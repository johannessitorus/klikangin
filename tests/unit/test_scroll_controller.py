import ctypes

import pytest

from klikangin.control.cursor_mapping import CursorPosition
from klikangin.control.mouse_controller import (
    MouseActionError,
    MouseController,
    MouseRecoveryError,
)
from klikangin.control.scroll_controller import (
    ScrollConfig,
    ScrollController,
)
from klikangin.platform.windows.input_backend import (
    MOUSEEVENTF_WHEEL,
    InputSendError,
    MouseButton,
    WindowsInputBackend,
)


def test_first_sample_does_not_scroll():
    controller = ScrollController()

    assert (
        controller.update(
            0.0,
            (0.5, 0.5),
            active=True,
        )
        is None
    )


def test_scroll_up():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    event = controller.update(
        0.05,
        (0.5, 0.44),
        active=True,
    )

    assert event is not None
    assert event.notches == 1


def test_scroll_down():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    event = controller.update(
        0.05,
        (0.5, 0.56),
        active=True,
    )

    assert event is not None
    assert event.notches == -1


def test_inverted_direction():
    controller = ScrollController(
        ScrollConfig(
            invert_direction=True,
        )
    )

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    event = controller.update(
        0.05,
        (0.5, 0.44),
        active=True,
    )

    assert event is not None
    assert event.notches == -1


def test_small_movement_accumulates():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.03,
            (0.5, 0.49),
            active=True,
        )
        is None
    )

    assert (
        controller.update(
            0.06,
            (0.5, 0.47),
            active=True,
        )
        is None
    )

    event = controller.update(
        0.09,
        (0.5, 0.44),
        active=True,
    )

    assert event is not None
    assert event.notches == 1


def test_stationary_hand_does_not_repeat():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    event = controller.update(
        0.05,
        (0.5, 0.44),
        active=True,
    )

    assert event is not None

    for index in range(2, 20):
        assert (
            controller.update(
                index * 0.05,
                (0.5, 0.44),
                active=True,
            )
            is None
        )


def test_horizontal_movement_rejected():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            (0.65, 0.5),
            active=True,
        )
        is None
    )


def test_diagonal_movement_rejected():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            (0.60, 0.40),
            active=True,
        )
        is None
    )


def test_maximum_notches_capped():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    event = controller.update(
        0.05,
        (0.5, 0.32),
        active=True,
    )

    assert event is not None
    assert event.notches == 2


def test_cooldown_does_not_create_backlog():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    first = controller.update(
        0.05,
        (0.5, 0.44),
        active=True,
    )

    assert first is not None

    assert (
        controller.update(
            0.08,
            (0.5, 0.38),
            active=True,
        )
        is None
    )

    # Walaupun cooldown selesai, tangan diam
    # tidak boleh menghasilkan event tertunda.
    assert (
        controller.update(
            0.20,
            (0.5, 0.38),
            active=True,
        )
        is None
    )

    event = controller.update(
        0.25,
        (0.5, 0.32),
        active=True,
    )

    assert event is not None
    assert event.notches == 1


def test_inactive_resets_motion():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            (0.5, 0.3),
            active=False,
        )
        is None
    )

    assert (
        controller.update(
            0.10,
            (0.5, 0.2),
            active=True,
        )
        is None
    )


@pytest.mark.parametrize(
    "position",
    [
        None,
        (float("nan"), 0.5),
        (0.5, float("inf")),
        (-0.1, 0.5),
        (0.5, 1.1),
        (True, 0.5),
    ],
)
def test_invalid_position_resets_motion(position):
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            position,
            active=True,
        )
        is None
    )

    assert (
        controller.update(
            0.10,
            (0.5, 0.2),
            active=True,
        )
        is None
    )


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timestamp(timestamp):
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            timestamp,
            (0.5, 0.4),
            active=True,
        )
        is None
    )


@pytest.mark.parametrize(
    "timestamp",
    [
        0.10,
        0.09,
    ],
)
def test_duplicate_and_backward_timestamp(timestamp):
    controller = ScrollController()

    controller.update(
        0.10,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            timestamp,
            (0.5, 0.4),
            active=True,
        )
        is None
    )

    assert (
        controller.update(
            0.15,
            (0.5, 0.3),
            active=True,
        )
        is None
    )


def test_large_gap_resets_motion():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.20,
            (0.5, 0.4),
            active=True,
        )
        is None
    )

    assert (
        controller.update(
            0.24,
            (0.5, 0.3),
            active=True,
        )
        is None
    )

    event = controller.update(
        0.30,
        (0.5, 0.24),
        active=True,
    )

    assert event is not None


def test_position_jump_resets_anchor():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            (0.5, 0.1),
            active=True,
        )
        is None
    )

    assert (
        controller.update(
            0.10,
            (0.5, 0.1),
            active=True,
        )
        is None
    )

    event = controller.update(
        0.15,
        (0.5, 0.16),
        active=True,
    )

    assert event is not None
    assert event.notches == -1


def test_reset_clears_cooldown():
    controller = ScrollController()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            (0.5, 0.44),
            active=True,
        )
        is not None
    )

    controller.reset()

    controller.update(
        0.0,
        (0.5, 0.5),
        active=True,
    )

    assert (
        controller.update(
            0.05,
            (0.5, 0.44),
            active=True,
        )
        is not None
    )


@pytest.mark.parametrize(
    "config",
    [
        {"notch_distance": 0.0},
        {"notch_distance": float("nan")},
        {"axis_ratio": 1.0},
        {"min_interval": 0.0},
        {"max_gap": 0.0},
        {"max_step": 0.0},
        {"max_notches_per_event": 0},
        {"max_notches_per_event": 3},
        {"max_notches_per_event": True},
        {"invert_direction": 1},
    ],
)
def test_invalid_scroll_config(config):
    with pytest.raises(ValueError):
        ScrollConfig(**config)


class FakeSender:
    """Simulasi pengiriman scroll ke Windows."""

    def __init__(self, results=None):
        self.results = list(results or [])
        self.calls = []

    def __call__(self, count, packets, size):
        self.calls.append(
            [
                (
                    packet.mi.dwFlags,
                    ctypes.c_int32(packet.mi.mouseData).value,
                )
                for packet in packets
            ]
        )

        if self.results:
            return self.results.pop(0)

        return count


def make_mouse_controller(results=None):
    sender = FakeSender(results)

    backend = WindowsInputBackend(
        sender=sender,
        last_error=lambda: 5,
    )

    return MouseController(backend), sender


@pytest.mark.parametrize(
    "notches,expected_delta",
    [
        (1, 120),
        (-2, -240),
    ],
)
def test_send_scroll(notches, expected_delta):
    controller, sender = make_mouse_controller()

    assert controller.scroll(notches) == 1

    assert sender.calls == [
        [
            (
                MOUSEEVENTF_WHEEL,
                expected_delta,
            )
        ]
    ]


@pytest.mark.parametrize(
    "notches",
    [
        0,
        3,
        -3,
        True,
        1.2,
    ],
)
def test_invalid_notches(notches):
    controller, sender = make_mouse_controller()

    with pytest.raises(ValueError):
        controller.scroll(notches)

    assert sender.calls == []


def test_scroll_blocked_during_drag():
    controller, sender = make_mouse_controller()

    controller.start_drag(CursorPosition(0.5, 0.5))

    with pytest.raises(MouseActionError):
        controller.scroll(1)

    assert len(sender.calls) == 1


def test_scroll_blocked_by_pending_release():
    controller, sender = make_mouse_controller([1, 0])

    with pytest.raises(MouseRecoveryError):
        controller.click(MouseButton.LEFT)

    with pytest.raises(MouseActionError):
        controller.scroll(1)

    assert len(sender.calls) == 2


def test_scroll_backend_failure():
    controller, sender = make_mouse_controller([0])

    with pytest.raises(InputSendError):
        controller.scroll(1)

    assert len(sender.calls) == 1
