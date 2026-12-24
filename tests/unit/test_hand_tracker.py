from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from klikangin.vision import hand_tracker
from klikangin.vision.camera import CameraFrame
from klikangin.vision.hand_tracker import HandTracker, TrackingError


def make_frame(frame_id=1, captured_at_ns=1_000_000):
    return CameraFrame(
        frame_id=frame_id,
        captured_at_ns=captured_at_ns,
        image=np.zeros((480, 640, 3), dtype=np.uint8),
    )


def make_landmarks(count=21):
    return [SimpleNamespace(x=0.5, y=0.5, z=0.0) for _ in range(count)]


@pytest.fixture
def tracker_setup(tmp_path, monkeypatch):
    model_path = tmp_path / "hand_landmarker.task"
    model_path.write_bytes(b"test-model")

    landmarker = Mock()

    landmarker.detect_for_video.return_value = SimpleNamespace(
        hand_landmarks=[],
        handedness=[],
    )

    factory = Mock(return_value=landmarker)

    monkeypatch.setattr(
        hand_tracker.vision,
        "HandLandmarker",
        SimpleNamespace(create_from_options=factory),
    )

    return HandTracker(model_path), landmarker, factory


def test_missing_model_raises(tmp_path):
    tracker = HandTracker(tmp_path / "missing.task")

    with pytest.raises(TrackingError, match="Model AI tidak ditemukan"):
        tracker.open()


def test_track_before_open_raises(tmp_path):
    tracker = HandTracker(tmp_path / "model.task")

    with pytest.raises(TrackingError, match="belum diinisialisasi"):
        tracker.track(make_frame())


def test_open_close_is_idempotent(tracker_setup):
    tracker, landmarker, factory = tracker_setup

    tracker.open()
    tracker.open()

    factory.assert_called_once()

    tracker.close()
    tracker.close()

    landmarker.close.assert_called_once()


def test_track_no_hands(tracker_setup):
    tracker, _, _ = tracker_setup

    with tracker:
        result = tracker.track(make_frame())

    assert result.frame_id == 1
    assert result.captured_at_ns == 1_000_000
    assert result.hands == ()
    assert result.inference_ms >= 0


def test_track_returns_21_landmarks(tracker_setup):
    tracker, landmarker, _ = tracker_setup

    landmarker.detect_for_video.return_value = SimpleNamespace(
        hand_landmarks=[make_landmarks()],
        handedness=[
            [
                SimpleNamespace(
                    category_name="Right",
                    score=0.95,
                )
            ]
        ],
    )

    with tracker:
        result = tracker.track(make_frame())

    assert len(result.hands) == 1
    assert len(result.hands[0].landmarks) == 21
    assert result.hands[0].handedness == "Right"
    assert result.hands[0].handedness_score == 0.95


def test_unknown_handedness(tracker_setup):
    tracker, landmarker, _ = tracker_setup

    landmarker.detect_for_video.return_value = SimpleNamespace(
        hand_landmarks=[make_landmarks()],
        handedness=[],
    )

    with tracker:
        result = tracker.track(make_frame())

    assert result.hands[0].handedness == "Unknown"
    assert result.hands[0].handedness_score == 0.0


def test_invalid_landmark_count_is_ignored(tracker_setup):
    tracker, landmarker, _ = tracker_setup

    landmarker.detect_for_video.return_value = SimpleNamespace(
        hand_landmarks=[make_landmarks(20)],
        handedness=[],
    )

    with tracker:
        result = tracker.track(make_frame())

    assert result.hands == ()


def test_timestamps_are_increasing(tracker_setup):
    tracker, landmarker, _ = tracker_setup

    with tracker:
        tracker.track(make_frame(1, 1_000_000))
        tracker.track(make_frame(2, 1_500_000))

    calls = landmarker.detect_for_video.call_args_list

    first_timestamp = calls[0].args[1]
    second_timestamp = calls[1].args[1]

    assert second_timestamp > first_timestamp


def test_bgr_is_converted_to_rgb(tracker_setup):
    tracker, landmarker, _ = tracker_setup

    frame = make_frame()
    frame.image[0, 0] = [10, 20, 30]

    with tracker:
        tracker.track(frame)

    image = landmarker.detect_for_video.call_args.args[0]

    assert image.numpy_view()[0, 0].tolist() == [30, 20, 10]


def test_context_releases_model_on_error(tracker_setup):
    tracker, landmarker, _ = tracker_setup

    with pytest.raises(RuntimeError):
        with tracker:
            raise RuntimeError("Simulasi kesalahan")

    landmarker.close.assert_called_once()


def test_tracker_supports_two_hands(tracker_setup):
    tracker, _, factory = tracker_setup
    tracker.max_hands = 2

    with tracker:
        options = factory.call_args.args[0]

    assert options.num_hands == 2


def test_track_returns_two_hands(tracker_setup):
    tracker, landmarker, _ = tracker_setup
    tracker.max_hands = 2

    landmarker.detect_for_video.return_value = SimpleNamespace(
        hand_landmarks=[
            make_landmarks(),
            make_landmarks(),
        ],
        handedness=[
            [
                SimpleNamespace(
                    category_name="Left",
                    score=0.96,
                )
            ],
            [
                SimpleNamespace(
                    category_name="Right",
                    score=0.98,
                )
            ],
        ],
    )

    with tracker:
        result = tracker.track(make_frame())

    assert len(result.hands) == 2

    assert len(result.hands[0].landmarks) == 21
    assert len(result.hands[1].landmarks) == 21

    assert result.hands[0].handedness == "Left"
    assert result.hands[1].handedness == "Right"

    assert result.hands[0].handedness_score == pytest.approx(0.96)
    assert result.hands[1].handedness_score == pytest.approx(0.98)


def test_invalid_hand_does_not_remove_valid_hand(tracker_setup):
    tracker, landmarker, _ = tracker_setup
    tracker.max_hands = 2

    landmarker.detect_for_video.return_value = SimpleNamespace(
        hand_landmarks=[
            make_landmarks(20),
            make_landmarks(21),
        ],
        handedness=[
            [
                SimpleNamespace(
                    category_name="Left",
                    score=0.95,
                )
            ],
            [
                SimpleNamespace(
                    category_name="Right",
                    score=0.98,
                )
            ],
        ],
    )

    with tracker:
        result = tracker.track(make_frame())

    assert len(result.hands) == 1
    assert len(result.hands[0].landmarks) == 21
    assert result.hands[0].handedness == "Right"
