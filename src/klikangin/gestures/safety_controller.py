from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from klikangin.gestures.active_hand_selector import (
    ActiveHandResult,
    SelectionStatus,
)
from klikangin.gestures.static_recognizer import Gesture


class SafetyState(StrEnum):
    """Status keamanan controller."""

    DISABLED = "DISABLED"
    WAITING_FOR_HAND = "WAITING_FOR_HAND"
    WAITING_FOR_ARM = "WAITING_FOR_ARM"
    ARMING = "ARMING"
    WAITING_FOR_RELEASE = "WAITING_FOR_RELEASE"
    ARMED = "ARMED"
    EMERGENCY_STOP = "EMERGENCY_STOP"


@dataclass(frozen=True, slots=True)
class SafetyConfig:
    """Konfigurasi aktivasi dan keamanan controller."""

    arm_duration: float = 0.30
    release_timeout: float = 2.0
    max_gap: float = 0.15
    unknown_timeout: float = 0.20

    def __post_init__(self) -> None:
        values = (
            self.arm_duration,
            self.release_timeout,
            self.max_gap,
            self.unknown_timeout,
        )

        if any(not isfinite(value) or value <= 0 for value in values):
            raise ValueError("Konfigurasi safety controller tidak valid.")


@dataclass(frozen=True, slots=True)
class SafetyDecision:
    """Keputusan keamanan untuk frame terbaru."""

    state: SafetyState
    track_id: int | None
    can_start_action: bool
    cancel_required: bool


class SafetyController:
    """Mengatur izin kontrol berdasarkan tracking dan gesture."""

    def __init__(
        self,
        config: SafetyConfig | None = None,
    ) -> None:
        self.config = config or SafetyConfig()

        self._state = SafetyState.DISABLED
        self._track_id: int | None = None
        self._last_timestamp: float | None = None
        self._arm_started_at: float | None = None
        self._release_started_at: float | None = None
        self._unknown_since: float | None = None

    @property
    def state(self) -> SafetyState:
        return self._state

    @property
    def is_armed(self) -> bool:
        return self._state == SafetyState.ARMED

    def _clear_session(self) -> None:
        self._track_id = None
        self._arm_started_at = None
        self._release_started_at = None
        self._unknown_since = None

    def _decision(
        self,
        *,
        can_start_action: bool = False,
        cancel_required: bool | None = None,
    ) -> SafetyDecision:
        if cancel_required is None:
            cancel_required = not self.is_armed

        return SafetyDecision(
            state=self._state,
            track_id=self._track_id,
            can_start_action=can_start_action,
            cancel_required=cancel_required,
        )

    def enable(self) -> SafetyDecision:
        """Mengaktifkan controller tanpa langsung mengizinkan aksi."""

        if self._state == SafetyState.DISABLED:
            self._clear_session()
            self._last_timestamp = None
            self._state = SafetyState.WAITING_FOR_HAND

        return self._decision()

    def disable(self) -> SafetyDecision:
        """Menonaktifkan controller."""

        self._clear_session()
        self._last_timestamp = None

        if self._state != SafetyState.EMERGENCY_STOP:
            self._state = SafetyState.DISABLED

        return self._decision()

    def emergency_stop(self) -> SafetyDecision:
        """Menghentikan controller secara darurat."""

        self._clear_session()
        self._last_timestamp = None
        self._state = SafetyState.EMERGENCY_STOP

        return self._decision()

    def clear_emergency(self) -> SafetyDecision:
        """Mereset emergency stop tanpa mengaktifkan controller."""

        if self._state == SafetyState.EMERGENCY_STOP:
            self._clear_session()
            self._last_timestamp = None
            self._state = SafetyState.DISABLED

        return self._decision()

    def _suspend(self) -> SafetyDecision:
        """Mencabut izin kontrol dan menghapus sesi aktif."""

        self._clear_session()
        self._state = SafetyState.WAITING_FOR_HAND

        return self._decision()

    def _reset_arming(self) -> None:
        self._arm_started_at = None
        self._release_started_at = None
        self._state = SafetyState.WAITING_FOR_ARM

    @staticmethod
    def _valid_selection(
        selection: ActiveHandResult,
    ) -> bool:
        return (
            selection.status == SelectionStatus.ACTIVE
            and selection.hand is not None
            and selection.palm_position is not None
            and type(selection.track_id) is int
            and selection.track_id > 0
        )

    def update(
        self,
        timestamp: float,
        selection: ActiveHandResult,
        stable_gesture: Gesture | None,
    ) -> SafetyDecision:
        """Memperbarui status keamanan berdasarkan frame terbaru."""

        if self._state in (
            SafetyState.DISABLED,
            SafetyState.EMERGENCY_STOP,
        ):
            return self._decision()

        if not isfinite(timestamp) or timestamp < 0:
            return self._suspend()

        previous_timestamp = self._last_timestamp

        if previous_timestamp is not None and timestamp <= previous_timestamp:
            return self._suspend()

        self._last_timestamp = timestamp

        if (
            previous_timestamp is not None
            and timestamp - previous_timestamp > self.config.max_gap
        ):
            return self._suspend()

        if not self._valid_selection(selection):
            return self._suspend()

        if selection.track_id != self._track_id:
            self._clear_session()
            self._track_id = selection.track_id
            self._state = SafetyState.WAITING_FOR_ARM

        gesture = (
            stable_gesture if isinstance(stable_gesture, Gesture) else Gesture.UNKNOWN
        )

        if self._state == SafetyState.WAITING_FOR_ARM:
            if gesture == Gesture.FIST:
                self._arm_started_at = timestamp
                self._state = SafetyState.ARMING

            return self._decision()

        if self._state == SafetyState.ARMING:
            if gesture != Gesture.FIST:
                self._reset_arming()
                return self._decision()

            if (
                self._arm_started_at is not None
                and timestamp - self._arm_started_at >= self.config.arm_duration
            ):
                self._state = SafetyState.WAITING_FOR_RELEASE
                self._release_started_at = timestamp

            return self._decision()

        if self._state == SafetyState.WAITING_FOR_RELEASE:
            if (
                self._release_started_at is None
                or timestamp - self._release_started_at >= self.config.release_timeout
            ):
                self._reset_arming()
                return self._decision()

            if gesture == Gesture.OPEN_PALM:
                self._state = SafetyState.ARMED
                self._arm_started_at = None
                self._release_started_at = None

                # Frame aktivasi belum diperbolehkan menjalankan aksi.
                return self._decision()

            if gesture not in (
                Gesture.FIST,
                Gesture.UNKNOWN,
            ):
                self._reset_arming()

            return self._decision()

        if self._state == SafetyState.ARMED:
            if gesture == Gesture.UNKNOWN:
                if self._unknown_since is None:
                    self._unknown_since = timestamp

                elif timestamp - self._unknown_since >= self.config.unknown_timeout:
                    return self._suspend()

                return self._decision(
                    can_start_action=False,
                    cancel_required=False,
                )

            self._unknown_since = None

            if gesture == Gesture.FIST:
                return self._decision(
                    can_start_action=False,
                    cancel_required=True,
                )

            return self._decision(
                can_start_action=True,
                cancel_required=False,
            )

        return self._suspend()
