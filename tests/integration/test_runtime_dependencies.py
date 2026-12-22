import cv2
import numpy as np
import pytest
from mediapipe.tasks.python.vision import HandLandmarker
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickView

pytestmark = pytest.mark.integration


def test_opencv_numpy_integration():
    image = np.zeros((480, 640, 3), dtype=np.uint8)

    result = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

    assert result.shape == (480, 640, 3)
    assert result.dtype == np.uint8


def test_mediapipe_api_available():
    assert callable(HandLandmarker.create_from_options)


def test_qml_api_available():
    assert callable(QQmlApplicationEngine)
    assert callable(QQuickView)
