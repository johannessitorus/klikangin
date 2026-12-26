from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from klikangin.calibration.cursor import ProfileMapper
from klikangin.calibration.model import CalibrationProfile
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
    """Jenis aksi dari satu frame tervalidasi."""

    PLAY_PAUSE = "PLAY_PAUSE"
    DRAG_START = "DRAG_START"
    DRAG_MOVE = "DRAG_MOVE"
    DRAG_END = "DRAG_END"
    DRAG_CANCEL = "DRAG_CANCEL"
    LEFT_CLICK = "LEFT_CLICK"
    RIGHT_CLICK = "RIGHT_CLICK"
    DOUBLE_CLICK = "DOUBLE_CLICK"
    MOVE = "MOVE"
    SCROLL = "SCROLL"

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


CLICKS = {
    Gesture.PINCH_INDEX: ActionType.LEFT_CLICK,
    Gesture.PINCH_MIDDLE: ActionType.RIGHT_CLICK,
    Gesture.PINCH_RING: ActionType.DOUBLE_CLICK,
}


class GestureActionMapper:
    """Memetakan gesture aman menjadi instruksi aksi."""

    COOLDOWN = 0.35
    MAX_FRAME_GAP = 0.15

    def __init__(
        self,
        mode: ControlMode = ControlMode.POINTER,
        *,
        profile: CalibrationProfile | None = None,
    ) -> None:
        if not isinstance(mode, ControlMode):
            raise ValueError("Control mode tidak valid.")

        self._profile = profile
        self._mode = mode
        self.reset()

    @property
    def mode(self) -> ControlMode:
        return self._mode

    def reset(self) -> None:
        """Menghapus seluruh sesi pemetaan aksi."""

        self._released_at: float | None = None
        self._fist_since: float | None = None
        self._unlock_since: float | None = None
        self._swipe_locked = False
        self._media_ready = False
        self._last_move_at: float | None = None
        self._ready = False
        self._target: CursorPosition | None = None
        self._finger: Gesture | None = None
        self._pressed_at: float | None = None
        self._drag_origin: CursorPosition | None = None
        config = self._profile.smoothing_config if self._profile else None
        self._drag_filter = CursorSmoother(config)
        self._cursor = ProfileMapper(self._profile) if self._profile else CursorMapper()
        self._smooth = CursorSmoother(config)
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

    @property
    def dragging(self) -> bool:
        return self._drag_origin is not None

    def pointer_status(self, result: PipelineResult) -> str:
        """Alasan pemetaan untuk tampilan. Tidak memulai atau mengubah aksi."""
        if result.safety.state is not SafetyState.ARMED:
            return result.safety.state.value
        if self._track_id is None:
            return "SESSION_NOT_READY"
        if self.mode is not ControlMode.POINTER:
            return "PRESENTATION" if self.mode is ControlMode.PRESENTATION else "MEDIA"
        if self.dragging:
            return "DRAGGING"
        if self._finger:
            if self._released_at is not None:
                return "WAIT_STABLE_RELEASE"
            return "PINCH_HELD" if self._pressed_at is not None else "PINCH_PENDING"
        pose = result.raw_gesture
        if pose in CLICKS:
            return "PINCH_BLOCKED" if self._target else "NEED_MOVE"
        if pose is Gesture.UNKNOWN:
            return "UNKNOWN_POSE"
        if pose is not result.stable_gesture:
            return "STABILIZING"
        if pose is Gesture.POINTING:
            if self._smooth.position is None:
                return "OUTSIDE_FRAME"
            return "CLICK_READY" if self._ready else "NEED_MOVE"
        if pose is Gesture.PEACE:
            return "SCROLL_POSE"
        return "POINT_FIRST"

    def update(self, timestamp: float, result: PipelineResult) -> ActionIntent | None:
        """Pembatalan hanya memerintahkan pelepasan tombol milik sesi."""
        dragging = self.dragging
        track = self._track_id
        intent = self._map(timestamp, result)
        if (
            dragging
            and not self.dragging
            and intent is None
            and type(timestamp) in (float, int)
            and isfinite(timestamp)
            and timestamp >= 0
        ):
            return ActionIntent(ActionType.DRAG_CANCEL, self.mode, timestamp, track)
        return intent

    def _map(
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

        if self.mode is ControlMode.MEDIA and self._media(timestamp, result):
            return ActionIntent(
                ActionType.PLAY_PAUSE, self.mode, timestamp, self._track_id
            )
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
        if self.dragging:
            return self._drag(timestamp, result)
        # Gerakan terakhir memiliki batas waktu tetap. Frame diam tidak menyegarkan izin.
        if self._ready and (
            self._last_move_at is None
            or timestamp - self._last_move_at > self.MAX_FRAME_GAP
        ):
            self._ready = False
        click = self._click(timestamp, result)
        if self._finger or click:
            self._smooth.reset()
            self._scroll.reset()
            return click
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
                self._last_move_at = timestamp
                self._ready = True
                self._target = target
                return ActionIntent(
                    ActionType.MOVE,
                    self.mode,
                    timestamp,
                    result.safety.track_id,
                    target,
                )
            if not target or not previous or target != self._target:
                self._cancel()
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

    def _click(self, now: float, r: PipelineResult) -> ActionIntent | None:
        pose = r.raw_gesture
        distances = r.pinch_distances
        if (
            not distances
            or len(distances) != 4
            or any(
                type(d) not in (int, float) or not isfinite(d) or d < 0
                for d in distances
            )
            or r.safety.cancel_required
            or r.motion_event
            or r.pinch_event is PinchEvent.CANCELLED
        ):
            self._cancel()
            return None
        if (
            self._ready
            and pose is Gesture.POINTING
            and r.stable_gesture is pose
            and r.safety.can_start_action
            and not r.pinch_pressed
            and r.pinch_event is PinchEvent.NONE
            and min(distances) >= 0.35
        ):
            # Pose menunjuk aman yang masih mengarah ke target hasil MOVE.
            # _pointer memeriksa koordinat setelah filter diperbarui.
            return None
        # Zona histeresis menahan kandidat tanpa mengizinkan perintah baru.
        if self._finger and self._pressed_at is not None and self._released_at is None:
            held = list(CLICKS).index(self._finger)
            if (
                0.25 < distances[held] < 0.35
                and min(distances[:held] + distances[held + 1 :]) >= 0.35
                and pose in (Gesture.OPEN_PALM, Gesture.POINTING, self._finger)
            ):
                return None
        if pose is Gesture.OPEN_PALM and min(distances) >= 0.35 and not r.pinch_pressed:
            if self._released_at is None:
                self._released_at = now
            duration = (
                self._released_at - self._pressed_at
                if self._pressed_at is not None
                else 0
            )
            if r.stable_gesture is Gesture.UNKNOWN:
                return None
            finger, start = self._finger, self._pressed_at
            self._cancel()
            if self._neutral_release(r):
                self._ready = False
                if finger and start is not None and 0.12 <= duration < 0.55:
                    return ActionIntent(
                        CLICKS[finger], self.mode, now, r.safety.track_id, self._target
                    )
            return None
        if (
            self._released_at is not None
            or pose not in CLICKS
            or not isinstance(pose, Gesture)
            or (self._finger and self._finger is not pose)
        ):
            self._cancel()
            return None
        index = list(CLICKS).index(pose)
        if (
            min(distances[:index] + distances[index + 1 :]) < 0.35
            or distances[index] > 0.25
        ):
            self._cancel()
            return None
        if self._ready and self._target:
            self._finger = pose
            self._ready = False
        if self._finger and r.stable_gesture is pose and r.safety.can_start_action:
            if index == 0 and not r.pinch_pressed:
                self._cancel()
            elif self._pressed_at is None:
                self._pressed_at = now
            elif index == 0 and now - self._pressed_at >= 0.55:
                self._drag_origin = self._cursor.map(r.index_tip)
                if self._drag_origin is None:
                    self._cancel()
                    return None
                self._drag_filter.reset()
                self._drag_filter.update(now, self._target)
                return ActionIntent(
                    ActionType.DRAG_START,
                    self.mode,
                    now,
                    r.safety.track_id,
                    self._target,
                )
        return None

    def _neutral_release(self, r: PipelineResult) -> bool:
        return (
            r.safety.can_start_action
            and r.stable_gesture is Gesture.OPEN_PALM
            and r.pinch_event in (PinchEvent.NONE, PinchEvent.RELEASED)
        )

    def _cancel(self) -> None:
        self._released_at = None
        self._finger = None
        self._pressed_at = None
        self._ready = False

    def _drag(self, now: float, r: PipelineResult) -> ActionIntent | None:
        if (
            (
                self._neutral_release(r)
                or (
                    r.pinch_event is PinchEvent.RELEASED
                    and r.stable_gesture is Gesture.UNKNOWN
                )
            )
            and r.raw_gesture is Gesture.OPEN_PALM
            and not r.pinch_pressed
            and not r.safety.cancel_required
            and r.pinch_distances
            and min(r.pinch_distances) >= 0.35
        ):
            self._drag_origin = None
            self._target = None
            self._cancel()
            return ActionIntent(ActionType.DRAG_END, self.mode, now, r.safety.track_id)
        point = self._cursor.map(r.index_tip)
        if (
            not point
            or not r.safety.can_start_action
            or r.safety.cancel_required
            or r.raw_gesture is not Gesture.PINCH_INDEX
            or r.stable_gesture is not Gesture.PINCH_INDEX
            or not r.pinch_pressed
            or r.pinch_event is not PinchEvent.NONE
            or r.motion_event
            or not r.pinch_distances
            or len(r.pinch_distances) != 4
            or any(
                type(d) not in (int, float) or not isfinite(d)
                for d in r.pinch_distances
            )
            or min(r.pinch_distances[1:]) < 0.35
            or not 0 <= r.pinch_distances[0] < 0.35
        ):
            self.reset()
            return None

        def bound(value: float) -> float:
            return max(0.0, min(1.0, value))

        desired = CursorPosition(
            bound(self._target.x + point.x - self._drag_origin.x),
            bound(self._target.y + point.y - self._drag_origin.y),
        )
        previous = self._drag_filter.position
        target = self._drag_filter.update(now, desired)
        if target and target != previous:
            return ActionIntent(
                ActionType.DRAG_MOVE, self.mode, now, r.safety.track_id, target
            )
        return None

    def _media(self, now: float, r: PipelineResult) -> bool:
        if r.motion_event:
            self._swipe_locked = True
        if self._swipe_locked:
            self._media_ready = False
            self._fist_since = None
            if r.raw_gesture is Gesture.FIST and r.stable_gesture is Gesture.FIST:
                if self._unlock_since is None:
                    self._unlock_since = now
                elif now - self._unlock_since >= 0.15:
                    self._swipe_locked = False
                    self._unlock_since = None
            else:
                self._unlock_since = None
            return False
        # Kepalan pertama sesudah swipe hanya membuka pengunci gerak.
        if r.motion_event or r.pinch_pressed or r.pinch_event is not PinchEvent.NONE:
            self._media_ready = False
            self._fist_since = None
            return False
        if r.raw_gesture is Gesture.FIST:
            if (
                self._media_ready
                and r.stable_gesture is Gesture.FIST
                and r.safety.cancel_required
                and not r.safety.can_start_action
            ):
                if self._fist_since is None:
                    self._fist_since = now
            elif r.stable_gesture is not Gesture.UNKNOWN:
                self._media_ready = False
                self._fist_since = None
            return False
        if r.raw_gesture is Gesture.OPEN_PALM:
            if r.stable_gesture is Gesture.UNKNOWN:
                return False
            if (
                self._neutral_pose(r)
                and r.safety.can_start_action
                and not r.safety.cancel_required
            ):
                start = self._fist_since
                self._fist_since = None
                self._media_ready = True
                if (
                    start is not None
                    and 0.65 <= now - start <= 2
                    and (
                        self._last_action_at is None
                        or now - self._last_action_at >= self.COOLDOWN
                    )
                ):
                    self._last_action_at = now
                    return True
                return False
        self._media_ready = False
        self._fist_since = None
        return False
