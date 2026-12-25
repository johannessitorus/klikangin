from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from klikangin.control.core import CoreEngine, FrameReport
from klikangin.gestures.safety_controller import SafetyState
from klikangin.vision.hand_tracker import TrackingResult

spec = spec_from_file_location(
    "core_prototype", Path(__file__).resolve().parents[2] / "scripts/core_prototype.py"
)
prototype = module_from_spec(spec)
spec.loader.exec_module(prototype)


def test_diagnostics_disabled():
    engine = CoreEngine()
    report = FrameReport(
        TrackingResult(1, 0, (), 3.0), engine.pipeline.disable(), None, False
    )
    lines = prototype.diagnostics(report, 25.0, engine.mapper.mode, False)
    assert "25.0 FPS" in lines[0] and "3.0 ms" in lines[0]
    assert "DISABLED" in lines[3] and "gagal" in lines[5]
    assert not engine.dispatcher.backend.batches


def test_controls():
    engine = CoreEngine()
    try:
        for key in "e2":
            assert prototype.handle_key(engine, ord(key))
        assert engine.pipeline.state is SafetyState.DISABLED
        assert prototype.handle_key(engine, 32)
        assert prototype.handle_key(engine, ord("e"))
        assert engine.halted.is_set()
        assert prototype.handle_key(engine, ord("r"))
        assert not prototype.handle_key(engine, ord("q"))
    finally:
        engine.pause()


def test_simulated_preview_loop(monkeypatch):
    from time import monotonic_ns

    import numpy as np

    from klikangin.vision.camera import CameraFrame

    closed = []
    reports = []
    keys = iter("e2eq")

    class MockDevice:
        def open(self):
            pass

        def read(self):
            return CameraFrame(
                len(reports) + 1,
                monotonic_ns(),
                np.zeros((480, 640, 3), dtype=np.uint8),
            )

        def track(self, frame):
            return TrackingResult(frame.frame_id, frame.captured_at_ns, (), 1.2)

        def close(self):
            closed.append(self)

    class FakeHotkey:
        registered = False
        error = "Konflik"

        def __init__(self, stop):
            self.stop = stop

        def start(self):
            self.stop()
            return False

        def close(self):
            closed.append(self)

    monkeypatch.setattr(prototype, "EmergencyHotkey", FakeHotkey)
    monkeypatch.setattr(prototype, "Camera", lambda config: MockDevice())
    monkeypatch.setattr(prototype, "HandTracker", lambda path: MockDevice())
    monkeypatch.setattr(prototype.cv2, "waitKey", lambda _: ord(next(keys)))
    monkeypatch.setattr(prototype.cv2, "getWindowProperty", lambda *_: 1)
    monkeypatch.setattr(prototype.cv2, "imshow", lambda *_: None)
    monkeypatch.setattr(prototype.cv2, "destroyAllWindows", lambda: None)
    prototype.run(observe=reports.append)
    assert len(closed) == 3 and len(reports) == 4
    assert all(
        not r.simulated and r.result.safety.state is SafetyState.EMERGENCY_STOP
        for r in reports
    )
