import pytest

from klikangin.gestures.active_hand_selector import (
    ActiveHandConfig,
    ActiveHandSelector,
    SelectionStatus,
)
from klikangin.vision.hand_tracker import (
    HandObservation,
    Landmark,
)


def make_hand(
    side="Right",
    x=0.5,
    y=0.5,
    score=0.95,
    count=21,
):
    return HandObservation(
        landmarks=tuple(Landmark(x=x, y=y, z=0.0) for _ in range(count)),
        handedness=side,
        handedness_score=score,
    )


def confirm_hand(
    selector,
    hand=None,
    start=0.0,
):
    hand = hand or make_hand()

    selector.update(start, (hand,))
    selector.update(start + 0.05, (hand,))

    return selector.update(start + 0.10, (hand,))


@pytest.mark.parametrize("side", ["Left", "Right"])
def test_selects_single_hand_after_confirmation(side):
    selector = ActiveHandSelector()

    result = confirm_hand(
        selector,
        make_hand(side=side),
    )

    assert result.status == SelectionStatus.ACTIVE
    assert result.side == side
    assert result.track_id == 1


def test_candidate_requires_duration():
    selector = ActiveHandSelector()
    hand = make_hand()

    for timestamp in (0.00, 0.03, 0.06):
        result = selector.update(timestamp, (hand,))

        assert result.status == SelectionStatus.ACQUIRING

    assert selector.update(0.09, (hand,)).status == SelectionStatus.ACTIVE


def test_preferred_hand_rejects_other_hand():
    selector = ActiveHandSelector(ActiveHandConfig(preferred_hand="Right"))

    result = selector.update(
        0.00,
        (make_hand(side="Left"),),
    )

    assert result.status == SelectionStatus.WRONG_HAND

    result = confirm_hand(
        selector,
        make_hand(side="Right"),
        start=0.05,
    )

    assert result.status == SelectionStatus.ACTIVE


def test_low_confidence_cannot_acquire_hand():
    selector = ActiveHandSelector()

    result = selector.update(
        0.00,
        (make_hand(score=0.50),),
    )

    assert result.status == (SelectionStatus.INVALID_OBSERVATION)


def test_two_hands_suspend_selection():
    selector = ActiveHandSelector()

    confirm_hand(selector)

    result = selector.update(
        0.15,
        (
            make_hand(side="Right"),
            make_hand(side="Left"),
        ),
    )

    assert result.status == SelectionStatus.MULTIPLE_HANDS
    assert result.hand is None
    assert result.track_id is None


def test_no_hand_clears_selection():
    selector = ActiveHandSelector()

    confirm_hand(selector)

    result = selector.update(0.15, ())

    assert result.status == SelectionStatus.NO_HAND
    assert result.track_id is None


def test_reacquisition_has_new_track_id():
    selector = ActiveHandSelector()

    first = confirm_hand(selector)

    selector.update(0.15, ())

    second = confirm_hand(
        selector,
        start=0.20,
    )

    assert first.track_id == 1
    assert second.track_id == 2


def test_temporary_label_change_keeps_track():
    selector = ActiveHandSelector()

    initial = confirm_hand(
        selector,
        make_hand(side="Right"),
    )

    changed = selector.update(
        0.15,
        (make_hand(side="Left"),),
    )

    recovered = selector.update(
        0.20,
        (make_hand(side="Right"),),
    )

    assert changed.status == SelectionStatus.ACTIVE
    assert changed.side == "Right"
    assert changed.track_id == initial.track_id
    assert recovered.track_id == initial.track_id


def test_persistent_label_change_cancels_track():
    selector = ActiveHandSelector()

    confirm_hand(selector)

    changed_hand = make_hand(side="Left")

    selector.update(0.15, (changed_hand,))
    selector.update(0.25, (changed_hand,))

    result = selector.update(
        0.36,
        (changed_hand,),
    )

    assert result.status == SelectionStatus.TRACK_LOST
    assert result.track_id is None


def test_position_jump_cancels_track():
    selector = ActiveHandSelector()

    confirm_hand(selector)

    result = selector.update(
        0.15,
        (make_hand(x=0.95),),
    )

    assert result.status == SelectionStatus.TRACK_LOST


def test_large_frame_gap_cancels_track():
    selector = ActiveHandSelector()

    confirm_hand(selector)

    result = selector.update(
        0.40,
        (make_hand(),),
    )

    assert result.status == SelectionStatus.TRACK_LOST


def test_candidate_change_restarts_confirmation():
    selector = ActiveHandSelector()

    right = make_hand(side="Right")
    left = make_hand(side="Left")

    selector.update(0.00, (right,))
    selector.update(0.05, (right,))

    result = selector.update(0.10, (left,))

    assert result.status == SelectionStatus.ACQUIRING

    selector.update(0.15, (left,))

    result = selector.update(0.20, (left,))

    assert result.status == SelectionStatus.ACTIVE
    assert result.side == "Left"


@pytest.mark.parametrize(
    "timestamp",
    [
        0.10,
        0.09,
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timestamp_is_rejected(timestamp):
    selector = ActiveHandSelector()

    confirm_hand(selector)

    result = selector.update(
        timestamp,
        (make_hand(),),
    )

    assert result.status == SelectionStatus.INVALID_TIMESTAMP
    assert result.track_id is None


@pytest.mark.parametrize(
    "hand",
    [
        make_hand(count=20),
        make_hand(x=-0.1),
        make_hand(y=float("nan")),
        make_hand(score=float("nan")),
        make_hand(score=1.1),
    ],
)
def test_invalid_observation_is_rejected(hand):
    selector = ActiveHandSelector()

    result = selector.update(
        0.00,
        (hand,),
    )

    assert result.status == (SelectionStatus.INVALID_OBSERVATION)

    assert result.hand is None


@pytest.mark.parametrize(
    "config",
    [
        {"preferred_hand": "Invalid"},
        {"min_handedness_score": 0.0},
        {"min_frames": 1},
        {"max_step": 0.0},
        {"label_grace": 0.0},
    ],
)
def test_invalid_active_hand_config(config):
    with pytest.raises(ValueError):
        ActiveHandConfig(**config)


def test_reset_does_not_reuse_track_id():
    selector = ActiveHandSelector()

    first = confirm_hand(selector)

    selector.reset()

    second = confirm_hand(selector)

    assert first.track_id == 1
    assert second.track_id == 2
