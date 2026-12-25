import pytest

from klikangin.gestures.active_hand_selector import (
    ActiveHandResult,
    SelectionStatus,
)
from klikangin.gestures.safety_controller import (
    SafetyConfig,
    SafetyController,
    SafetyState,
)
from klikangin.gestures.static_recognizer import Gesture
from klikangin.vision.hand_tracker import (
    HandObservation,
    Landmark,
)


def make_selection(track_id=1):
    hand = HandObservation(
        landmarks=tuple(Landmark(x=0.5, y=0.5, z=0.0) for _ in range(21)),
        handedness="Right",
        handedness_score=0.95,
    )

    return ActiveHandResult(
        status=SelectionStatus.ACTIVE,
        hand=hand,
        palm_position=(0.5, 0.5),
        side="Right",
        track_id=track_id,
    )


def prepare_release(controller):
    controller.enable()

    for timestamp in (
        0.00,
        0.10,
        0.20,
        0.31,
    ):
        result = controller.update(
            timestamp,
            make_selection(),
            Gesture.FIST,
        )

    assert result.state == SafetyState.WAITING_FOR_RELEASE

    return result


def arm_controller(controller):
    prepare_release(controller)

    result = controller.update(
        0.40,
        make_selection(),
        Gesture.OPEN_PALM,
    )

    assert result.state == SafetyState.ARMED

    return result


def test_initial_state_is_disabled():
    controller = SafetyController()

    assert controller.state == SafetyState.DISABLED
    assert not controller.is_armed


def test_enable_waits_for_hand():
    controller = SafetyController()
    result = controller.enable()

    assert result.state == SafetyState.WAITING_FOR_HAND
    assert not result.can_start_action
    assert result.cancel_required


def test_disabled_controller_rejects_gesture():
    controller = SafetyController()

    result = controller.update(
        0.0,
        make_selection(),
        Gesture.POINTING,
    )

    assert result.state == SafetyState.DISABLED
    assert not result.can_start_action


def test_open_palm_cannot_activate_controller():
    controller = SafetyController()
    controller.enable()

    result = controller.update(
        0.0,
        make_selection(),
        Gesture.OPEN_PALM,
    )

    assert result.state == SafetyState.WAITING_FOR_ARM
    assert not result.can_start_action


def test_fist_requires_minimum_duration():
    controller = SafetyController()
    controller.enable()

    for timestamp in (0.0, 0.10, 0.20):
        result = controller.update(
            timestamp,
            make_selection(),
            Gesture.FIST,
        )

    assert result.state == SafetyState.ARMING
    assert not result.can_start_action


def test_interrupted_fist_resets_arming():
    controller = SafetyController()
    controller.enable()

    controller.update(
        0.0,
        make_selection(),
        Gesture.FIST,
    )

    result = controller.update(
        0.10,
        make_selection(),
        Gesture.OPEN_PALM,
    )

    assert result.state == SafetyState.WAITING_FOR_ARM
    assert not result.can_start_action


def test_fist_duration_waits_for_release():
    controller = SafetyController()

    result = prepare_release(controller)

    assert result.state == SafetyState.WAITING_FOR_RELEASE
    assert not result.can_start_action


def test_open_palm_completes_arming():
    controller = SafetyController()

    result = arm_controller(controller)

    assert controller.is_armed
    assert result.state == SafetyState.ARMED

    # Frame aktivasi tidak boleh langsung menjalankan aksi.
    assert not result.can_start_action


def test_armed_controller_allows_action():
    controller = SafetyController()
    arm_controller(controller)

    result = controller.update(
        0.45,
        make_selection(),
        Gesture.POINTING,
    )

    assert result.can_start_action
    assert not result.cancel_required


def test_unknown_allowed_during_arm_transition():
    controller = SafetyController()
    prepare_release(controller)

    result = controller.update(
        0.36,
        make_selection(),
        Gesture.UNKNOWN,
    )

    assert result.state == SafetyState.WAITING_FOR_RELEASE
    assert not result.can_start_action

    result = controller.update(
        0.41,
        make_selection(),
        Gesture.OPEN_PALM,
    )

    assert result.state == SafetyState.ARMED


def test_wrong_release_gesture_resets_arming():
    controller = SafetyController()
    prepare_release(controller)

    result = controller.update(
        0.40,
        make_selection(),
        Gesture.PEACE,
    )

    assert result.state == SafetyState.WAITING_FOR_ARM


def test_release_timeout():
    controller = SafetyController(SafetyConfig(release_timeout=0.20))

    prepare_release(controller)

    for timestamp in (0.41, 0.51, 0.55):
        result = controller.update(
            timestamp,
            make_selection(),
            Gesture.UNKNOWN,
        )

    assert result.state == SafetyState.WAITING_FOR_ARM
    assert not result.can_start_action


@pytest.mark.parametrize(
    "status",
    [
        SelectionStatus.NO_HAND,
        SelectionStatus.MULTIPLE_HANDS,
        SelectionStatus.TRACK_LOST,
        SelectionStatus.ACQUIRING,
        SelectionStatus.WRONG_HAND,
        SelectionStatus.INVALID_OBSERVATION,
        SelectionStatus.INVALID_TIMESTAMP,
    ],
)
def test_invalid_tracking_disarms_controller(status):
    controller = SafetyController()
    arm_controller(controller)

    result = controller.update(
        0.45,
        ActiveHandResult(status=status),
        Gesture.POINTING,
    )

    assert result.state == SafetyState.WAITING_FOR_HAND
    assert not result.can_start_action
    assert result.cancel_required
    assert result.track_id is None


def test_track_change_requires_new_arming():
    controller = SafetyController()
    arm_controller(controller)

    result = controller.update(
        0.45,
        make_selection(track_id=2),
        Gesture.POINTING,
    )

    assert result.state == SafetyState.WAITING_FOR_ARM
    assert not result.can_start_action
    assert result.cancel_required
    assert result.track_id == 2


def test_reacquired_hand_cannot_execute_immediately():
    controller = SafetyController()
    arm_controller(controller)

    controller.update(
        0.45,
        ActiveHandResult(status=SelectionStatus.NO_HAND),
        None,
    )

    result = controller.update(
        0.50,
        make_selection(track_id=2),
        Gesture.OPEN_PALM,
    )

    assert not result.can_start_action
    assert result.state == SafetyState.WAITING_FOR_ARM


def test_large_frame_gap_disarms_controller():
    controller = SafetyController()
    arm_controller(controller)

    result = controller.update(
        0.70,
        make_selection(),
        Gesture.POINTING,
    )

    assert result.state == SafetyState.WAITING_FOR_HAND
    assert result.cancel_required


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        0.40,
        0.35,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timestamp_disarms_controller(timestamp):
    controller = SafetyController()
    arm_controller(controller)

    result = controller.update(
        timestamp,
        make_selection(),
        Gesture.POINTING,
    )

    assert not result.can_start_action
    assert result.cancel_required
    assert result.state == SafetyState.WAITING_FOR_HAND


@pytest.mark.parametrize(
    "gesture",
    [
        Gesture.UNKNOWN,
        Gesture.FIST,
        None,
    ],
)
def test_ambiguous_gesture_blocks_action(gesture):
    controller = SafetyController()
    arm_controller(controller)

    result = controller.update(
        0.45,
        make_selection(),
        gesture,
    )

    assert result.state == SafetyState.ARMED
    assert not result.can_start_action
    assert result.cancel_required == (gesture == Gesture.FIST)


def test_disable_cancels_control():
    controller = SafetyController()
    arm_controller(controller)

    result = controller.disable()

    assert result.state == SafetyState.DISABLED
    assert not result.can_start_action
    assert result.cancel_required


def test_emergency_stop_cancels_control():
    controller = SafetyController()
    arm_controller(controller)

    result = controller.emergency_stop()

    assert result.state == SafetyState.EMERGENCY_STOP
    assert not result.can_start_action
    assert result.cancel_required


def test_emergency_stop_cannot_be_overridden():
    controller = SafetyController()
    controller.emergency_stop()

    assert controller.enable().state == SafetyState.EMERGENCY_STOP
    assert controller.disable().state == SafetyState.EMERGENCY_STOP

    result = controller.update(
        1.0,
        make_selection(),
        Gesture.FIST,
    )

    assert result.state == SafetyState.EMERGENCY_STOP
    assert not result.can_start_action


def test_clear_emergency_returns_disabled():
    controller = SafetyController()
    controller.emergency_stop()

    result = controller.clear_emergency()

    assert result.state == SafetyState.DISABLED
    assert not result.can_start_action

    assert controller.enable().state == SafetyState.WAITING_FOR_HAND


@pytest.mark.parametrize(
    "config",
    [
        {"arm_duration": 0.0},
        {"arm_duration": -0.1},
        {"release_timeout": 0.0},
        {"max_gap": -1.0},
        {"max_gap": float("inf")},
    ],
)
def test_invalid_safety_config(config):
    with pytest.raises(ValueError):
        SafetyConfig(**config)


def test_persistent_unknown_disarms_controller():
    controller = SafetyController()
    arm_controller(controller)

    for timestamp in (0.45, 0.55, 0.66):
        result = controller.update(
            timestamp,
            make_selection(),
            Gesture.UNKNOWN,
        )

    assert result.state == SafetyState.WAITING_FOR_HAND
    assert not result.can_start_action
    assert result.cancel_required
