import csv
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from klikangin.control.core import CoreEngine, FrameReport
from klikangin.vision.hand_tracker import TrackingResult


@pytest.fixture(autouse=True)
def isolated_calibration(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))


def test_session_without_marked_attempt(tmp_path, monkeypatch):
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
    assert set(tmp_path.iterdir()) == {path, path.with_suffix(".csv")}
    assert result["trials"] == 0 and result["successful"] == 0
    with pytest.raises(ValueError):
        totals.save("../invalid", True, tmp_path)


def test_evaluation_uses_simulator(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import core_evaluation as evaluation

    monkeypatch.setattr(sys, "argv", ["core_evaluation.py", "klik"])
    monkeypatch.setattr(evaluation, "OUTPUT", tmp_path)

    def simulate(camera, model, observe, **kwargs):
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


@pytest.fixture
def evaluation(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import core_evaluation

    return core_evaluation


def sample(index, action=None, simulated=True):
    from klikangin.control.action_mapping import ActionIntent, ActionType, ControlMode
    from klikangin.gestures.safety_controller import SafetyState
    from klikangin.gestures.static_recognizer import Gesture

    base = CoreEngine().pipeline.disable()
    result = replace(
        base,
        safety=replace(
            base.safety,
            state=SafetyState.ARMED,
            track_id=1,
            can_start_action=True,
            cancel_required=False,
        ),
        raw_gesture=Gesture.PINCH_INDEX,
        stable_gesture=Gesture.PINCH_INDEX,
    )
    stamp = index * 0.05
    intent = (
        ActionIntent(ActionType(action), ControlMode.POINTER, stamp, 1)
        if action
        else None
    )
    return FrameReport(
        TrackingResult(index, index * 50000000, (), 5.0),
        result,
        intent,
        bool(intent and simulated),
        completed_at=stamp + 0.02,
    )


def test_trial_boundaries_and_csv(evaluation, tmp_path):
    totals = evaluation.Summary("klik", clock=lambda: 0.0)
    totals.observe(sample(1, "MOVE"))
    for keys in [["LEFT_CLICK"], ["RIGHT_CLICK"], ["LEFT_CLICK", "LEFT_CLICK"], []]:
        totals.handle(ord("t"))
        totals.handle(ord("T"))
        for action in keys:
            totals.observe(sample(totals.frames + 1, action))
        totals.handle(ord("N"))
    totals.handle(ord("t"))
    totals.observe(sample(6))
    totals.handle(ord("n"))
    totals.handle(ord("t"))
    path = totals.save("klik", True, tmp_path)
    data = json.loads(path.read_text())
    assert data["successful"] == 1 and data["failed"] == 3 and data["unscored"] == 2
    assert data["actions_outside_trials"] == {"MOVE": 1}
    assert data["duplicates"] == 1 and data["false_activations"] == 1
    with path.with_suffix(".csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert [r["status"] for r in rows] == [
        "PASS",
        "UNEXPECTED_ACTION",
        "DUPLICATE",
        "INCOMPLETE",
        "ACTION_MISMATCH",
        "INCOMPLETE",
    ]
    assert rows[0]["expected_gesture"] == "PINCH_INDEX"
    assert json.loads(rows[0]["actual_gesture"]) == ["PINCH_INDEX"]
    assert float(rows[0]["response_ms"]) == 120.0
    assert json.loads(rows[0]["capture_to_action_ms"])["mean"] == 20.0
    assert rows[1]["response_ms"] == ""
    assert all(
        not any(word in col for word in ("image", "landmark", "face", "pixels"))
        for col in rows[0]
    )


@pytest.mark.parametrize("scenario,action", [("kursor", "MOVE"), ("gulir", "SCROLL")])
def test_continuous_not_duplicate(evaluation, scenario, action):
    totals = evaluation.Summary(scenario, clock=lambda: 0.0)
    totals.handle(ord("t"))
    for i in range(1, 10):
        totals.observe(sample(i, action))
    totals.handle(ord("n"))
    assert totals.rows[0]["status"] == "PASS"
    assert not totals.rows[0]["duplicates"]


def test_no_permission_and_rejection(evaluation, tmp_path):
    totals = evaluation.Summary("klik", "PINCH_MIDDLE")
    totals.handle(ord("t"))
    report = sample(1)
    totals.observe(replace(report, result=CoreEngine().pipeline.disable()))
    totals.handle(ord("n"))
    totals.handle(ord("t"))
    totals.observe(sample(2, "RIGHT_CLICK", False))
    totals.handle(ord("n"))
    assert [r["status"] for r in totals.rows] == ["NOT_ARMED", "DISPATCH_FAILURE"]
    assert not totals.actions
    assert totals.rows[0]["expected_actions"] == ("RIGHT_CLICK",)
    with pytest.raises(ValueError):
        evaluation.Summary("klik", "PEACE")
    with pytest.raises(ValueError):
        totals.save("media", True, tmp_path)


def test_export_interrupted_session(evaluation, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "OUTPUT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["core_evaluation.py", "klik"])

    def broken(camera, model, observe, *, on_key, status, profile=None):
        on_key(ord("t"))
        assert "PINCH_INDEX" in status()
        observe(sample(1))
        raise OSError("Informasi pribadi tidak boleh masuk laporan")

    monkeypatch.setattr(evaluation, "run", broken)
    with pytest.raises(OSError):
        evaluation.main()
    data = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert data["error"] == "OSError" and not data["normal_exit"]
    assert data["unscored"] == 1
    assert len(list(tmp_path.iterdir())) == 2


def test_reject_only_drag_start(evaluation):
    summary = evaluation.Summary("seret", clock=lambda: 0.0)
    summary.handle(ord("t"))
    summary.observe(replace(sample(1, "DRAG_START"), dragging=True))
    summary.handle(ord("n"))
    assert summary.rows[0]["status"] == "ACTION_MISMATCH"


def test_explain_no_actions_without_activation(evaluation):
    totals = evaluation.Summary("kursor", clock=lambda: 0.0)
    totals.handle(ord("T"))
    engine = CoreEngine()
    try:
        report = sample(1)
        totals.observe(
            replace(report, result=engine.pipeline.disable(), mapping_status="DISABLED")
        )
        engine.interrupt("HOTKEY_ERROR")
        engine.emergency()
        for i in range(2, 9):
            totals.observe(
                replace(
                    sample(i),
                    result=engine.pipeline.emergency_stop(),
                    stop_reason="HOTKEY_ERROR",
                    mapping_status="EMERGENCY_STOP",
                )
            )
        totals.handle(ord("N"))
        attempt = totals.rows[0]
        assert attempt["status"] == "EMERGENCY_STOP"
        assert attempt["emergency_reasons"] == {"HOTKEY_ERROR": 1}
        assert attempt["mapping_frames"] == {"DISABLED": 1, "EMERGENCY_STOP": 7}
        assert not attempt["activated"] and not attempt["actions"]
        assert attempt["response_ms"] is None
    finally:
        engine.pause()


@pytest.mark.parametrize(
    "scenario,source", [("kamera", "CAMERA_ERROR"), ("kursor", "TRACKING_ERROR")]
)
def test_capture_failure_without_next_frame(
    evaluation, monkeypatch, tmp_path, scenario, source
):
    monkeypatch.setattr(evaluation, "OUTPUT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["core_evaluation.py", scenario])
    fault = evaluation.CameraError if scenario == "kamera" else evaluation.TrackingError

    def fail(camera, model, observe, *, on_key, status, profile=None):
        on_key(ord("T"))
        on_key(ord("E"))
        observe(sample(1))
        raise fault("Tidak boleh ada informasi perangkat")

    monkeypatch.setattr(evaluation, "run", fail)
    with pytest.raises(fault):
        evaluation.main()
    summary = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert summary["stop_reasons"] == {source: 1}
    assert summary["successful"] == 0 and summary["unscored"] == 1
    with next(tmp_path.glob("*.csv")).open(newline="") as f:
        trial = next(csv.DictReader(f))
    assert trial["error"] == source and json.loads(trial["controls"]) == {"E": 1}
    assert json.loads(trial["stop_reasons"]) == {source: 1}


def test_multiple_actions_by_type_and_camera_intervals(evaluation):
    counts = evaluation.Summary("klik", clock=lambda: 0.0)
    counts.handle(ord("t"))
    counts.observe(sample(1, "LEFT_CLICK"))
    counts.observe(replace(sample(2, "RIGHT_CLICK"), completed_at=0.132))
    counts.observe(replace(sample(3), stop_reason="NO_HAND"))
    counts.handle(ord("n"))
    row = counts.rows[0]
    assert row["action_latency_ms"]["LEFT_CLICK"]["mean"] == 20.0
    assert row["action_latency_ms"]["RIGHT_CLICK"]["mean"] == 32.0
    assert row["capture_to_action_ms"]["p95"] == 32.0
    assert row["stop_events"][0]["gap_ms"] == 50.0
    assert row["stop_events"][0]["offset_ms"] == 100.0
    assert row["stop_events"][0]["frame"] == 3
    assert row["stop_events"][0]["source"] == "NO_HAND"


@pytest.mark.parametrize(
    "reason,ok", [("GLOBAL_HOTKEY", True), ("SPACE", False), ("FRAME_TIMEOUT", False)]
)
def test_emergency_requires_matching_source_and_release(evaluation, reason, ok):
    engine = CoreEngine()
    try:
        totals = evaluation.Summary("darurat", clock=lambda: 0.0)
        totals.handle(ord("t"))
        totals.observe(replace(sample(1, "DRAG_START"), dragging=True))
        totals.observe(
            replace(
                sample(2), result=engine.pipeline.emergency_stop(), stop_reason=reason
            )
        )
        totals.handle(ord("n"))
        assert (totals.rows[0]["status"] == "PASS") == ok
    finally:
        engine.pause()
