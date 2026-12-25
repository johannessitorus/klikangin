from math import exp, hypot
from statistics import mean

import pytest

from klikangin.control.cursor_mapping import CursorPosition
from klikangin.control.cursor_smoothing import (
    CursorSmoother,
    CursorSmoothingConfig,
)


def test_initial_position_none():
    smoother = CursorSmoother()

    assert smoother.position is None


def test_first_sample_seeds_position():
    smoother = CursorSmoother()
    position = CursorPosition(0.5, 0.5)

    result = smoother.update(0.0, position)

    assert result == position
    assert smoother.position == position


def test_ema_formula():
    smoother = CursorSmoother(
        CursorSmoothingConfig(
            time_constant=0.10,
            dead_zone=0.0,
            max_speed=100.0,
        )
    )

    smoother.update(
        0.0,
        CursorPosition(0.0, 0.0),
    )

    result = smoother.update(
        0.10,
        CursorPosition(1.0, 1.0),
    )

    expected = 1.0 - exp(-1.0)

    assert result is not None
    assert result.x == pytest.approx(expected)
    assert result.y == pytest.approx(expected)


def test_same_elapsed_time():
    config = CursorSmoothingConfig(
        time_constant=0.10,
        dead_zone=0.0,
        max_speed=100.0,
    )

    first = CursorSmoother(config)
    second = CursorSmoother(config)

    initial = CursorPosition(0.0, 0.0)
    target = CursorPosition(1.0, 1.0)

    first.update(0.0, initial)
    second.update(0.0, initial)

    result_a = first.update(0.10, target)

    second.update(0.05, target)
    result_b = second.update(0.10, target)

    assert result_a is not None
    assert result_b is not None

    assert result_a.x == pytest.approx(result_b.x)
    assert result_a.y == pytest.approx(result_b.y)


def test_dead_zone_ignores_small_movement():
    smoother = CursorSmoother()

    initial = CursorPosition(0.5, 0.5)

    smoother.update(0.0, initial)

    result = smoother.update(
        0.05,
        CursorPosition(0.501, 0.501),
    )

    assert result == initial


def test_zero_dead_zone_allows_small_movement():
    smoother = CursorSmoother(
        CursorSmoothingConfig(
            dead_zone=0.0,
        )
    )

    smoother.update(
        0.0,
        CursorPosition(0.5, 0.5),
    )

    result = smoother.update(
        0.05,
        CursorPosition(0.501, 0.5),
    )

    assert result is not None
    assert result.x > 0.5


def test_speed_limit():
    smoother = CursorSmoother(
        CursorSmoothingConfig(
            time_constant=0.01,
            max_speed=1.0,
            dead_zone=0.0,
        )
    )

    smoother.update(
        0.0,
        CursorPosition(0.0, 0.0),
    )

    result = smoother.update(
        0.10,
        CursorPosition(1.0, 0.0),
    )

    assert result is not None
    assert result.x == pytest.approx(0.10)
    assert result.y == 0.0


def test_diagonal_speed_limit():
    smoother = CursorSmoother(
        CursorSmoothingConfig(
            time_constant=0.01,
            max_speed=1.0,
            dead_zone=0.0,
        )
    )

    smoother.update(
        0.0,
        CursorPosition(0.0, 0.0),
    )

    result = smoother.update(
        0.10,
        CursorPosition(1.0, 1.0),
    )

    assert result is not None

    assert hypot(
        result.x,
        result.y,
    ) == pytest.approx(0.10)


def test_converges_toward_target():
    smoother = CursorSmoother()

    smoother.update(
        0.0,
        CursorPosition(0.0, 0.0),
    )

    target = CursorPosition(0.8, 0.6)

    for index in range(1, 101):
        result = smoother.update(
            index * 0.03,
            target,
        )

    assert result is not None

    assert (
        hypot(
            result.x - target.x,
            result.y - target.y,
        )
        <= smoother.config.dead_zone
    )


def test_reduces_jitter():
    smoother = CursorSmoother(
        CursorSmoothingConfig(
            time_constant=0.06,
            dead_zone=0.0,
            max_speed=10.0,
        )
    )

    smoother.update(
        0.0,
        CursorPosition(0.5, 0.5),
    )

    raw_errors = []
    filtered_errors = []

    for index in range(1, 41):
        x = 0.48 if index % 2 == 0 else 0.52

        result = smoother.update(
            index * 0.03,
            CursorPosition(x, 0.5),
        )

        assert result is not None

        raw_errors.append(abs(x - 0.5))

        filtered_errors.append(abs(result.x - 0.5))

    assert mean(filtered_errors) < mean(raw_errors)


@pytest.mark.parametrize(
    "position",
    [
        None,
        (0.1, 0.1),
        object(),
    ],
)
def test_invalid_position_resets_filter(position):
    smoother = CursorSmoother()

    smoother.update(
        0.0,
        CursorPosition(0.5, 0.5),
    )

    result = smoother.update(
        0.05,
        position,
    )

    assert result is None
    assert smoother.position is None


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_timestamp_resets_filter(timestamp):
    smoother = CursorSmoother()

    smoother.update(
        0.10,
        CursorPosition(0.5, 0.5),
    )

    result = smoother.update(
        timestamp,
        CursorPosition(0.8, 0.8),
    )

    assert result is None
    assert smoother.position is None


@pytest.mark.parametrize(
    "timestamp",
    [
        0.10,
        0.09,
    ],
)
def test_duplicate_backward_timestamp(timestamp):
    smoother = CursorSmoother()

    smoother.update(
        0.10,
        CursorPosition(0.5, 0.5),
    )

    result = smoother.update(
        timestamp,
        CursorPosition(0.8, 0.8),
    )

    assert result is None

    # Timestamp lama tetap tidak diizinkan.
    assert (
        smoother.update(
            0.095,
            CursorPosition(0.8, 0.8),
        )
        is None
    )

    target = CursorPosition(0.8, 0.8)

    assert (
        smoother.update(
            0.15,
            target,
        )
        == target
    )


def test_large_gap_resets_filter():
    smoother = CursorSmoother()

    smoother.update(
        0.0,
        CursorPosition(0.2, 0.2),
    )

    result = smoother.update(
        0.30,
        CursorPosition(0.8, 0.8),
    )

    assert result is None
    assert smoother.position is None

    target = CursorPosition(0.8, 0.8)

    assert (
        smoother.update(
            0.35,
            target,
        )
        == target
    )


def test_manual_reset():
    smoother = CursorSmoother()

    smoother.update(
        10.0,
        CursorPosition(0.5, 0.5),
    )

    smoother.reset()

    assert smoother.position is None

    target = CursorPosition(0.1, 0.1)

    assert (
        smoother.update(
            0.0,
            target,
        )
        == target
    )


@pytest.mark.parametrize(
    "config",
    [
        {"time_constant": 0.0},
        {"time_constant": -0.01},
        {"time_constant": float("nan")},
        {"dead_zone": -0.01},
        {"dead_zone": 0.06},
        {"dead_zone": float("inf")},
        {"max_speed": 0.0},
        {"max_speed": -1.0},
        {"max_gap": 0.0},
        {"max_gap": float("inf")},
    ],
)
def test_invalid_smoothing_config(config):
    with pytest.raises(ValueError):
        CursorSmoothingConfig(**config)


def test_output_stays_within_bounds():
    smoother = CursorSmoother()

    smoother.update(
        0.0,
        CursorPosition(0.0, 0.0),
    )

    for index in range(1, 51):
        target = CursorPosition(1.0, 1.0) if index % 2 else CursorPosition(0.0, 0.0)

        result = smoother.update(
            index * 0.02,
            target,
        )

        assert result is not None
        assert 0 <= result.x <= 1
        assert 0 <= result.y <= 1
