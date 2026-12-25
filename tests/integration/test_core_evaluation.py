import json
import sys
from pathlib import Path

import pytest

from klikangin.control.core import CoreEngine, FrameReport
from klikangin.vision.hand_tracker import TrackingResult


def test_aggregate_only(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import core_evaluation as evaluation

    engine = CoreEngine()
    report = FrameReport(
        TrackingResult(11, 12, (), 4.75), engine.pipeline.disable(), None, False
    )
    totals = evaluation.Summary()
    totals.observe(report)
    path = totals.save("diam", False, tmp_path)
    assert json.loads(path.read_text()) == {
        "scenario": "diam",
        "practice": True,
        "normal_exit": False,
        "frames": 1,
        "mean_inference_ms": 4.75,
        "actions": {},
        "rejected": 0,
        "safety_frames": {"DISABLED": 1},
        "manual_verdict": None,
    }
    assert list(tmp_path.iterdir()) == [path]
    with pytest.raises(ValueError):
        totals.save("../invalid", True, tmp_path)


def test_evaluation_uses_simulator(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import core_evaluation as evaluation

    monkeypatch.setattr(sys, "argv", ["core_evaluation.py", "klik"])
    monkeypatch.setattr(evaluation, "OUTPUT", tmp_path)

    def simulate(camera, model, observe):
        engine = CoreEngine()
        observe(
            FrameReport(
                TrackingResult(1, 1, (), 2.0), engine.pipeline.disable(), None, False
            )
        )

    monkeypatch.setattr(evaluation, "run", simulate)
    evaluation.main()
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["normal_exit"]
