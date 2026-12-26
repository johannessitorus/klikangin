from dataclasses import replace

import pytest

from klikangin.calibration.engine import GuidedCalibration, Step, comfortable_region
from klikangin.calibration.model import CalibrationProfile
from klikangin.vision.hand_tracker import HandObservation, Landmark

POINTS = {
    Step.CENTER: (0.5, 0.5),
    Step.LEFT: (0.25, 0.5),
    Step.RIGHT: (0.75, 0.5),
    Step.TOP: (0.5, 0.25),
    Step.BOTTOM: (0.5, 0.73),
}


def pointing(x=0.5, y=0.5, side="Right"):
    """Tangan sintetis dengan telunjuk lurus dan empat jari terlipat."""
    points = [
        (0, 0.20),
        (-0.07, 0.14),
        (-0.1, 0.11),
        (-0.09, 0.14),
        (-0.08, 0.16),
        (-0.025, 0.12),
        (-0.016, 0.08),
        (-0.008, 0.04),
        (0, 0),
    ]
    for offset in (0.02, 0.06, 0.10):
        points.extend(
            [
                (offset, 0.12),
                (offset, 0.09),
                (offset + 0.01, 0.11),
                (offset + 0.02, 0.13),
            ]
        )
    return HandObservation(
        tuple(Landmark(x + dx, y + dy, 0.0) for dx, dy in points), side, 0.95
    )


class Guide:
    def __init__(self, side="Right", mirror=False):
        self.side = side
        self.session = GuidedCalibration(CalibrationProfile(mirror=mirror))
        assert self.session.check_camera(640, 480)
        self.session.select_hand(side)
        self.tick = 0
        self.x, self.y = 0.5, 0.5

    def feed(self, hands):
        self.tick += 1
        self.session.observe(self.tick * 0.04, hands, 640, 480)

    def move(self, x=0.5, y=0.5, n=9):
        # Perpindahan antartitik dilakukan bertahap supaya ID tetap sama.
        start_x, start_y = self.x, self.y
        for i in range(1, n + 1):
            self.x = start_x + (x - start_x) * min(i / 5, 1.0)
            self.y = start_y + (y - start_y) * min(i / 5, 1.0)
            self.feed((pointing(self.x, self.y, self.side),))

    def collect(self):
        for step, (x, y) in POINTS.items():
            assert self.session.phase is step, self.session.message
            self.move(1 - x if self.session.base.mirror else x, y)
            self.session.capture()
            self.move(self.x, y, 15)
        assert self.session.phase == Step.SIMULATE, self.session.message


@pytest.mark.parametrize("side,mirror", [("Left", False), ("Right", True)])
def test_guide_to_save(side, mirror):
    g = Guide(side, mirror)
    g.collect()
    session = g.session
    with pytest.raises(RuntimeError):
        session.confirm()
    g.move()
    assert session.position
    assert session.candidate.region.left == pytest.approx(0.275)
    assert session.candidate.region.bottom == pytest.approx(0.706)
    with pytest.raises(RuntimeError):
        session.save(lambda _: None)
    results = []
    candidate = session.confirm()
    session.save(results.append)
    assert results == [candidate] and candidate.dominant_hand == side
    assert session.phase == Step.SAVED and not session.samples
    with pytest.raises(RuntimeError):
        session.save(results.append)


def test_camera_and_hand_before_capture():
    s = GuidedCalibration(CalibrationProfile())
    for w, h in [(0, 480), (1, 1), (640, False), (640, 240.5)]:
        assert not s.check_camera(w, h)
    with pytest.raises(RuntimeError):
        s.capture()
    assert s.check_camera(640, 480)
    with pytest.raises(ValueError):
        s.select_hand("Unknown")
    s.select_hand("Left")
    assert s.phase == Step.CENTER and not s.samples


def test_hold_and_outlier():
    g = Guide()
    g.move()
    s = g.session
    s.capture()
    g.move(n=5)
    assert 0 < len(s.window) < 9
    g.feed((pointing(0.55),))
    assert not s.window and not s.collecting and not s.samples
    s.capture()
    g.move(n=15)
    assert s.phase is Step.LEFT
    s.repeat()
    assert not s.window and not s.samples and s.phase is Step.CENTER


@pytest.mark.parametrize(
    "kind",
    [
        "absent",
        "multiple",
        "side",
        "jump",
        "gap",
        "nan",
        "score",
        "time",
        "shape",
        "malformed",
    ],
)
def test_discard_after_bad_frame(kind):
    g = Guide()
    s = g.session
    s.capture()
    g.move(n=20)
    assert s.samples
    hand = pointing()
    if kind == "gap":
        g.tick += 8
    if kind == "time":
        g.tick -= 1
    if kind == "nan":
        hand = replace(
            hand, landmarks=(*hand.landmarks[:20], Landmark(0.5, 0.5, float("nan")))
        )
    hands = {
        "absent": (),
        "multiple": (hand, hand),
        "side": (pointing(side="Left"),),
        "jump": (pointing(0.8),),
        "score": (replace(hand, handedness_score=0.2),),
        "malformed": (replace(hand, landmarks=()),),
    }.get(kind, (hand,))
    if kind == "shape":
        s.observe(0.86, hands, 480, 640)
    else:
        g.feed(hands)
    assert s.phase in (Step.CENTER, Step.CAMERA) and not s.samples and not s.window


@pytest.mark.parametrize(
    "values",
    [
        {},
        {Step.LEFT: (0.49, 0.5)},
        {Step.TOP: (0.5, 0.48)},
        {Step.RIGHT: (0.26, 0.5)},
        {Step.LEFT: (0.22, 0.8)},
        {Step.CENTER: (float("nan"), 0.5)},
    ],
)
def test_reject_bad_range(values):
    with pytest.raises(ValueError):
        comfortable_region({**POINTS, **values} if values else {})


def test_cancel_is_terminal():
    g = Guide()
    g.collect()
    g.session.cancel()
    assert g.session.candidate is None
    with pytest.raises(RuntimeError):
        g.session.save(lambda _: pytest.fail())
    with pytest.raises(RuntimeError):
        g.session.capture()
