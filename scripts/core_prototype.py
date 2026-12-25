"""Latihan webcam lokal dengan simulasi paket input."""

import argparse
from collections.abc import Callable
from pathlib import Path
from time import monotonic

import cv2

from klikangin.control.action_mapping import ControlMode
from klikangin.control.core import CoreEngine, FrameReport, SessionSupervisor
from klikangin.gestures.safety_controller import SafetyState
from klikangin.platform.windows.hotkey import EmergencyHotkey
from klikangin.vision.camera import Camera, CameraConfig
from klikangin.vision.hand_tracker import HandTracker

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


def handle_key(engine: CoreEngine, key: int) -> bool:
    if key in (27, ord("q")):
        return False
    if key in MODES:
        engine.pause()
        engine.mapper.set_mode(MODES[key])
    elif key == ord("e") and not engine.halted.is_set() and not engine.dispatcher.fault:
        engine.enable(engine.mapper.mode)
    elif key == ord("p"):
        engine.pause()
    elif key == 32:
        engine.emergency()
    elif key == ord("r"):
        engine.recover()
    return True


def run(
    camera: int = 0,
    model: Path = MODEL,
    observe: Callable[[FrameReport], None] | None = None,
) -> None:
    engine = CoreEngine()
    hotkey = EmergencyHotkey(engine.interrupt)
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
                image = cv2.flip(frame.image, 1)
                lines = diagnostics(report, fps, engine.mapper.mode, hotkey.registered)
                if engine.dispatcher.fault:
                    lines[5] = "Pemulihan diperlukan | R coba lepaskan tombol"
                elif engine.halted.is_set():
                    lines[5] = "Darurat terkunci | R reset, E aktifkan ulang"
                elif report.result.safety.state is SafetyState.DISABLED:
                    lines[2] = "Jeda | Tekan E, kepalkan tangan lalu buka telapak"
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
                for n, line in enumerate(lines):
                    point = (9, 22 + n * 23)
                    cv2.putText(
                        image, line, point, cv2.FONT_HERSHEY_SIMPLEX, 0.49, (0, 0, 0), 3
                    )
                    cv2.putText(
                        image,
                        line,
                        point,
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.49,
                        (255, 255, 255),
                        1,
                    )
                cv2.imshow(TITLE, image)
                if (
                    not handle_key(engine, cv2.waitKey(1) & 255)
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
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", type=Path, default=MODEL)
    options = parser.parse_args()
    run(options.camera, options.model)
