"""Interaksi kalibrasi yang bisa digunakan kembali tanpa sistem jendela."""

from collections.abc import Callable
from math import hypot

from klikangin.calibration.engine import STEPS, GuidedCalibration, Step
from klikangin.calibration.model import (
    MAX_SENSITIVITY,
    MAX_SMOOTHING,
    MIN_SENSITIVITY,
    MIN_SMOOTHING,
    CalibrationProfile,
    Orientation,
    bounded,
)
from klikangin.control.cursor_mapping import CursorPosition

TARGETS = ((0.5, 0.5), (0.22, 0.33), (0.78, 0.67))
RADIUS = 0.07
DWELL = 0.25


class TargetPractice:
    """Sasaran hanya merespons posisi simulasi yang bertahan berurutan."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.hits = 0
        self._since: float | None = None
        self._last: float | None = None

    @property
    def target(self) -> tuple[float, float] | None:
        return TARGETS[self.hits] if self.hits < len(TARGETS) else None

    def observe(self, now: float, position: CursorPosition | None) -> None:
        target = self.target
        if target is None:
            return
        if not bounded(now, 0, 1e12) or not isinstance(position, CursorPosition):
            self._since = None
            return
        if self._last is not None and not 0 < now - self._last <= 0.15:
            self._since = None
        self._last = now
        if hypot(position.x - target[0], position.y - target[1]) > RADIUS:
            self._since = None
        elif self._since is None:
            self._since = now
        elif now - self._since >= DWELL:
            self.hits += 1
            self._since = None


class CalibrationPractice:
    """Kandidat hanya keluar lewat konfirmasi C dan penyimpanan S."""

    def __init__(self, base: CalibrationProfile) -> None:
        self.guide = GuidedCalibration(base)
        self.test = TargetPractice()

    def refresh(self, now: float) -> None:
        if self.guide.phase is Step.SIMULATE:
            self.test.observe(now, self.guide.position)
        elif self.guide.phase is not Step.CONFIRMED:
            self.test.reset()

    def command(self, key: str, save: Callable[[CalibrationProfile], None]) -> bool:
        guide = self.guide
        phase = guide.phase
        if key in ("q", "esc"):
            if phase is not Step.SAVED:
                guide.cancel()
            return False
        if key == "r" and phase in (*STEPS, Step.SIMULATE, Step.CONFIRMED):
            guide.repeat()
            self.test.reset()
        elif phase is Step.HAND:
            if key in ("l", "d"):
                guide.select_hand("Left" if key == "l" else "Right")
            elif key in ("o", "m"):
                base = guide.base
                if key == "m":
                    guide.base = base.revise(mirror=not base.mirror)
                else:
                    guide.base = base.revise(
                        orientation=Orientation((base.orientation.value + 90) % 360)
                    )
        elif phase in STEPS and key == "t" and not guide.collecting:
            guide.capture()
        elif phase is Step.SIMULATE:
            if key in ("+", "=", "-", "[", "]"):
                p = guide.candidate
                change = {"-": -0.1, "=": 0.1, "+": 0.1}.get(key, 0.0)
                delay = {"[": -0.01, "]": 0.01}.get(key, 0.0)
                guide.tune(
                    sensitivity=max(
                        MIN_SENSITIVITY,
                        min(MAX_SENSITIVITY, round(p.sensitivity + change, 2)),
                    ),
                    smoothing=max(
                        MIN_SMOOTHING, min(MAX_SMOOTHING, round(p.smoothing + delay, 2))
                    ),
                )
                self.test.reset()
            elif key == "c":
                if self.test.target is None and guide.position:
                    guide.confirm()
                    guide.message = "Konfirmasi selesai. Tekan S untuk simpan."
                else:
                    guide.message = "Selesaikan semua sasaran"
        elif phase is Step.CONFIRMED and key == "s":
            guide.save(save)
            return False
        return True
