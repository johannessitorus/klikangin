from enum import IntEnum
from threading import Lock

from klikangin.control.mouse_controller import InputSender
from klikangin.platform.windows.input_backend import (
    InputSendError,
    build_key_input,
)


class VirtualKey(IntEnum):
    """Daftar tombol keyboard yang diizinkan."""

    SPACE = 0x20
    PAGE_UP = 0x21
    PAGE_DOWN = 0x22
    END = 0x23
    HOME = 0x24
    LEFT = 0x25
    UP = 0x26
    RIGHT = 0x27
    DOWN = 0x28

    VOLUME_MUTE = 0xAD
    VOLUME_DOWN = 0xAE
    VOLUME_UP = 0xAF
    MEDIA_NEXT_TRACK = 0xB0
    MEDIA_PREV_TRACK = 0xB1
    MEDIA_PLAY_PAUSE = 0xB3


EXTENDED_KEYS = frozenset(
    {
        VirtualKey.PAGE_UP,
        VirtualKey.PAGE_DOWN,
        VirtualKey.END,
        VirtualKey.HOME,
        VirtualKey.LEFT,
        VirtualKey.UP,
        VirtualKey.RIGHT,
        VirtualKey.DOWN,
        VirtualKey.VOLUME_MUTE,
        VirtualKey.VOLUME_DOWN,
        VirtualKey.VOLUME_UP,
        VirtualKey.MEDIA_NEXT_TRACK,
        VirtualKey.MEDIA_PREV_TRACK,
        VirtualKey.MEDIA_PLAY_PAUSE,
    }
)


class KeyboardActionError(RuntimeError):
    """Kesalahan ketika menjalankan aksi keyboard."""


class KeyboardRecoveryError(KeyboardActionError):
    """Kesalahan ketika pelepasan tombol keyboard gagal."""

    def __init__(
        self,
        key: VirtualKey,
        original_error: InputSendError,
        release_error: InputSendError,
    ) -> None:
        self.key = key
        self.original_error = original_error
        self.release_error = release_error

        super().__init__(
            f"Gagal melepaskan tombol {key.name} setelah kegagalan pengiriman input."
        )


class KeyboardController:
    """Mengelola aksi keyboard yang diizinkan."""

    def __init__(
        self,
        backend: InputSender,
    ) -> None:
        self._backend = backend
        self._lock = Lock()

        self._pending_release: VirtualKey | None = None

    @property
    def pending_release(self) -> VirtualKey | None:
        """Tombol yang masih membutuhkan pelepasan."""

        with self._lock:
            return self._pending_release

    def _release_pending_locked(self) -> int:
        if self._pending_release is None:
            return 0

        key = self._pending_release

        event = build_key_input(
            int(key),
            pressed=False,
            extended=key in EXTENDED_KEYS,
        )

        sent = self._backend.send([event])

        self._pending_release = None

        return sent

    def release_all(self) -> int:
        """Melepaskan tombol keyboard milik controller."""

        with self._lock:
            return self._release_pending_locked()

    def tap(self, key: VirtualKey) -> int:
        """Mengirim satu kali penekanan tombol keyboard."""

        if not isinstance(key, VirtualKey):
            raise ValueError("Tombol keyboard tidak diizinkan.")

        with self._lock:
            if self._pending_release is not None:
                raise KeyboardActionError(
                    "Aksi keyboard diblokir karena masih terdapat tombol yang tertahan."
                )

            extended = key in EXTENDED_KEYS

            events = [
                build_key_input(
                    int(key),
                    pressed=True,
                    extended=extended,
                ),
                build_key_input(
                    int(key),
                    pressed=False,
                    extended=extended,
                ),
            ]

            try:
                return self._backend.send(events)

            except InputSendError as error:
                # KEY_DOWN berhasil, tetapi KEY_UP gagal.
                if error.sent == 1:
                    self._pending_release = key

                    try:
                        self._release_pending_locked()

                    except InputSendError as release_error:
                        raise KeyboardRecoveryError(
                            key,
                            error,
                            release_error,
                        ) from release_error

                # Jangan mengulang penekanan tombol otomatis.
                raise

    def next_slide(self) -> int:
        """Berpindah ke slide berikutnya."""

        return self.tap(VirtualKey.RIGHT)

    def previous_slide(self) -> int:
        """Kembali ke slide sebelumnya."""

        return self.tap(VirtualKey.LEFT)
