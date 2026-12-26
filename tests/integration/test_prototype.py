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
    from klikangin.vision.hand_tracker import HandObservation, Landmark

    hand = HandObservation(
        tuple(Landmark(0.25, 0.5, 0.0) for _ in range(21)), "Right", 0.95
    )
    previews = []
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
            return TrackingResult(frame.frame_id, frame.captured_at_ns, (hand,), 1.2)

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
    monkeypatch.setattr(
        prototype.cv2, "imshow", lambda title, image: previews.append(image)
    )
    monkeypatch.setattr(prototype.cv2, "destroyAllWindows", lambda: None)
    prototype.run(observe=reports.append)
    assert all(r.stop_reason == "HOTKEY_ERROR" for r in reports)
    assert len(previews) == 4
    assert tuple(previews[0][239, 479]) == (255, 255, 0)
    assert tuple(previews[0][239, 159]) == (0, 0, 0)
    assert len(closed) == 3 and len(reports) == 4
    assert all(
        not r.simulated and r.result.safety.state is SafetyState.EMERGENCY_STOP
        for r in reports
    )


def test_diagnostic_panel(monkeypatch):
    from unittest.mock import Mock

    import numpy as np

    frame = np.full((240, 320, 3), 200, dtype=np.uint8)
    lines = ["Latihan", "Pelacakan", "Pose", "ARMED", "Terakhir MOVE " * 5]
    prototype._text_row.cache_clear()
    renderer = Mock(wraps=prototype.cv2.putText)
    monkeypatch.setattr(prototype.cv2, "putText", renderer)
    image = prototype.draw_panel(frame, lines, SafetyState.ARMED)
    assert renderer.call_count == len(lines)
    offset = (image.shape[1] - frame.shape[1]) // 2
    np.testing.assert_array_equal(image[:240, offset : offset + 320], frame)
    assert tuple(image[-1, 0]) == prototype.BACKGROUND
    previous = 240
    for call, line in zip(renderer.call_args_list, lines, strict=True):
        _, label, (x, y), font, scale, color, thickness, _ = call.args
        top = 240 + prototype.PADDING + lines.index(line) * prototype.ROW_HEIGHT
        assert np.any(np.all(image[top : top + prototype.ROW_HEIGHT] == 255, axis=-1))
        x += prototype.PADDING + 16
        y += top
        (width, height), baseline = prototype.cv2.getTextSize(
            label, font, scale, thickness
        )
        assert label == line and color == (255, 255, 255)
        assert y - height > previous and x + width < image.shape[1]
        previous = y + baseline
    assert previous < image.shape[0]
    second = prototype.draw_panel(np.zeros_like(frame), lines, SafetyState.DISABLED)
    assert renderer.call_count == len(lines)
    assert prototype._text_row.cache_info().currsize <= 48
    assert not np.any(second[:240, offset : offset + 320])
    assert not np.array_equal(second[240:], image[240:])
    assert set(prototype.STATE_COLORS) == set(SafetyState)
    assert (
        prototype.STATE_COLORS[SafetyState.ARMED]
        != prototype.STATE_COLORS[SafetyState.EMERGENCY_STOP]
    )


def test_uppercase_controls_and_locked_state():
    engine = CoreEngine()
    try:
        assert prototype.handle_key(engine, ord("E"))
        assert engine.pipeline.state is SafetyState.WAITING_FOR_HAND
        assert prototype.handle_key(engine, 32)
        assert prototype.handle_key(engine, ord("E"))
        report = FrameReport(
            TrackingResult(1, 0, (), 4.0),
            engine.pipeline.emergency_stop(),
            None,
            False,
            "SPACE",
        )
        assert "SPACE" in prototype.guidance(report)
        assert engine.halted.is_set()
        assert prototype.handle_key(engine, ord("R"))
        assert engine.pipeline.state is SafetyState.DISABLED
        assert not prototype.handle_key(engine, ord("Q"))
    finally:
        engine.pause()


def test_load_local_practice_profile(monkeypatch, tmp_path):
    from klikangin.calibration.model import CalibrationProfile
    from klikangin.storage.calibration import ProfileStore

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert prototype.practice_profile("active") is None
    assert not list(tmp_path.iterdir())
    store = ProfileStore()
    profile = CalibrationProfile(camera_id=2, dominant_hand="Left")
    store.create(profile, activate=True)
    assert prototype.practice_profile("active") == profile
    store.reset()
    assert prototype.practice_profile(profile.profile_id) == profile
    assert prototype.practice_profile("active") == store.active()
