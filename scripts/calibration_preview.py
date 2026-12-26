"""Pratinjau kalibrasi lokal tanpa pengiriman input sistem."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from klikangin.calibration.engine import SAMPLE_COUNT, STEPS, Step
from klikangin.calibration.model import CalibrationProfile, Orientation
from klikangin.calibration.practice import RADIUS, TARGETS, CalibrationPractice
from klikangin.storage.calibration import FACTORY_ID, ProfileStore
from klikangin.vision.camera import Camera, CameraConfig
from klikangin.vision.hand_tracker import HandTracker, TrackingResult
from klikangin.vision.visualization import preview_image

TITLE = "KlikAngin | Kalibrasi lokal"
MODEL = (
    Path(__file__).resolve().parents[1]
    / "src/klikangin/assets/models/hand_landmarker.task"
)
type Image = NDArray[np.uint8]
LABELS = {
    Step.CENTER: "Tengah",
    Step.LEFT: "Kiri",
    Step.RIGHT: "Kanan",
    Step.TOP: "Atas",
    Step.BOTTOM: "Bawah",
}


def _pixel(x: float, y: float, image: Image) -> tuple[int, int]:
    return round(x * (image.shape[1] - 1)), round(y * (image.shape[0] - 1))


def render(
    image: Image, tracking: TrackingResult, practice: CalibrationPractice
) -> Image:
    """Kamera dan koordinat layar simulasi memakai panel terpisah."""
    g = practice.guide
    profile = g.candidate or g.base
    view = preview_image(image, tracking, profile)
    view = cv2.resize(
        view, (480, 360) if view.shape[1] >= view.shape[0] else (270, 360)
    )
    if profile.region:
        area = profile.region
        cv2.rectangle(
            view,
            _pixel(area.left, area.top, view),
            _pixel(area.right, area.bottom, view),
            (115, 220, 82),
            2,
        )
    for point in g.samples.values():
        cv2.circle(view, _pixel(*point, view), 5, (55, 235, 255), -1)
    panel = np.full((360, 420, 3), (33, 29, 24), dtype=np.uint8)
    target = practice.test.target
    if target and g.phase is Step.SIMULATE:
        cv2.circle(
            panel,
            _pixel(*target, panel),
            round(RADIUS * 360),
            (80, 215, 255),
            2,
            cv2.LINE_AA,
        )
    if g.position:
        cv2.circle(
            panel,
            _pixel(g.position.x, g.position.y, panel),
            7,
            (180, 255, 80),
            -1,
            cv2.LINE_AA,
        )
    canvas = np.full((566, 960, 3), (24, 20, 17), dtype=np.uint8)
    x = 250 - view.shape[1] // 2
    canvas[45:405, x : x + view.shape[1]] = view
    canvas[45:405, 518:938] = panel
    label = LABELS.get(g.phase, g.phase.value)
    seen = ", ".join(h.handedness for h in tracking.hands) or "-"
    lines = [
        (17, 30, "KALIBRASI | LATIHAN", 0.62),
        (518, 30, f"Simulasi | Sasaran {practice.test.hits}/{len(TARGETS)}", 0.60),
        (
            18,
            433,
            f"Tahap: {label} | Titik {len(g.samples)}/{len(STEPS)} | Sampel {len(g.window)}/{SAMPLE_COUNT} | {g.message}",
            0.52,
        ),
        (
            18,
            462,
            f"Kamera {profile.camera_id} | Label {seen} | Dominan {profile.dominant_hand} | Rotasi {profile.orientation.value} | Mirror {profile.mirror}",
            0.50,
        ),
        (
            18,
            492,
            f"Sensitivitas {profile.sensitivity:.1f}   Filter {profile.smoothing * 1000:.0f} ms   |   +/- sensitivitas   [ ] penghalusan",
            0.52,
        ),
        (
            18,
            521,
            "L kiri   D kanan   O rotasi   M cermin   T rekam   R ulang   Q batal",
            0.54,
        ),
        (
            18,
            549,
            "Tahan telunjuk pada tiga sasaran, C konfirmasi, S simpan dan gunakan",
            0.53,
        ),
    ]
    for x, y, line, size in lines:
        cv2.putText(
            canvas,
            line,
            (x, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            size,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
    return canvas


def run(
    base: CalibrationProfile, model: Path = MODEL, *, edit: bool = False
) -> CalibrationProfile | None:
    practice = CalibrationPractice(base)
    guide = practice.guide

    def persist(profile: CalibrationProfile) -> None:
        store = ProfileStore()
        if edit:
            store.update(profile, activate=True)
        else:
            store.create(profile, activate=True)

    try:
        with (
            Camera(CameraConfig(index=base.camera_id)) as camera,
            HandTracker(model) as tracker,
        ):
            while True:
                frame = camera.read()
                observed = tracker.track(frame)
                if (observed.frame_id, observed.captured_at_ns) != (
                    frame.frame_id,
                    frame.captured_at_ns,
                ):
                    raise ValueError("Frame kamera dan model berbeda.")
                h, w = frame.image.shape[:2]
                if guide.phase is Step.CAMERA:
                    guide.check_camera(w, h)
                now = frame.captured_at_ns / 1e9
                guide.observe(now, observed.hands, w, h)
                practice.refresh(now)
                cv2.imshow(TITLE, render(frame.image, observed, practice))
                key = cv2.waitKey(1) & 255
                if key == 27 or cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1:
                    key = ord("q")
                if not practice.command(chr(key).lower(), persist):
                    return guide.candidate if guide.phase is Step.SAVED else None
    finally:
        if guide.phase not in (Step.SAVED, Step.CANCELLED):
            guide.cancel()
        cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument(
        "--rotation", type=int, choices=[o.value for o in Orientation], default=0
    )
    parser.add_argument("--no-mirror", action="store_true")
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--edit", metavar="ID")
    operation.add_argument("--reset", action="store_true")
    operation.add_argument("--recover", action="store_true")
    operation.add_argument("--list", action="store_true")
    operation.add_argument("--select", metavar="ID")
    args = parser.parse_args()
    if args.reset:
        print("Profil aktif:", ProfileStore().reset().profile_id)
        return
    if args.recover:
        print("Profil setelah pemeriksaan:", ProfileStore.recover().active().profile_id)
        return
    if args.list:
        store = ProfileStore()
        selected = store.active().profile_id
        for profile in store.profiles():
            print(
                "*" if profile.profile_id == selected else "-",
                profile.profile_id,
                profile.camera_id,
                profile.dominant_hand,
            )
        return
    if args.select:
        print("Profil terpilih:", ProfileStore().select(args.select).profile_id)
        return
    if args.edit:
        if args.edit == FACTORY_ID:
            parser.error("Buat profil baru untuk mengganti profil bawaan.")
        base = ProfileStore().read(args.edit)
    else:
        base = CalibrationProfile(
            camera_id=args.camera,
            orientation=Orientation(args.rotation),
            mirror=not args.no_mirror,
        )
    result = run(base, args.model, edit=bool(args.edit))
    print(
        f"Profil latihan tersimpan: {result.profile_id}"
        if result
        else "Kalibrasi dibatalkan."
    )


if __name__ == "__main__":
    main()
