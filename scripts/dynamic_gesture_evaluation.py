import csv
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import cv2

from klikangin.gestures.dynamic_recognizer import (
    DynamicGestureRecognizer,
    MotionEvent,
)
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

WINDOW_NAME = "KlikAngin - Dynamic Gesture Evaluation"

PREPARATION_TIME = 1.0
RECORDING_TIME = 3.0

PALM_INDICES = (0, 5, 9, 13, 17)

SCENARIOS = {
    ord("0"): ("NO_HAND", "NO_SWIPE"),
    ord("1"): ("SWIPE_LEFT", "SWIPE_LEFT"),
    ord("2"): ("SWIPE_RIGHT", "SWIPE_RIGHT"),
    ord("3"): ("SWIPE_UP", "SWIPE_UP"),
    ord("4"): ("SWIPE_DOWN", "SWIPE_DOWN"),
    ord("5"): ("STATIONARY", "NO_SWIPE"),
    ord("6"): ("DIAGONAL", "NO_SWIPE"),
    ord("7"): ("SLOW_MOTION", "NO_SWIPE"),
    ord("8"): ("FIST_MOTION", "NO_SWIPE"),
    ord("9"): ("TWO_HANDS", "NO_SWIPE"),
}

CSV_FIELDS = [
    "trial",
    "scenario",
    "expected_gesture",
    "predicted_gesture",
    "gesture_correct",
    "expected_hand",
    "active_hand",
    "observed_hands",
    "event_count",
    "observed_gestures",
    "first_event_duration",
    "first_event_displacement",
    "first_event_speed",
    "first_event_dx",
    "first_event_dy",
    "frame_count",
    "valid_pose_frames",
    "max_detected_hands",
    "average_inference_ms",
    "fps",
    "motion_config",
    "frame_trace",
]


def get_palm_position(
    hand: HandObservation,
) -> tuple[float, float]:
    x = sum(hand.landmarks[index].x for index in PALM_INDICES) / len(PALM_INDICES)

    y = sum(hand.landmarks[index].y for index in PALM_INDICES) / len(PALM_INDICES)

    return 1.0 - x, y


def analyze_pose(
    hands: tuple[HandObservation, ...],
    recognizer: StaticGestureRecognizer,
    frame_width: int,
    frame_height: int,
) -> tuple[str, tuple[float, float] | None]:
    if not hands:
        return "NO_HAND", None

    if len(hands) != 1:
        return "MULTIPLE_HANDS", None

    hand = hands[0]

    try:
        features = extract_hand_features(
            hand,
            frame_width=frame_width,
            frame_height=frame_height,
        )

        gesture = recognizer.recognize(features)

    except FeatureError:
        return "INVALID_FEATURES", None

    if gesture != Gesture.OPEN_PALM:
        return gesture.value, None

    if hand.handedness not in ("Left", "Right"):
        return gesture.value, None

    return gesture.value, get_palm_position(hand)


@dataclass(slots=True)
class EvaluationTrial:
    scenario: str
    expected_gesture: str
    expected_hand: str
    starts_at: float
    ends_at: float

    recognizer: DynamicGestureRecognizer = field(
        default_factory=DynamicGestureRecognizer
    )

    events: list[MotionEvent] = field(default_factory=list)
    frame_trace: list[dict] = field(default_factory=list)
    observed_hands: set[str] = field(default_factory=set)

    active_hand: str | None = None
    first_timestamp: float | None = None
    last_timestamp: float | None = None

    frame_count: int = 0
    valid_pose_frames: int = 0
    max_detected_hands: int = 0
    inference_total: float = 0.0

    def observe(
        self,
        timestamp: float,
        hands: tuple[HandObservation, ...],
        position: tuple[float, float] | None,
        inference_ms: float,
        pose: str,
    ) -> None:
        self.frame_count += 1
        self.inference_total += inference_ms

        self.max_detected_hands = max(
            self.max_detected_hands,
            len(hands),
        )

        self.observed_hands.update(hand.handedness for hand in hands)

        if self.first_timestamp is None:
            self.first_timestamp = timestamp

        self.last_timestamp = timestamp

        if position is not None and len(hands) == 1:
            handedness = hands[0].handedness

            if self.active_hand is None:
                self.active_hand = handedness

        if position is not None:
            self.valid_pose_frames += 1

        self.frame_trace.append(
            {
                "raw_palm_position": (
                    get_palm_position(hands[0]) if len(hands) == 1 else None
                ),
                "timestamp": round(
                    timestamp - self.starts_at,
                    6,
                ),
                "pose": pose,
                "position": position,
                "detected_hands": len(hands),
                "handedness": (hands[0].handedness if len(hands) == 1 else None),
            }
        )

        event = self.recognizer.update(
            timestamp,
            position,
            release=(pose == Gesture.FIST.value and len(hands) == 1),
        )

        if event is not None:
            self.events.append(event)
            print(f"Event: {event.gesture.value}")

    def make_row(self, trial_number: int) -> dict:
        event_count = len(self.events)

        if event_count == 0:
            predicted = "NO_SWIPE"

        elif event_count == 1:
            predicted = self.events[0].gesture.value

        else:
            predicted = "MULTIPLE_EVENTS"

        fps = 0.0

        if self.first_timestamp is not None and self.last_timestamp is not None:
            elapsed = self.last_timestamp - self.first_timestamp

            if elapsed > 0:
                fps = (self.frame_count - 1) / elapsed

        average_inference = (
            self.inference_total / self.frame_count if self.frame_count > 0 else 0.0
        )

        row = {
            "trial": trial_number,
            "scenario": self.scenario,
            "expected_gesture": self.expected_gesture,
            "predicted_gesture": predicted,
            "gesture_correct": int(
                predicted == self.expected_gesture and self.frame_count > 0
            ),
            "expected_hand": self.expected_hand,
            "active_hand": self.active_hand or "",
            "observed_hands": ";".join(sorted(self.observed_hands)),
            "event_count": event_count,
            "observed_gestures": ";".join(event.gesture.value for event in self.events),
            "frame_count": self.frame_count,
            "valid_pose_frames": self.valid_pose_frames,
            "max_detected_hands": self.max_detected_hands,
            "average_inference_ms": round(
                average_inference,
                3,
            ),
            "fps": round(fps, 2),
            "motion_config": json.dumps(asdict(self.recognizer.config)),
            "frame_trace": json.dumps(self.frame_trace),
        }

        if self.events:
            first = self.events[0]

            row.update(
                {
                    "first_event_duration": first.duration,
                    "first_event_displacement": (first.displacement),
                    "first_event_speed": first.speed,
                    "first_event_dx": first.dx,
                    "first_event_dy": first.dy,
                }
            )

        return row


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    output_path = OUTPUT_DIR / f"dynamic_gestures_{timestamp}.csv"

    static_recognizer = StaticGestureRecognizer()

    scenario = "SWIPE_LEFT"
    expected_gesture = "SWIPE_LEFT"
    expected_hand = "Right"

    trial: EvaluationTrial | None = None

    trial_count = 0
    correct_count = 0
    last_result = "-"
    window_created = False

    print("Memulai evaluasi gesture dinamis.")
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

            while True:
                frame = camera.read()
                result = tracker.track(frame)

                now = frame.captured_at_ns / 1_000_000_000

                image = cv2.flip(frame.image, 1)

                image = draw_landmarks(
                    image,
                    result,
                    mirrored=True,
                )

                pose, position = analyze_pose(
                    result.hands,
                    static_recognizer,
                    frame_width=image.shape[1],
                    frame_height=image.shape[0],
                )

                status = "IDLE - Press SPACE"

                if trial is not None:
                    if now >= trial.ends_at:
                        trial_count += 1

                        row = trial.make_row(trial_count)

                        correct_count += row["gesture_correct"]

                        writer.writerow(row)
                        csv_file.flush()

                        last_result = row["predicted_gesture"]

                        print(
                            f"Trial {trial_count} | "
                            f"{trial.scenario} | "
                            f"Predicted: {last_result} | "
                            f"Events: {row['event_count']}"
                        )

                        trial = None

                    elif now >= trial.starts_at:
                        trial.observe(
                            now,
                            result.hands,
                            position,
                            result.inference_ms,
                            pose,
                        )

                        remaining = trial.ends_at - now

                        status = (
                            f"RECORDING: {remaining:.1f}s | Events: {len(trial.events)}"
                        )

                    else:
                        remaining = trial.starts_at - now

                        status = f"GET READY: {remaining:.1f}s"

                accuracy = correct_count / trial_count * 100 if trial_count > 0 else 0.0

                lines = [
                    f"Scenario: {scenario}",
                    f"Expected: {expected_gesture}",
                    f"Expected hand: {expected_hand}",
                    f"Static pose: {pose}",
                    status,
                    f"Last result: {last_result}",
                    (f"Trials: {trial_count} | Accuracy: {accuracy:.1f}%"),
                    "0=None 1=Left 2=Right",
                    "3=Up 4=Down 5=Stationary",
                    "6=Diagonal 7=Slow",
                    "8=Fist 9=Two Hands",
                    "L/R=Hand SPACE=Start Q=Exit",
                ]

                for index, line in enumerate(lines):
                    cv2.putText(
                        image,
                        line,
                        (15, 25 + index * 25),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        (0, 255, 0),
                        1,
                    )

                if position is not None:
                    center = (
                        int(position[0] * (image.shape[1] - 1)),
                        int(position[1] * (image.shape[0] - 1)),
                    )

                    cv2.circle(
                        image,
                        center,
                        6,
                        (0, 255, 255),
                        -1,
                    )

                cv2.imshow(WINDOW_NAME, image)
                window_created = True

                key = cv2.waitKey(1) & 0xFF

                if key in (ord("q"), 27):
                    break

                if trial is None:
                    if key in SCENARIOS:
                        scenario, expected_gesture = SCENARIOS[key]

                    elif key == ord("l"):
                        expected_hand = "Left"

                    elif key == ord("r"):
                        expected_hand = "Right"

                    elif key == 32:
                        starts_at = now + PREPARATION_TIME

                        trial = EvaluationTrial(
                            scenario=scenario,
                            expected_gesture=expected_gesture,
                            expected_hand=(
                                ""
                                if scenario
                                in (
                                    "NO_HAND",
                                    "TWO_HANDS",
                                )
                                else expected_hand
                            ),
                            starts_at=starts_at,
                            ends_at=(starts_at + RECORDING_TIME),
                        )

                        print(f"Memulai trial {trial_count + 1}: {scenario}")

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

    if trial is not None:
        print("Trial yang belum selesai tidak disimpan.")

    accuracy = correct_count / trial_count * 100 if trial_count > 0 else 0.0

    print("\n=== HASIL EVALUASI ===")
    print(f"Total pengujian: {trial_count}")
    print(f"Prediksi benar: {correct_count}")
    print(f"Prediksi salah: {trial_count - correct_count}")
    print(f"Akurasi: {accuracy:.2f}%")
    print(f"Data tersimpan: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
