"""Transformasi tunggal dari kamera ke ruang kerja dan layar simulasi."""

from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.control.cursor_mapping import CursorMapper, CursorPosition
from klikangin.control.cursor_smoothing import CursorSmoother

type Point = tuple[float, float]


def orient(point: Point, orientation: Orientation) -> Point:
    x, y = point
    if orientation is Orientation.RIGHT:
        return 1 - y, x
    if orientation is Orientation.INVERTED:
        return 1 - x, 1 - y
    if orientation is Orientation.LEFT:
        return y, 1 - x
    return x, y


def preview_point(point: Point, profile: CalibrationProfile) -> Point:
    x, y = orient(point, profile.orientation)
    return (1 - x if profile.mirror else x, y)


class PracticeCursor:
    """Kursor lokal. Sampel pertama hanya membentuk acuan posisi."""

    def __init__(self, profile: CalibrationProfile) -> None:
        self.profile = profile
        self.mapper = CursorMapper(profile.mapping_config)
        self.filter = CursorSmoother(profile.smoothing_config)

    def update(self, timestamp: float, tip: Point | None) -> CursorPosition | None:
        prev = self.filter.position
        mapped = self.mapper.map(orient(tip, self.profile.orientation)) if tip else None
        value = self.filter.update(timestamp, mapped)
        return value if prev else None
