from dataclasses import dataclass
from math import isfinite

from klikangin.gestures.static_recognizer import Gesture


@dataclass(frozen=True, slots=True)
class StabilizerConfig:
    """Konfigurasi stabilisasi gesture."""

    min_frames: int = 3
    min_duration: float = 0.08
    max_gap: float = 0.15

    def __post_init__(self) -> None:
        if not isinstance(self.min_frames, int) or self.min_frames < 2:
            raise ValueError("Jumlah minimum frame tidak valid.")

        if not isfinite(self.min_duration) or self.min_duration <= 0:
            raise ValueError("Durasi konfirmasi tidak valid.")

        if not isfinite(self.max_gap) or self.max_gap <= 0:
            raise ValueError("Jeda maksimum frame tidak valid.")


class GestureStabilizer:
    """Mengonfirmasi gesture berdasarkan konsistensi antar-frame."""

    def __init__(
        self,
        config: StabilizerConfig | None = None,
    ) -> None:
        self.config = config or StabilizerConfig()

        self._candidate = Gesture.UNKNOWN
        self._candidate_since: float | None = None
        self._candidate_frames = 0

        self._stable = Gesture.UNKNOWN
        self._last_timestamp: float | None = None

    @property
    def stable_gesture(self) -> Gesture:
        return self._stable

    @property
    def candidate_gesture(self) -> Gesture:
        return self._candidate

    @property
    def candidate_frame_count(self) -> int:
        return self._candidate_frames

    def _clear_confirmation(self) -> None:
        self._candidate = Gesture.UNKNOWN
        self._candidate_since = None
        self._candidate_frames = 0
        self._stable = Gesture.UNKNOWN

    def reset(self) -> None:
        """Menghapus seluruh riwayat stabilisasi."""

        self._clear_confirmation()
        self._last_timestamp = None

    def update(
        self,
        timestamp: float,
        gesture: Gesture | None,
    ) -> Gesture:
        """Memperbarui hasil stabilisasi dari observasi terbaru."""

        if not isfinite(timestamp) or timestamp < 0:
            self._clear_confirmation()
            return Gesture.UNKNOWN

        if self._last_timestamp is not None:
            gap = timestamp - self._last_timestamp

            if gap <= 0:
                self._clear_confirmation()
                return Gesture.UNKNOWN

            if gap > self.config.max_gap:
                self._clear_confirmation()

        self._last_timestamp = timestamp

        if not isinstance(gesture, Gesture) or gesture == Gesture.UNKNOWN:
            self._clear_confirmation()
            return Gesture.UNKNOWN

        if gesture != self._candidate:
            self._candidate = gesture
            self._candidate_since = timestamp
            self._candidate_frames = 1
            self._stable = Gesture.UNKNOWN

            return Gesture.UNKNOWN

        self._candidate_frames += 1

        if self._candidate_since is None:
            self._clear_confirmation()
            return Gesture.UNKNOWN

        duration = timestamp - self._candidate_since

        if (
            self._candidate_frames >= self.config.min_frames
            and duration >= self.config.min_duration
        ):
            self._stable = gesture

        return self._stable
