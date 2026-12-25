from dataclasses import dataclass
from math import expm1, hypot, isfinite

from klikangin.control.cursor_mapping import CursorPosition


def _finite_number(value: object) -> bool:
    """Memastikan nilai merupakan angka yang valid."""

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


@dataclass(frozen=True, slots=True)
class CursorSmoothingConfig:
    """Konfigurasi penghalusan gerakan kursor."""

    time_constant: float = 0.05
    dead_zone: float = 0.0025
    max_speed: float = 2.5
    max_gap: float = 0.15

    def __post_init__(self) -> None:
        values = (
            self.time_constant,
            self.dead_zone,
            self.max_speed,
            self.max_gap,
        )

        if not all(_finite_number(value) for value in values):
            raise ValueError("Konfigurasi smoothing tidak valid.")

        if self.time_constant <= 0:
            raise ValueError("Time constant harus lebih dari nol.")

        if not 0 <= self.dead_zone <= 0.05:
            raise ValueError("Dead zone tidak valid.")

        if self.max_speed <= 0:
            raise ValueError("Maximum speed tidak valid.")

        if self.max_gap <= 0:
            raise ValueError("Maximum frame gap tidak valid.")


class CursorSmoother:
    """Menghaluskan koordinat menggunakan EMA berbasis waktu."""

    def __init__(
        self,
        config: CursorSmoothingConfig | None = None,
    ) -> None:
        self.config = config or CursorSmoothingConfig()

        self._position: CursorPosition | None = None
        self._last_timestamp: float | None = None

    @property
    def position(self) -> CursorPosition | None:
        """Mengembalikan posisi kursor terakhir."""

        return self._position

    def reset(self) -> None:
        """Menghapus seluruh riwayat smoothing."""

        self._position = None
        self._last_timestamp = None

    def update(
        self,
        timestamp: float,
        position: CursorPosition | None,
    ) -> CursorPosition | None:
        """Memperbarui posisi berdasarkan sampel terbaru."""

        if not _finite_number(timestamp) or timestamp < 0:
            self._position = None

            return None

        previous_timestamp = self._last_timestamp

        if previous_timestamp is not None:
            gap = timestamp - previous_timestamp

            if gap <= 0:
                self._position = None

                return None

            if gap > self.config.max_gap:
                self._last_timestamp = timestamp
                self._position = None

                return None

        else:
            gap = None

        self._last_timestamp = timestamp

        if not isinstance(position, CursorPosition):
            self._position = None

            return None

        # Sampel pertama membentuk posisi referensi.
        if self._position is None or gap is None:
            self._position = position

            return self._position

        dx = position.x - self._position.x
        dy = position.y - self._position.y

        distance = hypot(dx, dy)

        # Abaikan pergerakan yang sangat kecil.
        if distance <= self.config.dead_zone:
            return self._position

        # EMA berbasis selisih waktu antar-frame.
        alpha = -expm1(-gap / self.config.time_constant)

        step_x = alpha * dx
        step_y = alpha * dy

        step_distance = hypot(
            step_x,
            step_y,
        )

        # Batasi kecepatan perpindahan kursor.
        max_step = self.config.max_speed * gap

        if step_distance > max_step:
            scale = max_step / step_distance

            step_x *= scale
            step_y *= scale

        next_x = self._position.x + step_x
        next_y = self._position.y + step_y

        self._position = CursorPosition(
            x=max(0.0, min(1.0, next_x)),
            y=max(0.0, min(1.0, next_y)),
        )

        return self._position
