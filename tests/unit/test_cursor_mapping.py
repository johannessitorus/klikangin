import pytest

from klikangin.control.cursor_mapping import (
    CursorMapper,
    CursorMappingConfig,
    CursorPosition,
    InputRegion,
)
from klikangin.platform.windows.input_backend import (
    INPUT_MOUSE,
    MOUSEEVENTF_ABSOLUTE,
    MOUSEEVENTF_MOVE,
    MOUSEEVENTF_VIRTUALDESK,
    build_normalized_move,
)


def test_default_region():
    region = InputRegion()

    assert region.width == pytest.approx(0.70)
    assert region.height == pytest.approx(0.70)


def test_map_center():
    mapper = CursorMapper()

    result = mapper.map((0.5, 0.5))

    assert result is not None
    assert result.x == pytest.approx(0.5)
    assert result.y == pytest.approx(0.5)


@pytest.mark.parametrize(
    "position,expected",
    [
        ((0.85, 0.15), (0.0, 0.0)),
        ((0.15, 0.15), (1.0, 0.0)),
        ((0.85, 0.85), (0.0, 1.0)),
        ((0.15, 0.85), (1.0, 1.0)),
    ],
)
def test_mapping_corners(position, expected):
    mapper = CursorMapper()

    result = mapper.map(position)

    assert result is not None
    assert result.x == pytest.approx(expected[0])
    assert result.y == pytest.approx(expected[1])


def test_mapping_axis_direction():
    mapper = CursorMapper()

    first = mapper.map((0.60, 0.40))
    second = mapper.map((0.40, 0.60))

    assert first is not None
    assert second is not None

    assert second.x > first.x
    assert second.y > first.y


@pytest.mark.parametrize(
    "position,expected",
    [
        ((1.0, 0.5), (0.0, 0.5)),
        ((0.0, 0.5), (1.0, 0.5)),
        ((0.5, 0.0), (0.5, 0.0)),
        ((0.5, 1.0), (0.5, 1.0)),
    ],
)
def test_clamping_outside_active_region(
    position,
    expected,
):
    mapper = CursorMapper()

    result = mapper.map(position)

    assert result is not None
    assert result.x == pytest.approx(expected[0])
    assert result.y == pytest.approx(expected[1])


def test_mirror_disabled():
    mapper = CursorMapper(
        CursorMappingConfig(
            mirror_x=False,
        )
    )

    result = mapper.map((0.15, 0.5))

    assert result is not None
    assert result.x == pytest.approx(0.0)
    assert result.y == pytest.approx(0.5)


def test_custom_region():
    mapper = CursorMapper(
        CursorMappingConfig(
            region=InputRegion(
                left=0.10,
                right=0.70,
                top=0.20,
                bottom=0.80,
            ),
        )
    )

    result = mapper.map((0.60, 0.50))

    assert result is not None
    assert result.x == pytest.approx(0.5)
    assert result.y == pytest.approx(0.5)


@pytest.mark.parametrize(
    "position",
    [
        None,
        (),
        (0.5,),
        (0.5, 0.5, 0.5),
        (-0.1, 0.5),
        (0.5, 1.1),
        (float("nan"), 0.5),
        (0.5, float("inf")),
        (True, 0.5),
        ("0.5", 0.5),
    ],
)
def test_invalid_positions(position):
    mapper = CursorMapper()

    assert mapper.map(position) is None


@pytest.mark.parametrize(
    "config",
    [
        {"left": -0.01},
        {"right": 1.01},
        {"top": float("nan")},
        {"bottom": float("inf")},
        {"left": 0.90, "right": 0.10},
        {"left": 0.40, "right": 0.50},
        {"top": 0.80, "bottom": 0.20},
    ],
)
def test_invalid_regions(config):
    with pytest.raises(ValueError):
        InputRegion(**config)


@pytest.mark.parametrize(
    "config",
    [
        {"region": None},
        {"mirror_x": 1},
    ],
)
def test_invalid_mapping_config(config):
    with pytest.raises(ValueError):
        CursorMappingConfig(**config)


@pytest.mark.parametrize(
    "x,y",
    [
        (-0.1, 0.5),
        (0.5, float("inf")),
        (True, 0.5),
    ],
)
def test_invalid_mapped_cursor(x, y):
    with pytest.raises(ValueError):
        CursorPosition(x=x, y=y)


@pytest.mark.parametrize(
    "position,expected",
    [
        ((0.0, 0.0), (0, 0)),
        ((0.5, 0.5), (32768, 32768)),
        ((1.0, 1.0), (65535, 65535)),
    ],
)
def test_normalized_move_creates_primary_monitor_packet(
    position,
    expected,
):
    event = build_normalized_move(*position)

    assert event.type == INPUT_MOUSE
    assert event.mi.dx == expected[0]
    assert event.mi.dy == expected[1]

    assert event.mi.dwFlags == (MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE)

    assert not (event.mi.dwFlags & MOUSEEVENTF_VIRTUALDESK)


@pytest.mark.parametrize(
    "x,y",
    [
        (-0.01, 0.5),
        (0.5, 1.01),
        (float("nan"), 0.5),
        (0.5, float("inf")),
        (True, 0.5),
        ("0.5", 0.5),
    ],
)
def test_invalid_normalized_move(x, y):
    with pytest.raises(ValueError):
        build_normalized_move(x, y)


def test_mapper_to_input():
    mapper = CursorMapper()

    position = mapper.map((0.85, 0.15))

    assert position is not None

    event = build_normalized_move(
        position.x,
        position.y,
    )

    assert event.mi.dx == 0
    assert event.mi.dy == 0
