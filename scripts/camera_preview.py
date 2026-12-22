import argparse
from time import monotonic

import cv2

from klikangin.vision.camera import Camera, CameraConfig, CameraError


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument(
        "--backend",
        choices=["msmf", "dshow"],
        default="msmf",
    )

    args = parser.parse_args()

    backends = {
        "msmf": cv2.CAP_MSMF,
        "dshow": cv2.CAP_DSHOW,
    }

    config = CameraConfig(
        index=args.camera,
        backend=backends[args.backend],
    )

    frame_count = 0
    window_created = False

    try:
        with Camera(config) as camera:
            start = monotonic()

            while True:
                frame = camera.read()
                frame_count += 1

                image = cv2.flip(frame.image, 1)

                height, width = image.shape[:2]

                elapsed = monotonic() - start
                fps = frame_count / elapsed if elapsed > 0 else 0

                cv2.putText(
                    image,
                    f"{width}x{height} | FPS: {fps:.1f}",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )

                cv2.imshow("KlikAngin - Camera Preview", image)
                window_created = True

                key = cv2.waitKey(1) & 0xFF

                if key in (ord("q"), 27):
                    break

                if (
                    cv2.getWindowProperty(
                        "KlikAngin - Camera Preview",
                        cv2.WND_PROP_VISIBLE,
                    )
                    < 1
                ):
                    break

    except (CameraError, cv2.error) as error:
        print(f"Error: {error}")
        return 1

    except KeyboardInterrupt:
        pass

    finally:
        if window_created:
            cv2.destroyAllWindows()

    print("Kamera berhasil dihentikan.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
