import pytest

from klikangin.gestures.pinch_hysteresis import (
    PinchConfig,
    PinchEvent,
    PinchHysteresis,
)


def press_pinch(hysteresis):
    hysteresis.update(
        0.00,
        0.50,
        can_press=False,
    )

    return hysteresis.update(
        0.05,
        0.20,
        can_press=True,
    )


def test_starts_disarmed_when_pinch_already_closed():
    hysteresis = PinchHysteresis()

    assert hysteresis.update(0.00, 0.20, can_press=True) == PinchEvent.NONE

    assert not hysteresis.is_pressed
    assert not hysteresis.is_armed


def test_requires_open_distance_to_arm():
    hysteresis = PinchHysteresis()

    hysteresis.update(0.00, 0.34, can_press=False)
    assert not hysteresis.is_armed

    hysteresis.update(0.05, 0.35, can_press=False)
    assert hysteresis.is_armed


def test_press_requires_confirmed_pose():
    hysteresis = PinchHysteresis()

    hysteresis.update(0.00, 0.50, can_press=False)

    assert hysteresis.update(0.05, 0.20, can_press=False) == PinchEvent.NONE

    assert hysteresis.update(0.10, 0.20, can_press=True) == PinchEvent.PRESSED


def test_activation_threshold_boundary():
    hysteresis = PinchHysteresis()

    hysteresis.update(0.00, 0.50, can_press=False)

    assert hysteresis.update(0.05, 0.25, can_press=True) == PinchEvent.PRESSED


def test_held_pinch_does_not_repeat():
    hysteresis = PinchHysteresis()

    assert press_pinch(hysteresis) == PinchEvent.PRESSED

    for index in range(2, 10):
        assert (
            hysteresis.update(
                index * 0.05,
                0.20,
                can_press=True,
            )
            == PinchEvent.NONE
        )

    assert hysteresis.is_pressed


def test_dead_zone_preserves_pressed_state():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(0.10, 0.30, can_press=False) == PinchEvent.NONE

    assert hysteresis.is_pressed


def test_release_threshold_boundary():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(0.10, 0.34, can_press=False) == PinchEvent.NONE

    assert hysteresis.update(0.15, 0.35, can_press=False) == PinchEvent.RELEASED

    assert not hysteresis.is_pressed
    assert hysteresis.is_armed


def test_normal_release_allows_next_press():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(0.10, 0.40, can_press=False) == PinchEvent.RELEASED

    assert hysteresis.update(0.15, 0.20, can_press=True) == PinchEvent.PRESSED


@pytest.mark.parametrize(
    "distance",
    [
        None,
        -0.1,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_distance_cancels_pressed_pinch(distance):
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(0.10, distance, can_press=True) == PinchEvent.CANCELLED

    assert not hysteresis.is_pressed
    assert not hysteresis.is_armed


def test_invalid_tracking_cancels_pinch():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert (
        hysteresis.update(
            0.10,
            0.20,
            can_press=True,
            tracking_valid=False,
        )
        == PinchEvent.CANCELLED
    )


def test_cancel_disarms_without_press():
    hysteresis = PinchHysteresis()

    hysteresis.update(0.00, 0.50, can_press=False)

    assert hysteresis.cancel() == PinchEvent.NONE
    assert not hysteresis.is_armed


def test_manual_cancel_is_idempotent():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.cancel() == PinchEvent.CANCELLED
    assert hysteresis.cancel() == PinchEvent.NONE


def test_large_frame_gap_cancels_pinch():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(0.30, 0.20, can_press=True) == PinchEvent.CANCELLED

    assert not hysteresis.is_pressed
    assert not hysteresis.is_armed


@pytest.mark.parametrize(
    "timestamp",
    [0.05, 0.04],
)
def test_non_monotonic_timestamp_cancels_pinch(timestamp):
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(timestamp, 0.20, can_press=True) == PinchEvent.CANCELLED


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timestamp_cancels_pinch(timestamp):
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(timestamp, 0.20, can_press=True) == PinchEvent.CANCELLED


@pytest.mark.parametrize(
    "config",
    [
        {"activation_threshold": 0.0},
        {"activation_threshold": 0.35},
        {"release_threshold": 0.20},
        {"release_threshold": float("nan")},
        {"max_gap": float("inf")},
    ],
)
def test_invalid_pinch_config(config):
    with pytest.raises(ValueError):
        PinchConfig(**config)


def test_tracking_loss_requires_release_before_rearming():
    hysteresis = PinchHysteresis()

    press_pinch(hysteresis)

    assert hysteresis.update(0.10, None, can_press=False) == PinchEvent.CANCELLED

    assert hysteresis.update(0.15, 0.20, can_press=True) == PinchEvent.NONE

    hysteresis.update(0.20, 0.40, can_press=False)

    assert hysteresis.update(0.25, 0.20, can_press=True) == PinchEvent.PRESSED
