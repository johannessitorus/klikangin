from collections.abc import Iterable
from threading import Lock
from typing import Protocol

from klikangin.control.cursor_mapping import CursorPosition
from klikangin.platform.windows.input_backend import (
    INPUT,
    InputSendError,
    MouseButton,
    build_mouse_button,
    build_normalized_move,
)


class InputSender(Protocol):
    """Kontrak pengiriman input untuk mouse controller."""

    def send(self, events: Iterable[INPUT]) -> int: ...


class MouseActionError(RuntimeError):
    """Kesalahan saat menjalankan aksi mouse."""


class MouseRecoveryError(MouseActionError):
    """Kesalahan ketika pelepasan tombol mouse gagal."""

    def __init__(
        self,
        button: MouseButton,
        original_error: InputSendError,
        release_error: InputSendError,
    ) -> None:
        self.button = button
        self.original_error = original_error
        self.release_error = release_error

        super().__init__(
            f"Gagal melepaskan tombol mouse {button} "
            "setelah kegagalan pengiriman input."
        )


class MouseController:
    """Mengelola klik, drag, dan pelepasan input mouse."""

    def __init__(
        self,
        backend: InputSender,
    ) -> None:
        self._backend = backend
        self._lock = Lock()

        self._pending_release: MouseButton | None = None
        self._dragging = False

    @property
    def pending_release(self) -> MouseButton | None:
        """Tombol yang masih memerlukan pelepasan."""

        with self._lock:
            return self._pending_release

    @property
    def is_dragging(self) -> bool:
        """Menunjukkan apakah drag sedang berlangsung."""

        with self._lock:
            return self._dragging

    def _release_pending_locked(self) -> int:
        if self._pending_release is None:
            return 0

        event = build_mouse_button(
            self._pending_release,
            pressed=False,
        )

        sent = self._backend.send([event])

        self._pending_release = None

        return sent

    def recover_pending_release(self) -> int:
        """Mencoba melepaskan tombol yang tertahan."""

        with self._lock:
            return self._release_pending_locked()

    def _perform_click(
        self,
        button: MouseButton,
        *,
        count: int,
    ) -> int:
        with self._lock:
            if self._pending_release is not None:
                raise MouseActionError(
                    "Aksi mouse diblokir karena masih "
                    "terdapat tombol yang perlu dilepaskan."
                )

            if self._dragging:
                raise MouseActionError("Klik tidak diperbolehkan selama drag.")

            events = []

            for _ in range(count):
                events.extend(
                    [
                        build_mouse_button(
                            button,
                            pressed=True,
                        ),
                        build_mouse_button(
                            button,
                            pressed=False,
                        ),
                    ]
                )

            try:
                return self._backend.send(events)

            except InputSendError as error:
                if 0 < error.sent < len(events) and error.sent % 2 == 1:
                    self._pending_release = button

                    try:
                        self._release_pending_locked()

                    except InputSendError as release_error:
                        raise MouseRecoveryError(
                            button,
                            error,
                            release_error,
                        ) from release_error

                raise

    def click(
        self,
        button: MouseButton = MouseButton.LEFT,
    ) -> int:
        """Menjalankan satu klik mouse."""

        return self._perform_click(
            button,
            count=1,
        )

    def double_click(self) -> int:
        """Menjalankan dua klik kiri dalam satu batch."""

        return self._perform_click(
            MouseButton.LEFT,
            count=2,
        )

    def start_drag(
        self,
        position: CursorPosition,
    ) -> int:
        """Memindahkan kursor ke target dan memulai drag."""

        with self._lock:
            if self._pending_release is not None:
                raise MouseActionError(
                    "Drag diblokir karena masih ada tombol mouse yang tertahan."
                )

            if self._dragging:
                return 0

            if not isinstance(position, CursorPosition):
                raise ValueError("Posisi awal drag tidak valid.")

            events = [
                build_normalized_move(
                    position.x,
                    position.y,
                ),
                build_mouse_button(
                    MouseButton.LEFT,
                    pressed=True,
                ),
            ]

            sent = self._backend.send(events)

            # Drag aktif hanya jika seluruh event berhasil.
            self._dragging = True

            return sent

    def _end_drag_locked(self) -> int:
        if not self._dragging:
            return 0

        # Hentikan status drag, tetapi pertahankan informasi
        # kepemilikan tombol sampai release berhasil.
        self._dragging = False
        self._pending_release = MouseButton.LEFT

        return self._release_pending_locked()

    def move_drag(
        self,
        position: CursorPosition,
    ) -> int:
        """Memindahkan kursor tanpa mengulang button down."""

        with self._lock:
            if not self._dragging:
                raise MouseActionError("Drag belum diaktifkan.")

            if not isinstance(position, CursorPosition):
                self._end_drag_locked()

                raise ValueError("Posisi drag tidak valid.")

            event = build_normalized_move(
                position.x,
                position.y,
            )

            try:
                return self._backend.send([event])

            except InputSendError as error:
                # Kesalahan perpindahan harus menghentikan drag.
                try:
                    self._end_drag_locked()

                except InputSendError as release_error:
                    raise MouseRecoveryError(
                        MouseButton.LEFT,
                        error,
                        release_error,
                    ) from release_error

                raise

    def end_drag(self) -> int:
        """Mengakhiri drag dan melakukan drop."""

        with self._lock:
            return self._end_drag_locked()

    def release_all(self) -> int:
        """Melepaskan input mouse milik controller."""

        with self._lock:
            if self._dragging:
                return self._end_drag_locked()

            return self._release_pending_locked()

    def scroll(self, notches: int) -> int:
        """Mengirim scroll vertikal melalui Windows Input Backend."""

        from klikangin.control.scroll_controller import MAX_SCROLL_NOTCHES
        from klikangin.platform.windows.input_backend import (
            WHEEL_DELTA,
            build_mouse_wheel,
        )

        if (
            type(notches) is not int
            or notches == 0
            or abs(notches) > MAX_SCROLL_NOTCHES
        ):
            raise ValueError("Jumlah scroll notch tidak valid.")

        with self._lock:
            if self._dragging:
                raise MouseActionError("Scroll tidak diperbolehkan selama drag.")

            if self._pending_release is not None:
                raise MouseActionError(
                    "Scroll diblokir karena masih ada tombol mouse yang tertahan."
                )

            event = build_mouse_wheel(
                notches * WHEEL_DELTA,
            )

            return self._backend.send([event])
