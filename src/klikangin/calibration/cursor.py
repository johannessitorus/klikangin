"""Transformasi tunggal dari kamera ke ruang kerja dan layar simulasi."""

from klikangin.calibration.model import CalibrationProfile, Orientation, bounded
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


def valid_point(point: object) -> bool:
    return (
        isinstance(point, tuple)
        and len(point) == 2
        and all(bounded(v, 0, 1) for v in point)
    )


def _gain(value: float, gain: float) -> float:
    """Kurva monotonik dengan kemiringan pusat yang dapat diatur dan ujung tetap."""
    if value in (0.0, 0.5, 1.0) or gain == 1.0:
        return value
    delta = 2 * value - 1
    adjusted = gain * delta / (1 + (gain - 1) * abs(delta))
    return max(0.0, min(1.0, (adjusted + 1) / 2))


class ProfileMapper(CursorMapper):
    """Terima koordinat mentah. CursorMapper melakukan mirror satu kali."""

    def __init__(self, profile: CalibrationProfile) -> None:
        if not isinstance(profile, CalibrationProfile):
            raise ValueError("Profil tidak valid.")
        super().__init__(profile.mapping_config)
        self.profile = profile

    def map(self, point: Point | None) -> CursorPosition | None:
        if not valid_point(point):
            return None
        position = super().map(orient(point, self.profile.orientation))
        if position is None:
            return None
        gain = self.profile.sensitivity
        return CursorPosition(_gain(position.x, gain), _gain(position.y, gain))


class PracticeCursor:
    """Kursor lokal. Sampel pertama hanya membentuk acuan posisi."""

    def __init__(self, profile: CalibrationProfile) -> None:
        self.profile = profile
        self.mapper = ProfileMapper(profile)
        self.filter = CursorSmoother(profile.smoothing_config)

    def configure(self, *, sensitivity: float, smoothing: float) -> None:
        """Buat filter baru sebelum membuang konfigurasi yang telah divalidasi."""
        profile = self.profile.revise(sensitivity=sensitivity, smoothing=smoothing)
        self.profile = profile
        self.mapper = ProfileMapper(profile)
        self.filter = CursorSmoother(profile.smoothing_config)

    def update(self, timestamp: float, tip: Point | None) -> CursorPosition | None:
        if not bounded(timestamp, 0, 1e12):
            self.filter.reset()
            return None
        prev = self.filter.position
        mapped = self.mapper.map(tip)
        value = self.filter.update(timestamp, mapped)
        return value if prev else None
