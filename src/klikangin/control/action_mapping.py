from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from klikangin.control.cursor_mapping import CursorMapper, CursorPosition
from klikangin.control.cursor_smoothing import CursorSmoother
from klikangin.control.scroll_controller import ScrollController
from klikangin.gestures.active_hand_selector import (
    SelectionStatus,
)
from klikangin.gestures.dynamic_recognizer import (
    DynamicGesture,
)
from klikangin.gestures.pinch_hysteresis import (
    PinchEvent,
)
from klikangin.gestures.safety_controller import (
    SafetyState,
)
from klikangin.gestures.safety_pipeline import (
    PipelineResult,
)
from klikangin.gestures.static_recognizer import (
    Gesture,
)
from klikangin.gestures.watchdog import WatchdogStatus


class ControlMode(StrEnum):
    """Mode kontrol KlikAngin."""

    POINTER = "POINTER"
    PRESENTATION = "PRESENTATION"
    MEDIA = "MEDIA"


class ActionType(StrEnum):
    MOVE = "MOVE"
    SCROLL = "SCROLL"
    """Jenis aksi yang dapat dihasilkan gesture."""

    NEXT_SLIDE = "NEXT_SLIDE"
    PREVIOUS_SLIDE = "PREVIOUS_SLIDE"

    NEXT_TRACK = "NEXT_TRACK"
    PREVIOUS_TRACK = "PREVIOUS_TRACK"
    VOLUME_UP = "VOLUME_UP"
    VOLUME_DOWN = "VOLUME_DOWN"


@dataclass(frozen=True, slots=True)
class ActionIntent:
    """Instruksi aksi sebelum diteruskan ke Windows."""

    action: ActionType
    mode: ControlMode
    timestamp: float
    track_id: int
    target: CursorPosition | None = None
    notches: int = 0


SWIPE_ACTIONS = {
    ControlMode.PRESENTATION: {
        DynamicGesture.SWIPE_RIGHT: ActionType.NEXT_SLIDE,
        DynamicGesture.SWIPE_LEFT: ActionType.PREVIOUS_SLIDE,
    },
    ControlMode.MEDIA: {
        DynamicGesture.SWIPE_RIGHT: ActionType.NEXT_TRACK,
        DynamicGesture.SWIPE_LEFT: ActionType.PREVIOUS_TRACK,
        DynamicGesture.SWIPE_UP: ActionType.VOLUME_UP,
        DynamicGesture.SWIPE_DOWN: ActionType.VOLUME_DOWN,
    },
}


class GestureActionMapper:
    """Memetakan gesture aman menjadi instruksi aksi."""

    COOLDOWN = 0.35
    MAX_FRAME_GAP = 0.15

    def __init__(
        self,
        mode: ControlMode = ControlMode.POINTER,
    ) -> None:
        if not isinstance(mode, ControlMode):
            raise ValueError("Control mode tidak valid.")

        self._mode = mode
        self.reset()

    @property
    def mode(self) -> ControlMode:
        return self._mode

    def reset(self) -> None:
        """Menghapus seluruh sesi pemetaan aksi."""

        self._cursor = CursorMapper()
        self._smooth = CursorSmoother()
        self._scroll = ScrollController()
        self._track_id: int | None = None
        self._last_timestamp: float | None = None
        self._last_action_at: float | None = None

        self._saw_disabled = False

    def set_mode(self, mode: ControlMode) -> None:
        """Mengganti mode dan membatalkan sesi sebelumnya."""

        if not isinstance(mode, ControlMode):
            raise ValueError("Control mode tidak valid.")

        if mode != self._mode:
            self._mode = mode
            self.reset()

    @staticmethod
    def _valid_tracking(result: PipelineResult) -> bool:
        return (
            result.selection_status is SelectionStatus.ACTIVE
            and result.watchdog.status is WatchdogStatus.MONITORING
            and type(result.safety.track_id) is int
            and result.safety.track_id > 0
        )

    @staticmethod
    def _neutral_pose(result: PipelineResult) -> bool:
        return (
            result.raw_gesture is Gesture.OPEN_PALM
            and result.stable_gesture is Gesture.OPEN_PALM
            and not result.pinch_pressed
            and result.pinch_event is PinchEvent.NONE
        )

    def update(
        self,
        timestamp: float,
        result: PipelineResult,
    ) -> ActionIntent | None:
        """Menghasilkan maksimal satu aksi untuk setiap frame."""

        if (
            not isinstance(timestamp, (int, float))
            or isinstance(timestamp, bool)
            or not isfinite(timestamp)
            or timestamp < 0
        ):
            self.reset()
            return None

        previous_timestamp = self._last_timestamp

        if previous_timestamp is not None:
            gap = timestamp - previous_timestamp

            if gap <= 0:
                self.reset()
                return None

            if self._track_id is not None and gap > self.MAX_FRAME_GAP:
                self.reset()
                return None

        self._last_timestamp = timestamp

        safety = result.safety

        # Controller harus benar-benar dinonaktifkan
        # sebelum sesi baru dapat dimulai.
        if safety.state is SafetyState.DISABLED:
            self.reset()
            self._last_timestamp = timestamp

            self._saw_disabled = result.watchdog.status is WatchdogStatus.STOPPED

            return None

        if safety.state is SafetyState.EMERGENCY_STOP:
            self.reset()
            return None

        if safety.state is not SafetyState.ARMED:
            if self._track_id is not None:
                self.reset()

            return None

        if not self._valid_tracking(result):
            self.reset()
            return None

        # Menunggu aktivasi baru setelah mode berubah.
        if self._track_id is None:
            if (
                self._saw_disabled
                and not safety.can_start_action
                and not safety.cancel_required
                and self._neutral_pose(result)
                and result.motion_event is None
            ):
                self._track_id = safety.track_id
                self._saw_disabled = False

            # Frame aktivasi tidak menghasilkan aksi.
            return None

        if safety.track_id != self._track_id:
            self.reset()
            return None

        if self.mode is ControlMode.POINTER:
            return self._pointer(timestamp, result)

        # Gesture ambigu atau dibatalkan tidak menghasilkan aksi.
        if (
            not safety.can_start_action
            or safety.cancel_required
            or not self._neutral_pose(result)
        ):
            return None

        motion = result.motion_event

        if motion is None:
            return None

        # Event harus berasal dari frame saat ini.
        if (
            type(motion.timestamp) not in (float, int)
            or not isfinite(motion.timestamp)
            or motion.timestamp != timestamp
            or not isinstance(motion.gesture, DynamicGesture)
        ):
            return None

        action = SWIPE_ACTIONS.get(
            self._mode,
            {},
        ).get(motion.gesture)

        if action is None:
            return None

        if (
            self._last_action_at is not None
            and timestamp - self._last_action_at < self.COOLDOWN
        ):
            return None

        self._last_action_at = timestamp

        return ActionIntent(
            action=action,
            mode=self._mode,
            timestamp=timestamp,
            track_id=self._track_id,
        )

    def _pointer(self, timestamp: float, result: PipelineResult) -> ActionIntent | None:
        pose = result.raw_gesture
        safe = (
            result.safety.can_start_action
            and not result.safety.cancel_required
            and pose is result.stable_gesture
            and not result.pinch_pressed
            and result.pinch_event is PinchEvent.NONE
            and result.motion_event is None
        )
        if safe and pose is Gesture.POINTING:
            self._scroll.reset()
            previous = self._smooth.position
            target = self._smooth.update(timestamp, self._cursor.map(result.index_tip))
            if previous and target and target != previous:
                return ActionIntent(
                    ActionType.MOVE,
                    self.mode,
                    timestamp,
                    result.safety.track_id,
                    target,
                )
            return None
        self._smooth.reset()
        if safe and pose is Gesture.PEACE:
            event = self._scroll.update(timestamp, result.palm_position, active=True)
            if event:
                return ActionIntent(
                    ActionType.SCROLL,
                    self.mode,
                    timestamp,
                    result.safety.track_id,
                    notches=event.notches,
                )
        else:
            self._scroll.reset()
        return None
