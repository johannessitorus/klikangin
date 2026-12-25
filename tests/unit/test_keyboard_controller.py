import pytest

from klikangin.control.keyboard_controller import (
    EXTENDED_KEYS,
    KeyboardActionError,
    KeyboardController,
    KeyboardRecoveryError,
    VirtualKey,
)
from klikangin.platform.windows.input_backend import (
    INPUT_KEYBOARD,
    KEYEVENTF_EXTENDEDKEY,
    KEYEVENTF_KEYUP,
    InputSendError,
    WindowsInputBackend,
)


class FakeSender:
    """Simulasi SendInput untuk pengujian keyboard."""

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

    return KeyboardController(backend), sender


@pytest.mark.parametrize(
    "key",
    list(VirtualKey),
)
def test_tap_key(key):
    controller, sender = make_controller()

    assert controller.tap(key) == 2

    extended = KEYEVENTF_EXTENDEDKEY if key in EXTENDED_KEYS else 0

    assert sender.calls == [
        [
            (
                INPUT_KEYBOARD,
                int(key),
                extended,
            ),
            (
                INPUT_KEYBOARD,
                int(key),
                extended | KEYEVENTF_KEYUP,
            ),
        ]
    ]

    assert controller.pending_release is None


def test_next_slide():
    controller, sender = make_controller()

    assert controller.next_slide() == 2

    assert sender.calls == [
        [
            (
                INPUT_KEYBOARD,
                0x27,
                KEYEVENTF_EXTENDEDKEY,
            ),
            (
                INPUT_KEYBOARD,
                0x27,
                KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP,
            ),
        ]
    ]


def test_previous_slide():
    controller, sender = make_controller()

    assert controller.previous_slide() == 2

    assert sender.calls == [
        [
            (
                INPUT_KEYBOARD,
                0x25,
                KEYEVENTF_EXTENDEDKEY,
            ),
            (
                INPUT_KEYBOARD,
                0x25,
                KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP,
            ),
        ]
    ]


def test_repeated_taps_are_separate_batches():
    controller, sender = make_controller()

    controller.next_slide()
    controller.next_slide()

    assert len(sender.calls) == 2
    assert sender.calls[0] == sender.calls[1]


@pytest.mark.parametrize(
    "key",
    [
        0x27,
        "RIGHT",
        None,
        True,
        0x5B,
    ],
)
def test_invalid_key(key):
    controller, sender = make_controller()

    with pytest.raises(ValueError):
        controller.tap(key)

    assert sender.calls == []


def test_zero_sent_does_not_release():
    controller, sender = make_controller([0])

    with pytest.raises(InputSendError) as error:
        controller.next_slide()

    assert error.value.sent == 0

    assert controller.pending_release is None
    assert len(sender.calls) == 1


@pytest.mark.parametrize(
    "key",
    [
        VirtualKey.RIGHT,
        VirtualKey.SPACE,
    ],
)
def test_partial_send_releases_key(key):
    controller, sender = make_controller([1, 1])

    with pytest.raises(InputSendError) as error:
        controller.tap(key)

    assert error.value.sent == 1

    extended = KEYEVENTF_EXTENDEDKEY if key in EXTENDED_KEYS else 0

    assert sender.calls[-1] == [
        (
            INPUT_KEYBOARD,
            int(key),
            extended | KEYEVENTF_KEYUP,
        )
    ]

    assert controller.pending_release is None
    assert len(sender.calls) == 2


def test_recovery_failure_blocks_new_taps():
    controller, sender = make_controller([1, 0])

    with pytest.raises(KeyboardRecoveryError):
        controller.next_slide()

    assert controller.pending_release == VirtualKey.RIGHT

    with pytest.raises(KeyboardActionError):
        controller.previous_slide()

    assert len(sender.calls) == 2


def test_release_all_recovers_pending_key():
    controller, sender = make_controller([1, 0, 1, 2])

    with pytest.raises(KeyboardRecoveryError):
        controller.next_slide()

    assert controller.release_all() == 1
    assert controller.pending_release is None

    assert controller.previous_slide() == 2

    assert len(sender.calls) == 4


def test_release_failure_keeps_pending_key():
    controller, sender = make_controller([1, 0, 0])

    with pytest.raises(KeyboardRecoveryError):
        controller.next_slide()

    with pytest.raises(InputSendError):
        controller.release_all()

    assert controller.pending_release == VirtualKey.RIGHT

    assert len(sender.calls) == 3


def test_release_all_idle_is_noop():
    controller, sender = make_controller()

    assert controller.release_all() == 0
    assert sender.calls == []
