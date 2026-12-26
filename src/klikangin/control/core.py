"""Jalur pengenalan hingga simulasi dengan waktu tangkap monotonik."""

from collections.abc import Callable
from dataclasses import dataclass
from threading import Event
from time import monotonic

from klikangin.calibration.model import CalibrationProfile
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
    stop_reason: str | None = None
    completed_at: float | None = None
    mode: ControlMode = ControlMode.POINTER
    frame_gap_ms: float | None = None
    dragging: bool = False
    release_pending: bool = False
    mapping_status: str = "UNAVAILABLE"


class CoreEngine:
    """Satu pemilik pemrosesan frame dengan gerbang stop independen."""

    def __init__(
        self,
        clock: Callable[[], float] = monotonic,
        backend: PracticeBackend | None = None,
        *,
        profile: CalibrationProfile | None = None,
    ) -> None:
        self.clock = clock
        self.halted = Event()
        self.stop_reason: str | None = None
        self._profile = profile
        self.pipeline = SafetyPipeline(
            clock=clock, on_trip=self.interrupt, profile=profile
        )
        self.mapper = GestureActionMapper(profile=profile)
        self.dispatcher = ActionDispatcher(backend, clock)
        self.session = 0
        self._previous: float | None = None
        self._armed = False

    @property
    def profile(self) -> CalibrationProfile | None:
        return self._profile

    def apply_profile(self, profile: CalibrationProfile | None) -> None:
        """Ganti konfigurasi pada thread frame tanpa mempertahankan izin atau riwayat."""
        self.pause()
        if (
            self.halted.is_set()
            or self.dispatcher.fault
            or self.pipeline.state is not SafetyState.DISABLED
        ):
            raise RuntimeError("Pulihkan sesi sebelum mengganti kalibrasi.")
        pipeline = SafetyPipeline(
            clock=self.clock, on_trip=self.interrupt, profile=profile
        )
        mapper = GestureActionMapper(self.mapper.mode, profile=profile)
        self._profile = profile
        self.pipeline = pipeline
        self.mapper = mapper
        self.session = self.dispatcher.generation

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

    def interrupt(self, reason: str = "EXTERNAL_STOP") -> None:
        """Jalur thread lain tidak mengubah pengenal yang sedang memproses frame."""
        if not self.halted.is_set():
            self.stop_reason = reason
        self.halted.set()
        self.dispatcher.stop()

    def emergency(self) -> None:
        self.interrupt("SPACE")
        self.mapper.reset()
        self._armed = False
        self.pipeline.emergency_stop()

    def recover(self) -> bool:
        self.pause()
        if not self.dispatcher.recover():
            return False
        self.pipeline.clear_emergency()
        self.stop_reason = None
        self.halted.clear()
        return self.pipeline.state is SafetyState.DISABLED

    def _report(
        self,
        tracking: TrackingResult,
        result: PipelineResult,
        intent: ActionIntent | None,
        sent: bool,
        reason: str | None,
        gap: float | None,
    ) -> FrameReport:
        completed = self.clock()
        dispatcher = self.dispatcher
        return FrameReport(
            tracking,
            result,
            intent,
            sent,
            stop_reason=reason or self.stop_reason,
            completed_at=completed,
            mode=self.mapper.mode,
            frame_gap_ms=gap * 1000 if gap is not None else None,
            dragging=dispatcher.mouse.is_dragging,
            release_pending=bool(
                dispatcher.mouse.pending_release or dispatcher.keyboard.pending_release
            ),
            mapping_status=reason or self.mapper.pointer_status(result),
        )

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
            reason = None
            gap = now - self._previous if self._previous is not None else None
            if (
                self._armed
                and self._previous is not None
                and (
                    now - self._previous > self.mapper.MAX_FRAME_GAP
                    or self.clock() - now >= 0.15
                )
            ):
                reason = (
                    "FRAME_GAP" if gap > self.mapper.MAX_FRAME_GAP else "STALE_FRAME"
                )
                self.pause()
            self._previous = now
            height, width = frame.image.shape[:2]
            result = self.pipeline.process(
                now, tracking.hands, frame_width=width, frame_height=height
            )
            if result.safety.state is SafetyState.EMERGENCY_STOP:
                trip = result.watchdog.reason
                reason = (
                    trip.value
                    if trip and trip.value != "MANUAL_STOP"
                    else self.stop_reason or "MANUAL_STOP"
                )
            if self._armed and result.safety.state is not SafetyState.ARMED:
                self.pause()
                if not reason:
                    reason = (
                        result.selection_status.value
                        if result.selection_status.value != "ACTIVE"
                        else "SAFETY_DISARMED"
                    )
                return self._report(tracking, result, None, False, reason, gap)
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
                    reason = (
                        "INPUT_FAULT" if self.dispatcher.fault else "DISPATCH_REJECTED"
                    )
                    self.pause()
            elif self.dispatcher.mouse.is_dragging and not self.mapper.dragging:
                self.pause()
                reason = "DRAG_ABORTED"
            return self._report(tracking, result, intent, sent, reason, gap)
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
        self._check_camera()
        try:
            self.camera.open()
            self.tracker.open()
            self.running = True
        except BaseException:
            self._close_devices()
            raise

    def _check_camera(self) -> None:
        profile = self.engine.profile
        if profile and self.camera.config.index != profile.camera_id:
            raise ValueError("Ganti perangkat dan buka sesi kamera sesuai profil.")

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
            self._check_camera()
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
