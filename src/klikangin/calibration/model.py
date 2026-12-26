"""Profil kalibrasi tanpa status izin atau data pengamatan."""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from enum import IntEnum
from re import fullmatch
from typing import Literal
from uuid import uuid4

from klikangin.control.cursor_mapping import CursorMappingConfig, InputRegion
from klikangin.control.cursor_smoothing import CursorSmoothingConfig
from klikangin.gestures.active_hand_selector import ActiveHandConfig

SCHEMA_VERSION = 1
PRIMARY_DISPLAY = "primary"
MIN_SENSITIVITY = 0.5
MAX_SENSITIVITY = 2.0
MIN_SMOOTHING = 0.02
MAX_SMOOTHING = 0.20

type Side = Literal["Left", "Right"]


class Orientation(IntEnum):
    """Rotasi searah jarum jam sebelum pencerminan horizontal."""

    NORMAL = 0
    RIGHT = 90
    INVERTED = 180
    LEFT = 270


def utc_now() -> datetime:
    return datetime.now(UTC)


def validate_id(value: str) -> None:
    if type(value) is not str or not fullmatch(r"[A-Za-z0-9_-]{1,64}", value):
        raise ValueError("Identitas profil tidak valid.")


def bounded(value: float, minimum: float, maximum: float) -> bool:
    return type(value) in (float, int) and minimum <= value <= maximum


@dataclass(frozen=True, slots=True)
class CalibrationProfile:
    """Area berada dalam koordinat pratinjau. Kamera memakai indeks lokal."""

    profile_id: str = field(default_factory=lambda: uuid4().hex)
    camera_id: int = 0
    dominant_hand: Side = "Right"
    region: InputRegion = field(default_factory=InputRegion)
    orientation: Orientation = Orientation.NORMAL
    mirror: bool = True
    sensitivity: float = 1.0
    smoothing: float = CursorSmoothingConfig().time_constant
    display_id: str = PRIMARY_DISPLAY
    schema_version: int = SCHEMA_VERSION
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime | None = None

    def __post_init__(self) -> None:
        validate_id(self.profile_id)
        if type(self.camera_id) is not int or not 0 <= self.camera_id <= 2**31 - 1:
            raise ValueError("Indeks kamera tidak valid.")
        if type(self.dominant_hand) is not str or self.dominant_hand not in (
            "Left",
            "Right",
        ):
            raise ValueError("Tangan dominan tidak valid.")
        if (
            type(self.region) is not InputRegion
            or type(self.orientation) is not Orientation
            or type(self.mirror) is not bool
        ):
            raise ValueError("Wilayah atau orientasi pratinjau tidak valid.")
        if not bounded(
            self.sensitivity, MIN_SENSITIVITY, MAX_SENSITIVITY
        ) or not bounded(self.smoothing, MIN_SMOOTHING, MAX_SMOOTHING):
            raise ValueError("Sensitivitas atau penghalusan di luar batas.")
        if type(self.display_id) is not str or self.display_id != PRIMARY_DISPLAY:
            raise ValueError("Hanya layar utama yang didukung.")
        if (
            type(self.schema_version) is not int
            or self.schema_version != SCHEMA_VERSION
        ):
            raise ValueError("Versi profil tidak didukung.")
        if self.updated_at is None:
            object.__setattr__(self, "updated_at", self.created_at)
        for stamp in (self.created_at, self.updated_at):
            if type(stamp) is not datetime or stamp.tzinfo is not UTC:
                raise ValueError("Waktu profil harus dalam UTC.")
        if self.updated_at < self.created_at:
            raise ValueError("Urutan waktu profil tidak valid.")

    @property
    def mapping_config(self) -> CursorMappingConfig:
        return CursorMappingConfig(region=self.region, mirror_x=self.mirror)

    @property
    def smoothing_config(self) -> CursorSmoothingConfig:
        return CursorSmoothingConfig(time_constant=self.smoothing)

    @property
    def hand_config(self) -> ActiveHandConfig:
        return ActiveHandConfig(preferred_hand=self.dominant_hand)

    def revise(self, **changes: object) -> "CalibrationProfile":
        """Buat revisi baru dengan identitas dan waktu pembuatan yang sama."""
        return replace(
            self,
            profile_id=self.profile_id,
            created_at=self.created_at,
            updated_at=max(utc_now(), self.updated_at + timedelta(microseconds=1)),
            **changes,
        )
