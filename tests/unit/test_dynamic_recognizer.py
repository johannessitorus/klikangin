import pytest

from klikangin.gestures.dynamic_recognizer import (
    DynamicGesture,
    DynamicGestureRecognizer,
    MotionConfig,
)


def move_hand(
    recognizer,
    start_time=0.0,
    direction=(1, 0),
):
    events = []

    for index in range(5):
        timestamp = start_time + index * 0.05

        position = (
            0.5 + direction[0] * index * 0.06,
            0.5 + direction[1] * index * 0.06,
        )

        event = recognizer.update(
            timestamp,
            position,
        )

        if event is not None:
            events.append(event)

    return events


@pytest.mark.parametrize(
    "direction,expected",
    [
        ((-1, 0), DynamicGesture.SWIPE_LEFT),
        ((1, 0), DynamicGesture.SWIPE_RIGHT),
        ((0, -1), DynamicGesture.SWIPE_UP),
        ((0, 1), DynamicGesture.SWIPE_DOWN),
    ],
)
def test_recognize_swipe(direction, expected):
    recognizer = DynamicGestureRecognizer()

    events = move_hand(
        recognizer,
        direction=direction,
    )

    assert len(events) == 1
    assert events[0].gesture == expected
    assert events[0].displacement >= 0.18
    assert events[0].duration >= 0.12
    assert events[0].speed >= 0.35


def test_stationary_hand_does_not_trigger_swipe():
    recognizer = DynamicGestureRecognizer()

    for index in range(10):
        event = recognizer.update(
            index * 0.05,
            (0.5, 0.5),
        )

        assert event is None


def test_diagonal_motion_is_rejected():
    recognizer = DynamicGestureRecognizer()

    events = move_hand(
        recognizer,
        direction=(1, 1),
    )

    assert events == []


def test_slow_motion_is_rejected():
    recognizer = DynamicGestureRecognizer()

    for index in range(21):
        event = recognizer.update(
            index * 0.10,
            (0.2 + index * 0.012, 0.5),
        )

        assert event is None


def test_tracking_loss_clears_motion_history():
    recognizer = DynamicGestureRecognizer()

    recognizer.update(0.00, (0.20, 0.5))
    recognizer.update(0.05, (0.26, 0.5))
    recognizer.update(0.10, (0.32, 0.5))

    recognizer.update(0.15, None)

    assert (
        recognizer.update(
            0.20,
            (0.38, 0.5),
        )
        is None
    )

    assert (
        recognizer.update(
            0.25,
            (0.44, 0.5),
        )
        is None
    )


def test_large_frame_gap_clears_history():
    recognizer = DynamicGestureRecognizer()

    recognizer.update(0.00, (0.20, 0.5))
    recognizer.update(0.05, (0.26, 0.5))
    recognizer.update(0.10, (0.32, 0.5))

    assert (
        recognizer.update(
            0.40,
            (0.38, 0.5),
        )
        is None
    )

    assert (
        recognizer.update(
            0.45,
            (0.44, 0.5),
        )
        is None
    )


def test_sudden_position_jump_is_rejected():
    recognizer = DynamicGestureRecognizer()

    recognizer.update(0.00, (0.20, 0.5))
    recognizer.update(0.05, (0.20, 0.5))
    recognizer.update(0.10, (0.20, 0.5))

    assert (
        recognizer.update(
            0.15,
            (0.80, 0.5),
        )
        is None
    )


def test_swipe_does_not_repeat_without_release():
    recognizer = DynamicGestureRecognizer()

    first_events = move_hand(recognizer)

    second_events = move_hand(
        recognizer,
        start_time=0.75,
        direction=(-1, 0),
    )

    assert len(first_events) == 1
    assert second_events == []


def test_swipe_can_repeat_after_release():
    recognizer = DynamicGestureRecognizer()

    first_events = move_hand(recognizer)

    recognizer.update(0.25, None, release=True)
    recognizer.update(0.35, None, release=True)
    recognizer.update(0.45, None, release=True)

    second_events = move_hand(
        recognizer,
        start_time=0.75,
        direction=(-1, 0),
    )

    assert len(first_events) == 1
    assert len(second_events) == 1
    assert second_events[0].gesture == (DynamicGesture.SWIPE_LEFT)


def test_short_release_does_not_rearm():
    recognizer = DynamicGestureRecognizer()

    first_events = move_hand(recognizer)

    recognizer.update(0.25, None, release=True)

    second_events = move_hand(
        recognizer,
        start_time=0.35,
    )

    assert len(first_events) == 1
    assert second_events == []


def test_cooldown_prevents_early_swipe():
    recognizer = DynamicGestureRecognizer(MotionConfig(cooldown=1.0))

    first_events = move_hand(recognizer)

    recognizer.update(0.25, None, release=True)
    recognizer.update(0.35, None, release=True)
    recognizer.update(0.45, None, release=True)

    early_events = move_hand(
        recognizer,
        start_time=0.55,
    )

    later_events = move_hand(
        recognizer,
        start_time=1.35,
    )

    assert len(first_events) == 1
    assert early_events == []
    assert len(later_events) == 1


@pytest.mark.parametrize(
    "position",
    [
        (-0.1, 0.5),
        (0.5, 1.1),
        (float("nan"), 0.5),
    ],
)
def test_invalid_position_is_rejected(position):
    recognizer = DynamicGestureRecognizer()

    assert (
        recognizer.update(
            0.0,
            position,
        )
        is None
    )


def test_out_of_order_timestamp_is_rejected():
    recognizer = DynamicGestureRecognizer()

    recognizer.update(0.10, (0.20, 0.5))

    assert (
        recognizer.update(
            0.05,
            (0.80, 0.5),
        )
        is None
    )


@pytest.mark.parametrize(
    "config",
    [
        {"min_distance": 0.0},
        {"axis_ratio": 1.0},
        {"min_duration": 0.8},
        {"max_gap": 0.8},
        {"min_samples": 1},
    ],
)
def test_invalid_motion_config(config):
    with pytest.raises(ValueError):
        MotionConfig(**config)


def test_comfortable_swipe_speed():
    recognizer = DynamicGestureRecognizer()

    events = []

    for index in range(13):
        event = recognizer.update(
            index * 0.05,
            (0.5, 0.20 + index * 0.016),
        )

        if event is not None:
            events.append(event)

    assert len(events) == 1
    assert events[0].gesture == DynamicGesture.SWIPE_DOWN


def test_tracking_loss_does_not_rearm_locked_swipe():
    recognizer = DynamicGestureRecognizer()

    first_events = move_hand(recognizer)

    for timestamp in (0.25, 0.35, 0.45, 0.55, 0.65):
        recognizer.update(timestamp, None)

    second_events = move_hand(
        recognizer,
        start_time=0.80,
        direction=(-1, 0),
    )

    assert len(first_events) == 1
    assert second_events == []


def test_interrupted_release_does_not_rearm():
    recognizer = DynamicGestureRecognizer()

    first_events = move_hand(recognizer)

    recognizer.update(0.25, None, release=True)
    recognizer.update(0.35, None)
    recognizer.update(0.45, None, release=True)
    recognizer.update(0.55, None, release=True)

    second_events = move_hand(
        recognizer,
        start_time=0.70,
    )

    assert len(first_events) == 1
    assert second_events == []


@pytest.mark.parametrize(
    "direction",
    [
        (1, 0.6),
        (-1, 0.6),
        (0.6, 1),
        (0.6, -1),
    ],
)
def test_reject_near_diagonal_motion(direction):
    recognizer = DynamicGestureRecognizer()

    events = move_hand(
        recognizer,
        direction=direction,
    )

    assert events == []


@pytest.mark.parametrize(
    "direction,expected",
    [
        ((1, 0.2), DynamicGesture.SWIPE_RIGHT),
        ((-1, 0.2), DynamicGesture.SWIPE_LEFT),
        ((0.2, 1), DynamicGesture.SWIPE_DOWN),
        ((0.2, -1), DynamicGesture.SWIPE_UP),
    ],
)
def test_swipe_with_small_direction_deviation(
    direction,
    expected,
):
    recognizer = DynamicGestureRecognizer()

    events = move_hand(
        recognizer,
        direction=direction,
    )

    assert len(events) == 1
    assert events[0].gesture == expected


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("vertical", [True, False])
def test_diagonal_entry_cannot_end_as_swipe(sign, vertical):
    recognizer = DynamicGestureRecognizer()
    recognizer.update(0.0, None)
    # Offset akhir lolos uji rasio, tetapi bagian awal menyilang sumbu.
    for i, (forward, side) in enumerate(
        [
            (0, 0),
            (0.03, -0.02),
            (0.065, -0.04),
            (0.11, -0.04),
            (0.19, -0.03),
            (0.26, -0.03),
            (0.34, 0),
            (0.42, 0),
        ]
    ):
        x, y = sign * forward, side
        if vertical:
            x, y = y, x
        assert recognizer.update((i + 1) * 0.05, (0.5 + x, 0.5 + y)) is None
    for time in (0.45, 0.55, 0.65):
        assert recognizer.update(time, None, release=True) is None
    assert len(move_hand(recognizer, start_time=1.0)) == 1


def test_initial_small_jitter_is_allowed():
    recognizer = DynamicGestureRecognizer()
    recognizer.update(0.0, None)
    samples = [(0.4, 0.4), (0.39, 0.425), (0.47, 0.419), (0.53, 0.416), (0.61, 0.421)]
    events = [recognizer.update((i + 1) * 0.05, p) for i, p in enumerate(samples)]
    assert events[-1].gesture is DynamicGesture.SWIPE_RIGHT
    assert not any(events[:-1])
