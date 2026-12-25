import pytest

from klikangin.gestures.stabilizer import (
    GestureStabilizer,
    StabilizerConfig,
)
from klikangin.gestures.static_recognizer import Gesture


def confirm_gesture(
    stabilizer,
    gesture=Gesture.OPEN_PALM,
    start=0.0,
):
    stabilizer.update(start, gesture)
    stabilizer.update(start + 0.05, gesture)

    return stabilizer.update(start + 0.10, gesture)


def test_candidate_requires_duration_and_frames():
    stabilizer = GestureStabilizer()

    assert stabilizer.update(0.00, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.update(0.03, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.update(0.06, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.update(0.09, Gesture.OPEN_PALM) == Gesture.OPEN_PALM


def test_minimum_frames_is_required():
    stabilizer = GestureStabilizer(
        StabilizerConfig(
            min_frames=4,
            min_duration=0.05,
        )
    )

    assert stabilizer.update(0.00, Gesture.FIST) == Gesture.UNKNOWN
    assert stabilizer.update(0.06, Gesture.FIST) == Gesture.UNKNOWN
    assert stabilizer.update(0.12, Gesture.FIST) == Gesture.UNKNOWN
    assert stabilizer.update(0.18, Gesture.FIST) == Gesture.FIST


def test_confirmed_gesture_remains_stable():
    stabilizer = GestureStabilizer()

    assert confirm_gesture(stabilizer) == Gesture.OPEN_PALM
    assert stabilizer.update(0.15, Gesture.OPEN_PALM) == Gesture.OPEN_PALM
    assert stabilizer.stable_gesture == Gesture.OPEN_PALM


def test_gesture_change_invalidates_previous_gesture():
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)

    assert stabilizer.update(0.13, Gesture.POINTING) == Gesture.UNKNOWN
    assert stabilizer.update(0.18, Gesture.POINTING) == Gesture.UNKNOWN
    assert stabilizer.update(0.23, Gesture.POINTING) == Gesture.POINTING


def test_flickering_gesture_does_not_confirm():
    stabilizer = GestureStabilizer()

    for index in range(10):
        gesture = Gesture.OPEN_PALM if index % 2 == 0 else Gesture.PEACE

        assert (
            stabilizer.update(
                index * 0.04,
                gesture,
            )
            == Gesture.UNKNOWN
        )


@pytest.mark.parametrize(
    "observation",
    [None, Gesture.UNKNOWN],
)
def test_invalid_observation_clears_gesture(observation):
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)

    assert stabilizer.update(0.13, observation) == Gesture.UNKNOWN
    assert stabilizer.stable_gesture == Gesture.UNKNOWN
    assert stabilizer.candidate_frame_count == 0


def test_reacquired_gesture_requires_confirmation():
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)
    stabilizer.update(0.13, None)

    assert stabilizer.update(0.15, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.update(0.20, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.update(0.25, Gesture.OPEN_PALM) == Gesture.OPEN_PALM


def test_large_frame_gap_resets_confirmation():
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)

    assert stabilizer.update(0.40, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.candidate_frame_count == 1

    assert stabilizer.update(0.45, Gesture.OPEN_PALM) == Gesture.UNKNOWN
    assert stabilizer.update(0.50, Gesture.OPEN_PALM) == Gesture.OPEN_PALM


@pytest.mark.parametrize(
    "timestamp",
    [0.10, 0.09],
)
def test_non_monotonic_timestamp_is_rejected(timestamp):
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)

    assert (
        stabilizer.update(
            timestamp,
            Gesture.OPEN_PALM,
        )
        == Gesture.UNKNOWN
    )

    assert stabilizer.stable_gesture == Gesture.UNKNOWN


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timestamp_is_rejected(timestamp):
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)

    assert (
        stabilizer.update(
            timestamp,
            Gesture.OPEN_PALM,
        )
        == Gesture.UNKNOWN
    )


def test_reset_clears_confirmation():
    stabilizer = GestureStabilizer()

    confirm_gesture(stabilizer)
    stabilizer.reset()

    assert stabilizer.stable_gesture == Gesture.UNKNOWN
    assert stabilizer.candidate_gesture == Gesture.UNKNOWN
    assert stabilizer.candidate_frame_count == 0

    assert (
        stabilizer.update(
            0.0,
            Gesture.OPEN_PALM,
        )
        == Gesture.UNKNOWN
    )


@pytest.mark.parametrize(
    "config",
    [
        {"min_frames": 1},
        {"min_duration": 0.0},
        {"min_duration": float("nan")},
        {"max_gap": 0.0},
        {"max_gap": float("inf")},
    ],
)
def test_invalid_stabilizer_config(config):
    with pytest.raises(ValueError):
        StabilizerConfig(**config)
