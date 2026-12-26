"""Regresi alur kalibrasi hingga pemilihan profil latihan."""

import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest
from test_calibration_engine import Guide, pointing

from klikangin.calibration.engine import Step
from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.calibration.practice import TARGETS, CalibrationPractice
from klikangin.control.core import CoreEngine
from klikangin.control.dispatcher import PracticeBackend
from klikangin.gestures.safety_controller import SafetyState
from klikangin.storage.calibration import CorruptProfiles, ProfileStore


@pytest.mark.parametrize("side,mirror", [("Left", True), ("Right", False)])
def test_synthetic_calibration_to_disabled_session(tmp_path, side, mirror):
    guide = Guide(side, mirror)
    guide.collect()
    practice = CalibrationPractice(guide.session.base)
    practice.guide = guide.session
    guide.move()
    g = guide.session
    bounds = g.candidate.region
    database = tmp_path / "practice.db"
    store = ProfileStore(database)
    previous = store.active()
    for tx, ty in TARGETS:
        x = bounds.left + tx * bounds.width
        y = bounds.top + ty * bounds.height
        for _ in range(26):
            guide.move(
                1 - x if mirror else x,
                y,
                1 if abs(guide.x - (1 - x if mirror else x)) < 0.15 else 5,
            )
            practice.refresh(guide.tick * 0.04)
    assert practice.test.target is None
    assert store.active() == previous

    def store_profile(profile):
        store.create(profile, activate=True)

    assert practice.command("c", store_profile)
    assert store.active() == previous
    assert not practice.command("s", store_profile)
    engine = CoreEngine()
    engine.apply_profile(ProfileStore(database).active())
    assert engine.profile == g.candidate
    assert engine.pipeline.state is SafetyState.DISABLED
    assert isinstance(engine.dispatcher.backend, PracticeBackend)
    assert not engine.dispatcher.backend.batches
    engine.apply_profile(store.reset())
    assert engine.pipeline.state is SafetyState.DISABLED
    assert not engine.dispatcher.backend.batches
    assert store.read(g.candidate.profile_id) == g.candidate


@pytest.mark.parametrize(
    "mutation",
    [
        "invalid_time",
        "huge_z",
        "none",
        "bool",
        "outside",
        "nan",
        "wrong_length",
        "wrong_size",
        "score",
        "jump",
    ],
)
def test_bad_sample_never_leaves_a_savable_candidate(mutation):
    g = Guide()
    g.collect()
    g.move()
    s = g.session
    assert s.position
    hand = pointing()
    point = hand.landmarks[8]
    if mutation in ("outside", "bool", "nan", "huge_z"):
        changed = {
            "outside": {"x": 1.01},
            "bool": {"x": True},
            "nan": {"z": float("nan")},
            "huge_z": {"z": 10**500},
        }[mutation]
        hand = replace(
            hand,
            landmarks=(
                *hand.landmarks[:8],
                replace(point, **changed),
                *hand.landmarks[9:],
            ),
        )
    if mutation == "score":
        hand = replace(hand, handedness_score=float("nan"))
    if mutation == "wrong_length":
        hand = replace(hand, landmarks=hand.landmarks[:-1])
    if mutation == "jump":
        hand = pointing(0.84)
    s.observe(
        float("nan") if mutation == "invalid_time" else (g.tick + 1) * 0.04,
        (None,) if mutation == "none" else (hand,),
        640,
        481 if mutation == "wrong_size" else 480,
    )
    assert s.candidate is None and s.position is None and not s.samples
    with pytest.raises(RuntimeError):
        s.confirm()
    with pytest.raises(RuntimeError):
        s.save(lambda _: pytest.fail())


def test_confirmed_cancel_does_not_persist(tmp_path):
    g = Guide()
    g.collect()
    g.move()
    s = g.session
    s.confirm()
    s.cancel()
    assert not list(tmp_path.iterdir())
    with pytest.raises(RuntimeError):
        s.save(lambda _: pytest.fail())


def test_failed_write_does_not_mark_saved(tmp_path):
    g = Guide()
    g.collect()
    g.move()
    s = g.session
    p = s.confirm()
    store = ProfileStore(tmp_path / "p.db")
    store.create(p)
    selected = store.active()
    with pytest.raises(sqlite3.IntegrityError):
        s.save(lambda profile: store.create(profile, activate=True))
    assert s.phase is Step.CONFIRMED
    assert store.active() == selected and store.read(p.profile_id) == p


def test_failed_migration_rolls_back(tmp_path):
    path = tmp_path / "p.db"
    store = ProfileStore(path)
    profile = CalibrationProfile()
    store.create(profile)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DROP TABLE preferences")
        db.execute("PRAGMA user_version=1")
        db.execute(
            "UPDATE profiles SET dominant_hand='broken' WHERE profile_id=?",
            (profile.profile_id,),
        )
    with pytest.raises(CorruptProfiles):
        ProfileStore(path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1
        assert not db.execute(
            "SELECT name FROM sqlite_master WHERE name='preferences'"
        ).fetchone()


@pytest.mark.parametrize("orientation", list(Orientation))
@pytest.mark.parametrize("mirror", [True, False])
def test_overlay_matches_transformed_index(orientation, mirror, monkeypatch):
    import numpy as np

    from klikangin.calibration.cursor import preview_point
    from klikangin.vision import visualization as view
    from klikangin.vision.hand_tracker import TrackingResult

    p = CalibrationProfile(orientation=orientation, mirror=mirror)
    hand = pointing(0.35, 0.4)
    result = TrackingResult(1, 1, (hand,), 0.3)
    original = np.zeros((480, 640, 3), dtype=np.uint8)
    points = []
    monkeypatch.setattr(
        view.cv2, "circle", lambda image, point, *args: points.append(point)
    )
    transformed = view.preview_image(original, result, p)
    x, y = preview_point((0.35, 0.4), p)
    height, width = transformed.shape[:2]
    assert points[8] == pytest.approx((x * (width - 1), y * (height - 1)), abs=1.01)
    assert not original.any()


def test_timeout_without_new_samples_does_not_advance():
    g = Guide()
    g.move()
    s = g.session
    s.capture()
    g.move(n=3)
    assert s.collecting and not s.samples
    g.tick += 7
    g.feed((pointing(),))
    assert not s.collecting and s.phase is Step.CENTER and not s.samples
