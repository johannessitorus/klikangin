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
    result = json.loads(path.read_text())
    assert not result["activated"] and result["average_fps"] is None
    assert result["inference_ms"] == dict.fromkeys(("min", "mean", "p95", "max"), 4.75)
    assert {
        k: result[k]
        for k in (
            "scenario",
            "practice",
            "normal_exit",
            "frames",
            "mean_inference_ms",
            "actions",
            "rejected",
            "safety_frames",
            "manual_verdict",
        )
    } == {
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


def test_timing_and_stop_episodes(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from core_metrics import Metrics, describe

    engine = CoreEngine()
    totals = Metrics()
    assert describe([])["p95"] is None
    assert describe(list(range(1, 21)))["p95"] == 19
    for i in range(1, 21):
        if i == 11:
            engine.emergency()
        result = (
            engine.pipeline.emergency_stop() if i >= 11 else engine.pipeline.disable()
        )
        totals.observe(
            FrameReport(
                TrackingResult(i, i * 50000000, (), i),
                result,
                None,
                False,
                "SPACE" if i >= 11 else None,
                i / 20 + 0.02,
            )
        )
    values = totals.metrics()
    assert values["duration_s"] == 0.97
    assert values["average_fps"] == 20
    assert values["inference_ms"] == {"min": 1, "mean": 10.5, "p95": 19, "max": 20}
    assert values["emergency_reasons"] == {"SPACE": 1}
    assert values["stop_reasons"] == {"SPACE": 1}
    assert not values["tracking_losses"]
    assert values["activation_path"] == ["DISABLED", "EMERGENCY_STOP"]
    assert values["capture_to_action_ms"]["mean"] is None
    engine.pause()


def test_invalid_interval_and_no_hand(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from core_metrics import Metrics

    totals = Metrics()
    engine = CoreEngine(clock=lambda: 1.0)
    try:
        engine.enable()
        for i in range(2):
            totals.observe(
                FrameReport(
                    TrackingResult(i, 1000000000, (), 2.0),
                    engine.pipeline.process(1.0, (), frame_width=640, frame_height=480),
                    None,
                    False,
                )
            )
        assert totals.metrics()["average_fps"] is None
        assert totals.invalid_intervals == 1
        assert "INVALID_TIMESTAMP" in totals.selection
    finally:
        engine.pause()
