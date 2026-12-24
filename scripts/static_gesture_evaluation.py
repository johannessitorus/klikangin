import csv
from datetime import datetime
from pathlib import Path
from time import monotonic

import cv2

from klikangin.gestures.static_recognizer import (
    Gesture,
    StaticGestureRecognizer,
)
from klikangin.vision.camera import Camera, CameraError
from klikangin.vision.hand_features import (
    FeatureError,
    extract_hand_features,
)
from klikangin.vision.hand_tracker import (
    HandObservation,
    HandTracker,
    TrackingError,
)
from klikangin.vision.visualization import draw_landmarks

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    PROJECT_ROOT / "src" / "klikangin" / "assets" / "models" / "hand_landmarker.task"
)

OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "evaluation"

WINDOW_NAME = "KlikAngin - Static Gesture Evaluation"

SCENARIOS = {
    ord("0"): "NO_HAND",
    ord("1"): Gesture.OPEN_PALM.value,
    ord("2"): Gesture.FIST.value,
    ord("3"): Gesture.POINTING.value,
    ord("4"): Gesture.PEACE.value,
    ord("5"): Gesture.THUMB_ONLY.value,
    ord("6"): Gesture.PINCH_INDEX.value,
    ord("7"): Gesture.PINCH_MIDDLE.value,
    ord("8"): Gesture.PINCH_RING.value,
    ord("9"): Gesture.PINCH_PINKY.value,
    ord("u"): Gesture.UNKNOWN.value,
}

CSV_FIELDS = [
    "trial",
    "expected_gesture",
    "predicted_gesture",
    "gesture_correct",
    "expected_hand",
    "handedness",
    "handedness_correct",
    "handedness_score",
    "frame_id",
    "detected_hands",
    "observed_gestures",
    "feature_status",
    "finger_count",
    "extended_fingers",
    "palm_scale",
    "thumb_index_distance",
    "thumb_middle_distance",
    "thumb_ring_distance",
    "thumb_pinky_distance",
    "pinch_threshold",
    "pinch_margin",
    "thumb_fist_max",
    "thumb_only_min",
    "inference_ms",
    "fps",
    "error",
]


def analyze_hand(
    hand: HandObservation,
    recognizer: StaticGestureRecognizer,
    frame_width: int,
    frame_height: int,
) -> dict:
    observation = {
        "handedness": hand.handedness,
        "handedness_score": hand.handedness_score,
    }

    try:
        features = extract_hand_features(
            hand,
            frame_width=frame_width,
            frame_height=frame_height,
        )

        gesture = recognizer.recognize(features)

        observation.update(
            {
                "predicted_gesture": gesture.value,
                "feature_status": "VALID",
                "finger_count": features.finger_count,
                "extended_fingers": ",".join(features.extended_fingers),
                "palm_scale": features.palm_scale,
                "thumb_index_distance": (features.thumb_index_distance),
                "thumb_middle_distance": (features.thumb_middle_distance),
                "thumb_ring_distance": (features.thumb_ring_distance),
                "thumb_pinky_distance": (features.thumb_pinky_distance),
            }
        )

    except FeatureError as error:
        observation.update(
            {
                "predicted_gesture": "INVALID_FEATURES",
                "feature_status": "INVALID",
                "error": str(error),
            }
        )

    return observation


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    output_path = OUTPUT_DIR / f"static_gestures_{timestamp}.csv"

    recognizer = StaticGestureRecognizer()

    expected_gesture = "NO_HAND"
    expected_hand = "Right"

    trial_count = 0
    correct_count = 0
    frame_count = 0
    window_created = False

    print("Memulai evaluasi gesture statis.")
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
            csv_file.flush()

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

                observations = [
                    analyze_hand(
                        hand,
                        recognizer,
                        frame_width=image.shape[1],
                        frame_height=image.shape[0],
                    )
                    for hand in result.hands
                ]

                row = {
                    "frame_id": frame.frame_id,
                    "detected_hands": len(result.hands),
                    "pinch_threshold": (recognizer.config.pinch_threshold),
                    "pinch_margin": (recognizer.config.pinch_margin),
                    "thumb_fist_max": (recognizer.config.thumb_fist_max),
                    "thumb_only_min": (recognizer.config.thumb_only_min),
                    "inference_ms": round(
                        result.inference_ms,
                        3,
                    ),
                    "fps": round(fps, 2),
                    "observed_gestures": ";".join(
                        f"{item['handedness']}:{item['predicted_gesture']}"
                        for item in observations
                    ),
                }

                if not observations:
                    row.update(
                        {
                            "predicted_gesture": "NO_HAND",
                            "feature_status": "NO_HAND",
                        }
                    )

                elif len(observations) == 1:
                    row.update(observations[0])

                else:
                    row.update(
                        {
                            "predicted_gesture": "MULTIPLE_HANDS",
                            "feature_status": "MULTIPLE_HANDS",
                        }
                    )

                predicted_gesture = row["predicted_gesture"]

                accuracy = correct_count / trial_count * 100 if trial_count > 0 else 0.0

                display_lines = [
                    f"Expected: {expected_gesture}",
                    f"Expected hand: {expected_hand}",
                    f"Predicted: {predicted_gesture}",
                    f"Hands: {len(result.hands)}",
                    f"FPS: {fps:.1f}",
                    (f"Trials: {trial_count} | Accuracy: {accuracy:.1f}%"),
                ]

                for hand_index, observation in enumerate(
                    observations,
                    start=1,
                ):
                    display_lines.append(
                        f"Hand {hand_index}: "
                        f"{observation['handedness']} | "
                        f"{observation['predicted_gesture']}"
                    )

                display_lines.extend(
                    [
                        "0=None 1=Palm 2=Fist 3=Point",
                        "4=Peace 5=Thumb",
                        "6=Index 7=Middle 8=Ring 9=Pinky",
                        "U=Unknown L=Left R=Right",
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
                    expected_gesture = SCENARIOS[key]

                    print(f"Expected gesture: {expected_gesture}")

                elif key == ord("l"):
                    expected_hand = "Left"
                    print("Expected hand: Left")

                elif key == ord("r"):
                    expected_hand = "Right"
                    print("Expected hand: Right")

                elif key == 32:
                    trial_count += 1

                    gesture_correct = predicted_gesture == expected_gesture

                    correct_count += int(gesture_correct)

                    row.update(
                        {
                            "trial": trial_count,
                            "expected_gesture": expected_gesture,
                            "gesture_correct": int(gesture_correct),
                            "expected_hand": (
                                "" if expected_gesture == "NO_HAND" else expected_hand
                            ),
                            "handedness_correct": (
                                ""
                                if expected_gesture == "NO_HAND"
                                else int(row.get("handedness") == expected_hand)
                            ),
                        }
                    )

                    writer.writerow(row)
                    csv_file.flush()

                    status = "CORRECT" if gesture_correct else "INCORRECT"

                    print(
                        f"Trial {trial_count} | "
                        f"Expected: {expected_gesture} | "
                        f"Predicted: {predicted_gesture} | "
                        f"{status}",
                        flush=True,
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

    accuracy = correct_count / trial_count * 100 if trial_count > 0 else 0.0

    print("\n=== HASIL EVALUASI ===")
    print(f"Total pengujian: {trial_count}")
    print(f"Prediksi benar: {correct_count}")
    print(f"Prediksi salah: {trial_count - correct_count}")
    print(f"Akurasi gesture: {accuracy:.2f}%")
    print(f"Data tersimpan: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
