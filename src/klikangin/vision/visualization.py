from dataclasses import replace

import cv2
import numpy as np
from numpy.typing import NDArray

from klikangin.calibration.cursor import orient
from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.vision.hand_tracker import Landmark, TrackingResult

HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (0, 17),
    (17, 18),
    (18, 19),
    (19, 20),
)


def preview_image(
    image: NDArray[np.uint8], tracking: TrackingResult, profile: CalibrationProfile
) -> NDArray[np.uint8]:
    """Gambar berorientasi pada salinan. Model menerima frame asli."""
    rotation = profile.orientation
    if rotation is Orientation.NORMAL:
        view = image.copy()
    else:
        code = {
            Orientation.RIGHT: cv2.ROTATE_90_CLOCKWISE,
            Orientation.INVERTED: cv2.ROTATE_180,
            Orientation.LEFT: cv2.ROTATE_90_COUNTERCLOCKWISE,
        }[rotation]
        view = cv2.rotate(image, code)

        def rotate_point(pt: Landmark) -> Landmark:
            x, y = orient((pt.x, pt.y), rotation)
            return Landmark(x, y, pt.z)

        hands = tuple(
            replace(hand, landmarks=tuple(rotate_point(pt) for pt in hand.landmarks))
            for hand in tracking.hands
        )
        tracking = replace(tracking, hands=hands)
    if profile.mirror:
        view = cv2.flip(view, 1)
    return draw_landmarks(view, tracking, mirrored=profile.mirror)


def draw_landmarks(
    image: NDArray[np.uint8],
    result: TrackingResult,
    mirrored: bool = True,
) -> NDArray[np.uint8]:
    height, width = image.shape[:2]

    for hand in result.hands:
        points = []

        for landmark in hand.landmarks:
            x = 1.0 - landmark.x if mirrored else landmark.x

            points.append(
                (
                    int(x * (width - 1)),
                    int(landmark.y * (height - 1)),
                )
            )

        for start, end in HAND_CONNECTIONS:
            cv2.line(
                image,
                points[start],
                points[end],
                (0, 255, 255),
                2,
            )

        for point in points:
            cv2.circle(
                image,
                point,
                4,
                (255, 255, 0),
                -1,
            )

        wrist = points[0]

        label = f"{hand.handedness} ({hand.handedness_score:.2f})"

        cv2.putText(
            image,
            label,
            wrist,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
        )

    return image
