from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns

import cv2
import mediapipe as mp
from mediapipe.tasks.python import vision

from klikangin.vision.camera import CameraFrame


class TrackingError(RuntimeError):
    """Kesalahan saat menjalankan hand tracking."""


@dataclass(frozen=True, slots=True)
class Landmark:
    x: float
    y: float
    z: float


@dataclass(frozen=True, slots=True)
class HandObservation:
    landmarks: tuple[Landmark, ...]
    handedness: str
    handedness_score: float


@dataclass(frozen=True, slots=True)
class TrackingResult:
    frame_id: int
    captured_at_ns: int
    hands: tuple[HandObservation, ...]
    inference_ms: float


class HandTracker:
    def __init__(self, model_path: Path, max_hands: int = 1):
        self.model_path = model_path
        self.max_hands = max_hands
        self._landmarker = None
        self._last_timestamp_ms = -1

    def open(self) -> None:
        if self._landmarker is not None:
            return

        if not self.model_path.is_file():
            raise TrackingError(f"Model AI tidak ditemukan: {self.model_path}")

        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(self.model_path),
            ),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=self.max_hands,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        self._landmarker = vision.HandLandmarker.create_from_options(options)

        self._last_timestamp_ms = -1

    def track(self, frame: CameraFrame) -> TrackingResult:
        if self._landmarker is None:
            raise TrackingError("Hand tracker belum diinisialisasi.")

        rgb_image = cv2.cvtColor(
            frame.image,
            cv2.COLOR_BGR2RGB,
        )

        mp_image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=rgb_image,
        )

        timestamp_ms = max(
            frame.captured_at_ns // 1_000_000,
            self._last_timestamp_ms + 1,
        )

        self._last_timestamp_ms = timestamp_ms

        start = perf_counter_ns()

        result = self._landmarker.detect_for_video(
            mp_image,
            timestamp_ms,
        )

        inference_ms = (perf_counter_ns() - start) / 1_000_000

        hands = []

        for index, points in enumerate(result.hand_landmarks):
            landmarks = tuple(
                Landmark(
                    x=point.x,
                    y=point.y,
                    z=point.z,
                )
                for point in points
            )

            if len(landmarks) != 21:
                continue

            handedness = "Unknown"
            handedness_score = 0.0

            if index < len(result.handedness):
                categories = result.handedness[index]

                if categories:
                    handedness = categories[0].category_name
                    handedness_score = categories[0].score

            hands.append(
                HandObservation(
                    landmarks=landmarks,
                    handedness=handedness,
                    handedness_score=handedness_score,
                )
            )

        return TrackingResult(
            frame_id=frame.frame_id,
            captured_at_ns=frame.captured_at_ns,
            hands=tuple(hands),
            inference_ms=inference_ms,
        )

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()
