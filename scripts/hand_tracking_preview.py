from pathlib import Path
from time import monotonic

import cv2

from klikangin.vision.camera import Camera, CameraError
from klikangin.vision.hand_tracker import HandTracker, TrackingError
from klikangin.vision.visualization import draw_landmarks

MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "klikangin"
    / "assets"
    / "models"
    / "hand_landmarker.task"
)

WINDOW_NAME = "KlikAngin - Hand Tracking"


def main() -> int:
    frame_count = 0
    window_created = False

    print("Memulai KlikAngin Hand Tracking...", flush=True)
    print(f"Model: {MODEL_PATH}", flush=True)

    try:
        with HandTracker(MODEL_PATH) as tracker:
            print("Model AI berhasil dimuat.", flush=True)

            with Camera() as camera:
                print("Kamera berhasil dibuka.", flush=True)
                print("Tekan Q atau Esc untuk berhenti.")

                start = monotonic()

                while True:
                    frame = camera.read()
                    result = tracker.track(frame)

                    frame_count += 1

                    elapsed = monotonic() - start
                    fps = frame_count / elapsed if elapsed > 0 else 0

                    image = cv2.flip(frame.image, 1)

                    image = draw_landmarks(
                        image,
                        result,
                        mirrored=True,
                    )

                    status = (
                        f"Hands: {len(result.hands)} | "
                        f"FPS: {fps:.1f} | "
                        f"AI: {result.inference_ms:.1f} ms"
                    )

                    cv2.putText(
                        image,
                        status,
                        (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        (0, 255, 0),
                        2,
                    )

                    cv2.imshow(WINDOW_NAME, image)
                    window_created = True

                    key = cv2.waitKey(1) & 0xFF

                    if key in (ord("q"), 27):
                        break

                    if (
                        cv2.getWindowProperty(
                            WINDOW_NAME,
                            cv2.WND_PROP_VISIBLE,
                        )
                        < 1
                    ):
                        break

    except (
        CameraError,
        TrackingError,
        cv2.error,
        RuntimeError,
        ValueError,
    ) as error:
        print(f"Error: {error}")
        return 1

    except KeyboardInterrupt:
        pass

    finally:
        if window_created:
            cv2.destroyAllWindows()

    print("Hand tracking dihentikan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
