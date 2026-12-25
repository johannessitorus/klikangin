import ctypes
import sys

import pytest

from klikangin.platform.windows.input_backend import (
    HARDWAREINPUT,
    INPUT,
    INPUT_HARDWARE,
    INPUT_KEYBOARD,
    INPUT_MOUSE,
    KEYBDINPUT,
    KEYEVENTF_EXTENDEDKEY,
    KEYEVENTF_KEYUP,
    MAX_BATCH_SIZE,
    MOUSEEVENTF_ABSOLUTE,
    MOUSEEVENTF_HWHEEL,
    MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP,
    MOUSEEVENTF_MIDDLEDOWN,
    MOUSEEVENTF_MIDDLEUP,
    MOUSEEVENTF_MOVE,
    MOUSEEVENTF_RIGHTDOWN,
    MOUSEEVENTF_RIGHTUP,
    MOUSEEVENTF_VIRTUALDESK,
    MOUSEEVENTF_WHEEL,
    MOUSEINPUT,
    InputSendError,
    MouseButton,
    WindowsInputBackend,
    build_absolute_move,
    build_key_input,
    build_mouse_button,
    build_mouse_wheel,
)


class FakeSender:
    """Simulasi SendInput tanpa mengirim input nyata."""

    def __init__(self, result=None):
        self.result = result
        self.calls = []

    def __call__(self, count, packets, size):
        self.calls.append(
            (
                count,
                size,
                tuple(packet.type for packet in packets),
            )
        )

        return count if self.result is None else self.result


def test_structure_layout():
    pointer_size = ctypes.sizeof(ctypes.c_void_p)

    if pointer_size == 8:
        assert ctypes.sizeof(MOUSEINPUT) == 32
        assert ctypes.sizeof(KEYBDINPUT) == 24
        assert ctypes.sizeof(INPUT) == 40

    else:
        assert ctypes.sizeof(MOUSEINPUT) == 24
        assert ctypes.sizeof(KEYBDINPUT) == 16
        assert ctypes.sizeof(INPUT) == 28

    assert ctypes.sizeof(HARDWAREINPUT) == 8


@pytest.mark.parametrize("virtual_desktop", [True, False])
def test_move_absolute(virtual_desktop):
    event = build_absolute_move(
        12345,
        65535,
        virtual_desktop=virtual_desktop,
    )

    expected_flags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE

    if virtual_desktop:
        expected_flags |= MOUSEEVENTF_VIRTUALDESK

    assert event.type == INPUT_MOUSE
    assert event.mi.dx == 12345
    assert event.mi.dy == 65535
    assert event.mi.dwFlags == expected_flags


@pytest.mark.parametrize(
    "x,y",
    [
        (-1, 0),
        (0, 65536),
        (True, 0),
        (1.2, 1),
    ],
)
def test_invalid_absolute_coordinates(x, y):
    with pytest.raises(ValueError):
        build_absolute_move(x, y)


@pytest.mark.parametrize(
    "button,pressed,expected",
    [
        (MouseButton.LEFT, True, MOUSEEVENTF_LEFTDOWN),
        (MouseButton.LEFT, False, MOUSEEVENTF_LEFTUP),
        (MouseButton.RIGHT, True, MOUSEEVENTF_RIGHTDOWN),
        (MouseButton.RIGHT, False, MOUSEEVENTF_RIGHTUP),
        (MouseButton.MIDDLE, True, MOUSEEVENTF_MIDDLEDOWN),
        (MouseButton.MIDDLE, False, MOUSEEVENTF_MIDDLEUP),
    ],
)
def test_button_flags(button, pressed, expected):
    event = build_mouse_button(
        button,
        pressed=pressed,
    )

    assert event.type == INPUT_MOUSE
    assert event.mi.dwFlags == expected
    assert event.mi.mouseData == 0


def test_invalid_button():
    with pytest.raises(ValueError):
        build_mouse_button(
            "invalid",
            pressed=True,
        )


@pytest.mark.parametrize(
    "delta,horizontal,expected_flags",
    [
        (120, False, MOUSEEVENTF_WHEEL),
        (-120, False, MOUSEEVENTF_WHEEL),
        (120, True, MOUSEEVENTF_HWHEEL),
        (-120, True, MOUSEEVENTF_HWHEEL),
    ],
)
def test_wheel_signed_data(
    delta,
    horizontal,
    expected_flags,
):
    event = build_mouse_wheel(
        delta,
        horizontal=horizontal,
    )

    assert event.type == INPUT_MOUSE
    assert event.mi.dwFlags == expected_flags

    signed_data = ctypes.c_int32(event.mi.mouseData).value

    assert signed_data == delta


@pytest.mark.parametrize(
    "delta",
    [
        0,
        1.5,
        True,
        2**31,
    ],
)
def test_invalid_wheel_delta(delta):
    with pytest.raises(ValueError):
        build_mouse_wheel(delta)


@pytest.mark.parametrize(
    "pressed,extended,expected",
    [
        (True, False, 0),
        (False, False, KEYEVENTF_KEYUP),
        (True, True, KEYEVENTF_EXTENDEDKEY),
        (
            False,
            True,
            KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP,
        ),
    ],
)
def test_key_flags(pressed, extended, expected):
    event = build_key_input(
        0x41,
        pressed=pressed,
        extended=extended,
    )

    assert event.type == INPUT_KEYBOARD
    assert event.ki.wVk == 0x41
    assert event.ki.dwFlags == expected


@pytest.mark.parametrize(
    "virtual_key",
    [
        0,
        255,
        True,
        1.2,
    ],
)
def test_invalid_virtual_key(virtual_key):
    with pytest.raises(ValueError):
        build_key_input(
            virtual_key,
            pressed=True,
        )


def test_send_empty():
    sender = FakeSender()

    backend = WindowsInputBackend(
        sender=sender,
    )

    assert backend.send([]) == 0
    assert sender.calls == []


def test_send_batch():
    sender = FakeSender()

    backend = WindowsInputBackend(
        sender=sender,
    )

    packets = [
        build_mouse_button(
            MouseButton.LEFT,
            pressed=True,
        ),
        build_mouse_button(
            MouseButton.LEFT,
            pressed=False,
        ),
        build_key_input(
            0x41,
            pressed=True,
        ),
        build_key_input(
            0x41,
            pressed=False,
        ),
    ]

    assert backend.send(packets) == 4

    assert sender.calls == [
        (
            4,
            ctypes.sizeof(INPUT),
            (
                INPUT_MOUSE,
                INPUT_MOUSE,
                INPUT_KEYBOARD,
                INPUT_KEYBOARD,
            ),
        )
    ]


@pytest.mark.parametrize(
    "packet",
    [
        object(),
        INPUT(type=INPUT_HARDWARE),
    ],
)
def test_invalid_packet(packet):
    sender = FakeSender()

    backend = WindowsInputBackend(
        sender=sender,
    )

    with pytest.raises(ValueError):
        backend.send([packet])

    assert sender.calls == []


def test_send_total_failure():
    sender = FakeSender(result=0)

    backend = WindowsInputBackend(
        sender=sender,
        last_error=lambda: 5,
    )

    with pytest.raises(InputSendError) as error:
        backend.send(
            [
                build_key_input(
                    0x41,
                    pressed=True,
                ),
            ]
        )

    assert error.value.requested == 1
    assert error.value.sent == 0
    assert error.value.winerror == 5


def test_send_partial_failure():
    sender = FakeSender(result=1)

    backend = WindowsInputBackend(
        sender=sender,
        last_error=lambda: 0,
    )

    packets = [
        build_mouse_button(
            MouseButton.LEFT,
            pressed=True,
        ),
        build_mouse_button(
            MouseButton.LEFT,
            pressed=False,
        ),
    ]

    with pytest.raises(InputSendError) as error:
        backend.send(packets)

    assert error.value.requested == 2
    assert error.value.sent == 1

    # Tidak melakukan retry otomatis.
    assert len(sender.calls) == 1


def test_batch_limit():
    sender = FakeSender()

    backend = WindowsInputBackend(
        sender=sender,
    )

    packet = build_absolute_move(0, 0)

    with pytest.raises(ValueError):
        backend.send([packet for _ in range(MAX_BATCH_SIZE + 1)])

    assert sender.calls == []


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="Pengujian khusus Windows.",
)
def test_native_backend_loads():
    backend = WindowsInputBackend()

    # Verifikasi DLL tanpa mengirim aksi nyata.
    assert backend.send([]) == 0
