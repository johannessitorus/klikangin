from dataclasses import replace

import pytest

from klikangin.gestures.static_recognizer import (
    Gesture,
    GestureConfig,
    StaticGestureRecognizer,
)
from klikangin.vision.hand_features import (
    FingerFeature,
    HandFeatures,
)

FINGER_NAMES = (
    "Thumb",
    "Index",
    "Middle",
    "Ring",
    "Pinky",
)


def make_features(
    extended=(),
    distances=(1.2, 1.3, 1.4, 1.5),
):
    fingers = tuple(
        FingerFeature(
            name=name,
            proximal_angle=180.0 if name in extended else 90.0,
            distal_angle=180.0 if name in extended else 90.0,
            is_extended=name in extended,
        )
        for name in FINGER_NAMES
    )

    return HandFeatures(
        handedness="Right",
        fingers=fingers,
        palm_scale=140.0,
        thumb_index_distance=distances[0],
        thumb_middle_distance=distances[1],
        thumb_ring_distance=distances[2],
        thumb_pinky_distance=distances[3],
        index_tip=(0.5, 0.5),
    )


@pytest.fixture
def recognizer():
    return StaticGestureRecognizer()


@pytest.mark.parametrize(
    "extended,expected",
    [
        (FINGER_NAMES, Gesture.OPEN_PALM),
        ((), Gesture.FIST),
        (("Index",), Gesture.POINTING),
        (("Thumb", "Index"), Gesture.POINTING),
        (("Index", "Middle"), Gesture.PEACE),
        (("Thumb", "Index", "Middle"), Gesture.PEACE),
        (("Thumb",), Gesture.THUMB_ONLY),
        (("Pinky",), Gesture.UNKNOWN),
    ],
)
def test_recognize_static_pose(
    recognizer,
    extended,
    expected,
):
    features = make_features(extended)

    assert recognizer.recognize(features) == expected


@pytest.mark.parametrize(
    "finger_index,expected",
    [
        (0, Gesture.PINCH_INDEX),
        (1, Gesture.PINCH_MIDDLE),
        (2, Gesture.PINCH_RING),
        (3, Gesture.PINCH_PINKY),
    ],
)
def test_recognize_pinch(
    recognizer,
    finger_index,
    expected,
):
    distances = [0.8, 0.9, 1.0, 1.1]
    distances[finger_index] = 0.15

    features = make_features(
        extended=("Thumb", "Index"),
        distances=distances,
    )

    assert recognizer.recognize(features) == expected


@pytest.mark.parametrize(
    "extended,distances",
    [
        (
            ("Index",),
            (0.15, 0.20, 0.8, 0.9),
        ),
        (
            ("Index",),
            (0.24, 0.29, 0.8, 0.9),
        ),
        (
            (),
            (0.15, 0.8, 0.9, 1.0),
        ),
    ],
)
def test_reject_ambiguous_pinch(
    recognizer,
    extended,
    distances,
):
    features = make_features(
        extended=extended,
        distances=distances,
    )

    assert recognizer.recognize(features) == Gesture.UNKNOWN


@pytest.mark.parametrize(
    "distance,expected",
    [
        (0.25, Gesture.PINCH_INDEX),
        (0.26, Gesture.POINTING),
    ],
)
def test_pinch_threshold_boundary(
    recognizer,
    distance,
    expected,
):
    features = make_features(
        extended=(
            "Thumb",
            "Index",
        ),
        distances=(distance, 0.8, 0.9, 1.0),
    )

    assert recognizer.recognize(features) == expected


@pytest.mark.parametrize(
    "invalid_distance",
    [
        float("nan"),
        float("inf"),
        -0.1,
    ],
)
def test_invalid_distance_returns_unknown(
    recognizer,
    invalid_distance,
):
    features = make_features(
        extended=("Index",),
        distances=(invalid_distance, 0.8, 0.9, 1.0),
    )

    assert recognizer.recognize(features) == Gesture.UNKNOWN


@pytest.mark.parametrize(
    "threshold,margin",
    [
        (0.0, 0.10),
        (-0.25, 0.10),
        (0.25, 0.0),
        (0.25, float("nan")),
    ],
)
def test_invalid_gesture_config(threshold, margin):
    with pytest.raises(ValueError):
        GestureConfig(
            pinch_threshold=threshold,
            pinch_margin=margin,
        )


def test_invalid_finger_count_returns_unknown(recognizer):
    features = make_features(FINGER_NAMES)

    invalid_features = replace(
        features,
        fingers=features.fingers[:-1],
    )

    assert recognizer.recognize(invalid_features) == Gesture.UNKNOWN


@pytest.mark.parametrize(
    "distance,expected",
    [
        (0.43, Gesture.FIST),
        (0.75, Gesture.FIST),
        (0.85, Gesture.UNKNOWN),
        (1.00, Gesture.THUMB_ONLY),
    ],
)
def test_thumb_position_classification(
    recognizer,
    distance,
    expected,
):
    features = make_features(
        extended=("Thumb",),
        distances=(distance, 1.2, 1.4, 1.6),
    )

    assert recognizer.recognize(features) == expected


@pytest.mark.parametrize(
    "extended,distances,expected",
    [
        (
            ("Index",),
            (0.98, 0.16, 0.52, 0.66),
            Gesture.POINTING,
        ),
        (
            ("Index", "Middle"),
            (1.29, 1.22, 0.125, 0.375),
            Gesture.PEACE,
        ),
    ],
)
def test_folded_thumb_does_not_trigger_pinch(
    recognizer,
    extended,
    distances,
    expected,
):
    features = make_features(
        extended=extended,
        distances=distances,
    )

    assert recognizer.recognize(features) == expected


@pytest.mark.parametrize(
    "fist_max,only_min",
    [
        (0.0, 1.0),
        (1.1, 1.0),
        (0.75, float("inf")),
    ],
)
def test_invalid_thumb_config(fist_max, only_min):
    with pytest.raises(ValueError):
        GestureConfig(
            thumb_fist_max=fist_max,
            thumb_only_min=only_min,
        )
