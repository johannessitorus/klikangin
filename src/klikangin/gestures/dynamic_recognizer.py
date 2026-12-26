from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from math import hypot, isfinite


class DynamicGesture(StrEnum):
    """Jenis gesture dinamis yang didukung KlikAngin."""

    SWIPE_LEFT = "SWIPE_LEFT"
    SWIPE_RIGHT = "SWIPE_RIGHT"
    SWIPE_UP = "SWIPE_UP"
    SWIPE_DOWN = "SWIPE_DOWN"


@dataclass(frozen=True, slots=True)
class MotionConfig:
    """Konfigurasi pengenalan gerakan tangan."""

    min_distance: float = 0.18
    min_duration: float = 0.12
    max_duration: float = 0.70
    min_speed: float = 0.30

    axis_ratio: float = 2.0
    max_gap: float = 0.15
    max_step: float = 0.20

    cooldown: float = 0.40
    release_duration: float = 0.15

    min_samples: int = 4

    def __post_init__(self) -> None:
        values = (
            self.min_distance,
            self.min_duration,
            self.max_duration,
            self.min_speed,
            self.axis_ratio,
            self.max_gap,
            self.max_step,
            self.cooldown,
            self.release_duration,
        )

        if any(not isfinite(value) or value <= 0 for value in values):
            raise ValueError("Konfigurasi gerakan tidak valid.")

        if self.min_duration >= self.max_duration:
            raise ValueError("Rentang durasi tidak valid.")

        if self.axis_ratio <= 1:
            raise ValueError("Rasio dominasi arah tidak valid.")

        if self.max_gap > self.max_duration:
            raise ValueError("Jeda antar-frame tidak valid.")

        if not 2 <= self.min_samples <= 120:
            raise ValueError("Jumlah minimum sampel tidak valid.")


@dataclass(frozen=True, slots=True)
class MotionSample:
    """Sampel posisi tangan pada waktu tertentu."""

    timestamp: float
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class MotionEvent:
    """Hasil pengenalan sebuah gerakan tangan."""

    gesture: DynamicGesture
    timestamp: float
    duration: float
    displacement: float
    speed: float
    dx: float
    dy: float


class DynamicGestureRecognizer:
    """Mengenali gesture berdasarkan perubahan posisi tangan."""

    def __init__(
        self,
        config: MotionConfig | None = None,
    ) -> None:
        self.config = config or MotionConfig()

        self._samples: deque[MotionSample] = deque(maxlen=120)

        self._last_timestamp: float | None = None
        self._last_event_at: float | None = None
        self._release_since: float | None = None

        self._locked = False
        self._reacquiring = False
        self._resume_at: float | None = None

    def _consistent_path(self, first: MotionSample, dx: float, dy: float) -> bool:
        """Periksa juga arah sebelum titik akhir agar belokan tidak memicu sapuan."""
        horizontal = abs(dx) > abs(dy)
        direction = dx if horizontal else dy
        # Abaikan jitter dekat titik awal sampai sepertiga jarak aktivasi.
        for sample in self._samples:
            x, y = sample.x - first.x, sample.y - first.y
            if max(abs(x), abs(y)) < self.config.min_distance / 3:
                continue
            along, across = (x, y) if horizontal else (y, x)
            if along * direction <= 0 or abs(along) < self.config.axis_ratio * abs(
                across
            ):
                return False
        return True

    def update(
        self,
        timestamp: float,
        position: tuple[float, float] | None,
        *,
        release: bool = False,
    ) -> MotionEvent | None:
        if not isfinite(timestamp) or timestamp < 0:
            self._samples.clear()
            self._release_since = None
            return None

        if self._last_timestamp is not None:
            gap = timestamp - self._last_timestamp

            if gap <= 0:
                self._samples.clear()
                self._release_since = None
                return None

            if gap > self.config.max_gap:
                self._reacquiring = True
                self._resume_at = None
                self._samples.clear()
                self._release_since = None

        self._last_timestamp = timestamp

        if position is None:
            if not release:
                self._reacquiring = True
                self._resume_at = None
            self._samples.clear()

            if not release:
                self._release_since = None
                return None

            if self._locked:
                if self._release_since is None:
                    self._release_since = timestamp

                elif timestamp - self._release_since >= self.config.release_duration:
                    self._locked = False

            return None

        x, y = position

        if not (isfinite(x) and isfinite(y) and 0 <= x <= 1 and 0 <= y <= 1):
            self._samples.clear()
            self._release_since = None
            return None

        self._release_since = None

        if self._locked:
            return None

        if self._last_event_at is not None:
            elapsed = timestamp - self._last_event_at

            if elapsed < self.config.cooldown:
                self._samples.clear()
                return None

        if self._reacquiring:
            if self._resume_at is None:
                self._resume_at = timestamp
            elif timestamp - self._resume_at > self.config.max_duration:
                self._reacquiring = False

        if self._samples:
            previous = self._samples[-1]

            step = hypot(
                x - previous.x,
                y - previous.y,
            )

            if step > self.config.max_step:
                self._samples.clear()

        self._samples.append(
            MotionSample(
                timestamp=timestamp,
                x=x,
                y=y,
            )
        )

        while (
            self._samples
            and timestamp - self._samples[0].timestamp > self.config.max_duration
        ):
            self._samples.popleft()

        if len(self._samples) < self.config.min_samples:
            return None

        first = self._samples[0]

        duration = timestamp - first.timestamp

        if duration < self.config.min_duration:
            return None

        dx = x - first.x
        dy = y - first.y

        abs_dx = abs(dx)
        abs_dy = abs(dy)

        if abs_dx >= abs_dy * self.config.axis_ratio:
            displacement = abs_dx

            gesture = (
                DynamicGesture.SWIPE_RIGHT if dx > 0 else DynamicGesture.SWIPE_LEFT
            )

        elif abs_dy >= abs_dx * self.config.axis_ratio:
            displacement = abs_dy

            gesture = DynamicGesture.SWIPE_DOWN if dy > 0 else DynamicGesture.SWIPE_UP

        else:
            return None

        if displacement < self.config.min_distance:
            return None

        speed = displacement / duration

        if speed < self.config.min_speed:
            return None

        # Sesudah kehilangan posisi, sebagian awal gerakan bisa terpotong.
        # Wajibkan arah konsisten sampai tersedia satu jendela lengkap.
        if self._reacquiring and not self._consistent_path(first, dx, dy):
            # Kunci sisa lintasan sampai pelepasan sah, termasuk saat jendela bergeser.
            self._locked = True
            self._samples.clear()
            return None

        event = MotionEvent(
            gesture=gesture,
            timestamp=timestamp,
            duration=duration,
            displacement=displacement,
            speed=speed,
            dx=dx,
            dy=dy,
        )

        self._last_event_at = timestamp
        self._locked = True
        self._samples.clear()

        return event
