from dataclasses import replace

import pytest

from klikangin.control.action_mapping import (
    ActionType,
    ControlMode,
    GestureActionMapper,
)
from klikangin.gestures.active_hand_selector import (
    SelectionStatus,
)
from klikangin.gestures.dynamic_recognizer import (
    DynamicGesture,
    MotionEvent,
)
from klikangin.gestures.pinch_hysteresis import (
    PinchEvent,
)
from klikangin.gestures.safety_controller import (
    SafetyDecision,
    SafetyState,
)
from klikangin.gestures.safety_pipeline import (
    PipelineResult,
)
from klikangin.gestures.static_recognizer import (
    Gesture,
)
from klikangin.gestures.watchdog import (
    WatchdogSnapshot,
    WatchdogStatus,
)


def make_result(
    timestamp,
    gesture=None,
    *,
    state=SafetyState.ARMED,
    can_start=True,
    cancel=False,
    track_id=1,
    selection=SelectionStatus.ACTIVE,
    pose=Gesture.OPEN_PALM,
    watchdog=WatchdogStatus.MONITORING,
    pinch_pressed=False,
    pinch_event=PinchEvent.NONE,
):
    motion = None

    if gesture is not None:
        dx, dy = {
            DynamicGesture.SWIPE_RIGHT: (0.3, 0.0),
            DynamicGesture.SWIPE_LEFT: (-0.3, 0.0),
            DynamicGesture.SWIPE_UP: (0.0, -0.3),
            DynamicGesture.SWIPE_DOWN: (0.0, 0.3),
        }[gesture]

        motion = MotionEvent(
            gesture=gesture,
            timestamp=timestamp,
            duration=0.3,
            displacement=0.3,
            speed=1.0,
            dx=dx,
            dy=dy,
        )

    return PipelineResult(
        selection_status=selection,
        raw_gesture=pose,
        stable_gesture=pose,
        safety=SafetyDecision(
            state=state,
            track_id=track_id,
            can_start_action=can_start,
            cancel_required=cancel,
        ),
        watchdog=WatchdogSnapshot(
            status=watchdog,
        ),
        pinch_event=pinch_event,
        pinch_pressed=pinch_pressed,
        motion_event=motion,
        thumb_index_distance=0.8,
    )


def activate(mapper, start=0.0, track_id=1):
    mapper.update(
        start,
        make_result(
            start,
            state=SafetyState.DISABLED,
            track_id=None,
            can_start=False,
            cancel=True,
            watchdog=WatchdogStatus.STOPPED,
            selection=SelectionStatus.NO_HAND,
            pose=Gesture.UNKNOWN,
        ),
    )

    timestamp = start + 0.05

    assert (
        mapper.update(
            timestamp,
            make_result(
                timestamp,
                can_start=False,
                track_id=track_id,
            ),
        )
        is None
    )


@pytest.mark.parametrize(
    ("mode", "gesture", "expected"),
    [
        (
            ControlMode.PRESENTATION,
            DynamicGesture.SWIPE_RIGHT,
            ActionType.NEXT_SLIDE,
        ),
        (
            ControlMode.PRESENTATION,
            DynamicGesture.SWIPE_LEFT,
            ActionType.PREVIOUS_SLIDE,
        ),
        (
            ControlMode.MEDIA,
            DynamicGesture.SWIPE_RIGHT,
            ActionType.NEXT_TRACK,
        ),
        (
            ControlMode.MEDIA,
            DynamicGesture.SWIPE_LEFT,
            ActionType.PREVIOUS_TRACK,
        ),
        (
            ControlMode.MEDIA,
            DynamicGesture.SWIPE_UP,
            ActionType.VOLUME_UP,
        ),
        (
            ControlMode.MEDIA,
            DynamicGesture.SWIPE_DOWN,
            ActionType.VOLUME_DOWN,
        ),
    ],
)
def test_swipe_mapping(mode, gesture, expected):
    mapper = GestureActionMapper(mode)
    activate(mapper)

    intent = mapper.update(
        0.10,
        make_result(0.10, gesture),
    )

    assert intent is not None
    assert intent.action == expected
    assert intent.mode == mode
    assert intent.timestamp == 0.10
    assert intent.track_id == 1


@pytest.mark.parametrize(
    "gesture",
    list(DynamicGesture),
)
def test_pointer_ignores_swipes(gesture):
    mapper = GestureActionMapper(ControlMode.POINTER)
    activate(mapper)

    assert (
        mapper.update(
            0.10,
            make_result(0.10, gesture),
        )
        is None
    )


@pytest.mark.parametrize(
    "gesture",
    [
        DynamicGesture.SWIPE_UP,
        DynamicGesture.SWIPE_DOWN,
    ],
)
def test_presentation_ignores_vertical_swipes(gesture):
    mapper = GestureActionMapper(ControlMode.PRESENTATION)

    activate(mapper)

    assert (
        mapper.update(
            0.10,
            make_result(0.10, gesture),
        )
        is None
    )


def test_requires_fresh_activation():
    mapper = GestureActionMapper(ControlMode.MEDIA)

    assert (
        mapper.update(
            0.10,
            make_result(0.10, can_start=False),
        )
        is None
    )

    assert (
        mapper.update(
            0.15,
            make_result(
                0.15,
                DynamicGesture.SWIPE_RIGHT,
            ),
        )
        is None
    )


@pytest.mark.parametrize(
    "options",
    [
        {"can_start": False},
        {"cancel": True},
        {"pose": Gesture.UNKNOWN},
        {"pose": Gesture.FIST},
        {"pinch_pressed": True},
        {"pinch_event": PinchEvent.RELEASED},
        {"watchdog": WatchdogStatus.TRIPPED},
        {"selection": SelectionStatus.NO_HAND},
        {"selection": SelectionStatus.MULTIPLE_HANDS},
        {"state": SafetyState.EMERGENCY_STOP},
        {"track_id": 2},
    ],
)
def test_unsafe_action_is_blocked(options):
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    assert (
        mapper.update(
            0.10,
            make_result(
                0.10,
                DynamicGesture.SWIPE_RIGHT,
                **options,
            ),
        )
        is None
    )


def test_no_motion_produces_no_action():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    assert (
        mapper.update(
            0.10,
            make_result(0.10),
        )
        is None
    )


def test_stale_motion_is_rejected():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    result = make_result(
        0.08,
        DynamicGesture.SWIPE_RIGHT,
    )

    assert mapper.update(0.10, result) is None


def test_duplicate_frame_is_rejected():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    result = make_result(
        0.10,
        DynamicGesture.SWIPE_RIGHT,
    )

    assert mapper.update(0.10, result) is not None
    assert mapper.update(0.10, result) is None


def test_raw_gesture_conflict_is_rejected():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    result = make_result(
        0.10,
        DynamicGesture.SWIPE_RIGHT,
    )

    result = replace(
        result,
        raw_gesture=Gesture.PINCH_INDEX,
    )

    assert mapper.update(0.10, result) is None


def test_action_cooldown():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    assert (
        mapper.update(
            0.10,
            make_result(
                0.10,
                DynamicGesture.SWIPE_UP,
            ),
        )
        is not None
    )

    assert (
        mapper.update(
            0.20,
            make_result(
                0.20,
                DynamicGesture.SWIPE_UP,
            ),
        )
        is None
    )

    for timestamp in (0.30, 0.40):
        mapper.update(
            timestamp,
            make_result(timestamp),
        )

    assert (
        mapper.update(
            0.50,
            make_result(
                0.50,
                DynamicGesture.SWIPE_UP,
            ),
        )
        is not None
    )


def test_mode_change_requires_reactivation():
    mapper = GestureActionMapper(ControlMode.PRESENTATION)

    activate(mapper)

    mapper.set_mode(ControlMode.MEDIA)

    assert (
        mapper.update(
            0.10,
            make_result(
                0.10,
                DynamicGesture.SWIPE_RIGHT,
            ),
        )
        is None
    )

    activate(mapper, start=0.20)

    intent = mapper.update(
        0.30,
        make_result(
            0.30,
            DynamicGesture.SWIPE_RIGHT,
        ),
    )

    assert intent is not None
    assert intent.action == ActionType.NEXT_TRACK


def test_large_frame_gap_cancels_session():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    assert (
        mapper.update(
            0.30,
            make_result(
                0.30,
                DynamicGesture.SWIPE_RIGHT,
            ),
        )
        is None
    )

    assert (
        mapper.update(
            0.35,
            make_result(
                0.35,
                DynamicGesture.SWIPE_RIGHT,
            ),
        )
        is None
    )


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        float("nan"),
        float("inf"),
        True,
    ],
)
def test_invalid_timestamp(timestamp):
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)

    assert (
        mapper.update(
            timestamp,
            make_result(
                0.10,
                DynamicGesture.SWIPE_RIGHT,
            ),
        )
        is None
    )


def test_invalid_mode():
    with pytest.raises(ValueError):
        GestureActionMapper("MEDIA")


def test_untyped_selection_cannot_authorize_swipe():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)
    frame = make_result(0.1, DynamicGesture.SWIPE_RIGHT, selection="ACTIVE")
    assert mapper.update(0.1, frame) is None


def test_pointer_scroll_isolation():
    mapper = GestureActionMapper()
    activate(mapper)

    def sample(time, pose, x, y):
        return mapper.update(
            time,
            replace(
                make_result(time, pose=pose), index_tip=(x, y), palm_position=(x, y)
            ),
        )

    assert sample(0.1, Gesture.POINTING, 0.5, 0.5) is None
    move = sample(0.15, Gesture.POINTING, 0.7, 0.5)
    assert move.action is ActionType.MOVE and 0.36 < move.target.x < 0.5
    assert sample(0.2, Gesture.PEACE, 0.5, 0.5) is None
    assert sample(0.25, Gesture.PEACE, 0.5, 0.42).action is ActionType.SCROLL
    assert sample(0.3, Gesture.POINTING, 0.1, 0.1) is None
    assert sample(0.35, Gesture.UNKNOWN, 0.4, 0.4) is None
    assert sample(0.4, Gesture.POINTING, 0.8, 0.8) is None


def pointer_frame(mapper, time, pose, x=0.5):
    distances = [0.8] * 4
    if pose in FINGERS:
        distances[FINGERS.index(pose)] = 0.15
    return mapper.update(
        time,
        replace(
            make_result(time, pose=pose, pinch_pressed=pose is Gesture.PINCH_INDEX),
            index_tip=(x, 0.5),
            pinch_distances=tuple(distances),
        ),
    )


FINGERS = [Gesture.PINCH_INDEX, Gesture.PINCH_MIDDLE, Gesture.PINCH_RING]


def pointed():
    mapper = GestureActionMapper()
    activate(mapper)
    pointer_frame(mapper, 0.1, Gesture.POINTING)
    return mapper, pointer_frame(mapper, 0.15, Gesture.POINTING, 0.6).target


@pytest.mark.parametrize(
    "pose,action",
    list(
        zip(
            FINGERS,
            [ActionType.LEFT_CLICK, ActionType.RIGHT_CLICK, ActionType.DOUBLE_CLICK],
            strict=True,
        )
    ),
)
def test_release_click(pose, action):
    mapper, target = pointed()
    for time in (0.2, 0.3):
        assert pointer_frame(mapper, time, pose) is None
    intent = pointer_frame(mapper, 0.35, Gesture.OPEN_PALM)
    assert (intent.action, intent.target) == (action, target)
    assert pointer_frame(mapper, 0.4, Gesture.OPEN_PALM) is None


@pytest.mark.parametrize(
    "pose", [Gesture.UNKNOWN, Gesture.FIST, Gesture.PINCH_RING, Gesture.OPEN_PALM]
)
def test_cancel_click(pose):
    mapper, _ = pointed()
    pointer_frame(mapper, 0.2, Gesture.PINCH_INDEX)
    assert pointer_frame(mapper, 0.25, pose) is None
    assert pointer_frame(mapper, 0.35, Gesture.OPEN_PALM) is None


def dragging():
    mapper, target = pointed()
    for i in range(6):
        assert pointer_frame(mapper, 0.2 + i * 0.1, Gesture.PINCH_INDEX) is None
    start = pointer_frame(mapper, 0.8, Gesture.PINCH_INDEX)
    assert start.action is ActionType.DRAG_START and start.target == target
    return mapper


def test_drag_and_drop():
    mapper = dragging()
    assert (
        pointer_frame(mapper, 0.85, Gesture.PINCH_INDEX, 0.4).action
        is ActionType.DRAG_MOVE
    )
    assert pointer_frame(mapper, 0.9, Gesture.OPEN_PALM).action is ActionType.DRAG_END
    assert pointer_frame(mapper, 0.95, Gesture.OPEN_PALM) is None


@pytest.mark.parametrize("pose", [Gesture.UNKNOWN, Gesture.FIST, Gesture.PINCH_RING])
def test_drag_aborted(pose):
    mapper = dragging()
    assert pointer_frame(mapper, 0.85, pose).action is ActionType.DRAG_CANCEL
    assert not mapper.dragging
    assert pointer_frame(mapper, 0.9, Gesture.OPEN_PALM) is None


@pytest.mark.parametrize("mode", list(ControlMode))
def test_deliberate_media_fist(mode):
    mapper = GestureActionMapper(mode)
    activate(mapper)
    mapper.update(0.1, make_result(0.1))
    for i in range(8):
        now = 0.2 + i * 0.1
        assert (
            mapper.update(
                now, make_result(now, pose=Gesture.FIST, can_start=False, cancel=True)
            )
            is None
        )
    intent = mapper.update(1.0, make_result(1.0))
    if mode is ControlMode.MEDIA:
        assert intent.action is ActionType.PLAY_PAUSE
    else:
        assert intent is None
    assert mapper.update(1.05, make_result(1.05)) is None


def test_swipe_reset_fist_is_silent():
    mapper = GestureActionMapper(ControlMode.MEDIA)
    activate(mapper)
    assert mapper.update(0.1, make_result(0.1, DynamicGesture.SWIPE_UP))
    for i in range(8):
        now = 0.2 + i * 0.1
        assert (
            mapper.update(
                now, make_result(now, pose=Gesture.FIST, can_start=False, cancel=True)
            )
            is None
        )
    assert mapper.update(1.0, make_result(1.0)) is None


@pytest.mark.parametrize(
    "finger,expected",
    [
        (Gesture.PINCH_INDEX, ActionType.LEFT_CLICK),
        (Gesture.PINCH_MIDDLE, ActionType.RIGHT_CLICK),
        (Gesture.PINCH_RING, ActionType.DOUBLE_CLICK),
    ],
)
def test_short_pause_over_confirmed_target(finger, expected):
    mapper, anchor = pointed()
    x = 0.5 + (0.5 - anchor.x) * 0.7
    for now in (0.18, 0.21, 0.24):
        assert pointer_frame(mapper, now, Gesture.POINTING, x) is None
    for now in (0.26, 0.31, 0.36, 0.41):
        assert pointer_frame(mapper, now, finger) is None
    released = pointer_frame(mapper, 0.46, Gesture.OPEN_PALM)
    assert released and released.action is expected and released.target == anchor
    assert pointer_frame(mapper, 0.5, Gesture.OPEN_PALM) is None


@pytest.mark.parametrize(
    "pose", [Gesture.UNKNOWN, Gesture.FIST, Gesture.PEACE, Gesture.OPEN_PALM]
)
def test_interrupted_target_is_not_reused(pose):
    mapper, anchor = pointed()
    x = 0.5 + (0.5 - anchor.x) * 0.7
    assert pointer_frame(mapper, 0.18, pose, x) is None
    for now in (0.21, 0.26, 0.31, 0.36):
        assert pointer_frame(mapper, now, Gesture.PINCH_INDEX) is None
    assert pointer_frame(mapper, 0.41, Gesture.OPEN_PALM) is None


def test_stationary_pointing_never_extends_target_lifetime():
    mapper, anchor = pointed()
    x = 0.5 + (0.5 - anchor.x) * 0.7
    for now in (0.20, 0.25, 0.29, 0.34, 0.39):
        assert pointer_frame(mapper, now, Gesture.POINTING, x) is None
    for now in (0.41, 0.46, 0.51, 0.56):
        assert pointer_frame(mapper, now, Gesture.PINCH_INDEX) is None
    assert pointer_frame(mapper, 0.61, Gesture.OPEN_PALM) is None


@pytest.mark.parametrize(
    "changes",
    [
        {"index_tip": None},
        {"pinch_distances": (0.31, 0.8, 0.8, 0.8)},
        {"pinch_distances": (0.8, 0.15, 0.15, 0.8)},
        {"pinch_distances": None},
        {"stable_gesture": Gesture.UNKNOWN},
        {"pinch_pressed": True},
    ],
)
def test_untrusted_pause_clears_click_readiness(changes):
    mapper, anchor = pointed()
    frame = replace(
        make_result(0.18, pose=Gesture.POINTING),
        index_tip=(0.5 + (0.5 - anchor.x) * 0.7, 0.5),
        pinch_distances=(0.8,) * 4,
    )
    assert mapper.update(0.18, replace(frame, **changes)) is None
    for now in (0.21, 0.26, 0.31, 0.36):
        assert pointer_frame(mapper, now, Gesture.PINCH_INDEX) is None
    assert pointer_frame(mapper, 0.41, Gesture.OPEN_PALM) is None
