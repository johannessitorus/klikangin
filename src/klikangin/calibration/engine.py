"""Kalibrasi terpandu dari satu aliran observasi. Tanpa akses perangkat input."""

from collections.abc import Callable
from enum import StrEnum
from math import hypot, isfinite
from statistics import median

from klikangin.calibration.cursor import Point, PracticeCursor, preview_point
from klikangin.calibration.model import CalibrationProfile, Side, bounded
from klikangin.control.cursor_mapping import CursorPosition, InputRegion
from klikangin.gestures.active_hand_selector import ActiveHandSelector, SelectionStatus
from klikangin.gestures.stabilizer import GestureStabilizer
from klikangin.gestures.static_recognizer import Gesture, StaticGestureRecognizer
from klikangin.vision.hand_features import FeatureError, extract_hand_features
from klikangin.vision.hand_tracker import HandObservation, Landmark


class Step(StrEnum):
    CAMERA = "CAMERA"
    HAND = "HAND"
    CENTER = "CENTER"
    LEFT = "LEFT"
    RIGHT = "RIGHT"
    TOP = "TOP"
    BOTTOM = "BOTTOM"
    SIMULATE = "SIMULATE"
    CONFIRMED = "CONFIRMED"
    SAVED = "SAVED"
    CANCELLED = "CANCELLED"


STEPS = (Step.CENTER, Step.LEFT, Step.RIGHT, Step.TOP, Step.BOTTOM)
SAMPLE_COUNT = 9
HOLD_SECONDS = 0.32
JITTER = 0.025


def comfortable_region(samples: dict[Step, Point]) -> InputRegion:
    """Gunakan median tiap arah dan sisakan lima persen untuk kenyamanan."""
    if set(samples) != set(STEPS):
        raise ValueError("Lima titik wajib lengkap.")
    for point in samples.values():
        if (
            not isinstance(point, tuple)
            or len(point) != 2
            or not all(bounded(v, 0, 1) for v in point)
        ):
            raise ValueError("Koordinat tidak valid.")
    x, y = samples[Step.CENTER]
    left, right = samples[Step.LEFT][0], samples[Step.RIGHT][0]
    top, bottom = samples[Step.TOP][1], samples[Step.BOTTOM][1]
    if not (
        0.35 <= x <= 0.65
        and 0.35 <= y <= 0.65
        and left < x < right
        and top < y < bottom
    ):
        raise ValueError("Titik tengah atau urutan arah salah.")
    if not (
        0.3 <= (x - left) / (right - left) <= 0.7
        and 0.3 <= (y - top) / (bottom - top) <= 0.7
    ):
        raise ValueError("Jangkauan tidak seimbang.")
    if any(abs(samples[i][1] - y) > 0.15 for i in (Step.LEFT, Step.RIGHT)) or any(
        abs(samples[i][0] - x) > 0.15 for i in (Step.TOP, Step.BOTTOM)
    ):
        raise ValueError("Gerak menyilang terlalu jauh.")
    dx, dy = 0.05 * (right - left), 0.05 * (bottom - top)
    return InputRegion(left + dx, right - dx, top + dy, bottom - dy)


class GuidedCalibration:
    """Kumpulkan jendela stabil dengan satu identitas pelacakan berkelanjutan."""

    def __init__(self, base: CalibrationProfile) -> None:
        if not isinstance(base, CalibrationProfile):
            raise ValueError("Profil dasar tidak valid.")
        self.base = base
        self.recognizer = StaticGestureRecognizer()
        self.stabilizer = GestureStabilizer()
        self.selector = ActiveHandSelector(base.hand_config)
        self.samples: dict[Step, Point] = {}
        self.window: list[Point] = []
        self.phase = Step.CAMERA
        self.message = "Periksa kamera dan ukuran frame"
        self._size: tuple[int, int] | None = None
        self._last: float | None = None
        self._start: float | None = None
        self._track: int | None = None
        self.candidate: CalibrationProfile | None = None
        self._cursor: PracticeCursor | None = None
        self.position: CursorPosition | None = None
        self.collecting = False

    def check_camera(self, width: int, height: int) -> bool:
        if self.phase is not Step.CAMERA:
            raise RuntimeError("Pemeriksaan kamera sudah selesai.")
        if any(type(n) is not int or not 240 <= n <= 16384 for n in (width, height)):
            self.message = "Ukuran frame tidak valid"
            return False
        self._size = (width, height)
        self.phase = Step.HAND
        self.message = "Pilih tangan dominan"
        return True

    def select_hand(self, side: Side) -> None:
        if self.phase is not Step.HAND:
            raise RuntimeError("Periksa kamera lebih dulu.")
        self.base = self.base.revise(dominant_hand=side)
        self.selector = ActiveHandSelector(self.base.hand_config)
        self.phase = Step.CENTER
        self.repeat()

    def _discard(self, message: str) -> None:
        self.window.clear()
        self._start = None
        self.collecting = False
        self.stabilizer.reset()
        self.position = None
        self.message = message

    def repeat(self) -> None:
        if self.phase not in (*STEPS, Step.SIMULATE, Step.CONFIRMED):
            raise RuntimeError("Sesi tidak bisa diulang.")
        self._discard("Arahkan telunjuk ke tengah")
        self.selector.reset()
        self._track = None
        self.samples.clear()
        self.candidate = None
        self._cursor = None
        self.phase = Step.CENTER

    def cancel(self) -> None:
        if self.phase is Step.SAVED:
            raise RuntimeError("Profil sudah disimpan.")
        self._discard("Dibatalkan")
        self.samples.clear()
        self._cursor = None
        self.candidate = None
        self.selector.reset()
        self._track = None
        self.phase = Step.CANCELLED

    def capture(self) -> None:
        if self.phase not in STEPS or self.collecting:
            raise RuntimeError("Tahap belum bisa direkam.")
        self._discard("Tahan posisi telunjuk")
        self.collecting = True

    def _lost(self, message: str) -> None:
        self.repeat()
        self.message = message

    def observe(
        self,
        timestamp: float,
        hands: tuple[HandObservation, ...],
        width: int,
        height: int,
    ) -> None:
        """Waktu dalam detik monotonik. Panggil juga saat tangan hilang."""
        if self.phase not in (*STEPS, Step.SIMULATE):
            return
        if (
            (width, height) != self._size
            or type(width) is not int
            or type(height) is not int
        ):
            self._lost("Ukuran kamera berubah")
            self._size = None
            self.phase = Step.CAMERA
            return
        if not bounded(timestamp, 0, 1e12) or (
            self._last is not None and timestamp <= self._last
        ):
            self._lost("Timestamp tidak valid")
            return
        gap = timestamp - self._last if self._last is not None else 0
        self._last = timestamp
        if gap > self.selector.config.max_gap:
            self._lost("Jeda pelacakan terlalu panjang")
            return
        if not isinstance(hands, tuple) or len(hands) != 1:
            self._lost("Tampilkan tepat satu tangan")
            return
        hand = hands[0]
        if (
            not isinstance(hand, HandObservation)
            or hand.handedness != self.base.dominant_hand
            or not bounded(
                hand.handedness_score, self.selector.config.min_handedness_score, 1
            )
            or not isinstance(hand.landmarks, tuple)
            or len(hand.landmarks) != 21
            or any(
                not isinstance(pt, Landmark)
                or not bounded(pt.x, 0, 1)
                or not bounded(pt.y, 0, 1)
                or type(pt.z) not in (float, int)
                or not isfinite(pt.z)
                for pt in hand.landmarks
            )
        ):
            self._lost("Tangan atau landmark tidak valid")
            return
        selection = self.selector.update(timestamp, hands)
        if selection.status is SelectionStatus.ACQUIRING and self._track is None:
            self.message = "Tunggu tangan stabil"
            return
        if selection.status is not SelectionStatus.ACTIVE or (
            self._track is not None and selection.track_id != self._track
        ):
            self._lost("Identitas pelacakan berubah")
            return
        self._track = selection.track_id
        try:
            features = extract_hand_features(hand, width, height)
        except FeatureError:
            self._lost("Geometri tangan tidak valid")
            return
        if not 0.07 <= features.palm_scale / min(width, height) <= 0.55:
            self._lost("Sesuaikan jarak tangan ke kamera")
            return
        pose = self.recognizer.recognize(features)
        stable = self.stabilizer.update(timestamp, pose)
        if pose is not Gesture.POINTING:
            self._discard("Tunjukkan hanya telunjuk lalu ulangi titik")
            if self._cursor:
                self._cursor.filter.reset()
            return
        if stable is not pose:
            self.message = "Menunggu pose stabil"
            return
        if self._cursor:
            self.position = self._cursor.update(timestamp, features.index_tip)
            self.message = "Uji sasaran di layar simulasi"
            return
        if not self.collecting:
            self.message = "Tekan tombol rekam saat siap"
            return
        self._sample(timestamp, preview_point(features.index_tip, self.base))

    def _sample(self, now: float, point: Point) -> None:
        if (
            self.window
            and hypot(point[0] - self.window[0][0], point[1] - self.window[0][1])
            > JITTER
        ):
            self._discard("Posisi bergeser, ulangi titik")
            return
        if self.phase is Step.CENTER and max(abs(v - 0.5) for v in point) > 0.15:
            self._discard("Atur kamera agar telunjuk di tengah")
            return
        if self._start is None:
            self._start = now
        self.window.append(point)
        self.message = f"Sampel {len(self.window)}/{SAMPLE_COUNT}"
        if len(self.window) < SAMPLE_COUNT or now - self._start < HOLD_SECONDS:
            return
        self.samples[self.phase] = (
            median(v[0] for v in self.window),
            median(v[1] for v in self.window),
        )
        self._discard("Titik diterima")
        if len(self.samples) < len(STEPS):
            self.phase = STEPS[len(self.samples)]
            return
        try:
            region = comfortable_region(self.samples)
        except ValueError as exc:
            self._lost(str(exc))
            return
        self.candidate = self.base.revise(region=region)
        self._cursor = PracticeCursor(self.candidate)
        self.phase = Step.SIMULATE

    def tune(self, *, sensitivity: float, smoothing: float) -> None:
        if self.phase is not Step.SIMULATE or self._cursor is None:
            raise RuntimeError("Pengaturan memerlukan simulasi.")
        self._cursor.configure(sensitivity=sensitivity, smoothing=smoothing)
        self.candidate = self._cursor.profile
        self.position = None

    def confirm(self) -> CalibrationProfile:
        if (
            self.phase is not Step.SIMULATE
            or not self.candidate
            or self.position is None
        ):
            raise RuntimeError("Coba pemetaan sampai kursor simulasi terlihat.")
        self.phase = Step.CONFIRMED
        return self.candidate

    def save(self, store: Callable[[CalibrationProfile], None]) -> None:
        if self.phase is not Step.CONFIRMED or not self.candidate:
            raise RuntimeError("Konfirmasi belum lengkap.")
        store(self.candidate)
        self.phase = Step.SAVED
        self._discard("Profil tersimpan")
        self.samples.clear()
