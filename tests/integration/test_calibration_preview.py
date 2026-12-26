"""Tes pratinjau menggunakan citra kosong dan perangkat palsu."""

import importlib.util
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest

from klikangin.calibration.engine import Step
from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.calibration.practice import TARGETS, CalibrationPractice, TargetPractice
from klikangin.control.cursor_mapping import CursorPosition
from klikangin.vision.camera import CameraFrame
from klikangin.vision.hand_tracker import TrackingResult

spec = importlib.util.spec_from_file_location(
    "calibration_preview",
    Path(__file__).resolve().parents[2] / "scripts/calibration_preview.py",
)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def test_dwell_interrupted():
    test = TargetPractice()
    center = CursorPosition(0.5, 0.5)
    test.observe(0.1, center)
    test.observe(0.2, center)
    test.observe(0.3, None)
    test.observe(0.4, center)
    test.observe(0.5, center)
    test.observe(0.6, CursorPosition(0.1, 0.1))
    test.observe(0.9, center)
    assert test.hits == 0
    for i in range(1, 7):
        test.observe(0.9 + i * 0.05, center)
    assert test.hits == 1


def test_controls_save_only_after_targets(monkeypatch):
    from dataclasses import replace

    store = Mock()
    practice = CalibrationPractice(CalibrationProfile())
    g = practice.guide
    assert g.check_camera(640, 480)
    for key in ("o", "m", "l", "s", "c"):
        assert practice.command(key, store)
    assert not g.base.mirror and g.base.orientation is Orientation.RIGHT
    assert g.base.dominant_hand == "Left"
    assert g.phase == Step.CENTER and not store.called
    assert practice.command("t", store) and g.collecting
    practice.command("r", store)
    assert not g.collecting
    # Simulasi terisolasi dari sampel sensor.
    from klikangin.calibration.cursor import PracticeCursor

    g.phase = Step.SIMULATE
    g.candidate = replace(g.base)
    g._cursor = PracticeCursor(g.candidate)
    g.position = CursorPosition(0.5, 0.5)
    practice.command("c", store)
    assert g.phase == Step.SIMULATE
    practice.command("+", store)
    assert g.candidate.sensitivity == 1.1
    assert g.position is None
    for index, point in enumerate(TARGETS):
        g.position = CursorPosition(*point)
        for n in range(9):
            practice.refresh(index * 0.45 + n * 0.05)
    assert practice.test.target is None
    practice.command("s", store)
    store.assert_not_called()
    practice.command("c", store)
    assert g.phase is Step.CONFIRMED
    assert not practice.command("s", store)
    store.assert_called_once_with(g.candidate)
    assert g.phase == Step.SAVED


@pytest.mark.parametrize("rotation", list(Orientation))
def test_preview_draws_on_copy(rotation):
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    result = TrackingResult(1, 2, (), 3.0)
    panel = app.render(
        image, result, CalibrationPractice(CalibrationProfile(orientation=rotation))
    )
    assert panel.shape == (566, 960, 3)
    assert not image.any() and panel.any()


def test_cancel_closes_both_devices_no_database(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    closed = []

    class Device:
        def __init__(self, *_):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            closed.append(self)

        def read(self):
            return CameraFrame(1, 1, np.zeros((480, 640, 3), dtype=np.uint8))

        def track(self, frame):
            return TrackingResult(1, 1, (), 4.0)

    monkeypatch.setattr(app, "Camera", Device)
    monkeypatch.setattr(app, "HandTracker", Device)
    monkeypatch.setattr(app.cv2, "imshow", lambda *_: None)
    monkeypatch.setattr(app.cv2, "waitKey", lambda _: 27)
    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    assert app.run(CalibrationProfile()) is None
    assert len(closed) == 2 and not list(tmp_path.iterdir())
