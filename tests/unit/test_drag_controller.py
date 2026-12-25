import pytest

from klikangin.control.cursor_mapping import CursorPosition
from klikangin.control.mouse_controller import (
    MouseActionError,
    MouseController,
    MouseRecoveryError,
)
from klikangin.platform.windows.input_backend import (
    MOUSEEVENTF_ABSOLUTE,
    MOUSEEVENTF_LEFTDOWN,
    MOUSEEVENTF_LEFTUP,
    MOUSEEVENTF_MOVE,
    MOUSEEVENTF_RIGHTUP,
    InputSendError,
    MouseButton,
    WindowsInputBackend,
)

MOVE_FLAGS = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE


class FakeSender:
    """Simulasi SendInput untuk pengujian drag."""

    def __init__(self, results=None):
        self.results = list(results or [])
        self.calls = []

    def __call__(self, count, packets, size):
        self.calls.append(
            [
                (
                    packet.mi.dwFlags,
                    packet.mi.dx,
                    packet.mi.dy,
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

    return MouseController(backend), sender


def test_initial_idle():
    controller, _ = make_controller()

    assert not controller.is_dragging
    assert controller.pending_release is None


def test_start_drag_moves_then_holds():
    controller, sender = make_controller()

    result = controller.start_drag(CursorPosition(0.5, 0.5))

    assert result == 2
    assert controller.is_dragging

    assert sender.calls == [
        [
            (MOVE_FLAGS, 32768, 32768),
            (MOUSEEVENTF_LEFTDOWN, 0, 0),
        ]
    ]


def test_move_does_not_repeat_button_down():
    controller, sender = make_controller()

    controller.start_drag(CursorPosition(0.2, 0.2))

    controller.move_drag(CursorPosition(0.4, 0.4))

    controller.move_drag(CursorPosition(0.8, 0.8))

    assert controller.is_dragging
    assert len(sender.calls) == 3

    assert sender.calls[1] == [(MOVE_FLAGS, 26214, 26214)]

    assert sender.calls[2] == [(MOVE_FLAGS, 52428, 52428)]


def test_drop_once():
    controller, sender = make_controller()

    controller.start_drag(CursorPosition(0.5, 0.5))

    assert controller.end_drag() == 1
    assert controller.end_drag() == 0

    assert not controller.is_dragging
    assert controller.pending_release is None

    assert sender.calls[-1] == [(MOUSEEVENTF_LEFTUP, 0, 0)]

    assert len(sender.calls) == 2


def test_end_when_idle():
    controller, sender = make_controller()

    assert controller.end_drag() == 0
    assert sender.calls == []


def test_release_all_ends_drag():
    controller, sender = make_controller()

    controller.start_drag(CursorPosition(0.5, 0.5))

    assert controller.release_all() == 1

    assert not controller.is_dragging

    assert sender.calls[-1] == [(MOUSEEVENTF_LEFTUP, 0, 0)]

    assert controller.pending_release is None


def test_duplicate_start_does_not_press_again():
    controller, sender = make_controller()

    controller.start_drag(CursorPosition(0.5, 0.5))

    result = controller.start_drag(CursorPosition(0.6, 0.6))

    assert result == 0
    assert controller.is_dragging
    assert len(sender.calls) == 1


@pytest.mark.parametrize(
    "action",
    [
        "left",
        "right",
        "double",
    ],
)
def test_clicking_during_drag_is_blocked(action):
    controller, sender = make_controller()

    controller.start_drag(CursorPosition(0.5, 0.5))

    with pytest.raises(MouseActionError):
        if action == "left":
            controller.click()

        elif action == "right":
            controller.click(MouseButton.RIGHT)

        else:
            controller.double_click()

    assert len(sender.calls) == 1
    assert controller.is_dragging


def test_move_without_drag():
    controller, sender = make_controller()

    with pytest.raises(MouseActionError):
        controller.move_drag(CursorPosition(0.5, 0.5))

    assert sender.calls == []


def test_invalid_start_position():
    controller, sender = make_controller()

    with pytest.raises(ValueError):
        controller.start_drag(None)

    assert not controller.is_dragging
    assert sender.calls == []


def test_invalid_move_releases_button():
    controller, sender = make_controller()

    controller.start_drag(CursorPosition(0.5, 0.5))

    with pytest.raises(ValueError):
        controller.move_drag(None)

    assert not controller.is_dragging
    assert controller.pending_release is None

    assert sender.calls[-1] == [(MOUSEEVENTF_LEFTUP, 0, 0)]


@pytest.mark.parametrize("sent", [0, 1])
def test_start_failure_does_not_activate_drag(sent):
    controller, sender = make_controller([sent])

    with pytest.raises(InputSendError):
        controller.start_drag(CursorPosition(0.5, 0.5))

    assert not controller.is_dragging
    assert controller.pending_release is None

    # Event pertama adalah MOVE, bukan button down.
    assert len(sender.calls) == 1


def test_move_failure_releases_button():
    controller, sender = make_controller([2, 0, 1])

    controller.start_drag(CursorPosition(0.5, 0.5))

    with pytest.raises(InputSendError):
        controller.move_drag(CursorPosition(0.7, 0.7))

    assert not controller.is_dragging
    assert controller.pending_release is None

    assert sender.calls[-1] == [(MOUSEEVENTF_LEFTUP, 0, 0)]


def test_move_recovery_failure():
    controller, sender = make_controller([2, 0, 0])

    controller.start_drag(CursorPosition(0.5, 0.5))

    with pytest.raises(MouseRecoveryError):
        controller.move_drag(CursorPosition(0.7, 0.7))

    assert not controller.is_dragging

    assert controller.pending_release == MouseButton.LEFT

    assert len(sender.calls) == 3


def test_end_failure_blocks_and_recover():
    controller, sender = make_controller([2, 0, 1, 2])

    controller.start_drag(CursorPosition(0.5, 0.5))

    with pytest.raises(InputSendError):
        controller.end_drag()

    assert not controller.is_dragging

    assert controller.pending_release == MouseButton.LEFT

    with pytest.raises(MouseActionError):
        controller.click()

    with pytest.raises(MouseActionError):
        controller.start_drag(CursorPosition(0.8, 0.8))

    assert controller.release_all() == 1
    assert controller.pending_release is None

    assert controller.click() == 2
    assert len(sender.calls) == 4


def test_release_all_idle_is_noop():
    controller, sender = make_controller()

    assert controller.release_all() == 0
    assert sender.calls == []


def test_pending_failed_click_blocks_drag():
    controller, sender = make_controller([1, 0])

    with pytest.raises(MouseRecoveryError):
        controller.click(MouseButton.RIGHT)

    with pytest.raises(MouseActionError):
        controller.start_drag(CursorPosition(0.5, 0.5))

    assert len(sender.calls) == 2


def test_release_all_recovers_other_button():
    controller, sender = make_controller([1, 0, 1])

    with pytest.raises(MouseRecoveryError):
        controller.click(MouseButton.RIGHT)

    assert controller.pending_release == MouseButton.RIGHT

    assert controller.release_all() == 1

    assert controller.pending_release is None

    assert sender.calls[-1] == [(MOUSEEVENTF_RIGHTUP, 0, 0)]
