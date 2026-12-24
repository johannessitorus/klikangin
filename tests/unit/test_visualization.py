import numpy as np
import pytest

from klikangin.vision.hand_tracker import (
    HandObservation,
    Landmark,
    TrackingResult,
)
from klikangin.vision.visualization import draw_landmarks


def test_draw_without_hands():
    image = np.zeros((480, 640, 3), dtype=np.uint8)

    result = TrackingResult(
        frame_id=1,
        captured_at_ns=1_000_000,
        hands=(),
        inference_ms=1.0,
    )

    output = draw_landmarks(image, result)

    assert np.count_nonzero(output) == 0


@pytest.mark.parametrize("mirrored", [False, True])
def test_draw_hand_landmarks(mirrored):
    image = np.zeros((480, 640, 3), dtype=np.uint8)

    hand = HandObservation(
        landmarks=tuple(Landmark(x=0.25, y=0.5, z=0.0) for _ in range(21)),
        handedness="Right",
        handedness_score=0.95,
    )

    result = TrackingResult(
        frame_id=1,
        captured_at_ns=1_000_000,
        hands=(hand,),
        inference_ms=1.0,
    )

    output = draw_landmarks(
        image,
        result,
        mirrored=mirrored,
    )

    x = int((0.75 if mirrored else 0.25) * 639)
    y = int(0.5 * 479)

    assert output.shape == (480, 640, 3)
    assert output[y, x].any()
