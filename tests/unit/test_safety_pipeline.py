import pytest

from klikangin.gestures.active_hand_selector import SelectionStatus
from klikangin.gestures.dynamic_recognizer import DynamicGesture
from klikangin.gestures.pinch_hysteresis import PinchEvent
from klikangin.gestures.safety_controller import SafetyState
from klikangin.gestures.safety_pipeline import SafetyPipeline
from klikangin.gestures.static_recognizer import Gesture
from klikangin.gestures.watchdog import WatchdogReason
from klikangin.vision.hand_features import (
    FeatureError,
    FingerFeature,
    HandFeatures,
)
from klikangin.vision.hand_tracker import (
    HandObservation,
    Landmark,
)

FINGERS = (
    "Thumb",
    "Index",
    "Middle",
    "Ring",
    "Pinky",
)


def make_features(pose, distance=None):
    extended = {
        Gesture.FIST: (),
        Gesture.OPEN_PALM: FINGERS,
        Gesture.POINTING: ("Thumb", "Index"),
        Gesture.PINCH_INDEX: ("Thumb", "Index"),
        Gesture.UNKNOWN: ("Pinky",),
    }[pose]

    if distance is None:
        distance = 0.15 if pose == Gesture.PINCH_INDEX else 0.80

    return HandFeatures(
        handedness="Right",
        fingers=tuple(
            FingerFeature(
                name=name,
                proximal_angle=(180.0 if name in extended else 90.0),
                distal_angle=(180.0 if name in extended else 90.0),
                is_extended=name in extended,
            )
            for name in FINGERS
        ),
        palm_scale=100.0,
        thumb_index_distance=distance,
        thumb_middle_distance=1.0,
        thumb_ring_distance=1.2,
        thumb_pinky_distance=1.4,
        index_tip=(0.5, 0.5),
    )


def make_hand(x=0.5, y=0.5, side="Right"):
    return HandObservation(
        landmarks=tuple(Landmark(x=x, y=y, z=0.0) for _ in range(21)),
        handedness=side,
        handedness_score=0.95,
    )


class PipelineHarness:
    """Simulasi frame dan fitur tangan untuk integration testing."""

    def __init__(self, monkeypatch):
        self.now = 0.0
        self.features = make_features(Gesture.OPEN_PALM)

        self.pipeline = SafetyPipeline(
            clock=lambda: self.now,
        )

        monkeypatch.setattr(
            "klikangin.gestures.safety_pipeline.extract_hand_features",
            lambda *args: self.features,
        )

    def frame(
        self,
        pose=Gesture.OPEN_PALM,
        *,
        count=1,
        x=0.5,
        y=0.5,
        distance=None,
    ):
        self.now += 0.05

        self.features = make_features(
            pose,
            distance,
        )

        hands = ()

        if count >= 1:
            hands = (make_hand(x, y),)

        if count == 2:
            hands += (make_hand(0.30, 0.5, "Left"),)

        return self.pipeline.process(
            self.now,
            hands,
            frame_width=640,
            frame_height=480,
        )

    def repeat(self, pose, count=5, **kwargs):
        return [self.frame(pose, **kwargs) for _ in range(count)]

    def arm(self):
        self.pipeline.enable()

        self.repeat(Gesture.FIST, count=13)

        result = self.repeat(
            Gesture.OPEN_PALM,
            count=5,
        )[-1]

        assert result.safety.state == SafetyState.ARMED

        return result

    def press(self):
        results = self.repeat(
            Gesture.PINCH_INDEX,
            count=5,
        )

        assert any(result.pinch_event == PinchEvent.PRESSED for result in results)

        return results


@pytest.fixture
def harness(monkeypatch):
    harness = PipelineHarness(monkeypatch)

    try:
        yield harness

    finally:
        harness.pipeline.disable()


def test_disabled_pipeline_blocks_action(harness):
    result = harness.frame(Gesture.PINCH_INDEX)

    assert result.safety.state == SafetyState.DISABLED
    assert not result.safety.can_start_action
    assert result.pinch_event == PinchEvent.NONE


def test_open_palm_does_not_arm(harness):
    harness.pipeline.enable()

    result = harness.repeat(
        Gesture.OPEN_PALM,
        count=15,
    )[-1]

    assert result.safety.state == SafetyState.WAITING_FOR_ARM
    assert not result.safety.can_start_action


def test_fist_open_palm_arms_pipeline(harness):
    result = harness.arm()

    assert result.safety.can_start_action
    assert result.safety.state == SafetyState.ARMED


def test_pinch_generates_single_press(harness):
    harness.arm()

    results = harness.press()

    results += harness.repeat(
        Gesture.PINCH_INDEX,
        count=5,
    )

    assert sum(result.pinch_event == PinchEvent.PRESSED for result in results) == 1

    assert results[-1].pinch_pressed


def test_pinch_deadband_and_release(harness):
    harness.arm()
    harness.press()

    results = harness.repeat(
        Gesture.POINTING,
        count=5,
        distance=0.30,
    )

    assert all(result.pinch_pressed for result in results)

    result = harness.frame(
        Gesture.OPEN_PALM,
        distance=0.50,
    )

    assert result.pinch_event == PinchEvent.RELEASED
    assert not result.pinch_pressed


@pytest.mark.parametrize("hand_count", [0, 2])
def test_invalid_hand_count_cancels_pinch(
    harness,
    hand_count,
):
    harness.arm()
    harness.press()

    result = harness.frame(
        Gesture.PINCH_INDEX,
        count=hand_count,
    )

    assert result.pinch_event == PinchEvent.CANCELLED
    assert result.safety.cancel_required
    assert not result.pinch_pressed
    assert not result.safety.can_start_action


def test_reacquisition_requires_arming(harness):
    harness.arm()

    harness.frame(count=0)

    result = harness.repeat(
        Gesture.OPEN_PALM,
        count=10,
    )[-1]

    assert result.safety.state == SafetyState.WAITING_FOR_ARM
    assert not result.safety.can_start_action


def test_position_jump_disarms_pipeline(harness):
    harness.arm()

    result = harness.frame(
        Gesture.OPEN_PALM,
        x=0.85,
    )

    assert result.selection_status == SelectionStatus.TRACK_LOST
    assert result.safety.cancel_required
    assert not result.safety.can_start_action


def test_persistent_unknown_cancels_control(harness):
    harness.arm()
    harness.press()

    results = harness.repeat(
        Gesture.UNKNOWN,
        count=7,
        distance=0.30,
    )

    assert any(result.pinch_event == PinchEvent.CANCELLED for result in results)

    assert results[-1].safety.state != SafetyState.ARMED
    assert not results[-1].pinch_pressed


def test_swipe_uses_mirrored_coordinates(harness):
    harness.arm()

    results = [
        harness.frame(
            Gesture.OPEN_PALM,
            x=x,
        )
        for x in (0.55, 0.62, 0.69, 0.76)
    ]

    events = [
        result.motion_event for result in results if result.motion_event is not None
    ]

    assert len(events) == 1
    assert events[0].gesture == DynamicGesture.SWIPE_LEFT

    results = [
        harness.frame(
            Gesture.OPEN_PALM,
            x=x,
        )
        for x in (0.70, 0.63, 0.56, 0.49)
    ]

    assert all(result.motion_event is None for result in results)


def test_watchdog_timeout_cancels_pinch(harness):
    harness.arm()
    harness.press()

    harness.now += 0.35

    result = harness.pipeline.poll()

    assert result is not None
    assert result.safety.state == SafetyState.EMERGENCY_STOP

    assert result.watchdog.reason == WatchdogReason.FRAME_TIMEOUT

    assert result.pinch_event == PinchEvent.CANCELLED
    assert not result.pinch_pressed


def test_emergency_requires_manual_reset(harness):
    harness.arm()
    harness.press()

    result = harness.pipeline.emergency_stop()

    assert result.pinch_event == PinchEvent.CANCELLED
    assert result.safety.state == SafetyState.EMERGENCY_STOP

    result = harness.pipeline.enable()

    assert result.safety.state == SafetyState.EMERGENCY_STOP

    result = harness.pipeline.clear_emergency()

    assert result.safety.state == SafetyState.DISABLED
    assert not result.safety.can_start_action

    result = harness.pipeline.enable()

    assert result.safety.state == SafetyState.WAITING_FOR_HAND


def test_stale_frame_is_rejected(harness):
    harness.arm()

    result = harness.pipeline.process(
        harness.now - 0.40,
        (make_hand(),),
        frame_width=640,
        frame_height=480,
    )

    assert result.selection_status == SelectionStatus.INVALID_TIMESTAMP

    assert result.safety.cancel_required
    assert not result.safety.can_start_action


def test_feature_error_cancels_control(
    harness,
    monkeypatch,
):
    harness.arm()
    harness.press()

    def fail_extraction(*args):
        raise FeatureError("Invalid features")

    monkeypatch.setattr(
        "klikangin.gestures.safety_pipeline.extract_hand_features",
        fail_extraction,
    )

    result = harness.frame(Gesture.PINCH_INDEX)

    assert result.selection_status == SelectionStatus.INVALID_OBSERVATION

    assert result.pinch_event == PinchEvent.CANCELLED
    assert result.safety.cancel_required


def test_disable_cancels_pressed_input(harness):
    harness.arm()
    harness.press()

    result = harness.pipeline.disable()

    assert result.safety.state == SafetyState.DISABLED
    assert result.pinch_event == PinchEvent.CANCELLED
    assert not result.pinch_pressed
    assert result.safety.cancel_required
