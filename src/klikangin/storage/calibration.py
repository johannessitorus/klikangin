"""Penyimpanan profil lokal. Semua koneksi ditutup setelah transaksi."""

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from klikangin.calibration.model import CalibrationProfile, Orientation, validate_id
from klikangin.control.cursor_mapping import InputRegion

DATABASE_VERSION = 2
FACTORY_ID = "default"


class CorruptProfiles(RuntimeError):
    """Integritas database atau isi profil tidak dapat dipercaya."""


class UnsupportedVersion(RuntimeError):
    """Jangan timpa data dari aplikasi yang lebih baru."""


def profile_path() -> Path:
    """Lokasi per pengguna Windows di luar direktori kerja."""
    root = Path(os.environ.get("LOCALAPPDATA", ""))
    if not root.is_absolute():
        raise RuntimeError("LOCALAPPDATA tidak tersedia.")
    return root / "KlikAngin" / "calibration.sqlite3"


def _record(p: CalibrationProfile) -> tuple:
    if type(p) is not CalibrationProfile:
        raise ValueError("Profil tidak valid.")
    r = p.region
    return (
        p.profile_id,
        p.camera_id,
        p.dominant_hand,
        r.left,
        r.right,
        r.top,
        r.bottom,
        p.orientation.value,
        int(p.mirror),
        p.sensitivity,
        p.smoothing,
        p.display_id,
        p.schema_version,
        p.created_at.isoformat(),
        p.updated_at.isoformat(),
    )


def _decode(row: sqlite3.Row) -> CalibrationProfile:
    try:
        values = dict(row)
        if type(values["mirror"]) is not int or values["mirror"] not in (0, 1):
            raise ValueError("Mirror tidak valid.")
        values["mirror"] = bool(values["mirror"])
        values["orientation"] = Orientation(values["orientation"])
        values["region"] = InputRegion(
            *(values.pop(k) for k in ("left_x", "right_x", "top_y", "bottom_y"))
        )
        for key in ("created_at", "updated_at"):
            values[key] = datetime.fromisoformat(values[key])
        return CalibrationProfile(**values)
    except (TypeError, ValueError, KeyError, OverflowError) as exc:
        raise CorruptProfiles("Nilai profil rusak.") from exc


def _insert(db: sqlite3.Connection, p: CalibrationProfile) -> None:
    db.execute("INSERT INTO profiles VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", _record(p))


def _fetch(db: sqlite3.Connection, profile_id: str) -> CalibrationProfile:
    validate_id(profile_id)
    row = db.execute(
        "SELECT * FROM profiles WHERE profile_id=?", (profile_id,)
    ).fetchone()
    if row is None:
        raise KeyError(profile_id)
    p = _decode(row)
    if profile_id == FACTORY_ID and p != CalibrationProfile(
        profile_id=FACTORY_ID, created_at=p.created_at
    ):
        raise CorruptProfiles("Profil bawaan tidak valid.")
    return p


def _migrate(db: sqlite3.Connection) -> None:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version > DATABASE_VERSION:
        raise UnsupportedVersion(
            "Gunakan aplikasi yang mendukung versi basis data ini."
        )
    if version == 0:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
            raise UnsupportedVersion("Database tidak dikenal.")
        db.execute("""CREATE TABLE profiles(
            profile_id TEXT PRIMARY KEY, camera_id INTEGER NOT NULL,
            dominant_hand TEXT NOT NULL,left_x REAL NOT NULL,right_x REAL NOT NULL,
            top_y REAL NOT NULL,bottom_y REAL NOT NULL,orientation INTEGER NOT NULL,
            mirror INTEGER NOT NULL CHECK(mirror IN(0,1)),
            sensitivity REAL NOT NULL,smoothing REAL NOT NULL,display_id TEXT NOT NULL,
            schema_version INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL
        ) STRICT""")
        db.execute("PRAGMA user_version=1")
        version = 1
    if version == 1:
        if not db.execute(
            "SELECT 1 FROM profiles WHERE profile_id=?", (FACTORY_ID,)
        ).fetchone():
            _insert(db, CalibrationProfile(profile_id=FACTORY_ID))
        db.execute("""CREATE TABLE preferences (
            slot INTEGER PRIMARY KEY CHECK(slot=1),
            selected TEXT NOT NULL REFERENCES profiles(profile_id)
        ) STRICT""")
        db.execute("INSERT INTO preferences VALUES(1,?)", (FACTORY_ID,))
        db.execute("PRAGMA user_version=2")
    if (
        db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
        or db.execute("PRAGMA foreign_key_check").fetchone()
    ):
        raise CorruptProfiles("Pemeriksaan integritas gagal.")
    try:
        _fetch(db, FACTORY_ID)
    except KeyError as exc:
        raise CorruptProfiles("Profil bawaan hilang.") from exc
    for row in db.execute("SELECT * FROM profiles"):
        _decode(row)
    _active(db)


def _active(db: sqlite3.Connection) -> CalibrationProfile:
    row = db.execute("SELECT selected FROM preferences WHERE slot=1").fetchone()
    if not row:
        raise CorruptProfiles("Pilihan profil hilang.")
    try:
        return _fetch(db, row[0])
    except (ValueError, KeyError) as exc:
        raise CorruptProfiles("Pilihan profil rusak.") from exc


def _select(db: sqlite3.Connection, profile_id: str) -> None:
    if (
        db.execute(
            "UPDATE preferences SET selected=? WHERE slot=1", (profile_id,)
        ).rowcount
        != 1
    ):
        raise CorruptProfiles("Pengaturan profil tidak ditemukan.")


class ProfileStore:
    """Penyimpanan preferensi kalibrasi. Profil bawaan dilindungi."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = profile_path() if path is None else path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._transaction() as db:
            _migrate(db)

    @contextmanager
    def _transaction(self, *, write: bool = True) -> Iterator[sqlite3.Connection]:
        try:
            with closing(sqlite3.connect(self.path)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("PRAGMA trusted_schema=OFF")
                with db:
                    db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                    yield db
        except (sqlite3.IntegrityError, sqlite3.OperationalError) as error:
            if (
                isinstance(error, sqlite3.OperationalError)
                and getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_ERROR
            ):
                raise CorruptProfiles("Struktur profil rusak.") from error
            raise
        except sqlite3.DatabaseError as exc:
            if getattr(exc, "sqlite_errorcode", None) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
                sqlite3.SQLITE_READONLY,
                sqlite3.SQLITE_FULL,
                sqlite3.SQLITE_CANTOPEN,
                sqlite3.SQLITE_IOERR,
            ):
                raise
            raise CorruptProfiles("Basis data rusak atau skema tidak valid.") from exc

    def create(self, profile: CalibrationProfile, *, activate: bool = False) -> None:
        with self._transaction() as db:
            _insert(db, profile)
            if activate:
                _select(db, profile.profile_id)

    def read(self, profile_id: str) -> CalibrationProfile:
        with self._transaction(write=False) as db:
            return _fetch(db, profile_id)

    def profiles(self) -> list[CalibrationProfile]:
        with self._transaction(write=False) as db:
            return [
                _decode(row)
                for row in db.execute("SELECT * FROM profiles ORDER BY profile_id")
            ]

    def active(self) -> CalibrationProfile:
        with self._transaction(write=False) as db:
            return _active(db)

    def select(self, profile_id: str) -> CalibrationProfile:
        with self._transaction() as db:
            profile = _fetch(db, profile_id)
            _select(db, profile_id)
            return profile

    def update(self, profile: CalibrationProfile, *, activate: bool = False) -> None:
        with self._transaction() as db:
            current = _fetch(db, profile.profile_id)
            if (
                current.profile_id == FACTORY_ID
                or current.created_at != profile.created_at
                or profile.updated_at <= current.updated_at
            ):
                raise ValueError("Profil bawaan atau versi kedaluwarsa.")
            db.execute(
                """UPDATE profiles SET camera_id=?,dominant_hand=?,left_x=?,right_x=?,
              top_y=?,bottom_y=?,orientation=?,mirror=?,sensitivity=?,smoothing=?,display_id=?,
              schema_version=?,created_at=?,updated_at=? WHERE profile_id=?""",
                (*_record(profile)[1:], profile.profile_id),
            )
            if activate:
                _select(db, profile.profile_id)

    def delete(self, profile_id: str) -> None:
        if profile_id == FACTORY_ID:
            raise ValueError("Profil bawaan tidak boleh dihapus.")
        with self._transaction() as db:
            _fetch(db, profile_id)
            if _active(db).profile_id == profile_id:
                _select(db, FACTORY_ID)
            db.execute("DELETE FROM profiles WHERE profile_id=?", (profile_id,))

    def reset(self) -> CalibrationProfile:
        """Kembali ke profil bawaan tanpa menghapus profil lain."""
        return self.select(FACTORY_ID)

    @classmethod
    def recover(cls, path: Path | None = None) -> "ProfileStore":
        """Karantina berkas rusak hanya setelah verifikasi dan permintaan eksplisit."""
        source = profile_path() if path is None else path
        try:
            return cls(source)
        except CorruptProfiles:
            if not source.is_file() or source.is_symlink():
                raise
        backup = source.with_name(source.name + "." + uuid4().hex + ".bak")
        for suffix in ("", "-wal", "-shm", "-journal"):
            part = Path(str(source) + suffix)
            if part.exists():
                part.rename(Path(str(backup) + suffix))
        return cls(source)
