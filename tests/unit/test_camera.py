from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from klikangin.vision.camera import Camera, CameraConfig, CameraError


@pytest.fixture
def capture_mock(monkeypatch):
    capture = Mock()

    capture.isOpened.return_value = True
    capture.read.return_value = (
        True,
        np.zeros((480, 640, 3), dtype=np.uint8),
    )

    factory = Mock(return_value=capture)

    monkeypatch.setattr(cv2, "VideoCapture", factory)

    return capture, factory


def test_open_configures_capture(capture_mock):
    capture, factory = capture_mock

    config = CameraConfig(
        index=1,
        width=320,
        height=240,
        fps=15,
        backend=cv2.CAP_DSHOW,
    )

    with Camera(config):
        factory.assert_called_once_with(1, cv2.CAP_DSHOW)

        capture.set.assert_any_call(cv2.CAP_PROP_FRAME_WIDTH, 320)
        capture.set.assert_any_call(cv2.CAP_PROP_FRAME_HEIGHT, 240)
        capture.set.assert_any_call(cv2.CAP_PROP_FPS, 15)

    capture.release.assert_called_once()


def test_read_returns_frame_and_increments_id(capture_mock):
    with Camera() as camera:
        first = camera.read()
        second = camera.read()

        assert first.frame_id == 1
        assert second.frame_id == 2

        assert first.image.shape == (480, 640, 3)
        assert first.image.dtype == np.uint8

        assert second.captured_at_ns >= first.captured_at_ns


def test_read_before_open_raises():
    camera = Camera()

    with pytest.raises(CameraError, match="Kamera belum dibuka"):
        camera.read()


def test_open_failure_releases_capture(capture_mock):
    capture, _ = capture_mock

    capture.isOpened.return_value = False

    camera = Camera()

    with pytest.raises(CameraError, match="Kamera tidak dapat dibuka"):
        camera.open()

    capture.release.assert_called_once()


@pytest.mark.parametrize(
    "success,image",
    [
        (False, None),
        (True, None),
        (True, np.empty((0, 0, 3), dtype=np.uint8)),
    ],
)
def test_read_failure_raises(capture_mock, success, image):
    capture, _ = capture_mock

    capture.read.return_value = (success, image)

    with Camera() as camera:
        with pytest.raises(CameraError, match="Gagal membaca frame"):
            camera.read()


def test_context_releases_camera_on_error(capture_mock):
    capture, _ = capture_mock

    capture.read.return_value = (False, None)

    with pytest.raises(CameraError):
        with Camera() as camera:
            camera.read()

    capture.release.assert_called_once()


def test_open_close_is_idempotent(capture_mock):
    capture, factory = capture_mock

    camera = Camera()

    camera.open()
    camera.open()

    factory.assert_called_once()

    camera.close()
    camera.close()

    capture.release.assert_called_once()


def test_reopen_resets_frame_id(capture_mock):
    camera = Camera()

    with camera:
        assert camera.read().frame_id == 1
        assert camera.read().frame_id == 2

    with camera:
        assert camera.read().frame_id == 1
