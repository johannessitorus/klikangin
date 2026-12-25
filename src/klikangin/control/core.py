"""Jalur pengenalan hingga simulasi dengan waktu tangkap monotonik."""

from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

from klikangin.control.action_mapping import (
    ActionIntent,
    ControlMode,
    GestureActionMapper,
)
from klikangin.control.dispatcher import ActionDispatcher, PracticeBackend
from klikangin.gestures.safety_controller import SafetyState
from klikangin.gestures.safety_pipeline import PipelineResult, SafetyPipeline
from klikangin.vision.camera import CameraFrame
from klikangin.vision.hand_tracker import HandTracker, TrackingResult


@dataclass(frozen=True, slots=True)
class FrameReport:
    tracking: TrackingResult
    result: PipelineResult
    intent: ActionIntent | None
    simulated: bool


class CoreEngine:
    """Satu pemilik pemrosesan frame dengan gerbang stop independen."""

    def __init__(
        self,
        clock: Callable[[], float] = monotonic,
        backend: PracticeBackend | None = None,
    ) -> None:
        self.clock = clock
        self.pipeline = SafetyPipeline(clock=clock)
        self.mapper = GestureActionMapper()
        self.dispatcher = ActionDispatcher(backend, clock)
        self.session = 0

    def pause(self) -> None:
        self.dispatcher.stop()
        self.mapper.reset()
        self.pipeline.disable()

    def enable(self, mode: ControlMode = ControlMode.POINTER) -> None:
        self.pause()
        if self.pipeline.state is not SafetyState.DISABLED:
            raise RuntimeError("Reset darurat diperlukan")
        self.mapper.set_mode(mode)
        self.mapper.update(self.clock(), self.pipeline.disable())
        self.session = self.dispatcher.begin(mode)
        self.pipeline.enable()

    def process(self, frame: CameraFrame, tracker: HandTracker) -> FrameReport:
        session = self.session
        try:
            tracking = tracker.track(frame)
            if (tracking.frame_id, tracking.captured_at_ns) != (
                frame.frame_id,
                frame.captured_at_ns,
            ):
                raise ValueError("Identitas frame berubah")
            now = frame.captured_at_ns / 1_000_000_000
            height, width = frame.image.shape[:2]
            result = self.pipeline.process(
                now, tracking.hands, frame_width=width, frame_height=height
            )
            intent = self.mapper.update(now, result)
            sent = False
            if result.safety.state is SafetyState.EMERGENCY_STOP:
                self.dispatcher.stop()
            elif intent:
                sent = self.dispatcher.dispatch(intent, result, session)
                if not sent:
                    self.pause()
            elif self.dispatcher.mouse.is_dragging and not self.mapper.dragging:
                self.pause()
            return FrameReport(tracking, result, intent, sent)
        except Exception:
            self.pause()
            raise
