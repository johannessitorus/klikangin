from math import hypot

import pytest

from klikangin.calibration.cursor import PracticeCursor, ProfileMapper, preview_point
from klikangin.calibration.model import (
    MAX_SENSITIVITY,
    MAX_SMOOTHING,
    MIN_SENSITIVITY,
    MIN_SMOOTHING,
    CalibrationProfile,
    Orientation,
)
from klikangin.control.cursor_mapping import CursorMapper, InputRegion
from klikangin.control.cursor_smoothing import CursorSmoothingConfig


@pytest.mark.parametrize(
    "orientation,expected",
    [
        (Orientation.NORMAL, (0.2, 0.3)),
        (Orientation.RIGHT, (0.7, 0.2)),
        (Orientation.LEFT, (0.3, 0.8)),
        (Orientation.INVERTED, (0.8, 0.7)),
    ],
)
@pytest.mark.parametrize("mirror", [True, False])
def test_preview_and_cursor_share_one_transform(orientation, expected, mirror):
    profile = CalibrationProfile(
        region=InputRegion(0, 1, 0, 1), orientation=orientation, mirror=mirror
    )
    actual = ProfileMapper(profile).map((0.2, 0.3))
    x, y = expected
    assert (actual.x, actual.y) == pytest.approx((1 - x if mirror else x, y))
    assert preview_point((0.2, 0.3), profile) == pytest.approx((actual.x, actual.y))


@pytest.mark.parametrize("gain", [MIN_SENSITIVITY, 1.0, MAX_SENSITIVITY])
def test_gain_preserves_screen_and_safety(gain):
    profile = CalibrationProfile(
        sensitivity=gain, mirror=False, region=InputRegion(0, 1, 0, 1)
    )
    cursor = PracticeCursor(profile)
    config = cursor.filter.config
    default = CursorSmoothingConfig()
    assert (
        config.max_speed == default.max_speed and config.dead_zone == default.dead_zone
    )
    assert config.max_gap == default.max_gap
    points = [cursor.mapper.map((i / 100, 0.5)).x for i in range(101)]
    assert points[0] == 0 and points[50] == 0.5 and points[-1] == 1
    assert all(a < b for a, b in zip(points, points[1:]))
    if gain == 1:
        assert points[65] == 0.65
    else:
        assert (points[65] > 0.65) == (gain > 1)
    assert cursor.update(0.1, (0.5, 0.5)) is None
    result = cursor.update(0.12, (1.0, 0.0))
    assert hypot(result.x - 0.5, result.y - 0.5) <= config.max_speed * 0.02 + 1e-8
    assert cursor.update(0.5, (0.0, 0.0)) is None
    assert cursor.update(0.54, (0.0, 0.0)) is None


@pytest.mark.parametrize("point", [(0.01, 0.1), (0.85, 0.8), (0.27, 0.49), (0.8, 0.35)])
def test_default_identical_to_existing_mapper(point):
    assert ProfileMapper(CalibrationProfile()).map(point) == CursorMapper().map(point)


@pytest.mark.parametrize(
    "value", [False, -0.5, 0, 0.499, 2.001, float("inf"), float("nan")]
)
def test_invalid_gain(value):
    with pytest.raises(ValueError):
        CalibrationProfile(sensitivity=value)


@pytest.mark.parametrize("value", [True, 0.019, 0.201, float("-inf"), float("nan")])
def test_invalid_smoothing(value):
    with pytest.raises(ValueError):
        CalibrationProfile(smoothing=value)


@pytest.mark.parametrize(
    "tip", [None, (), (float("nan"), 0.5), (-0.1, 0.2), (True, 0.1), (0.1, 1.2)]
)
def test_invalid_sample_resets_filter(tip):
    cursor = PracticeCursor(CalibrationProfile())
    cursor.update(1.0, (0.5, 0.5))
    assert cursor.update(1.02, tip) is None
    assert cursor.update(1.04, (0.8, 0.7)) is None


def test_tuning_needs_new_anchor():
    profile = CalibrationProfile(smoothing=MIN_SMOOTHING)
    cursor = PracticeCursor(profile)
    cursor.update(0.0, (0.5, 0.5))
    assert cursor.update(0.08, (0.45, 0.5)).x > 0.54
    cursor.configure(sensitivity=1, smoothing=MAX_SMOOTHING)
    assert cursor.filter.position is None
    assert cursor.update(0.10, (0.5, 0.5)) is None
    assert cursor.update(0.18, (0.45, 0.5)).x < 0.54
    previous = cursor.filter.position
    assert cursor.update(0.19, (0.484, 0.5)) == previous
    with pytest.raises(ValueError):
        cursor.configure(sensitivity=4, smoothing=0.1)
    assert cursor.filter.position == previous
