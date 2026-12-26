from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite
from time import monotonic

from klikangin.calibration.cursor import preview_point
from klikangin.calibration.model import CalibrationProfile
from klikangin.gestures.active_hand_selector import (
    ActiveHandConfig,
    ActiveHandResult,
    ActiveHandSelector,
    SelectionStatus,
)
from klikangin.gestures.dynamic_recognizer import (
    DynamicGestureRecognizer,
    MotionEvent,
)
from klikangin.gestures.pinch_hysteresis import (
    PinchEvent,
    PinchHysteresis,
)
from klikangin.gestures.safety_controller import (
    SafetyController,
    SafetyDecision,
    SafetyState,
)
from klikangin.gestures.stabilizer import GestureStabilizer
from klikangin.gestures.static_recognizer import (
    Gesture,
    StaticGestureRecognizer,
)
from klikangin.gestures.watchdog import (
    SafetyWatchdog,
    WatchdogConfig,
    WatchdogSnapshot,
    WatchdogStatus,
)
from klikangin.vision.hand_features import (
    FeatureError,
    extract_hand_features,
)
from klikangin.vision.hand_tracker import HandObservation


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Hasil pemrosesan gesture dan keputusan keamanan."""

    selection_status: SelectionStatus
    raw_gesture: Gesture
    stable_gesture: Gesture
    safety: SafetyDecision
    watchdog: WatchdogSnapshot
    pinch_event: PinchEvent
    pinch_pressed: bool
    motion_event: MotionEvent | None
    thumb_index_distance: float | None
    pinch_distances: tuple[float, float, float, float] | None = None
    index_tip: tuple[float, float] | None = None
    palm_position: tuple[float, float] | None = None


class SafetyPipeline:
    """Mengintegrasikan seluruh komponen keamanan gesture."""

    def __init__(
        self,
        *,
        preferred_hand: str | None = None,
        profile: CalibrationProfile | None = None,
        watchdog_config: WatchdogConfig | None = None,
        clock: Callable[[], float] = monotonic,
        on_trip: Callable[[], None] | None = None,
    ) -> None:
        self._clock = clock

        if profile is not None and (
            not isinstance(profile, CalibrationProfile)
            or preferred_hand not in (None, profile.dominant_hand)
        ):
            raise ValueError("Profil dan pilihan tangan tidak sesuai.")
        self._profile = profile
        self._selector = ActiveHandSelector(
            profile.hand_config
            if profile
            else ActiveHandConfig(preferred_hand=preferred_hand)
        )

        self._static = StaticGestureRecognizer()
        self._stabilizer = GestureStabilizer()
        self._pinch = PinchHysteresis()
        self._motion = DynamicGestureRecognizer()
        self._safety = SafetyController()

        self._watchdog = SafetyWatchdog(
            watchdog_config,
            clock=clock,
            on_trip=on_trip,
        )

        self._last_track_id: int | None = None
        self._last_frame_timestamp: float | None = None

    @property
    def state(self) -> SafetyState:
        return self._safety.state

    @property
    def watchdog_status(self) -> WatchdogSnapshot:
        return self._watchdog.snapshot()

    def _result(
        self,
        decision: SafetyDecision,
        *,
        selection_status: SelectionStatus = SelectionStatus.NO_HAND,
        raw_gesture: Gesture = Gesture.UNKNOWN,
        stable_gesture: Gesture = Gesture.UNKNOWN,
        pinch_event: PinchEvent = PinchEvent.NONE,
        motion_event: MotionEvent | None = None,
        distance: float | None = None,
        pinch_distances: tuple[float, float, float, float] | None = None,
        index_tip: tuple[float, float] | None = None,
        palm_position: tuple[float, float] | None = None,
    ) -> PipelineResult:
        return PipelineResult(
            selection_status=selection_status,
            raw_gesture=raw_gesture,
            stable_gesture=stable_gesture,
            safety=decision,
            watchdog=self._watchdog.snapshot(),
            pinch_event=pinch_event,
            pinch_pressed=self._pinch.is_pressed,
            motion_event=motion_event,
            thumb_index_distance=distance,
            pinch_distances=pinch_distances,
            index_tip=index_tip,
            palm_position=palm_position,
        )

    def _reset_tracking(self) -> PinchEvent:
        event = self._pinch.cancel()

        self._selector.reset()
        self._stabilizer.reset()

        self._pinch = PinchHysteresis()
        self._motion = DynamicGestureRecognizer()

        self._last_track_id = None

        return event

    def enable(self) -> PipelineResult:
        """Memulai controller dalam kondisi belum di-arm."""

        pending = self.poll()

        if pending is not None:
            return pending

        if self.state != SafetyState.DISABLED:
            return self._result(self._safety.enable())

        self._reset_tracking()
        self._last_frame_timestamp = None

        if not self._watchdog.start():
            return self.emergency_stop()

        return self._result(self._safety.enable())

    def disable(self) -> PipelineResult:
        """Menonaktifkan controller dan menghentikan watchdog."""

        pending = self.poll()

        if pending is not None:
            self._watchdog.stop()
            return pending

        self._watchdog.stop()

        event = self._reset_tracking()
        self._last_frame_timestamp = None

        return self._result(
            self._safety.disable(),
            pinch_event=event,
        )

    def emergency_stop(self) -> PipelineResult:
        """Menghentikan seluruh izin kontrol secara darurat."""

        self._watchdog.emergency_stop()

        event = self._reset_tracking()
        self._last_frame_timestamp = None

        return self._result(
            self._safety.emergency_stop(),
            pinch_event=event,
        )

    def clear_emergency(self) -> PipelineResult:
        """Mereset emergency stop tanpa mengaktifkan controller."""

        self.poll()

        if self.state != SafetyState.EMERGENCY_STOP:
            return self._result(self._safety.clear_emergency())

        self._watchdog.stop()
        self._watchdog.reset()

        self._reset_tracking()
        self._last_frame_timestamp = None

        return self._result(self._safety.clear_emergency())

    def poll(self) -> PipelineResult | None:
        """Menyinkronkan penghentian watchdog dengan controller."""

        if self.state in (
            SafetyState.DISABLED,
            SafetyState.EMERGENCY_STOP,
        ):
            return None

        snapshot = self._watchdog.check()

        if snapshot.status != WatchdogStatus.MONITORING:
            return self.emergency_stop()

        return None

    def _valid_frame(
        self,
        timestamp: float,
        width: int,
        height: int,
    ) -> bool:
        now = self._clock()

        if not (
            isfinite(timestamp)
            and isfinite(now)
            and 0 <= now - timestamp < self._watchdog.config.timeout
        ):
            return False

        if timestamp < 0:
            return False

        if width <= 0 or height <= 0:
            return False

        return (
            self._last_frame_timestamp is None or timestamp > self._last_frame_timestamp
        )

    def process(
        self,
        timestamp: float,
        hands: tuple[HandObservation, ...],
        *,
        frame_width: int,
        frame_height: int,
    ) -> PipelineResult:
        """Memproses satu frame dan menghasilkan keputusan aman."""

        if self.state == SafetyState.DISABLED:
            return self._result(self._safety.disable())

        if self.state == SafetyState.EMERGENCY_STOP:
            return self._result(self._safety.emergency_stop())

        pending = self.poll()

        if pending is not None:
            return pending

        if not self._valid_frame(
            timestamp,
            frame_width,
            frame_height,
        ):
            event = self._reset_tracking()

            selection = ActiveHandResult(
                status=SelectionStatus.INVALID_TIMESTAMP,
            )

            decision = self._safety.update(
                float("nan"),
                selection,
                Gesture.UNKNOWN,
            )

            return self._result(
                decision,
                selection_status=selection.status,
                pinch_event=event,
            )

        self._last_frame_timestamp = timestamp

        # Profil eksplisit menolak label tangan yang berubah sejak frame pertama.
        if (
            self._profile
            and len(hands) == 1
            and (
                hands[0].handedness != self._profile.dominant_hand
                or not self._selector.config.min_handedness_score
                <= hands[0].handedness_score
                <= 1
            )
        ):
            self._selector.reset()
            selection = ActiveHandResult(status=SelectionStatus.WRONG_HAND)
        else:
            selection = self._selector.update(timestamp, hands)
        palm = selection.palm_position
        if self._profile and palm is not None:
            palm = preview_point(palm, self._profile)

        if selection.track_id != self._last_track_id:
            self._stabilizer.reset()

        self._last_track_id = selection.track_id

        features = None
        raw_gesture = Gesture.UNKNOWN
        distance = None

        if selection.status == SelectionStatus.ACTIVE and selection.hand is not None:
            try:
                features = extract_hand_features(
                    selection.hand,
                    frame_width,
                    frame_height,
                )

                raw_gesture = self._static.recognize(features)

                distance = features.thumb_index_distance

            except FeatureError:
                selection = ActiveHandResult(
                    status=SelectionStatus.INVALID_OBSERVATION,
                )

                self._selector.reset()
                self._stabilizer.reset()
                self._last_track_id = None

        stable_gesture = self._stabilizer.update(
            timestamp,
            raw_gesture,
        )

        decision = self._safety.update(
            timestamp,
            selection,
            stable_gesture,
        )

        pinch_event = PinchEvent.NONE
        motion_event = None

        if decision.state != SafetyState.ARMED:
            pinch_event = self._pinch.cancel()
            self._motion = DynamicGestureRecognizer()

        else:
            if decision.cancel_required:
                pinch_event = self._pinch.cancel()

            else:
                pinch_event = self._pinch.update(
                    timestamp,
                    distance,
                    can_press=(
                        decision.can_start_action
                        and stable_gesture == Gesture.PINCH_INDEX
                    ),
                    tracking_valid=(selection.status == SelectionStatus.ACTIVE),
                )

            position = None

            if (
                decision.can_start_action
                and stable_gesture == Gesture.OPEN_PALM
                and selection.palm_position is not None
                and not self._pinch.is_pressed
                and pinch_event == PinchEvent.NONE
            ):
                x, y = selection.palm_position

                # Menyesuaikan arah dengan preview kamera mirror.
                position = palm if self._profile else (1.0 - x, y)

            motion_event = self._motion.update(
                timestamp,
                position,
                release=(
                    stable_gesture == Gesture.FIST
                    and selection.status == SelectionStatus.ACTIVE
                ),
            )

        # Heartbeat diberikan setelah pemrosesan selesai.
        # Event tidak diteruskan jika watchdog sudah terpicu.
        if not self._watchdog.heartbeat():
            return self.emergency_stop()

        return self._result(
            decision,
            selection_status=selection.status,
            raw_gesture=raw_gesture,
            stable_gesture=stable_gesture,
            pinch_event=pinch_event,
            motion_event=motion_event,
            pinch_distances=(
                features.thumb_index_distance,
                features.thumb_middle_distance,
                features.thumb_ring_distance,
                features.thumb_pinky_distance,
            )
            if features
            else None,
            index_tip=features.index_tip if features else None,
            palm_position=palm if selection.hand is not None else None,
            distance=distance,
        )
