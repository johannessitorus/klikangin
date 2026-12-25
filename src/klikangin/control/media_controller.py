from enum import StrEnum

from klikangin.control.keyboard_controller import (
    KeyboardController,
    VirtualKey,
)


class MediaAction(StrEnum):
    """Daftar aksi multimedia yang diizinkan."""

    PLAY_PAUSE = "PLAY_PAUSE"
    NEXT_TRACK = "NEXT_TRACK"
    PREVIOUS_TRACK = "PREVIOUS_TRACK"
    VOLUME_UP = "VOLUME_UP"
    VOLUME_DOWN = "VOLUME_DOWN"
    MUTE_TOGGLE = "MUTE_TOGGLE"


MEDIA_KEYS = {
    MediaAction.PLAY_PAUSE: VirtualKey.MEDIA_PLAY_PAUSE,
    MediaAction.NEXT_TRACK: VirtualKey.MEDIA_NEXT_TRACK,
    MediaAction.PREVIOUS_TRACK: VirtualKey.MEDIA_PREV_TRACK,
    MediaAction.VOLUME_UP: VirtualKey.VOLUME_UP,
    MediaAction.VOLUME_DOWN: VirtualKey.VOLUME_DOWN,
    MediaAction.MUTE_TOGGLE: VirtualKey.VOLUME_MUTE,
}


class MediaController:
    """Mengelola aksi multimedia Windows."""

    def __init__(
        self,
        keyboard: KeyboardController,
    ) -> None:
        self._keyboard = keyboard

    def execute(self, action: MediaAction) -> int:
        """Menjalankan satu aksi multimedia."""

        if not isinstance(action, MediaAction):
            raise ValueError("Aksi multimedia tidak diizinkan.")

        key = MEDIA_KEYS[action]

        return self._keyboard.tap(key)
