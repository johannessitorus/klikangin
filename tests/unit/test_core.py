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

    def frame(self, pose=Gesture.OPEN_PALM, x=0.5, count=1):
        self.tick += 1
        self.features = replace(make_features(pose), index_tip=(x, 0.5))
        self.hands = (make_hand(), make_hand(0.3))[:count]
        return self.engine.process(
            CameraFrame(self.tick, self.tick * 50000000, self.image), self
        )

    def arm(self):
        self.engine.enable()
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
