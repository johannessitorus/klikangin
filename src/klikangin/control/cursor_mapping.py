from dataclasses import dataclass, field
from math import isfinite

MIN_REGION_SPAN = 0.20


def _valid_coordinate(value: object) -> bool:
    """Memvalidasi koordinat ternormalisasi."""

    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
        and 0 <= value <= 1
    )


def _clamp(value: float) -> float:
    """Membatasi nilai ke rentang 0-1."""

    return max(0.0, min(1.0, value))


@dataclass(frozen=True, slots=True)
class InputRegion:
    """Area aktif tangan pada tampilan kamera."""

    left: float = 0.15
    right: float = 0.85
    top: float = 0.15
    bottom: float = 0.85

    def __post_init__(self) -> None:
        coordinates = (
            self.left,
            self.right,
            self.top,
            self.bottom,
        )

        if not all(_valid_coordinate(value) for value in coordinates):
            raise ValueError("Koordinat input region tidak valid.")

        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError("Batas input region tidak valid.")

        if self.width < MIN_REGION_SPAN - 1e-9 or self.height < MIN_REGION_SPAN - 1e-9:
            raise ValueError("Ukuran input region terlalu kecil.")

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top


@dataclass(frozen=True, slots=True)
class CursorPosition:
    """Posisi kursor dalam koordinat layar ternormalisasi."""

    x: float
    y: float

    def __post_init__(self) -> None:
        if not (_valid_coordinate(self.x) and _valid_coordinate(self.y)):
            raise ValueError("Posisi kursor tidak valid.")


@dataclass(frozen=True, slots=True)
class CursorMappingConfig:
    """Konfigurasi pemetaan posisi tangan."""

    region: InputRegion = field(default_factory=InputRegion)

    mirror_x: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.region, InputRegion):
            raise ValueError("Input region tidak valid.")

        if not isinstance(self.mirror_x, bool):
            raise ValueError("Konfigurasi mirror tidak valid.")


class CursorMapper:
    """Memetakan ujung telunjuk ke koordinat layar."""

    def __init__(
        self,
        config: CursorMappingConfig | None = None,
    ) -> None:
        self.config = config or CursorMappingConfig()

    def map(
        self,
        position: tuple[float, float] | None,
    ) -> CursorPosition | None:
        """Memetakan posisi landmark mentah dari MediaPipe."""

        if not isinstance(position, tuple) or len(position) != 2:
            return None

        x, y = position

        if not (_valid_coordinate(x) and _valid_coordinate(y)):
            return None

        if self.config.mirror_x:
            x = 1.0 - x

        region = self.config.region

        normalized_x = (x - region.left) / region.width

        normalized_y = (y - region.top) / region.height

        return CursorPosition(
            x=_clamp(normalized_x),
            y=_clamp(normalized_y),
        )
