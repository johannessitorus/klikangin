from dataclasses import dataclass
from enum import StrEnum
from math import isfinite


class PinchEvent(StrEnum):
    """Event perubahan status pinch."""

    NONE = "NONE"
    PRESSED = "PRESSED"
    RELEASED = "RELEASED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True, slots=True)
class PinchConfig:
    """Konfigurasi threshold pinch."""

    activation_threshold: float = 0.25
    release_threshold: float = 0.35
    max_gap: float = 0.15

    def __post_init__(self) -> None:
        if not (
            isfinite(self.activation_threshold)
            and isfinite(self.release_threshold)
            and 0 < self.activation_threshold < self.release_threshold
        ):
            raise ValueError("Threshold pinch tidak valid.")

        if not isfinite(self.max_gap) or self.max_gap <= 0:
            raise ValueError("Jeda maksimum frame tidak valid.")


class PinchHysteresis:
    """Mengelola aktivasi, penahanan, dan pelepasan pinch."""

    def __init__(
        self,
        config: PinchConfig | None = None,
    ) -> None:
        self.config = config or PinchConfig()

        self._pressed = False
        self._armed = False

        self._last_timestamp: float | None = None

    @property
    def is_pressed(self) -> bool:
        return self._pressed

    @property
    def is_armed(self) -> bool:
        return self._armed

    def cancel(self) -> PinchEvent:
        """Membatalkan pinch dan menonaktifkan aktivasi."""

        was_pressed = self._pressed

        self._pressed = False
        self._armed = False

        if was_pressed:
            return PinchEvent.CANCELLED

        return PinchEvent.NONE

    def update(
        self,
        timestamp: float,
        distance: float | None,
        *,
        can_press: bool,
        tracking_valid: bool = True,
    ) -> PinchEvent:
        """Memperbarui status pinch berdasarkan observasi terbaru."""

        if not isfinite(timestamp) or timestamp < 0:
            return self.cancel()

        if self._last_timestamp is not None:
            gap = timestamp - self._last_timestamp

            if gap <= 0:
                return self.cancel()

            if gap > self.config.max_gap:
                self._last_timestamp = timestamp
                return self.cancel()

        self._last_timestamp = timestamp

        if (
            not tracking_valid
            or distance is None
            or not isfinite(distance)
            or distance < 0
        ):
            return self.cancel()

        if self._pressed:
            if distance >= self.config.release_threshold:
                self._pressed = False
                self._armed = True

                return PinchEvent.RELEASED

            return PinchEvent.NONE

        if distance >= self.config.release_threshold:
            self._armed = True

            return PinchEvent.NONE

        if self._armed and can_press and distance <= self.config.activation_threshold:
            self._pressed = True
            self._armed = False

            return PinchEvent.PRESSED

        return PinchEvent.NONE
