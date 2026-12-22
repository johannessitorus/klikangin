from dataclasses import dataclass
from time import monotonic_ns

import cv2
import numpy as np
from numpy.typing import NDArray


class CameraError(RuntimeError):
    """Kesalahan saat mengakses kamera."""


@dataclass(frozen=True, slots=True)
class CameraConfig:
    index: int = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    backend: int = cv2.CAP_MSMF


@dataclass(slots=True)
class CameraFrame:
    frame_id: int
    captured_at_ns: int
    image: NDArray[np.uint8]


class Camera:
    def __init__(self, config: CameraConfig | None = None):
        self.config = config or CameraConfig()
        self._capture = None
        self._frame_id = 0

    def open(self) -> None:
        if self._capture is not None:
            return

        capture = cv2.VideoCapture(
            self.config.index,
            self.config.backend,
        )

        try:
            if not capture.isOpened():
                raise CameraError("Kamera tidak dapat dibuka.")

            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
            capture.set(cv2.CAP_PROP_FPS, self.config.fps)

        except Exception:
            capture.release()
            raise

        self._capture = capture
        self._frame_id = 0

    def read(self) -> CameraFrame:
        if self._capture is None:
            raise CameraError("Kamera belum dibuka.")

        success, image = self._capture.read()

        if not success or image is None or image.size == 0:
            raise CameraError("Gagal membaca frame kamera.")

        self._frame_id += 1

        return CameraFrame(
            frame_id=self._frame_id,
            captured_at_ns=monotonic_ns(),
            image=image,
        )

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *_):
        self.close()
