import csv
from datetime import datetime
from pathlib import Path
from time import monotonic

import cv2

from klikangin.vision.camera import Camera, CameraError
from klikangin.vision.hand_features import (
    FeatureError,
    extract_hand_features,
)
from klikangin.vision.hand_tracker import HandTracker, TrackingError
from klikangin.vision.visualization import draw_landmarks

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    PROJECT_ROOT / "src" / "klikangin" / "assets" / "models" / "hand_landmarker.task"
)

OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "evaluation"

WINDOW_NAME = "KlikAngin - Feature Evaluation"

SCENARIOS = {
    ord("0"): "NO_HAND",
    ord("1"): "OPEN_PALM",
    ord("2"): "FIST",
    ord("3"): "POINTING",
    ord("4"): "PEACE",
    ord("5"): "PINCH",
    ord("6"): "MIXED_GESTURE",
}

FINGERS = ("thumb", "index", "middle", "ring", "pinky")

CSV_FIELDS = [
    "trial",
    "scenario",
    "frame_id",
    "detected_hands",
    "hand_index",
    "handedness",
    "handedness_score",
    "feature_status",
    "finger_count",
    "extended_fingers",
    "palm_scale",
    "thumb_index_distance",
    "thumb_middle_distance",
    "thumb_ring_distance",
    "thumb_pinky_distance",
    "inference_ms",
    "fps",
    "error",
]

for finger in FINGERS:
    CSV_FIELDS.extend(
        [
            f"{finger}_proximal_angle",
            f"{finger}_distal_angle",
        ]
    )


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output_path = OUTPUT_DIR / f"hand_features_{timestamp}.csv"

    scenario = "NO_HAND"
    trial_count = 0
    frame_count = 0
    row_count = 0
    window_created = False

    print("Memulai evaluasi fitur tangan.")
    print(f"Output: {output_path}")

    try:
        with (
            output_path.open(
                "w",
                newline="",
                encoding="utf-8",
            ) as csv_file,
            HandTracker(MODEL_PATH, max_hands=2) as tracker,
            Camera() as camera,
        ):
            writer = csv.DictWriter(
                csv_file,
                fieldnames=CSV_FIELDS,
            )

            writer.writeheader()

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

                common_data = {
                    "scenario": scenario,
                    "frame_id": frame.frame_id,
                    "detected_hands": len(result.hands),
                    "inference_ms": round(result.inference_ms, 3),
                    "fps": round(fps, 2),
                }

                rows = []

                display_lines = [
                    f"Scenario: {scenario}",
                    f"Hands: {len(result.hands)}",
                    f"Trials recorded: {trial_count}",
                    f"Rows recorded: {row_count}",
                    f"FPS: {fps:.1f}",
                    f"AI: {result.inference_ms:.1f} ms",
                ]

                if not result.hands:
                    rows.append(
                        {
                            **common_data,
                            "feature_status": "NO_HAND",
                        }
                    )

                    display_lines.append("Status: NO_HAND")

                for hand_index, hand in enumerate(result.hands, start=1):
                    row = {
                        **common_data,
                        "hand_index": hand_index,
                        "handedness": hand.handedness,
                        "handedness_score": hand.handedness_score,
                        "feature_status": "VALID",
                    }

                    try:
                        features = extract_hand_features(
                            hand,
                            frame_width=image.shape[1],
                            frame_height=image.shape[0],
                        )

                        row.update(
                            {
                                "finger_count": features.finger_count,
                                "extended_fingers": ",".join(features.extended_fingers),
                                "palm_scale": features.palm_scale,
                                "thumb_index_distance": (features.thumb_index_distance),
                                "thumb_middle_distance": (
                                    features.thumb_middle_distance
                                ),
                                "thumb_ring_distance": (features.thumb_ring_distance),
                                "thumb_pinky_distance": (features.thumb_pinky_distance),
                            }
                        )

                        for finger in features.fingers:
                            name = finger.name.lower()

                            row[f"{name}_proximal_angle"] = finger.proximal_angle

                            row[f"{name}_distal_angle"] = finger.distal_angle

                        display_lines.extend(
                            [
                                f"Hand {hand_index}: {hand.handedness}",
                                f"Fingers: {features.finger_count}",
                                (f"Pinch: {features.thumb_index_distance:.3f}"),
                            ]
                        )

                    except FeatureError as error:
                        row["feature_status"] = "INVALID"
                        row["error"] = str(error)

                        display_lines.append(f"Hand {hand_index}: INVALID")

                    rows.append(row)

                display_lines.extend(
                    [
                        "0=None 1=Palm 2=Fist",
                        "3=Point 4=Peace 5=Pinch",
                        "6=Mixed Gesture",
                        "SPACE=Record Q=Exit",
                    ]
                )

                for index, line in enumerate(display_lines):
                    cv2.putText(
                        image,
                        line,
                        (15, 25 + index * 25),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 0),
                        1,
                    )

                cv2.imshow(WINDOW_NAME, image)
                window_created = True

                key = cv2.waitKey(1) & 0xFF

                if key in SCENARIOS:
                    scenario = SCENARIOS[key]

                    print(f"Skenario: {scenario}")

                elif key == 32:
                    trial_count += 1

                    for row in rows:
                        row["trial"] = trial_count
                        writer.writerow(row)
                        row_count += 1

                    csv_file.flush()

                    print(
                        f"Trial {trial_count}: {scenario} | "
                        f"Hands: {len(result.hands)} | "
                        f"Rows: {len(rows)}"
                    )

                elif key in (ord("q"), 27):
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
        OSError,
    ) as error:
        print(f"Error: {error}")
        return 1

    except KeyboardInterrupt:
        pass

    finally:
        if window_created:
            cv2.destroyAllWindows()

    print(f"Total pengujian: {trial_count}")
    print(f"Total baris data: {row_count}")
    print(f"Data tersimpan: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
