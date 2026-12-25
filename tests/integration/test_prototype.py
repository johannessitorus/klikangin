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
