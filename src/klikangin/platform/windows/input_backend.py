import ctypes
import sys
from collections.abc import Callable, Iterable
from enum import StrEnum
from threading import Lock

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
INPUT_HARDWARE = 2

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

ABSOLUTE_MAX = 65535
WHEEL_DELTA = 120
MAX_BATCH_SIZE = 64


class MouseButton(StrEnum):
    """Tombol mouse yang didukung."""

    LEFT = "LEFT"
    RIGHT = "RIGHT"
    MIDDLE = "MIDDLE"


class MOUSEINPUT(ctypes.Structure):
    """Struktur native input mouse Windows."""

    _fields_ = [
        ("dx", ctypes.c_int32),
        ("dy", ctypes.c_int32),
        ("mouseData", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    """Struktur native input keyboard Windows."""

    _fields_ = [
        ("wVk", ctypes.c_uint16),
        ("wScan", ctypes.c_uint16),
        ("dwFlags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    """Struktur hardware untuk melengkapi layout Win32."""

    _fields_ = [
        ("uMsg", ctypes.c_uint32),
        ("wParamL", ctypes.c_uint16),
        ("wParamH", ctypes.c_uint16),
    ]


class INPUTUNION(ctypes.Union):
    """Union native untuk berbagai jenis input."""

    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    """Struktur yang diterima fungsi Win32 SendInput."""

    _anonymous_ = ("payload",)

    _fields_ = [
        ("type", ctypes.c_uint32),
        ("payload", INPUTUNION),
    ]


class InputSendError(RuntimeError):
    """Kesalahan pengiriman input ke Windows."""

    def __init__(
        self,
        requested: int,
        sent: int,
        winerror: int,
    ) -> None:
        self.requested = requested
        self.sent = sent
        self.winerror = winerror

        super().__init__(
            f"SendInput gagal: "
            f"{sent}/{requested} event terkirim. "
            f"Windows error: {winerror}."
        )


def _mouse_input(
    flags: int,
    *,
    x: int = 0,
    y: int = 0,
    data: int = 0,
) -> INPUT:
    event = INPUT()
    event.type = INPUT_MOUSE

    event.mi = MOUSEINPUT(
        dx=x,
        dy=y,
        mouseData=data & 0xFFFFFFFF,
        dwFlags=flags,
        time=0,
        dwExtraInfo=0,
    )

    return event


def build_absolute_move(
    x: int,
    y: int,
    *,
    virtual_desktop: bool = True,
) -> INPUT:
    """Membuat event perpindahan kursor absolut."""

    if (
        type(x) is not int
        or type(y) is not int
        or not 0 <= x <= ABSOLUTE_MAX
        or not 0 <= y <= ABSOLUTE_MAX
    ):
        raise ValueError("Koordinat absolut harus berada pada rentang 0-65535.")

    flags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE

    if virtual_desktop:
        flags |= MOUSEEVENTF_VIRTUALDESK

    return _mouse_input(
        flags,
        x=x,
        y=y,
    )


def build_mouse_button(
    button: MouseButton,
    *,
    pressed: bool,
) -> INPUT:
    """Membuat event button down atau button up."""

    if not isinstance(button, MouseButton):
        raise ValueError("Tombol mouse tidak valid.")

    flags = {
        MouseButton.LEFT: (
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
        ),
        MouseButton.RIGHT: (
            MOUSEEVENTF_RIGHTDOWN,
            MOUSEEVENTF_RIGHTUP,
        ),
        MouseButton.MIDDLE: (
            MOUSEEVENTF_MIDDLEDOWN,
            MOUSEEVENTF_MIDDLEUP,
        ),
    }

    down_flag, up_flag = flags[button]

    return _mouse_input(down_flag if pressed else up_flag)


def build_mouse_wheel(
    delta: int,
    *,
    horizontal: bool = False,
) -> INPUT:
    """Membuat event scroll vertikal atau horizontal."""

    if type(delta) is not int or delta == 0 or not -(2**31) <= delta < 2**31:
        raise ValueError("Scroll delta tidak valid.")

    flags = MOUSEEVENTF_HWHEEL if horizontal else MOUSEEVENTF_WHEEL

    return _mouse_input(
        flags,
        data=delta,
    )


def build_key_input(
    virtual_key: int,
    *,
    pressed: bool,
    extended: bool = False,
) -> INPUT:
    """Membuat event keyboard berdasarkan virtual-key code."""

    if type(virtual_key) is not int or not 1 <= virtual_key <= 254:
        raise ValueError("Virtual-key code tidak valid.")

    flags = 0

    if not pressed:
        flags |= KEYEVENTF_KEYUP

    if extended:
        flags |= KEYEVENTF_EXTENDEDKEY

    event = INPUT()
    event.type = INPUT_KEYBOARD

    event.ki = KEYBDINPUT(
        wVk=virtual_key,
        wScan=0,
        dwFlags=flags,
        time=0,
        dwExtraInfo=0,
    )

    return event


class WindowsInputBackend:
    """Adapter pengiriman input menggunakan Win32 SendInput."""

    def __init__(
        self,
        *,
        sender: Callable | None = None,
        last_error: Callable[[], int] | None = None,
    ) -> None:
        self._lock = Lock()

        if sender is not None:
            self._sender = sender
            self._last_error = last_error or (lambda: 0)
            self._clear_error = lambda: None

            return

        if sys.platform != "win32":
            raise OSError("Windows Input Backend hanya mendukung Windows.")

        self._user32 = ctypes.WinDLL(
            "user32.dll",
            use_last_error=True,
        )

        self._sender = self._user32.SendInput

        self._sender.argtypes = [
            ctypes.c_uint32,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        ]

        self._sender.restype = ctypes.c_uint32

        self._last_error = last_error or ctypes.get_last_error

        self._clear_error = lambda: ctypes.set_last_error(0)

    def send(
        self,
        events: Iterable[INPUT],
    ) -> int:
        """Mengirim kumpulan event dan memvalidasi hasilnya."""

        packets = tuple(events)

        if not packets:
            return 0

        if len(packets) > MAX_BATCH_SIZE:
            raise ValueError("Jumlah event melebihi batas batch.")

        for packet in packets:
            if not isinstance(packet, INPUT) or packet.type not in (
                INPUT_MOUSE,
                INPUT_KEYBOARD,
            ):
                raise ValueError("Jenis input tidak didukung.")

        array = (INPUT * len(packets))(*packets)

        with self._lock:
            self._clear_error()

            sent = self._sender(
                len(packets),
                array,
                ctypes.sizeof(INPUT),
            )

            if sent != len(packets):
                raise InputSendError(
                    requested=len(packets),
                    sent=sent,
                    winerror=self._last_error(),
                )

        return sent


def build_normalized_move(
    x: float,
    y: float,
) -> INPUT:
    """Mengubah koordinat 0-1 menjadi input layar utama."""

    from math import isfinite

    values = (x, y)

    if not all(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
        and 0 <= value <= 1
        for value in values
    ):
        raise ValueError("Koordinat ternormalisasi tidak valid.")

    return build_absolute_move(
        round(x * ABSOLUTE_MAX),
        round(y * ABSOLUTE_MAX),
        virtual_desktop=False,
    )
