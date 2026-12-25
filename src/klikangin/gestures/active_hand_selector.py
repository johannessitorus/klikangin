from dataclasses import dataclass
from enum import StrEnum
from math import hypot, isfinite

from klikangin.vision.hand_tracker import HandObservation


class SelectionStatus(StrEnum):
    """Status pemilihan tangan aktif."""

    NO_HAND = "NO_HAND"
    MULTIPLE_HANDS = "MULTIPLE_HANDS"
    INVALID_OBSERVATION = "INVALID_OBSERVATION"
    INVALID_TIMESTAMP = "INVALID_TIMESTAMP"
    WRONG_HAND = "WRONG_HAND"
    ACQUIRING = "ACQUIRING"
    ACTIVE = "ACTIVE"
    TRACK_LOST = "TRACK_LOST"


@dataclass(frozen=True, slots=True)
class ActiveHandConfig:
    """Konfigurasi pemilihan tangan aktif."""

    preferred_hand: str | None = None

    min_handedness_score: float = 0.75
    min_frames: int = 3
    min_duration: float = 0.08

    max_gap: float = 0.15
    max_step: float = 0.20
    label_grace: float = 0.20

    def __post_init__(self) -> None:
        if self.preferred_hand not in (
            None,
            "Left",
            "Right",
        ):
            raise ValueError("Tangan pilihan tidak valid.")

        if not (
            isfinite(self.min_handedness_score) and 0 < self.min_handedness_score <= 1
        ):
            raise ValueError("Handedness score tidak valid.")

        if not isinstance(self.min_frames, int) or self.min_frames < 2:
            raise ValueError("Jumlah minimum frame tidak valid.")

        values = (
            self.min_duration,
            self.max_gap,
            self.max_step,
            self.label_grace,
        )

        if any(not isfinite(value) or value <= 0 for value in values):
            raise ValueError("Konfigurasi pemilihan tangan tidak valid.")


@dataclass(frozen=True, slots=True)
class ActiveHandResult:
    """Hasil pemilihan tangan pada frame terbaru."""

    status: SelectionStatus

    hand: HandObservation | None = None
    palm_position: tuple[float, float] | None = None
    side: str | None = None

    track_id: int | None = None


PALM_INDICES = (0, 5, 9, 13, 17)


def get_palm_position(
    hand: HandObservation,
) -> tuple[float, float]:
    """Menghitung pusat telapak tangan."""

    x = sum(hand.landmarks[index].x for index in PALM_INDICES) / len(PALM_INDICES)

    y = sum(hand.landmarks[index].y for index in PALM_INDICES) / len(PALM_INDICES)

    return x, y


class ActiveHandSelector:
    """Memilih satu tangan aktif berdasarkan kontinuitas tracking."""

    def __init__(
        self,
        config: ActiveHandConfig | None = None,
    ) -> None:
        self.config = config or ActiveHandConfig()

        self._last_timestamp: float | None = None
        self._next_track_id = 1

        self._clear_tracking()

    def _clear_tracking(self) -> None:
        self._track_id: int | None = None
        self._side: str | None = None

        self._position: tuple[float, float] | None = None

        self._candidate_side: str | None = None
        self._candidate_since: float | None = None
        self._candidate_frames = 0

        self._label_mismatch_since: float | None = None

    def reset(self) -> None:
        """Membatalkan pemilihan tangan aktif."""

        self._clear_tracking()
        self._last_timestamp = None

    def _reject(
        self,
        status: SelectionStatus,
    ) -> ActiveHandResult:
        self._clear_tracking()

        return ActiveHandResult(status=status)

    def _valid_observation(
        self,
        hand: HandObservation,
    ) -> bool:
        if len(hand.landmarks) != 21:
            return False

        if not (isfinite(hand.handedness_score) and 0 <= hand.handedness_score <= 1):
            return False

        return all(
            isfinite(point.x)
            and isfinite(point.y)
            and 0 <= point.x <= 1
            and 0 <= point.y <= 1
            for point in hand.landmarks
        )

    def _position_jump(
        self,
        position: tuple[float, float],
    ) -> bool:
        if self._position is None:
            return False

        distance = hypot(
            position[0] - self._position[0],
            position[1] - self._position[1],
        )

        return distance > self.config.max_step

    def _active_result(
        self,
        hand: HandObservation,
        position: tuple[float, float],
    ) -> ActiveHandResult:
        return ActiveHandResult(
            status=SelectionStatus.ACTIVE,
            hand=hand,
            palm_position=position,
            side=self._side,
            track_id=self._track_id,
        )

    def update(
        self,
        timestamp: float,
        hands: tuple[HandObservation, ...],
    ) -> ActiveHandResult:
        if not isfinite(timestamp) or timestamp < 0:
            return self._reject(SelectionStatus.INVALID_TIMESTAMP)

        if self._last_timestamp is not None:
            gap = timestamp - self._last_timestamp

            if gap <= 0:
                return self._reject(SelectionStatus.INVALID_TIMESTAMP)

            if gap > self.config.max_gap:
                self._last_timestamp = timestamp

                return self._reject(SelectionStatus.TRACK_LOST)

        self._last_timestamp = timestamp

        if not hands:
            return self._reject(SelectionStatus.NO_HAND)

        if len(hands) != 1:
            return self._reject(SelectionStatus.MULTIPLE_HANDS)

        hand = hands[0]

        if not self._valid_observation(hand):
            return self._reject(SelectionStatus.INVALID_OBSERVATION)

        position = get_palm_position(hand)

        side = (
            hand.handedness
            if (
                hand.handedness in ("Left", "Right")
                and hand.handedness_score >= self.config.min_handedness_score
            )
            else None
        )

        if self._track_id is not None:
            if self._position_jump(position):
                return self._reject(SelectionStatus.TRACK_LOST)

            if side != self._side:
                if self._label_mismatch_since is None:
                    self._label_mismatch_since = timestamp

                elif timestamp - self._label_mismatch_since >= self.config.label_grace:
                    return self._reject(SelectionStatus.TRACK_LOST)

            else:
                self._label_mismatch_since = None

            self._position = position

            return self._active_result(hand, position)

        if side is None:
            return self._reject(SelectionStatus.INVALID_OBSERVATION)

        if (
            self.config.preferred_hand is not None
            and side != self.config.preferred_hand
        ):
            return self._reject(SelectionStatus.WRONG_HAND)

        if self._candidate_side != side or self._position_jump(position):
            self._candidate_side = side
            self._candidate_since = timestamp
            self._candidate_frames = 1
            self._position = position

            return ActiveHandResult(status=SelectionStatus.ACQUIRING)

        self._candidate_frames += 1
        self._position = position

        if self._candidate_since is None:
            return self._reject(SelectionStatus.INVALID_OBSERVATION)

        duration = timestamp - self._candidate_since

        if (
            self._candidate_frames >= self.config.min_frames
            and duration >= self.config.min_duration
        ):
            self._track_id = self._next_track_id
            self._next_track_id += 1

            self._side = side

            return self._active_result(hand, position)

        return ActiveHandResult(status=SelectionStatus.ACQUIRING)
