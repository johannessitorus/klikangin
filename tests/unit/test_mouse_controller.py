import pytest

from klikangin.control.mouse_controller import (
    MouseActionError,
    MouseController,
    MouseRecoveryError,
)
from klikangin.platform.windows.input_backend import (
    MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP,
    MOUSEEVENTF_MIDDLEDOWN,
    MOUSEEVENTF_MIDDLEUP,
    MOUSEEVENTF_RIGHTDOWN,
    MOUSEEVENTF_RIGHTUP,
    InputSendError,
    MouseButton,
    WindowsInputBackend,
)


class FakeSender:
    """Simulasi pengiriman input tanpa kontrol mouse nyata."""

    def __init__(self, results=None):
        self.results = list(results or [])
        self.calls = []

    def __call__(self, count, packets, size):
        self.calls.append(tuple(packet.mi.dwFlags for packet in packets))

        if self.results:
            return self.results.pop(0)

        return count


def make_controller(results=None):
    sender = FakeSender(results)

    backend = WindowsInputBackend(
        sender=sender,
        last_error=lambda: 5,
    )

    return MouseController(backend), sender


@pytest.mark.parametrize(
    "button,down,up",
    [
        (
            MouseButton.LEFT,
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
        ),
        (
            MouseButton.RIGHT,
            MOUSEEVENTF_RIGHTDOWN,
            MOUSEEVENTF_RIGHTUP,
        ),
        (
            MouseButton.MIDDLE,
            MOUSEEVENTF_MIDDLEDOWN,
            MOUSEEVENTF_MIDDLEUP,
        ),
    ],
)
def test_single_click_batch(button, down, up):
    controller, sender = make_controller()

    result = controller.click(button)

    assert result == 2
    assert sender.calls == [(down, up)]
    assert controller.pending_release is None


def test_double_click_batch():
    controller, sender = make_controller()

    result = controller.double_click()

    assert result == 4

    assert sender.calls == [
        (
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
        )
    ]


def test_repeated_calls_are_separate_batches():
    controller, sender = make_controller()

    controller.click()
    controller.click()

    assert sender.calls == [
        (
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
        ),
        (
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
        ),
    ]


def test_invalid_button():
    controller, sender = make_controller()

    with pytest.raises(ValueError):
        controller.click("invalid")

    assert sender.calls == []


def test_zero_sent_does_not_release():
    controller, sender = make_controller([0])

    with pytest.raises(InputSendError) as error:
        controller.click()

    assert error.value.sent == 0
    assert controller.pending_release is None

    assert len(sender.calls) == 1


@pytest.mark.parametrize(
    "button,down,up",
    [
        (
            MouseButton.LEFT,
            MOUSEEVENTF_LEFTDOWN,
            MOUSEEVENTF_LEFTUP,
        ),
        (
            MouseButton.RIGHT,
            MOUSEEVENTF_RIGHTDOWN,
            MOUSEEVENTF_RIGHTUP,
        ),
        (
            MouseButton.MIDDLE,
            MOUSEEVENTF_MIDDLEDOWN,
            MOUSEEVENTF_MIDDLEUP,
        ),
    ],
)
def test_partial_click_recovers_button(
    button,
    down,
    up,
):
    controller, sender = make_controller([1, 1])

    with pytest.raises(InputSendError) as error:
        controller.click(button)

    assert error.value.sent == 1

    assert sender.calls == [
        (down, up),
        (up,),
    ]

    assert controller.pending_release is None


@pytest.mark.parametrize("sent", [1, 3])
def test_partial_double_click_recovers_button(sent):
    controller, sender = make_controller([sent, 1])

    with pytest.raises(InputSendError):
        controller.double_click()

    assert len(sender.calls) == 2

    assert sender.calls[-1] == (MOUSEEVENTF_LEFTUP,)

    assert controller.pending_release is None


def test_partial_double_click_even_does_not_repeat():
    controller, sender = make_controller([2])

    with pytest.raises(InputSendError) as error:
        controller.double_click()

    assert error.value.sent == 2

    # Satu pasangan down/up sudah dikirim.
    # Jangan mengulangi double click.
    assert len(sender.calls) == 1

    assert controller.pending_release is None


def test_recovery_failure_blocks_new_clicks():
    controller, sender = make_controller([1, 0])

    with pytest.raises(MouseRecoveryError):
        controller.click()

    assert controller.pending_release == MouseButton.LEFT

    with pytest.raises(MouseActionError):
        controller.click(MouseButton.RIGHT)

    with pytest.raises(MouseActionError):
        controller.double_click()

    assert len(sender.calls) == 2


def test_manual_recovery_allows_new_clicks():
    controller, sender = make_controller([1, 0, 1, 2])

    with pytest.raises(MouseRecoveryError):
        controller.click()

    assert controller.recover_pending_release() == 1

    assert controller.pending_release is None

    assert controller.click() == 2
    assert len(sender.calls) == 4


def test_repeated_recovery_failure_remains_pending():
    controller, sender = make_controller([1, 0, 0])

    with pytest.raises(MouseRecoveryError):
        controller.click()

    with pytest.raises(InputSendError):
        controller.recover_pending_release()

    assert controller.pending_release == MouseButton.LEFT

    assert len(sender.calls) == 3


def test_no_pending_recovery_is_noop():
    controller, sender = make_controller()

    assert controller.recover_pending_release() == 0
    assert sender.calls == []
