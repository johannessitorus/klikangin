"""Latihan webcam lokal dengan simulasi paket input."""

import argparse
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from time import monotonic

import cv2
import numpy as np
from numpy.typing import NDArray

from klikangin.calibration.model import CalibrationProfile
from klikangin.control.action_mapping import ControlMode
from klikangin.control.core import CoreEngine, FrameReport, SessionSupervisor
from klikangin.gestures.safety_controller import SafetyState
from klikangin.platform.windows.hotkey import EmergencyHotkey
from klikangin.storage.calibration import ProfileStore, profile_path
from klikangin.vision.camera import Camera, CameraConfig
from klikangin.vision.hand_tracker import HandTracker
from klikangin.vision.visualization import preview_image

MODEL = (
    Path(__file__).resolve().parents[1]
    / "src/klikangin/assets/models/hand_landmarker.task"
)
TITLE = "KlikAngin | Latihan"
MODES = {
    ord("1"): ControlMode.POINTER,
    ord("2"): ControlMode.PRESENTATION,
    ord("3"): ControlMode.MEDIA,
}

STATE_COLORS = {
    SafetyState.DISABLED: (155, 155, 155),
    SafetyState.WAITING_FOR_HAND: (255, 185, 90),
    SafetyState.WAITING_FOR_ARM: (255, 185, 90),
    SafetyState.ARMING: (0, 195, 255),
    SafetyState.WAITING_FOR_RELEASE: (0, 195, 255),
    SafetyState.ARMED: (115, 225, 75),
    SafetyState.EMERGENCY_STOP: (75, 75, 255),
}
FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE = 0.57
ROW_HEIGHT = 29
PADDING = 16
BACKGROUND = (28, 23, 20)


@lru_cache(maxsize=48)
def _text_row(line: str) -> NDArray[np.uint8]:
    """Simpan hanya raster teks diagnostik. Area kamera selalu di luar cache."""
    width = cv2.getTextSize(line, FONT, FONT_SCALE, 1)[0][0] + 3
    row = np.full((ROW_HEIGHT, width, 3), BACKGROUND, dtype=np.uint8)
    cv2.putText(
        row,
        line,
        (0, ROW_HEIGHT // 2 + 6),
        FONT,
        FONT_SCALE,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    row.setflags(write=False)
    return row


def draw_panel(
    image: NDArray[np.uint8], lines: list[str], state: SafetyState
) -> NDArray[np.uint8]:
    """Letakkan teks di bawah video supaya tangan tetap terlihat seluruhnya."""
    height, width = image.shape[:2]
    left = PADDING + 16
    rows = [_text_row(line) for line in lines]
    longest = max(row.shape[1] for row in rows)
    extra = max(640, longest + left + PADDING, width) - width
    panel_height = 2 * PADDING + ROW_HEIGHT * len(lines)
    canvas = cv2.copyMakeBorder(
        image,
        0,
        panel_height,
        extra // 2,
        extra - extra // 2,
        cv2.BORDER_CONSTANT,
        value=BACKGROUND,
    )
    for index, row in enumerate(rows):
        top = height + PADDING + index * ROW_HEIGHT
        canvas[top : top + ROW_HEIGHT, left : left + row.shape[1]] = row
        if index == 3:
            cv2.circle(
                canvas,
                (PADDING, top + ROW_HEIGHT // 2),
                6,
                STATE_COLORS[state],
                -1,
                cv2.LINE_AA,
            )
    return canvas


def diagnostics(
    report: FrameReport, fps: float, mode: ControlMode, hotkey: bool
) -> list[str]:
    r = report.result
    command = report.intent.action.value if report.intent else "-"
    if report.intent and report.intent.target:
        target = report.intent.target
        command += f" ({target.x:.3f}, {target.y:.3f})"
    elif report.intent and report.intent.notches:
        command += f" {report.intent.notches:+d}"
    outcome = "berhasil" if report.simulated else ("ditolak" if report.intent else "-")
    return [
        f"LATIHAN | Kamera aktif | {fps:.1f} FPS | {report.tracking.inference_ms:.1f} ms",
        f"Pelacakan {r.selection_status.value} | ID {r.safety.track_id} | Tangan {len(report.tracking.hands)}",
        f"Mentah {r.raw_gesture.value} | Stabil {r.stable_gesture.value}",
        f"{r.safety.state.value} | {mode.value} | Watchdog {r.watchdog.status.value}",
        f"Aksi {command} | Simulasi {outcome}",
        "Ctrl+Alt+F10 terdaftar" if hotkey else "Pintasan global gagal | hanya latihan",
        "1 Pointer  2 Presentasi  3 Media  E Aktifkan  P Jeda",
        "Spasi Darurat  R Reset  Q Keluar",
    ]


def guidance(report: FrameReport) -> str:
    """Tampilkan langkah berikutnya tanpa mengubah keputusan keselamatan."""
    state = report.result.safety.state
    if state == SafetyState.DISABLED and report.stop_reason:
        return f"{report.stop_reason} | Periksa kondisi lalu E untuk aktivasi baru"
    if state == SafetyState.DISABLED:
        return "Fokus jendela ini | E mulai, lalu tunjukkan satu tangan"
    if state == SafetyState.EMERGENCY_STOP:
        return f"Darurat {report.stop_reason or 'terkunci'} | R reset, lalu E"
    if state == SafetyState.WAITING_FOR_HAND:
        return "Posisikan satu tangan di tengah, tunggu pelacakan aktif"
    if state in (SafetyState.WAITING_FOR_ARM, SafetyState.ARMING):
        return "Pertahankan kepalan sampai WAITING_FOR_RELEASE"
    if state == SafetyState.WAITING_FOR_RELEASE:
        return "Buka semua jari sekarang, tunggu ARMED"
    return {
        "POINT_FIRST": "Tunjuk lalu geser telunjuk untuk menentukan target",
        "UNKNOWN_POSE": "Pisahkan jari dan tampilkan pose dengan jelas",
        "STABILIZING": "Tahan satu pose hingga stabil",
        "OUTSIDE_FRAME": "Geser ujung telunjuk kembali ke wilayah kamera",
        "PINCH_PENDING": "Tahan satu pinch hingga stabil",
        "NEED_MOVE": "Gerakkan telunjuk sampai muncul MOVE sebelum pinch",
        "CLICK_READY": "Target siap | Pinch 350 ms lalu buka telapak",
        "PINCH_HELD": "Buka telapak untuk klik | Tahan telunjuk untuk seret",
        "WAIT_STABLE_RELEASE": "Pertahankan telapak terbuka hingga stabil",
        "PINCH_BLOCKED": "Pinch diblokir | Pisahkan jari dan gerakkan telunjuk lagi",
        "SESSION_NOT_READY": "Sesi belum siap | P jeda lalu E dan aktivasi ulang",
    }.get(report.mapping_status, report.mapping_status)


def normalize_key(key: int) -> int:
    return key + 32 if ord("A") <= key <= ord("Z") else key


def handle_key(engine: CoreEngine, key: int) -> bool:
    key = normalize_key(key)
    if key in (27, ord("q")):
        return False
    if key in MODES:
        engine.pause()
        engine.mapper.set_mode(MODES[key])
    elif key == ord("e") and not engine.halted.is_set() and not engine.dispatcher.fault:
        try:
            engine.enable(engine.mapper.mode)
        except RuntimeError:
            if not (
                engine.halted.is_set()
                or engine.dispatcher.fault
                or engine.pipeline.state is SafetyState.EMERGENCY_STOP
            ):
                raise
    elif key == ord("p"):
        engine.pause()
    elif key == 32:
        engine.emergency()
    elif key == ord("r"):
        engine.recover()
    return True


def practice_profile(choice: str | None) -> CalibrationProfile | None:
    """Gunakan pilihan lokal setelah ada kalibrasi. Tanpa profil, pertahankan latihan lama."""
    if choice is None:
        return None
    if choice == "active" and not profile_path().exists():
        return None
    store = ProfileStore()
    return store.active() if choice == "active" else store.read(choice)


def run(
    camera: int = 0,
    model: Path = MODEL,
    observe: Callable[[FrameReport], None] | None = None,
    *,
    profile: CalibrationProfile | None = None,
    on_key: Callable[[int], None] | None = None,
    status: Callable[[], str] | None = None,
) -> None:
    engine = CoreEngine(profile=profile)
    view_profile = profile or CalibrationProfile(camera_id=camera)

    def stop_from_hotkey() -> None:
        engine.interrupt("HOTKEY_ERROR" if hotkey.error else "GLOBAL_HOTKEY")

    hotkey = EmergencyHotkey(stop_from_hotkey)
    try:
        with SessionSupervisor(
            Camera(CameraConfig(index=camera)), HandTracker(model), engine
        ) as session:
            if not hotkey.start():
                print(f"Pintasan gagal: {hotkey.error}. Tekan R untuk latihan lokal.")
            start = monotonic()
            samples = 0
            fps = 0.0
            last_action = ""
            until = 0.0
            while True:
                frame, report = session.step()
                if observe:
                    observe(report)
                now = monotonic()
                samples += 1
                if now - start >= 0.5:
                    fps = samples / (now - start)
                    samples = 0
                    start = now
                image = preview_image(frame.image, report.tracking, view_profile)
                lines = diagnostics(report, fps, engine.mapper.mode, hotkey.registered)
                if engine.dispatcher.fault:
                    lines[5] = "Pemulihan diperlukan | R coba lepaskan tombol"
                elif engine.halted.is_set():
                    lines[5] = (
                        f"Darurat {report.stop_reason or 'terkunci'} | R reset, E aktifkan ulang"
                    )
                elif (
                    report.stop_reason
                    and report.result.safety.state is not SafetyState.DISABLED
                ):
                    lines[5] = (
                        f"Terhenti: {report.stop_reason} | Periksa status sebelum E"
                    )
                if report.intent and report.intent.target:
                    target = report.intent.target
                    pixel = (
                        round(target.x * (image.shape[1] - 1)),
                        round(target.y * (image.shape[0] - 1)),
                    )
                    cv2.circle(image, pixel, 7, (0, 210, 255), 2)
                if report.intent:
                    last_action = lines[4]
                    until = now + 0.5
                elif now < until:
                    lines[4] = "Terakhir " + last_action
                state = (
                    SafetyState.EMERGENCY_STOP
                    if engine.halted.is_set() or engine.dispatcher.fault
                    else report.result.safety.state
                )
                lines.append(guidance(report))
                if status:
                    lines.append(status())
                cv2.imshow(TITLE, draw_panel(image, lines, state))
                key = cv2.waitKey(1) & 255
                if on_key:
                    on_key(key)
                if (
                    not handle_key(engine, key)
                    or cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1
                ):
                    break
    finally:
        try:
            engine.pause()
        finally:
            hotkey.close()
            cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int)
    parser.add_argument(
        "--profile", default="active", help="active atau ID profil lokal"
    )
    parser.add_argument("--model", type=Path, default=MODEL)
    options = parser.parse_args()
    configured = practice_profile(options.profile)
    index = (
        options.camera
        if options.camera is not None
        else configured.camera_id
        if configured
        else 0
    )
    run(index, options.model, profile=configured)
