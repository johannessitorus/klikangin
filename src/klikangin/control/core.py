"""Jalur pengenalan hingga simulasi dengan waktu tangkap monotonik."""

from collections.abc import Callable
from dataclasses import dataclass
from threading import Event
from time import monotonic

from klikangin.control.action_mapping import (
    ActionIntent,
    ControlMode,
    GestureActionMapper,
)
from klikangin.control.dispatcher import ActionDispatcher, PracticeBackend
from klikangin.gestures.safety_controller import SafetyState
from klikangin.gestures.safety_pipeline import PipelineResult, SafetyPipeline
from klikangin.vision.camera import Camera, CameraFrame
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
        self.halted = Event()
        self.pipeline = SafetyPipeline(clock=clock, on_trip=self.interrupt)
        self.mapper = GestureActionMapper()
        self.dispatcher = ActionDispatcher(backend, clock)
        self.session = 0
        self._previous: float | None = None
        self._armed = False

    def pause(self) -> None:
        self.dispatcher.stop()
        self._armed = False
        self._previous = None
        self.mapper.reset()
        self.pipeline.disable()

    def enable(self, mode: ControlMode = ControlMode.POINTER) -> None:
        self.pause()
        if self.halted.is_set() or self.pipeline.state is not SafetyState.DISABLED:
            raise RuntimeError("Reset darurat diperlukan")
        self.mapper.set_mode(mode)
        self.mapper.update(self.clock(), self.pipeline.disable())
        self.session = self.dispatcher.begin(mode)
        self.pipeline.enable()

    def interrupt(self) -> None:
        """Jalur thread lain tidak mengubah pengenal yang sedang memproses frame."""
        self.halted.set()
        self.dispatcher.stop()

    def emergency(self) -> None:
        self.interrupt()
        self.mapper.reset()
        self._armed = False
        self.pipeline.emergency_stop()

    def recover(self) -> bool:
        self.pause()
        if not self.dispatcher.recover():
            return False
        self.pipeline.clear_emergency()
        self.halted.clear()
        return self.pipeline.state is SafetyState.DISABLED

    def process(self, frame: CameraFrame, tracker: HandTracker) -> FrameReport:
        if self.halted.is_set():
            self.emergency()
        session = self.session
        try:
            tracking = tracker.track(frame)
            if (tracking.frame_id, tracking.captured_at_ns) != (
                frame.frame_id,
                frame.captured_at_ns,
            ):
                raise ValueError("Identitas frame berubah")
            if self.halted.is_set():
                self.emergency()
            now = frame.captured_at_ns / 1_000_000_000
            if (
                self._armed
                and self._previous is not None
                and (
                    now - self._previous > self.mapper.MAX_FRAME_GAP
                    or self.clock() - now >= 0.15
                )
            ):
                self.pause()
            self._previous = now
            height, width = frame.image.shape[:2]
            result = self.pipeline.process(
                now, tracking.hands, frame_width=width, frame_height=height
            )
            if self._armed and result.safety.state is not SafetyState.ARMED:
                self.pause()
                return FrameReport(tracking, result, None, False)
            self._armed = result.safety.state is SafetyState.ARMED
            intent = self.mapper.update(now, result)
            sent = False
            if (
                self.halted.is_set()
                or result.safety.state is SafetyState.EMERGENCY_STOP
            ):
                intent = None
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


class SessionSupervisor:
    """Pemilik kamera dan model. Setiap pembukaan dimulai tanpa izin aksi."""

    def __init__(
        self, camera: Camera, tracker: HandTracker, engine: CoreEngine | None = None
    ) -> None:
        self.camera = camera
        self.tracker = tracker
        self.engine = engine or CoreEngine()
        self.running = False

    def start(self) -> None:
        if self.running:
            raise RuntimeError("Sesi sudah berjalan")
        self.engine.pause()
        try:
            self.camera.open()
            self.tracker.open()
            self.running = True
        except BaseException:
            self._close_devices()
            raise

    def _close_devices(self) -> None:
        try:
            self.tracker.close()
        finally:
            self.camera.close()

    def stop(self) -> None:
        try:
            self.engine.pause()
        finally:
            if self.running:
                self.running = False
                self._close_devices()

    def step(self) -> tuple[CameraFrame, FrameReport]:
        if not self.running:
            raise RuntimeError("Kamera belum dibuka")
        try:
            frame = self.camera.read()
            return frame, self.engine.process(frame, self.tracker)
        except BaseException:
            self.stop()
            raise

    def __enter__(self) -> "SessionSupervisor":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()
