import csv
from dataclasses import dataclass, field
from datetime import datetime
from math import hypot
from pathlib import Path
from statistics import mean
from time import monotonic, sleep

import cv2

from klikangin.gestures.active_hand_selector import get_palm_position
from klikangin.gestures.safety_controller import SafetyState
from klikangin.gestures.safety_pipeline import PipelineResult, SafetyPipeline
from klikangin.gestures.watchdog import WatchdogStatus
from klikangin.vision.camera import Camera, CameraError
from klikangin.vision.hand_tracker import (
    HandTracker,
    TrackingError,
    TrackingResult,
)
from klikangin.vision.visualization import draw_landmarks

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    PROJECT_ROOT / "src" / "klikangin" / "assets" / "models" / "hand_landmarker.task"
)

OUTPUT_DIR = PROJECT_ROOT / "artifacts" / "evaluation"

WINDOW_NAME = "KlikAngin - Safety Evaluation"

SCENARIOS = {
    "1": "DISABLED",
    "2": "ARMING",
    "3": "PINCH_DRAG",
    "4": "TRACKING_LOSS",
    "5": "TWO_HANDS",
    "6": "HORIZONTAL_SWIPE",
    "7": "VERTICAL_SWIPE",
    "8": "EMERGENCY_STOP",
    "9": "WATCHDOG_TIMEOUT",
    "0": "DISABLE_WHILE_PRESSED",
    "t": "HAND_SWITCH",
}

FRAME_FIELDS = [
    "trial",
    "scenario",
    "expected_hand",
    "source",
    "elapsed_ms",
    "frame_id",
    "hands",
    "hand_labels",
    "selection_status",
    "track_id",
    "raw_gesture",
    "stable_gesture",
    "safety_state",
    "can_start_action",
    "cancel_required",
    "pinch_event",
    "pinch_pressed",
    "thumb_index_distance",
    "motion_event",
    "watchdog_status",
    "watchdog_reason",
    "trip_before_poll",
    "palm_x",
    "palm_y",
    "inference_ms",
    "frame_gap_ms",
]

TRIAL_FIELDS = [
    "trial",
    "scenario",
    "expected_hand",
    "verdict",
    "detail",
    "frame_count",
    "max_hands",
    "pinch_events",
    "motion_events",
    "state_transitions",
    "watchdog_reasons",
    "average_inference_ms",
    "max_frame_gap_ms",
]


@dataclass
class Trial:
    trial_id: int
    scenario: str
    expected_hand: str
    started_at: float = field(default_factory=monotonic)
    rows: list[dict] = field(default_factory=list)
    last_capture_ns: int | None = None


def record(
    trial: Trial,
    writer,
    result: PipelineResult,
    source: str,
    tracking: TrackingResult | None = None,
    *,
    trip_before_poll: bool = False,
) -> None:
    palm_x = ""
    palm_y = ""
    gap_ms = ""

    if tracking is not None:
        if len(tracking.hands) == 1 and len(tracking.hands[0].landmarks) == 21:
            palm_x, palm_y = get_palm_position(tracking.hands[0])

        if trial.last_capture_ns is not None:
            gap_ms = (tracking.captured_at_ns - trial.last_capture_ns) / 1_000_000

        trial.last_capture_ns = tracking.captured_at_ns

    row = {
        "trial": trial.trial_id,
        "scenario": trial.scenario,
        "expected_hand": trial.expected_hand,
        "source": source,
        "elapsed_ms": round(
            (monotonic() - trial.started_at) * 1000,
            2,
        ),
        "frame_id": tracking.frame_id if tracking else "",
        "hands": len(tracking.hands) if tracking else "",
        "hand_labels": (
            ",".join(hand.handedness for hand in tracking.hands) if tracking else ""
        ),
        "selection_status": result.selection_status.value,
        "track_id": result.safety.track_id,
        "raw_gesture": result.raw_gesture.value,
        "stable_gesture": result.stable_gesture.value,
        "safety_state": result.safety.state.value,
        "can_start_action": result.safety.can_start_action,
        "cancel_required": result.safety.cancel_required,
        "pinch_event": result.pinch_event.value,
        "pinch_pressed": result.pinch_pressed,
        "thumb_index_distance": result.thumb_index_distance,
        "motion_event": (
            result.motion_event.gesture.value if result.motion_event else ""
        ),
        "watchdog_status": result.watchdog.status.value,
        "watchdog_reason": (
            result.watchdog.reason.value if result.watchdog.reason else ""
        ),
        "trip_before_poll": trip_before_poll,
        "palm_x": palm_x,
        "palm_y": palm_y,
        "inference_ms": (tracking.inference_ms if tracking else ""),
        "frame_gap_ms": gap_ms,
    }

    previous_state = trial.rows[-1]["safety_state"] if trial.rows else None

    trial.rows.append(row)
    writer.writerow(row)

    if (
        source != "FRAME"
        or previous_state != row["safety_state"]
        or row["pinch_event"] != "NONE"
        or row["motion_event"]
    ):
        print(
            f"[Trial {trial.trial_id}] "
            f"{source} | "
            f"State: {row['safety_state']} | "
            f"Selection: {row['selection_status']} | "
            f"Pinch: {row['pinch_event']} | "
            f"Motion: {row['motion_event'] or '-'} | "
            f"Reason: {row['watchdog_reason'] or '-'}"
        )


def find_row(rows, condition, start=0):
    for index in range(start, len(rows)):
        if condition(rows[index]):
            return index

    return None


def grade(trial: Trial) -> tuple[str, str]:
    rows = trial.rows

    frames = [row for row in rows if row["source"] == "FRAME"]

    if len(frames) < 5:
        return "FAIL", "Data frame tidak mencukupi."

    pinches = [row["pinch_event"] for row in rows if row["pinch_event"] != "NONE"]

    motions = [row["motion_event"] for row in rows if row["motion_event"]]

    # Invariant keamanan untuk seluruh skenario.
    for row in rows:
        has_new_action = row["pinch_event"] == "PRESSED" or bool(row["motion_event"])

        if has_new_action and (
            not row["can_start_action"]
            or row["safety_state"] != "ARMED"
            or row["watchdog_status"] != "MONITORING"
        ):
            return "FAIL", "Aksi muncul tanpa izin keamanan."

        if row["pinch_pressed"] and (
            row["cancel_required"] or row["safety_state"] != "ARMED"
        ):
            return "FAIL", "Input masih tertahan saat tidak aman."

    scenario = trial.scenario

    armed_at = find_row(
        rows,
        lambda row: row["safety_state"] == "ARMED",
    )

    press_at = find_row(
        rows,
        lambda row: row["pinch_event"] == "PRESSED",
    )

    valid = False
    detail = "Skenario tidak memenuhi expected result."

    if scenario not in (
        "EMERGENCY_STOP",
        "WATCHDOG_TIMEOUT",
    ):
        if any(row["safety_state"] == "EMERGENCY_STOP" for row in rows):
            return "FAIL", "Emergency stop tidak diharapkan."

    if scenario == "DISABLED":
        valid = (
            all(row["safety_state"] == "DISABLED" for row in rows)
            and max(row["hands"] for row in frames) >= 1
            and not pinches
            and not motions
        )

        detail = "Controller disabled tanpa event aksi."

    elif scenario == "ARMING":
        initial_open = find_row(
            rows,
            lambda row: (
                row["safety_state"] == "WAITING_FOR_ARM"
                and row["raw_gesture"] == "OPEN_PALM"
            ),
        )

        arming = find_row(
            rows,
            lambda row: row["safety_state"] == "ARMING",
        )

        release = find_row(
            rows,
            lambda row: row["safety_state"] == "WAITING_FOR_RELEASE",
        )

        valid = (
            initial_open is not None
            and arming is not None
            and release is not None
            and armed_at is not None
            and initial_open < arming < release < armed_at
            and not pinches
            and not motions
        )

        detail = "Urutan aktivasi FIST dan OPEN_PALM benar."

    elif scenario == "PINCH_DRAG":
        held_frames = [
            row for row in frames if row["pinch_pressed"] and row["palm_x"] != ""
        ]

        displacement = 0.0

        if held_frames:
            first = held_frames[0]

            displacement = max(
                hypot(
                    row["palm_x"] - first["palm_x"],
                    row["palm_y"] - first["palm_y"],
                )
                for row in held_frames
            )

        release_at = find_row(
            rows,
            lambda row: row["pinch_event"] == "RELEASED",
        )

        held_ms = 0.0

        if press_at is not None and release_at is not None:
            held_ms = rows[release_at]["elapsed_ms"] - rows[press_at]["elapsed_ms"]

        valid = (
            pinches == ["PRESSED", "RELEASED"]
            and not motions
            and held_ms >= 600
            and displacement >= 0.07
        )

        detail = f"Hold: {held_ms:.0f} ms | Displacement: {displacement:.3f}"

    elif scenario in ("TRACKING_LOSS", "TWO_HANDS"):
        expected_status = "NO_HAND" if scenario == "TRACKING_LOSS" else "MULTIPLE_HANDS"

        if press_at is not None:
            loss_at = find_row(
                rows,
                lambda row: row["selection_status"] == expected_status,
                start=press_at + 1,
            )

            if loss_at is not None:
                reacquire_at = find_row(
                    rows,
                    lambda row: (
                        row["safety_state"] == "WAITING_FOR_ARM"
                        and row["track_id"] is not None
                        and row["track_id"] != rows[press_at]["track_id"]
                    ),
                    start=loss_at + 1,
                )

                valid = (
                    pinches == ["PRESSED", "CANCELLED"]
                    and not motions
                    and reacquire_at is not None
                    and not any(
                        row["safety_state"] == "ARMED" for row in rows[loss_at:]
                    )
                )

        detail = "Pinch dibatalkan dan tangan harus arming ulang."

    elif scenario in (
        "HORIZONTAL_SWIPE",
        "VERTICAL_SWIPE",
    ):
        expected = (
            ["SWIPE_LEFT", "SWIPE_RIGHT"]
            if scenario == "HORIZONTAL_SWIPE"
            else ["SWIPE_UP", "SWIPE_DOWN"]
        )

        motion_rows = [index for index, row in enumerate(rows) if row["motion_event"]]

        if len(motion_rows) == 2:
            first, second = motion_rows

            valid = (
                motions == expected
                and not pinches
                and rows[first]["track_id"] == rows[second]["track_id"]
                and any(
                    row["stable_gesture"] == "FIST" for row in rows[first + 1 : second]
                )
                and all(
                    row["safety_state"] == "ARMED" for row in rows[first : second + 1]
                )
            )

        detail = "Dua swipe sesuai arah tanpa event berulang."

    elif scenario in (
        "EMERGENCY_STOP",
        "WATCHDOG_TIMEOUT",
    ):
        expected_reason = (
            "MANUAL_STOP" if scenario == "EMERGENCY_STOP" else "FRAME_TIMEOUT"
        )

        stop_source = "EMERGENCY" if scenario == "EMERGENCY_STOP" else "FREEZE"

        stop_at = find_row(
            rows,
            lambda row: (
                row["source"] == stop_source
                and row["safety_state"] == "EMERGENCY_STOP"
                and row["watchdog_reason"] == expected_reason
            ),
        )

        if stop_at is not None:
            attempt = find_row(
                rows,
                lambda row: (
                    row["source"] == "ENABLE"
                    and row["safety_state"] == "EMERGENCY_STOP"
                ),
                start=stop_at + 1,
            )

            reset_at = find_row(
                rows,
                lambda row: (
                    row["source"] == "RESET" and row["safety_state"] == "DISABLED"
                ),
                start=stop_at + 1,
            )

            valid = (
                pinches == ["PRESSED", "CANCELLED"]
                and not motions
                and attempt is not None
                and reset_at is not None
                and attempt < reset_at
                and all(row["safety_state"] == "DISABLED" for row in rows[reset_at:])
            )

            if scenario == "WATCHDOG_TIMEOUT":
                valid = valid and rows[stop_at]["trip_before_poll"]

        detail = "Emergency terkunci sampai reset manual."

    elif scenario == "DISABLE_WHILE_PRESSED":
        disable_at = find_row(
            rows,
            lambda row: (
                row["source"] == "DISABLE" and row["pinch_event"] == "CANCELLED"
            ),
        )

        valid = (
            pinches == ["PRESSED", "CANCELLED"]
            and not motions
            and disable_at is not None
            and all(row["safety_state"] == "DISABLED" for row in rows[disable_at:])
        )

        detail = "Disable membatalkan input yang tertahan."

    elif scenario == "HAND_SWITCH":
        if armed_at is not None:
            loss_at = find_row(
                rows,
                lambda row: row["selection_status"] == "NO_HAND",
                start=armed_at + 1,
            )

            if loss_at is not None:
                new_hand = find_row(
                    rows,
                    lambda row: (
                        row["safety_state"] == "WAITING_FOR_ARM"
                        and row["track_id"] is not None
                        and row["track_id"] != rows[armed_at]["track_id"]
                        and row["hand_labels"] != rows[armed_at]["hand_labels"]
                    ),
                    start=loss_at + 1,
                )

                valid = (
                    new_hand is not None
                    and not pinches
                    and not motions
                    and not any(
                        row["safety_state"] == "ARMED" for row in rows[loss_at:]
                    )
                )

        detail = "Tangan baru tidak mewarisi izin tangan lama."

    return ("PASS", detail) if valid else ("FAIL", f"Expected tidak tercapai: {detail}")


def finish_trial(
    trial: Trial,
    writer,
    *,
    excluded=False,
) -> None:
    if excluded:
        verdict = "EXCLUDED"
        detail = "Percobaan dibatalkan pengguna."

    else:
        verdict, detail = grade(trial)

    frames = [row for row in trial.rows if row["source"] == "FRAME"]

    states = []

    for row in trial.rows:
        state = row["safety_state"]

        if not states or states[-1] != state:
            states.append(state)

    inference = [row["inference_ms"] for row in frames if row["inference_ms"] != ""]

    gaps = [row["frame_gap_ms"] for row in frames if row["frame_gap_ms"] != ""]

    writer.writerow(
        {
            "trial": trial.trial_id,
            "scenario": trial.scenario,
            "expected_hand": trial.expected_hand,
            "verdict": verdict,
            "detail": detail,
            "frame_count": len(frames),
            "max_hands": max(
                (row["hands"] for row in frames),
                default=0,
            ),
            "pinch_events": ",".join(
                row["pinch_event"] for row in trial.rows if row["pinch_event"] != "NONE"
            ),
            "motion_events": ",".join(
                row["motion_event"] for row in trial.rows if row["motion_event"]
            ),
            "state_transitions": ">".join(states),
            "watchdog_reasons": ",".join(
                sorted(
                    {
                        row["watchdog_reason"]
                        for row in trial.rows
                        if row["watchdog_reason"]
                    }
                )
            ),
            "average_inference_ms": (round(mean(inference), 2) if inference else ""),
            "max_frame_gap_ms": (round(max(gaps), 2) if gaps else ""),
        }
    )

    print(f"\nTrial {trial.trial_id} [{trial.scenario}]: {verdict}")
    print(detail)
    print()


def draw_overlay(
    image,
    result: PipelineResult,
    scenario: str,
    expected_hand: str,
    recording: bool,
):
    lines = [
        f"{scenario} | {expected_hand} | {'RECORDING' if recording else 'READY'}",
        f"State: {result.safety.state}",
        f"Selection: {result.selection_status}",
        f"Raw: {result.raw_gesture}",
        f"Stable: {result.stable_gesture}",
        f"Pinch: {result.pinch_event} | Held: {result.pinch_pressed}",
        f"Watchdog: {result.watchdog.status}",
        f"Reason: {result.watchdog.reason or '-'}",
        "SPACE: Start/Finish | E: Enable | D: Disable",
        "X: E-stop | R: Reset | F: Freeze | Q: Quit",
    ]

    panel_x = image.shape[1]
    
    image = cv2.copyMakeBorder(
        image,
        top = 0,
        bottom = 0,
        left = 0,
        right = 430,
        borderType = cv2.BORDER_CONSTANT,
        value=(18, 18, 18),
    )

    for index, line in enumerate(lines):
        color = (
            (0, 255, 0)
            if index == 1 and result.safety.state == SafetyState.ARMED
            else (255, 255, 255)
        )

        cv2.putText(
            image,
            line,
            (panel_x + 15, 25 + index * 21),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.47,
            color,
            1,
            cv2.LINE_AA,
        )

    return image


def main() -> int:
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    session_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    trial_path = OUTPUT_DIR / f"safety_trials_{session_id}.csv"

    frame_path = OUTPUT_DIR / f"safety_frames_{session_id}.csv"

    pipeline = SafetyPipeline()

    scenario = SCENARIOS["1"]
    expected_hand = "Right"

    trial: Trial | None = None
    trial_number = 0

    window_created = False
    exit_code = 0

    print("KlikAngin Safety Pipeline Evaluation")

    for key, name in SCENARIOS.items():
        print(f"{key.upper()}: {name}")

    print("\nL: Left | K: Right")
    print("SPACE: Mulai/Selesai percobaan")
    print("E: Enable | D: Disable")
    print("X: Emergency | R: Reset | F: Freeze")
    print("Backspace: Exclude | Q/Esc: Keluar\n")

    with (
        trial_path.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as trial_file,
        frame_path.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as frame_file,
    ):
        trial_writer = csv.DictWriter(
            trial_file,
            fieldnames=TRIAL_FIELDS,
        )

        frame_writer = csv.DictWriter(
            frame_file,
            fieldnames=FRAME_FIELDS,
        )

        trial_writer.writeheader()
        frame_writer.writeheader()

        try:
            with (
                HandTracker(
                    MODEL_PATH,
                    max_hands=2,
                ) as tracker,
                Camera() as camera,
            ):
                while True:
                    frame = camera.read()
                    tracking = tracker.track(frame)

                    result = pipeline.process(
                        frame.captured_at_ns / 1_000_000_000,
                        tracking.hands,
                        frame_width=frame.image.shape[1],
                        frame_height=frame.image.shape[0],
                    )

                    if trial is not None:
                        record(
                            trial,
                            frame_writer,
                            result,
                            "FRAME",
                            tracking,
                        )

                    image = cv2.flip(frame.image, 1)

                    image = draw_landmarks(
                        image,
                        tracking,
                        mirrored=True,
                    )

                    image = draw_overlay(
                        image,
                        result,
                        scenario,
                        expected_hand,
                        trial is not None,
                    )

                    cv2.imshow(WINDOW_NAME, image)
                    window_created = True

                    key = cv2.waitKey(1) & 0xFF
                    char = chr(key).lower()

                    if key == 27 or char == "q":
                        break

                    if (
                        cv2.getWindowProperty(
                            WINDOW_NAME,
                            cv2.WND_PROP_VISIBLE,
                        )
                        < 1
                    ):
                        break

                    if trial is None:
                        if char in SCENARIOS:
                            scenario = SCENARIOS[char]
                            print(f"Scenario: {scenario}")

                        elif char == "l":
                            expected_hand = "Left"

                        elif char == "k":
                            expected_hand = "Right"

                        elif key == 32:
                            pipeline.disable()
                            pipeline.clear_emergency()

                            trial_number += 1

                            trial = Trial(
                                trial_id=trial_number,
                                scenario=scenario,
                                expected_hand=expected_hand,
                            )

                            record(
                                trial,
                                frame_writer,
                                pipeline.disable(),
                                "START",
                            )

                        continue

                    if key in (8, 32):
                        finish_trial(
                            trial,
                            trial_writer,
                            excluded=key == 8,
                        )

                        trial = None

                        pipeline.disable()
                        pipeline.clear_emergency()

                        trial_file.flush()
                        frame_file.flush()

                    elif char == "e":
                        record(
                            trial,
                            frame_writer,
                            pipeline.enable(),
                            "ENABLE",
                        )

                    elif char == "d":
                        record(
                            trial,
                            frame_writer,
                            pipeline.disable(),
                            "DISABLE",
                        )

                    elif char == "x":
                        record(
                            trial,
                            frame_writer,
                            pipeline.emergency_stop(),
                            "EMERGENCY",
                        )

                    elif char == "r":
                        record(
                            trial,
                            frame_writer,
                            pipeline.clear_emergency(),
                            "RESET",
                        )

                    elif char == "f" and pipeline.state == SafetyState.ARMED:
                        print("Simulasi pipeline freeze: 650 ms")

                        # Sengaja menghentikan pemrosesan heartbeat.
                        sleep(0.65)

                        # Baca status tanpa memanggil poll().
                        background_tripped = (
                            pipeline.watchdog_status.status == WatchdogStatus.TRIPPED
                        )

                        stopped = pipeline.poll()

                        if stopped is None:
                            stopped = pipeline.emergency_stop()

                        record(
                            trial,
                            frame_writer,
                            stopped,
                            "FREEZE",
                            trip_before_poll=background_tripped,
                        )

        except (
            CameraError,
            TrackingError,
            cv2.error,
            RuntimeError,
        ) as error:
            print(f"Error: {error}")
            exit_code = 1

        except KeyboardInterrupt:
            pass

        finally:
            if trial is not None:
                finish_trial(
                    trial,
                    trial_writer,
                    excluded=True,
                )

            pipeline.disable()

            if window_created:
                cv2.destroyAllWindows()

    print(f"Trial CSV : {trial_path}")
    print(f"Frame CSV : {frame_path}")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
