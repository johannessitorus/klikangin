import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest

from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.storage.calibration import (
    DATABASE_VERSION,
    FACTORY_ID,
    CorruptProfiles,
    ProfileStore,
    UnsupportedVersion,
    profile_path,
)


@pytest.fixture
def database(tmp_path):
    return tmp_path / "sub" / "profiles.sqlite3"


def execute(path, sql):
    with closing(sqlite3.connect(path)) as db, db:
        return db.execute(sql).fetchall()


def test_local_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert profile_path() == tmp_path / "KlikAngin" / "calibration.sqlite3"
    monkeypatch.delenv("LOCALAPPDATA")
    with pytest.raises(RuntimeError):
        profile_path()


def test_crud_and_active(database):
    store = ProfileStore(database)
    default = store.active()
    assert default.profile_id == FACTORY_ID
    p = CalibrationProfile(
        dominant_hand="Left",
        camera_id=3,
        mirror=False,
        orientation=Orientation.RIGHT,
        sensitivity=2.0,
    )
    store.create(p)
    assert store.active() == default and store.read(p.profile_id) == p
    with pytest.raises(sqlite3.IntegrityError):
        store.create(p)
    store.select(p.profile_id)
    updated = p.revise(smoothing=0.08)
    store.update(updated)
    assert ProfileStore(database).active() == updated
    assert set(store.profiles()) == {default, updated}
    assert store.reset() == default
    assert store.read(p.profile_id) == updated
    store.select(p.profile_id)
    store.delete(p.profile_id)
    assert store.active() == default
    with pytest.raises(KeyError):
        store.read(p.profile_id)


def test_reject_overwrite(database):
    store = ProfileStore(database)
    p = CalibrationProfile()
    store.create(p, activate=True)
    for item in (
        store.read(FACTORY_ID).revise(mirror=False),
        p,
        replace(p, created_at=p.created_at, updated_at=p.updated_at),
    ):
        with pytest.raises(ValueError):
            store.update(item)
    with pytest.raises(ValueError):
        store.delete(FACTORY_ID)
    with pytest.raises(KeyError):
        store.select("unknown")
    assert store.active() == p


@pytest.mark.parametrize(
    "damage",
    [
        "UPDATE profiles SET smoothing=9",
        "UPDATE profiles SET dominant_hand='LeftX'",
        "UPDATE profiles SET left_x=right_x",
        "UPDATE profiles SET updated_at='?'",
        "DELETE FROM preferences",
        "PRAGMA writable_schema=ON",
    ],
)
def test_bad_data_is_recoverable(database, damage):
    ProfileStore(database)
    if "writable" in damage:
        database.write_bytes(b"x" * 8192)
    else:
        execute(database, damage)
    with pytest.raises(CorruptProfiles):
        ProfileStore(database)
    assert not list(database.parent.glob("*.bak"))
    restored = ProfileStore.recover(database)
    assert restored.active().profile_id == FACTORY_ID
    assert len(list(database.parent.glob("*.bak"))) == 1


def test_future_version_preserved(database):
    ProfileStore(database)
    execute(database, "PRAGMA user_version=90")
    with pytest.raises(UnsupportedVersion):
        ProfileStore.recover(database)
    assert execute(database, "PRAGMA user_version") == [(90,)]


def test_migrate_profiles_only(database):
    p = CalibrationProfile()
    ProfileStore(database).create(p)
    execute(database, "DROP TABLE preferences")
    execute(database, "PRAGMA user_version=1")
    store = ProfileStore(database)
    assert store.active().profile_id == FACTORY_ID and store.read(p.profile_id) == p
    assert execute(database, "PRAGMA user_version") == [(DATABASE_VERSION,)]
    assert ProfileStore(database).profiles() == store.profiles()


def test_minimal_schema(database):
    ProfileStore(database)
    names = execute(database, "SELECT name FROM sqlite_master WHERE type='table'")
    assert set(names) == {("profiles",), ("preferences",)}
    columns = {r[1] for r in execute(database, "PRAGMA table_info(profiles)")}
    assert columns == {
        "camera_id",
        "profile_id",
        "dominant_hand",
        "left_x",
        "right_x",
        "top_y",
        "bottom_y",
        "orientation",
        "mirror",
        "sensitivity",
        "smoothing",
        "display_id",
        "schema_version",
        "created_at",
        "updated_at",
    }


def test_valid_values_cannot_replace_factory(database):
    s = ProfileStore(database)
    execute(database, "UPDATE profiles SET sensitivity=1.5")
    with pytest.raises(CorruptProfiles):
        s.active()
    with pytest.raises(CorruptProfiles):
        ProfileStore(database)


def test_update_never_rolls_back(database):
    store = ProfileStore(database)
    profile = CalibrationProfile()
    store.create(profile, activate=True)
    fresh = profile.revise(sensitivity=1.2)
    store.update(fresh)
    with pytest.raises(ValueError):
        store.update(profile)
    assert store.active() == fresh
