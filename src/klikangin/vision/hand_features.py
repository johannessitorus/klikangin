from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from klikangin.vision.hand_tracker import HandObservation


class FeatureError(ValueError):
    """Kesalahan saat mengekstraksi fitur tangan."""


@dataclass(frozen=True, slots=True)
class FingerFeature:
    name: str
    proximal_angle: float
    distal_angle: float
    is_extended: bool


@dataclass(frozen=True, slots=True)
class HandFeatures:
    handedness: str
    fingers: tuple[FingerFeature, ...]
    palm_scale: float
    thumb_index_distance: float
    thumb_middle_distance: float
    thumb_ring_distance: float
    thumb_pinky_distance: float
    index_tip: tuple[float, float]

    @property
    def extended_fingers(self) -> tuple[str, ...]:
        return tuple(finger.name for finger in self.fingers if finger.is_extended)

    @property
    def finger_count(self) -> int:
        return len(self.extended_fingers)


FINGER_LANDMARKS = {
    "Thumb": (1, 2, 3, 4),
    "Index": (5, 6, 7, 8),
    "Middle": (9, 10, 11, 12),
    "Ring": (13, 14, 15, 16),
    "Pinky": (17, 18, 19, 20),
}


def calculate_angle(
    a: NDArray[np.float64],
    b: NDArray[np.float64],
    c: NDArray[np.float64],
) -> float:
    vector_a = a - b
    vector_c = c - b

    denominator = np.linalg.norm(vector_a) * np.linalg.norm(vector_c)

    if denominator <= 1e-6:
        raise FeatureError("Sudut landmark tidak valid.")

    cosine = np.dot(vector_a, vector_c) / denominator
    cosine = np.clip(cosine, -1.0, 1.0)

    return float(np.degrees(np.arccos(cosine)))


def extract_hand_features(
    hand: HandObservation,
    frame_width: int,
    frame_height: int,
    extension_threshold: float = 150.0,
) -> HandFeatures:
    if len(hand.landmarks) != 21:
        raise FeatureError("Jumlah landmark harus 21.")

    if frame_width <= 0 or frame_height <= 0:
        raise FeatureError("Ukuran frame tidak valid.")

    if not 0 < extension_threshold <= 180:
        raise FeatureError("Threshold sudut tidak valid.")

    normalized_points = np.asarray(
        [(point.x, point.y) for point in hand.landmarks],
        dtype=np.float64,
    )

    if not np.isfinite(normalized_points).all():
        raise FeatureError("Koordinat landmark tidak valid.")

    if np.any(normalized_points < 0) or np.any(normalized_points > 1):
        raise FeatureError("Landmark berada di luar frame.")

    points = normalized_points * np.array(
        [frame_width, frame_height],
        dtype=np.float64,
    )

    palm_scale = float(np.linalg.norm(points[9] - points[0]))

    if palm_scale <= 1e-6:
        raise FeatureError("Ukuran telapak tangan tidak valid.")

    fingers = []

    for name, indices in FINGER_LANDMARKS.items():
        a, b, c, d = indices

        proximal_angle = calculate_angle(
            points[a],
            points[b],
            points[c],
        )

        distal_angle = calculate_angle(
            points[b],
            points[c],
            points[d],
        )

        is_extended = (
            proximal_angle >= extension_threshold
            and distal_angle >= extension_threshold
        )

        fingers.append(
            FingerFeature(
                name=name,
                proximal_angle=proximal_angle,
                distal_angle=distal_angle,
                is_extended=is_extended,
            )
        )

    def normalized_distance(
        first: int,
        second: int,
    ) -> float:
        distance = np.linalg.norm(points[first] - points[second])

        return float(distance / palm_scale)

    return HandFeatures(
        handedness=hand.handedness,
        fingers=tuple(fingers),
        palm_scale=palm_scale,
        thumb_index_distance=normalized_distance(4, 8),
        thumb_middle_distance=normalized_distance(4, 12),
        thumb_ring_distance=normalized_distance(4, 16),
        thumb_pinky_distance=normalized_distance(4, 20),
        index_tip=(
            hand.landmarks[8].x,
            hand.landmarks[8].y,
        ),
    )
