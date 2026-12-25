import pytest

from klikangin.control.keyboard_controller import (
    KeyboardActionError,
    KeyboardController,
    KeyboardRecoveryError,
    VirtualKey,
)
from klikangin.control.media_controller import (
    MediaAction,
    MediaController,
)
from klikangin.platform.windows.input_backend import (
    INPUT_KEYBOARD,
    KEYEVENTF_EXTENDEDKEY,
    KEYEVENTF_KEYUP,
    InputSendError,
    WindowsInputBackend,
)


class FakeSender:
    """Simulasi pengiriman input multimedia."""

    def __init__(self, results=None):
        self.results = list(results or [])
        self.calls = []

    def __call__(self, count, packets, size):
        self.calls.append(
            [
                (
                    packet.type,
                    packet.ki.wVk,
                    packet.ki.dwFlags,
                )
                for packet in packets
            ]
        )

        if self.results:
            return self.results.pop(0)

        return count


def make_controller(results=None):
    sender = FakeSender(results)

    backend = WindowsInputBackend(
        sender=sender,
        last_error=lambda: 5,
    )

    keyboard = KeyboardController(backend)
    media = MediaController(keyboard)

    return media, keyboard, sender


@pytest.mark.parametrize(
    ("action", "expected_key"),
    [
        (MediaAction.PLAY_PAUSE, 0xB3),
        (MediaAction.NEXT_TRACK, 0xB0),
        (MediaAction.PREVIOUS_TRACK, 0xB1),
        (MediaAction.VOLUME_UP, 0xAF),
        (MediaAction.VOLUME_DOWN, 0xAE),
        (MediaAction.MUTE_TOGGLE, 0xAD),
    ],
)
def test_execute_media_action(action, expected_key):
    media, keyboard, sender = make_controller()

    assert media.execute(action) == 2

    assert sender.calls == [
        [
            (
                INPUT_KEYBOARD,
                expected_key,
                KEYEVENTF_EXTENDEDKEY,
            ),
            (
                INPUT_KEYBOARD,
                expected_key,
                KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP,
            ),
        ]
    ]

    assert keyboard.pending_release is None


@pytest.mark.parametrize(
    "action",
    [
        None,
        "PLAY_PAUSE",
        True,
        0xB3,
    ],
)
def test_invalid_media_action(action):
    media, _, sender = make_controller()

    with pytest.raises(ValueError):
        media.execute(action)

    assert sender.calls == []


def test_volume_actions_are_separate():
    media, _, sender = make_controller()

    media.execute(MediaAction.VOLUME_UP)
    media.execute(MediaAction.VOLUME_UP)

    assert len(sender.calls) == 2
    assert sender.calls[0] == sender.calls[1]

    assert len(sender.calls[0]) == 2


def test_zero_sent_does_not_retry():
    media, keyboard, sender = make_controller([0])

    with pytest.raises(InputSendError) as error:
        media.execute(MediaAction.PLAY_PAUSE)

    assert error.value.sent == 0
    assert len(sender.calls) == 1
    assert keyboard.pending_release is None


def test_partial_send_releases_media_key():
    media, keyboard, sender = make_controller([1, 1])

    with pytest.raises(InputSendError):
        media.execute(MediaAction.PLAY_PAUSE)

    assert sender.calls[-1] == [
        (
            INPUT_KEYBOARD,
            0xB3,
            KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP,
        )
    ]

    assert len(sender.calls) == 2
    assert keyboard.pending_release is None


def test_failed_media_release_blocks_keyboard_and_media():
    media, keyboard, sender = make_controller([1, 0, 1, 2])

    with pytest.raises(KeyboardRecoveryError):
        media.execute(MediaAction.PLAY_PAUSE)

    assert keyboard.pending_release == VirtualKey.MEDIA_PLAY_PAUSE

    with pytest.raises(KeyboardActionError):
        media.execute(MediaAction.NEXT_TRACK)

    with pytest.raises(KeyboardActionError):
        keyboard.next_slide()

    assert len(sender.calls) == 2

    assert keyboard.release_all() == 1
    assert keyboard.pending_release is None

    assert media.execute(MediaAction.NEXT_TRACK) == 2


def test_pending_keyboard_release_blocks_media():
    media, keyboard, sender = make_controller([1, 0])

    with pytest.raises(KeyboardRecoveryError):
        keyboard.next_slide()

    assert keyboard.pending_release == VirtualKey.RIGHT

    with pytest.raises(KeyboardActionError):
        media.execute(MediaAction.VOLUME_UP)

    assert len(sender.calls) == 2
