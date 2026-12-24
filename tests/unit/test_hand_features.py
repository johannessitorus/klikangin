import numpy as np
import pytest

from klikangin.vision.hand_features import (
    FeatureError,
    calculate_angle,
    extract_hand_features,
)
from klikangin.vision.hand_tracker import HandObservation, Landmark

FRAME_WIDTH = 640
FRAME_HEIGHT = 480

OPEN_HAND_POINTS = (
    (320, 400),
    (280, 340),
    (255, 320),
    (230, 300),
    (205, 280),
    (270, 270),
    (260, 220),
    (250, 170),
    (240, 120),
    (320, 260),
    (320, 210),
    (320, 155),
    (320, 100),
    (370, 270),
    (380, 220),
    (390, 170),
    (400, 120),
    (410, 290),
    (425, 250),
    (440, 210),
    (455, 170),
)


def make_hand(points=OPEN_HAND_POINTS):
    return HandObservation(
        landmarks=tuple(
            Landmark(
                x=x / FRAME_WIDTH,
                y=y / FRAME_HEIGHT,
                z=0.0,
            )
            for x, y in points
        ),
        handedness="Right",
        handedness_score=0.95,
    )


def extract(hand):
    return extract_hand_features(
        hand,
        FRAME_WIDTH,
        FRAME_HEIGHT,
    )


@pytest.mark.parametrize(
    "a,b,c,expected",
    [
        ([1, 0], [0, 0], [0, 1], 90.0),
        ([-1, 0], [0, 0], [1, 0], 180.0),
    ],
)
def test_calculate_angle(a, b, c, expected):
    angle = calculate_angle(
        np.array(a, dtype=np.float64),
        np.array(b, dtype=np.float64),
        np.array(c, dtype=np.float64),
    )

    assert angle == pytest.approx(expected)


def test_invalid_angle_raises():
    with pytest.raises(FeatureError):
        calculate_angle(
            np.array([0.0, 0.0]),
            np.array([0.0, 0.0]),
            np.array([1.0, 1.0]),
        )


def test_open_hand_features():
    features = extract(make_hand())

    assert features.finger_count == 5
    assert features.extended_fingers == (
        "Thumb",
        "Index",
        "Middle",
        "Ring",
        "Pinky",
    )

    assert features.palm_scale == pytest.approx(140.0)
    assert features.index_tip == pytest.approx((0.375, 0.25))


def test_folded_index_finger():
    points = list(OPEN_HAND_POINTS)

    points[7] = (270, 240)
    points[8] = (280, 260)

    features = extract(make_hand(points))

    assert "Index" not in features.extended_fingers
    assert features.finger_count == 4


def test_pinch_distance_decreases():
    normal = extract(make_hand())

    points = list(OPEN_HAND_POINTS)
    points[8] = points[4]

    pinched = extract(make_hand(points))

    assert pinched.thumb_index_distance < normal.thumb_index_distance
    assert pinched.thumb_index_distance == pytest.approx(0.0)


def test_scale_invariant_distances():
    original = extract(make_hand())

    scaled_points = [(x * 0.7 + 100, y * 0.7 + 40) for x, y in OPEN_HAND_POINTS]

    scaled = extract(make_hand(scaled_points))

    assert scaled.thumb_index_distance == pytest.approx(original.thumb_index_distance)

    assert scaled.thumb_middle_distance == pytest.approx(original.thumb_middle_distance)

    assert scaled.finger_count == original.finger_count


def test_mirrored_hand_geometry():
    original = extract(make_hand())

    mirrored_points = [(FRAME_WIDTH - x, y) for x, y in OPEN_HAND_POINTS]

    mirrored = extract(make_hand(mirrored_points))

    assert mirrored.finger_count == original.finger_count
    assert mirrored.thumb_index_distance == pytest.approx(original.thumb_index_distance)


def test_invalid_landmark_count():
    hand = make_hand(OPEN_HAND_POINTS[:-1])

    with pytest.raises(FeatureError, match="Jumlah landmark"):
        extract(hand)


@pytest.mark.parametrize("width,height", [(0, 480), (640, 0)])
def test_invalid_frame_dimensions(width, height):
    with pytest.raises(FeatureError):
        extract_hand_features(
            make_hand(),
            width,
            height,
        )


@pytest.mark.parametrize("threshold", [0, 181])
def test_invalid_extension_threshold(threshold):
    with pytest.raises(FeatureError):
        extract_hand_features(
            make_hand(),
            FRAME_WIDTH,
            FRAME_HEIGHT,
            extension_threshold=threshold,
        )


@pytest.mark.parametrize(
    "invalid_point",
    [(float("nan"), 200), (-1, 200)],
)
def test_invalid_landmark_coordinates(invalid_point):
    points = list(OPEN_HAND_POINTS)
    points[8] = invalid_point

    with pytest.raises(FeatureError):
        extract(make_hand(points))


def test_invalid_palm_scale():
    points = list(OPEN_HAND_POINTS)

    points[9] = points[0]

    with pytest.raises(FeatureError, match="Ukuran telapak"):
        extract(make_hand(points))


def test_invalid_finger_geometry():
    points = list(OPEN_HAND_POINTS)

    points[2] = points[1]

    with pytest.raises(FeatureError, match="Sudut landmark"):
        extract(make_hand(points))


def test_two_hands_have_independent_features():
    open_hand = make_hand()

    folded_points = list(OPEN_HAND_POINTS)

    folded_points[7] = (270, 240)
    folded_points[8] = (280, 260)

    folded_hand = make_hand(folded_points)

    first_features = extract(open_hand)
    second_features = extract(folded_hand)

    assert first_features.finger_count == 5
    assert second_features.finger_count == 4

    assert "Index" in first_features.extended_fingers
    assert "Index" not in second_features.extended_fingers

    assert first_features.finger_count == 5
