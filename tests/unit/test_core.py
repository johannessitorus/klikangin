from dataclasses import replace

import numpy as np
import pytest
from test_safety_pipeline import make_features, make_hand

from klikangin.control.action_mapping import ActionType
from klikangin.control.core import ControlMode, CoreEngine, SessionSupervisor
from klikangin.control.cursor_mapping import CursorPosition
from klikangin.gestures.safety_controller import SafetyState
from klikangin.gestures.static_recognizer import Gesture
from klikangin.vision.camera import CameraFrame
from klikangin.vision.hand_tracker import TrackingResult


class Frames:
    def __init__(self, monkeypatch):
        self.tick = 0
        self.engine = CoreEngine(clock=lambda: self.tick / 20)
        self.image = np.zeros((480, 640, 3), dtype=np.uint8)
        monkeypatch.setattr(
            "klikangin.gestures.safety_pipeline.extract_hand_features",
            lambda *args: self.features,
        )

    def track(self, frame):
        return TrackingResult(frame.frame_id, frame.captured_at_ns, self.hands, 2.0)

    def frame(self, pose=Gesture.OPEN_PALM, x=0.5, count=1, y=0.5, ambiguous=False):
        self.tick += 1
        if pose is Gesture.PEACE:
            base = make_features(Gesture.POINTING)
            self.features = replace(
                base,
                fingers=tuple(
                    replace(f, is_extended=True) if f.name == "Middle" else f
                    for f in base.fingers
                ),
            )
        elif pose in (Gesture.PINCH_MIDDLE, Gesture.PINCH_RING):
            key = (
                "thumb_middle_distance"
                if pose is Gesture.PINCH_MIDDLE
                else "thumb_ring_distance"
            )
            self.features = replace(make_features(Gesture.POINTING), **{key: 0.15})
        else:
            self.features = make_features(pose)
        self.features = replace(self.features, index_tip=(x, y))
        if ambiguous:
            self.features = replace(self.features, thumb_middle_distance=0.15)
        self.hands = (make_hand(x, y), make_hand(0.3))[:count]
        return self.engine.process(
            CameraFrame(self.tick, self.tick * 50000000, self.image), self
        )

    def arm(self, mode=ControlMode.POINTER):
        self.engine.enable(mode)
        for _ in range(13):
            assert not self.frame(Gesture.FIST).simulated
        for _ in range(5):
            report = self.frame()
            assert not report.simulated
        assert report.result.safety.state is SafetyState.ARMED


@pytest.fixture
def frames(monkeypatch):
    f = Frames(monkeypatch)
    try:
        yield f
    finally:
        f.engine.pause()


def test_camera_to_simulation(frames):
    frames.arm()
    for _ in range(5):
        frames.frame(Gesture.POINTING)
    report = frames.frame(Gesture.POINTING, 0.6)
    assert report.simulated and report.intent.action is ActionType.MOVE
    assert report.intent.target.x < 0.5
    assert list(frames.engine.dispatcher.backend.batches) == [1]


@pytest.mark.parametrize("count", [0, 2])
def test_tracking_lost(frames, count):
    frames.arm()
    assert not frames.frame(count=count).simulated
    for _ in range(6):
        assert frames.frame().result.safety.state is not SafetyState.ARMED


class Device:
    def __init__(self):
        self.closed = 0

    def open(self):
        pass

    def close(self):
        self.closed += 1

    def read(self):
        raise OSError("Kamera terputus")


def test_resource_cleanup(frames):
    camera, tracker = Device(), Device()
    with (
        pytest.raises(OSError),
        SessionSupervisor(camera, tracker, frames.engine) as session,
    ):
        frames.arm()
        session.step()
    assert camera.closed == tracker.closed == 1
    assert frames.engine.pipeline.state is SafetyState.DISABLED
    with session:
        assert frames.engine.pipeline.state is SafetyState.DISABLED
    assert camera.closed == tracker.closed == 2


def test_model_open_failure(frames, monkeypatch):
    camera, tracker = Device(), Device()

    def fail():
        raise RuntimeError("Model gagal")

    monkeypatch.setattr(tracker, "open", fail)
    with pytest.raises(RuntimeError):
        SessionSupervisor(camera, tracker, frames.engine).start()
    assert camera.closed == tracker.closed == 1


def test_mode_pause_and_emergency(frames):
    engine = frames.engine
    frames.arm()
    session = engine.session
    engine.enable(ControlMode.MEDIA)
    assert engine.session != session
    assert frames.frame().result.safety.state is not SafetyState.ARMED
    engine.emergency()
    with pytest.raises(RuntimeError):
        engine.enable()
    assert engine.recover()
    assert engine.pipeline.state is SafetyState.DISABLED


def test_timeout_releases_without_inference(frames):
    frames.arm()
    engine = frames.engine
    engine.dispatcher.mouse.start_drag(CursorPosition(0.5, 0.5))
    frames.tick += 10
    assert engine.halted.wait(1)
    assert not engine.dispatcher.mouse.is_dragging
    assert engine.dispatcher.mouse.pending_release is None
    assert frames.frame().result.safety.state is SafetyState.EMERGENCY_STOP


def test_interrupt_during_tracking(frames, monkeypatch):
    frames.arm()
    track = frames.track

    def interrupted(frame):
        frames.engine.interrupt()
        return track(frame)

    monkeypatch.setattr(frames, "track", interrupted)
    report = frames.frame()
    assert not report.simulated
    assert report.result.safety.state is SafetyState.EMERGENCY_STOP


def actions(frames, pose, n, **kwargs):
    reports = [frames.frame(pose, **kwargs) for _ in range(n)]
    return [report.intent.action for report in reports if report.simulated]


def aim(frames):
    frames.arm()
    assert not actions(frames, Gesture.POINTING, 5)
    assert actions(frames, Gesture.POINTING, 1, x=0.55) == [ActionType.MOVE]


@pytest.mark.parametrize(
    "finger,action",
    [
        (Gesture.PINCH_INDEX, ActionType.LEFT_CLICK),
        (Gesture.PINCH_MIDDLE, ActionType.RIGHT_CLICK),
        (Gesture.PINCH_RING, ActionType.DOUBLE_CLICK),
    ],
)
def test_click_observations(frames, finger, action):
    aim(frames)
    assert not actions(frames, finger, 8)
    assert actions(frames, Gesture.OPEN_PALM, 8) == [action]


@pytest.mark.parametrize("cause", ["conflict", "loss", "brief", "stop"])
def test_pinch_fails_closed(frames, cause):
    aim(frames)
    assert not actions(frames, Gesture.PINCH_INDEX, 3 if cause == "brief" else 7)
    if cause == "conflict":
        assert not frames.frame(Gesture.PINCH_INDEX, ambiguous=True).simulated
    if cause == "loss":
        frames.frame(count=0)
    if cause == "stop":
        frames.engine.interrupt()
    assert not actions(frames, Gesture.OPEN_PALM, 7)


@pytest.mark.parametrize("end", ["release", "loss", "mode", "stop", "timeout"])
def test_drag_chain(frames, end):
    aim(frames)
    assert actions(frames, Gesture.PINCH_INDEX, 17) == [ActionType.DRAG_START]
    assert actions(frames, Gesture.PINCH_INDEX, 1, x=0.57) == [ActionType.DRAG_MOVE]
    engine = frames.engine
    assert engine.dispatcher.mouse.is_dragging
    if end == "release":
        assert actions(frames, Gesture.OPEN_PALM, 5) == [ActionType.DRAG_END]
    elif end == "loss":
        frames.frame(count=0)
    elif end == "mode":
        engine.enable(ControlMode.MEDIA)
    elif end == "stop":
        engine.interrupt()
    else:
        frames.tick += 10
        assert engine.halted.wait(1)
    assert not engine.dispatcher.mouse.is_dragging
    assert engine.dispatcher.mouse.pending_release is None
    assert engine.dispatcher.backend.batches[-1] == 1


@pytest.mark.parametrize(
    "mode,expected",
    [
        (ControlMode.MEDIA, [ActionType.PREVIOUS_TRACK]),
        (ControlMode.PRESENTATION, [ActionType.PREVIOUS_SLIDE]),
        (ControlMode.POINTER, []),
    ],
)
def test_swipe_and_lock(frames, mode, expected):
    frames.arm(mode)
    results = [
        frames.frame(x=x) for x in (0.55, 0.62, 0.69, 0.76, 0.7, 0.63, 0.56, 0.49)
    ]
    assert [r.intent.action for r in results if r.simulated] == expected
    assert not actions(frames, Gesture.FIST, 18)
    assert not actions(frames, Gesture.OPEN_PALM, 6)


def test_play_pause_after_arm(frames):
    frames.arm(ControlMode.MEDIA)
    assert not actions(frames, Gesture.FIST, 19)
    assert actions(frames, Gesture.OPEN_PALM, 8) == [ActionType.PLAY_PAUSE]


def test_scroll_with_pose_change(frames):
    frames.arm()
    assert not actions(frames, Gesture.PEACE, 5)
    assert actions(frames, Gesture.PEACE, 1, y=0.42) == [ActionType.SCROLL]
    assert not actions(frames, Gesture.POINTING, 4, y=0.5)


def test_sender_failure_stops(frames):
    aim(frames)
    dispatcher = frames.engine.dispatcher
    dispatcher.backend.counts.append(0)
    report = frames.frame(Gesture.POINTING, 0.62)
    assert report.intent and not report.simulated and dispatcher.fault
    assert not actions(frames, Gesture.POINTING, 6, x=0.65)
    assert frames.engine.recover()
    assert not actions(frames, Gesture.OPEN_PALM, 5)


@pytest.mark.parametrize("delta", [0, -1, -9, 3])
def test_bad_capture_time(frames, delta):
    aim(frames)
    frames.tick += 1
    report = frames.engine.process(
        CameraFrame(frames.tick, (frames.tick - 1 + delta) * 50000000, frames.image),
        frames,
    )
    assert not report.simulated
    assert not actions(frames, Gesture.POINTING, 6, x=0.6)


def test_landmarks_to_cursor_without_feature_stub(monkeypatch):
    from test_hand_features import OPEN_HAND_POINTS
    from test_hand_features import make_hand as observation

    source = Frames(monkeypatch)
    monkeypatch.undo()

    def capture(extended: int, delta: int = 0):
        points = list(OPEN_HAND_POINTS)
        for j in range(extended, 5):
            base = 1 + j * 4
            x, y = points[base + 1]
            points[base + 2] = (x + 14, y + 20)
            points[base + 3] = (x + 20, y + 38)
        source.tick += 1
        source.hands = (observation([(x + delta, y) for x, y in points]),)
        return source.engine.process(
            CameraFrame(source.tick, source.tick * 50000000, source.image), source
        )

    try:
        source.engine.enable()
        for _ in range(13):
            assert not capture(0).simulated
        for _ in range(5):
            report = capture(5)
        assert report.result.safety.state is SafetyState.ARMED
        for _ in range(5):
            assert not capture(2).simulated
        report = capture(2, 20)
        assert report.simulated and report.intent.action is ActionType.MOVE
    finally:
        source.engine.pause()


@pytest.mark.parametrize(
    "mode,dx,dy,action",
    [
        (ControlMode.MEDIA, -1, 0, ActionType.NEXT_TRACK),
        (ControlMode.PRESENTATION, -1, 0, ActionType.NEXT_SLIDE),
        (ControlMode.MEDIA, 0, -1, ActionType.VOLUME_UP),
        (ControlMode.MEDIA, 0, 1, ActionType.VOLUME_DOWN),
    ],
)
def test_swipe_direction(frames, mode, dx, dy, action):
    frames.arm(mode)
    reports = [
        frames.frame(x=0.5 + dx * step, y=0.5 + dy * step)
        for step in (0.05, 0.12, 0.19, 0.26)
    ]
    assert [r.intent.action for r in reports if r.simulated] == [action]
    assert list(frames.engine.dispatcher.backend.batches) == [2]


def test_drag_release_failure_requires_recovery(frames):
    aim(frames)
    assert actions(frames, Gesture.PINCH_INDEX, 17) == [ActionType.DRAG_START]
    engine = frames.engine
    engine.dispatcher.backend.counts.extend([0, 0, 0, 0, 1])
    engine.interrupt()
    assert engine.dispatcher.fault and engine.dispatcher.mouse.pending_release
    assert not engine.recover()
    assert engine.recover()
    assert not actions(frames, Gesture.POINTING, 5)


def test_no_auto_click_after_release(frames):
    aim(frames)
    for attempt in range(2):
        assert not actions(frames, Gesture.PINCH_MIDDLE, 8)
        assert actions(frames, Gesture.OPEN_PALM, 6) == (
            [ActionType.RIGHT_CLICK] if attempt == 0 else []
        )


def test_no_scroll_after_losing_pose(frames):
    frames.arm()
    assert not actions(frames, Gesture.PEACE, 5)
    assert not actions(frames, Gesture.UNKNOWN, 2, y=0.44)
    assert not actions(frames, Gesture.PEACE, 4, y=0.41)


def test_delayed_frame_disarms_even_before_watchdog(frames):
    aim(frames)
    frames.tick += 3
    assert not frames.frame(Gesture.POINTING, 0.64).simulated
    assert frames.engine.pipeline.state is SafetyState.DISABLED


def test_conflicting_press_does_not_change_button(frames):
    aim(frames)
    assert not actions(frames, Gesture.PINCH_MIDDLE, 7)
    assert not actions(frames, Gesture.PINCH_RING, 6)
    assert not actions(frames, Gesture.OPEN_PALM, 6)


def test_ambiguous_drag_cancels(frames):
    aim(frames)
    assert actions(frames, Gesture.PINCH_INDEX, 17) == [ActionType.DRAG_START]
    report = frames.frame(Gesture.PINCH_INDEX, ambiguous=True)
    assert report.intent.action is ActionType.DRAG_CANCEL
    assert not frames.engine.dispatcher.mouse.is_dragging
    assert not actions(frames, Gesture.OPEN_PALM, 6)


def test_stop_reason_is_latched_until_reset(frames):
    engine = frames.engine
    engine.interrupt("HOTKEY_ERROR")
    engine.emergency()
    assert frames.frame().stop_reason == "HOTKEY_ERROR"
    assert engine.recover()
    assert frames.frame().stop_reason is None
    engine.emergency()
    assert frames.frame().stop_reason == "SPACE"


def test_watchdog_reason_not_replaced_by_emergency(frames):
    frames.arm()
    frames.tick += 10
    assert frames.engine.halted.wait(1)
    assert frames.frame().stop_reason == "FRAME_TIMEOUT"


def test_measure_disarm_and_gap(frames):
    frames.arm()
    assert frames.frame(count=0).stop_reason == "NO_HAND"
    frames.arm()
    frames.tick += 3
    report = frames.frame()
    assert report.stop_reason == "FRAME_GAP"
    assert report.frame_gap_ms == pytest.approx(200)
    assert report.completed_at == frames.tick / 20


def test_pointer_readiness_explains_missing_click(frames):
    frames.arm()
    actions(frames, Gesture.POINTING, 5)
    assert frames.frame(Gesture.POINTING).mapping_status == "NEED_MOVE"
    report = frames.frame(Gesture.POINTING, 0.56)
    assert report.simulated and report.mapping_status == "CLICK_READY"
    assert not actions(frames, Gesture.PINCH_INDEX, 6)
    assert frames.frame(Gesture.PINCH_INDEX).mapping_status == "PINCH_HELD"
    assert frames.frame().mapping_status == "WAIT_STABLE_RELEASE"
    assert actions(frames, Gesture.OPEN_PALM, 6) == [ActionType.LEFT_CLICK]
    assert frames.frame().mapping_status == "POINT_FIRST"
    assert not actions(frames, Gesture.PINCH_INDEX, 7)
    assert frames.frame(Gesture.PINCH_INDEX).mapping_status in (
        "PINCH_BLOCKED",
        "NEED_MOVE",
    )
    assert not actions(frames, Gesture.OPEN_PALM, 6)


def test_synthetic_pipeline_to_trial_export(frames, monkeypatch, tmp_path):
    import csv
    import json
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from core_evaluation import Summary

    totals = Summary("klik", "PINCH_INDEX", clock=frames.engine.clock)
    frames.arm()
    for _ in range(6):
        totals.observe(frames.frame(Gesture.POINTING))
    totals.observe(frames.frame(Gesture.POINTING, 0.55))
    totals.handle(ord("t"))
    for _ in range(8):
        totals.observe(frames.frame(Gesture.PINCH_INDEX))
    for _ in range(7):
        totals.observe(frames.frame())
    totals.handle(ord("n"))
    totals.handle(ord("t"))
    totals.observe(frames.frame(count=0))
    totals.handle(ord("n"))
    path = totals.save("klik", True, tmp_path)
    session = json.loads(path.read_text())
    assert session["successful"] == 1 and session["failed"] == 1
    assert session["actions_outside_trials"] == {"MOVE": 1}
    assert session["actions"] == {"MOVE": 1, "LEFT_CLICK": 1}
    with path.with_suffix(".csv").open(newline="") as f:
        click, loss = list(csv.DictReader(f))
    assert json.loads(click["actual_actions"]) == ["LEFT_CLICK"]
    assert json.loads(click["mapping_frames"])["PINCH_HELD"] > 0
    assert "PINCH_INDEX" in json.loads(click["actual_gesture"])
    assert float(click["response_ms"]) >= 120
    assert json.loads(loss["stop_reasons"]) == {"NO_HAND": 1}
    assert loss["status"] != "PASS"


@pytest.mark.parametrize("mirror", [False, True])
def test_calibration_cursor_and_new_session(frames, mirror):
    from klikangin.calibration.cursor import PracticeCursor
    from klikangin.calibration.model import CalibrationProfile
    from klikangin.control.cursor_mapping import InputRegion
    from klikangin.control.dispatcher import PracticeBackend

    engine = frames.engine
    profile = CalibrationProfile(
        mirror=mirror,
        sensitivity=1.6,
        smoothing=0.09,
        region=InputRegion(0.22, 0.72, 0.24, 0.82),
    )
    engine.apply_profile(profile)
    assert engine.pipeline.state is SafetyState.DISABLED
    assert type(engine.dispatcher.backend) is PracticeBackend
    frames.arm()
    cursor = PracticeCursor(profile)
    for _ in range(7):
        report = frames.frame(Gesture.POINTING)
        if report.result.stable_gesture is Gesture.POINTING:
            cursor.update(frames.tick / 20, (0.5, 0.5))
        assert not report.simulated
    report = frames.frame(Gesture.POINTING, 0.6)
    assert report.simulated
    assert report.intent.target == cursor.update(frames.tick / 20, (0.6, 0.5))
    old = engine.session
    engine.apply_profile(profile.revise(mirror=not mirror))
    assert engine.session != old
    assert engine.mapper.pointer_status(report.result) == "SESSION_NOT_READY"
    assert engine.pipeline.state is SafetyState.DISABLED
    assert not engine.dispatcher.dispatch(report.intent, report.result, old)
    assert not actions(frames, Gesture.POINTING, 8, x=0.7)
    frames.arm()
    assert not actions(frames, Gesture.POINTING, 6, x=0.7)


def test_profile_change_releases_owned_drag(frames):
    from klikangin.calibration.model import CalibrationProfile

    aim(frames)
    assert actions(frames, Gesture.PINCH_INDEX, 17) == [ActionType.DRAG_START]
    engine = frames.engine
    engine.apply_profile(CalibrationProfile())
    assert not engine.dispatcher.mouse.is_dragging
    assert engine.dispatcher.mouse.pending_release is None
    assert not engine.mapper.dragging
    assert engine.pipeline.state is SafetyState.DISABLED
    assert not actions(frames, Gesture.OPEN_PALM, 5)


def test_cannot_switch_profile_on_pending_input(frames):
    from klikangin.calibration.model import CalibrationProfile

    aim(frames)
    assert actions(frames, Gesture.PINCH_INDEX, 17) == [ActionType.DRAG_START]
    engine = frames.engine
    engine.dispatcher.backend.counts.extend([0, 1])
    with pytest.raises(RuntimeError):
        engine.apply_profile(CalibrationProfile())
    assert engine.dispatcher.fault and engine.profile is None
    with pytest.raises(RuntimeError):
        engine.enable()
    assert engine.recover()
    assert engine.pipeline.state is SafetyState.DISABLED


def test_profile_dominant_hand_cannot_switch(frames):
    from dataclasses import replace

    from klikangin.calibration.model import CalibrationProfile

    engine = frames.engine
    engine.apply_profile(CalibrationProfile(dominant_hand="Left"))
    engine.enable()
    assert not actions(frames, Gesture.FIST, 13)
    assert not actions(frames, Gesture.OPEN_PALM, 5)
    assert engine.pipeline.state is not SafetyState.ARMED
    engine.apply_profile(CalibrationProfile(dominant_hand="Right"))
    frames.arm()
    previous = frames.track

    def switched(frame):
        return replace(previous(frame), hands=(make_hand(side="Left"),))

    frames.track = switched
    assert frames.frame().stop_reason == "WRONG_HAND"
    assert engine.pipeline.state is SafetyState.DISABLED


def test_change_during_emergency_locked(frames):
    from klikangin.calibration.model import CalibrationProfile

    frames.arm()
    frames.engine.emergency()
    with pytest.raises(RuntimeError):
        frames.engine.apply_profile(CalibrationProfile())
    assert frames.engine.halted.is_set()


def test_profile_camera_must_match():
    from klikangin.calibration.model import CalibrationProfile
    from klikangin.vision.camera import CameraConfig

    camera = Device()
    camera.config = CameraConfig(index=0)
    session = SessionSupervisor(
        camera, Device(), CoreEngine(profile=CalibrationProfile(camera_id=1))
    )
    with pytest.raises(ValueError):
        session.start()
    assert not session.running and session.engine.pipeline.state == SafetyState.DISABLED
