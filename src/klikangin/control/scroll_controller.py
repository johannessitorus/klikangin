from dataclasses import dataclass
from math import hypot, isfinite

MAX_SCROLL_NOTCHES = 2


def _finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


def _valid_position(position: object) -> bool:
    if not isinstance(position, tuple) or len(position) != 2:
        return False

    return all(_finite_number(value) and 0 <= value <= 1 for value in position)


@dataclass(frozen=True, slots=True)
class ScrollConfig:
    """Konfigurasi pengenalan gerakan scroll."""

    notch_distance: float = 0.04
    axis_ratio: float = 1.5
    min_interval: float = 0.10
    max_gap: float = 0.15
    max_step: float = 0.20
    max_notches_per_event: int = MAX_SCROLL_NOTCHES
    invert_direction: bool = False

    def __post_init__(self) -> None:
        values = (
            self.notch_distance,
            self.axis_ratio,
            self.min_interval,
            self.max_gap,
            self.max_step,
        )

        if not all(_finite_number(value) for value in values):
            raise ValueError("Konfigurasi scroll tidak valid.")

        if not 0 < self.notch_distance <= 1:
            raise ValueError("Jarak scroll tidak valid.")

        if self.axis_ratio <= 1:
            raise ValueError("Rasio arah scroll tidak valid.")

        if self.min_interval <= 0 or self.max_gap <= 0 or not 0 < self.max_step <= 1:
            raise ValueError("Batas waktu atau gerakan tidak valid.")

        if (
            type(self.max_notches_per_event) is not int
            or not 1 <= self.max_notches_per_event <= MAX_SCROLL_NOTCHES
        ):
            raise ValueError("Jumlah scroll notch tidak valid.")

        if not isinstance(self.invert_direction, bool):
            raise ValueError("Konfigurasi arah scroll tidak valid.")


@dataclass(frozen=True, slots=True)
class ScrollEvent:
    """Event scroll yang dihasilkan dari gerakan tangan."""

    notches: int
    timestamp: float


class ScrollController:
    """Menghasilkan scroll berdasarkan perpindahan vertikal."""

    def __init__(
        self,
        config: ScrollConfig | None = None,
    ) -> None:
        self.config = config or ScrollConfig()

        self._anchor: tuple[float, float] | None = None
        self._previous_position: tuple[float, float] | None = None

        self._last_timestamp: float | None = None
        self._last_event_at: float | None = None

    def _clear_motion(self) -> None:
        self._anchor = None
        self._previous_position = None

    def reset(self) -> None:
        """Menghapus seluruh riwayat scroll."""

        self._clear_motion()
        self._last_timestamp = None
        self._last_event_at = None

    def update(
        self,
        timestamp: float,
        position: tuple[float, float] | None,
        *,
        active: bool,
    ) -> ScrollEvent | None:
        """Memproses posisi tangan ketika mode scroll aktif."""

        if not _finite_number(timestamp) or timestamp < 0:
            self._clear_motion()

            return None

        previous_timestamp = self._last_timestamp

        if previous_timestamp is not None:
            gap = timestamp - previous_timestamp

            if gap <= 0:
                self._clear_motion()

                return None

            if gap > self.config.max_gap:
                self._last_timestamp = timestamp
                self._clear_motion()

                return None

        self._last_timestamp = timestamp

        if not active or not _valid_position(position):
            self._clear_motion()

            return None

        x, y = position

        if self._anchor is None or self._previous_position is None:
            self._anchor = position
            self._previous_position = position

            return None

        previous_x, previous_y = self._previous_position

        step = hypot(
            x - previous_x,
            y - previous_y,
        )

        self._previous_position = position

        if step > self.config.max_step:
            self._anchor = position

            return None

        anchor_x, anchor_y = self._anchor

        dx = x - anchor_x

        # Sumbu Y kamera bertambah ke bawah.
        # Nilai positif berarti gerakan ke atas.
        dy = anchor_y - y

        threshold = self.config.notch_distance

        if max(abs(dx), abs(dy)) < threshold:
            return None

        # Konsumsi perpindahan agar tidak terjadi backlog.
        self._anchor = position

        if abs(dy) < threshold or abs(dy) < abs(dx) * self.config.axis_ratio:
            return None

        if self._last_event_at is not None:
            elapsed = timestamp - self._last_event_at

            if elapsed < self.config.min_interval:
                return None

        notches = min(
            self.config.max_notches_per_event,
            int((abs(dy) + 1e-9) / threshold),
        )

        if notches == 0:
            return None

        direction = 1 if dy > 0 else -1

        if self.config.invert_direction:
            direction *= -1

        event = ScrollEvent(
            notches=notches * direction,
            timestamp=timestamp,
        )

        self._last_event_at = timestamp

        return event
