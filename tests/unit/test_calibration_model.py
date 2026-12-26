from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta

import pytest

from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.control.cursor_mapping import CursorMappingConfig, InputRegion
from klikangin.control.cursor_smoothing import CursorSmoothingConfig
from klikangin.gestures.active_hand_selector import ActiveHandConfig


def test_default_configs():
    p = CalibrationProfile()
    assert p.created_at == p.updated_at and p.created_at.tzinfo == UTC
    assert p.profile_id != CalibrationProfile().profile_id
    assert p.mapping_config == CursorMappingConfig()
    assert p.smoothing_config == CursorSmoothingConfig()
    assert p.hand_config == ActiveHandConfig(preferred_hand="Right")
    with pytest.raises(FrozenInstanceError):
        p.mirror = False


def test_revise_profile():
    p = CalibrationProfile(camera_id=2)
    area = InputRegion(0.1, 0.8, 0.2, 0.9)
    left = p.revise(
        dominant_hand="Left", region=area, orientation=Orientation.LEFT, mirror=False
    )
    assert left.profile_id == p.profile_id and left.created_at == p.created_at
    assert left.updated_at >= p.updated_at and left.camera_id == 2
    assert left.hand_config.preferred_hand == "Left"
    assert left.mapping_config == CursorMappingConfig(area, False)


@pytest.mark.parametrize(
    "key,value",
    [
        ("profile_id", ""),
        ("profile_id", "../foo"),
        ("profile_id", "a" * 65),
        ("camera_id", True),
        ("camera_id", -1),
        ("dominant_hand", "left"),
        ("dominant_hand", None),
        ("region", (0.1, 0.5, 0.1, 0.5)),
        ("orientation", 90),
        ("mirror", 1),
        ("sensitivity", float("nan")),
        ("smoothing", float("inf")),
        ("sensitivity", True),
        ("display_id", "secondary"),
        ("schema_version", True),
        ("schema_version", 2),
        ("created_at", datetime(2025, 1, 1)),
        ("updated_at", datetime.now(UTC) - timedelta(days=1)),
    ],
)
def test_reject_invalid_profile(key, value):
    with pytest.raises(ValueError):
        replace(CalibrationProfile(), **{key: value})
