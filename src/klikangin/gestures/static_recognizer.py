from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from klikangin.vision.hand_features import HandFeatures


class Gesture(StrEnum):
    """Jenis gesture statis yang didukung KlikAngin."""

    UNKNOWN = "UNKNOWN"

    OPEN_PALM = "OPEN_PALM"
    FIST = "FIST"
    POINTING = "POINTING"
    PEACE = "PEACE"
    THUMB_ONLY = "THUMB_ONLY"

    PINCH_INDEX = "PINCH_INDEX"
    PINCH_MIDDLE = "PINCH_MIDDLE"
    PINCH_RING = "PINCH_RING"
    PINCH_PINKY = "PINCH_PINKY"


@dataclass(frozen=True, slots=True)
class GestureConfig:
    """Konfigurasi pengenalan gesture statis."""

    pinch_threshold: float = 0.25
    pinch_margin: float = 0.10

    thumb_fist_max: float = 0.75
    thumb_only_min: float = 1.00

    def __post_init__(self) -> None:
        if not isfinite(self.pinch_threshold) or self.pinch_threshold <= 0:
            raise ValueError("Threshold pinch tidak valid.")

        if not isfinite(self.pinch_margin) or self.pinch_margin <= 0:
            raise ValueError("Margin pinch tidak valid.")

        if not (
            isfinite(self.thumb_fist_max)
            and isfinite(self.thumb_only_min)
            and 0 < self.thumb_fist_max < self.thumb_only_min
        ):
            raise ValueError("Threshold posisi ibu jari tidak valid.")


ALL_FINGERS = frozenset(
    {
        "Thumb",
        "Index",
        "Middle",
        "Ring",
        "Pinky",
    }
)


class StaticGestureRecognizer:
    """Mengenali gesture berdasarkan fitur geometris tangan."""

    def __init__(
        self,
        config: GestureConfig | None = None,
    ) -> None:
        self.config = config or GestureConfig()

    def recognize(self, features: HandFeatures) -> Gesture:
        finger_names = {finger.name for finger in features.fingers}

        if len(features.fingers) != 5 or finger_names != ALL_FINGERS:
            return Gesture.UNKNOWN

        extended = set(features.extended_fingers)
        non_thumb_fingers = extended - {"Thumb"}

        pinch_distances = [
            (
                Gesture.PINCH_INDEX,
                features.thumb_index_distance,
            ),
            (
                Gesture.PINCH_MIDDLE,
                features.thumb_middle_distance,
            ),
            (
                Gesture.PINCH_RING,
                features.thumb_ring_distance,
            ),
            (
                Gesture.PINCH_PINKY,
                features.thumb_pinky_distance,
            ),
        ]

        if any(
            not isfinite(distance) or distance < 0 for _, distance in pinch_distances
        ):
            return Gesture.UNKNOWN

        ranked = sorted(
            pinch_distances,
            key=lambda item: item[1],
        )

        closest_gesture, closest_distance = ranked[0]
        _, second_distance = ranked[1]

        if closest_distance <= self.config.pinch_threshold:
            separation = second_distance - closest_distance

            if separation < self.config.pinch_margin:
                return Gesture.UNKNOWN

            if not non_thumb_fingers:
                return Gesture.UNKNOWN

            if "Thumb" in extended:
                return closest_gesture

        if extended == ALL_FINGERS:
            return Gesture.OPEN_PALM

        if not extended:
            return Gesture.FIST

        if extended == {"Thumb"}:
            distance = features.thumb_index_distance

            if distance <= self.config.thumb_fist_max:
                return Gesture.FIST

            if distance >= self.config.thumb_only_min:
                return Gesture.THUMB_ONLY

            return Gesture.UNKNOWN

        if non_thumb_fingers == {"Index"}:
            return Gesture.POINTING

        if non_thumb_fingers == {"Index", "Middle"}:
            return Gesture.PEACE

        return Gesture.UNKNOWN
