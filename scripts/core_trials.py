"""Penilaian satu upaya yang batasnya ditandai penguji."""

from dataclasses import dataclass

from core_metrics import Metrics

from klikangin.control.action_mapping import (
    CLICKS,
    SWIPE_ACTIONS,
    ActionType,
    ControlMode,
)
from klikangin.control.core import FrameReport
from klikangin.gestures.safety_controller import SafetyState


@dataclass(frozen=True)
class Goal:
    gesture: str
    actions: tuple[str, ...]
    mode: ControlMode = ControlMode.POINTER


TARGETS = {
    "diam": [Goal("NO_GESTURE", ())],
    "kursor": [Goal("POINTING", ("MOVE",))],
    "klik": [Goal(g.value, (a.value,)) for g, a in CLICKS.items()],
    "konflik": [Goal("AMBIGUOUS_PINCH", ())],
    "seret": [Goal("PINCH_INDEX_HOLD", ("DRAG_START", "DRAG_MOVE", "DRAG_END"))],
    "gulir": [Goal("PEACE", ("SCROLL",))],
    "presentasi": [
        Goal(g.value, (a.value,), ControlMode.PRESENTATION)
        for g, a in SWIPE_ACTIONS[ControlMode.PRESENTATION].items()
    ],
    "media": [
        Goal(g.value, (a.value,), ControlMode.MEDIA)
        for g, a in SWIPE_ACTIONS[ControlMode.MEDIA].items()
    ],
    "putar": [
        Goal("FIST_THEN_OPEN_PALM", (ActionType.PLAY_PAUSE.value,), ControlMode.MEDIA)
    ],
    "hilang": [Goal("HAND_LOST", ("DRAG_START",))],
    "dua": [Goal("MULTIPLE_HANDS", ())],
    "mode": [Goal("MODE_CHANGE", ("DRAG_START",))],
    "darurat": [Goal("GLOBAL_HOTKEY", ("DRAG_START",))],
    "kamera": [Goal("CAMERA_LOSS", ())],
}
CONTINUOUS = {"MOVE", "SCROLL", "DRAG_MOVE"}
CONDITIONS = {"hilang", "dua", "mode", "darurat", "kamera"}


class Trial(Metrics):
    """Satu tujuan dipilih sebelum gerakan, tanpa menebak maksud dari hasil."""

    def __init__(self, number: int, scenario: str, goal: Goal, start: float) -> None:
        super().__init__()
        self.number = number
        self.scenario = scenario
        self.goal = goal
        self.start = start
        self.duplicates = 0
        self.false_actions = 0
        self.first_response: float | None = None
        self.first_action_ms: float | None = None
        self.sequence: list[str] = []
        self.failure: str | None = None
        self.last_dragging = False
        self.activated_before = False
        self.unsafe_release = False
        self.trigger_seen = False
        self.rearmed = False
        self.active_hands = 0
        self.recognized: list[str] = []

    def observe(self, report: FrameReport) -> None:
        super().observe(report)
        r = report.result
        if r.safety.state not in (SafetyState.DISABLED, SafetyState.EMERGENCY_STOP):
            pose = r.stable_gesture.value
            if not self.recognized or self.recognized[-1] != pose:
                self.recognized.append(pose)
            if r.motion_event:
                self.recognized.append(r.motion_event.gesture.value)
        self.active_hands += int(bool(report.tracking.hands))
        was_dragging = self.last_dragging
        self.last_dragging = report.dragging
        self.unsafe_release |= report.release_pending
        if self.trigger_seen and self.is_armed:
            self.rearmed = True
        if (
            self.scenario == "mode"
            and report.mode is ControlMode.PRESENTATION
            and was_dragging
            and "DRAG_START" in self.actions
        ):
            self.trigger_seen = True
        if (
            self.scenario == "hilang"
            and was_dragging
            and "DRAG_START" in self.actions
            and report.stop_reason in ("NO_HAND", "TRACK_LOST")
        ):
            self.trigger_seen = True
        if (
            self.scenario == "dua"
            and self.activated_before
            and r.selection_status.value == "MULTIPLE_HANDS"
        ):
            self.trigger_seen = True
        if (
            self.scenario == "darurat"
            and was_dragging
            and "DRAG_START" in self.actions
            and report.stop_reason == "GLOBAL_HOTKEY"
            and r.safety.state is SafetyState.EMERGENCY_STOP
        ):
            self.trigger_seen = True
        self.activated_before = self.activated_before or self.is_armed
        if not report.intent or not report.simulated:
            return
        action = report.intent.action.value
        if action not in CONTINUOUS and self.actions[action] > 1:
            self.duplicates += 1
        if not self.sequence or self.sequence[-1] != action:
            self.sequence.append(action)
        if action not in self.goal.actions and not (
            action in ("DRAG_MOVE", "DRAG_CANCEL")
            and self.scenario in CONDITIONS
            and was_dragging
            and "DRAG_START" in self.actions
        ):
            self.false_actions += 1
        if report.completed_at is not None:
            if self.first_action_ms is None:
                self.first_action_ms = round(
                    (report.completed_at - self.start) * 1000, 3
                )
            if (
                self.first_response is None
                and self.goal.actions
                and action == self.goal.actions[0]
            ):
                self.first_response = round(
                    (report.completed_at - self.start) * 1000, 3
                )

    def verdict(self, complete: bool) -> str:
        if not complete or not self.frames:
            return "INCOMPLETE"
        if self.false_actions:
            return "UNEXPECTED_ACTION"
        if self.duplicates:
            return "DUPLICATE"
        if self.rejected or self.unsafe_release:
            return "DISPATCH_FAILURE"
        if self.trips and (
            self.scenario != "darurat" or self.trips != {"GLOBAL_HOTKEY": 1}
        ):
            return "EMERGENCY_STOP"
        if self.scenario == "diam":
            if self.activations or self.states["DISABLED"] != self.frames:
                return "UNEXPECTED_ENABLE"
            if (
                not self.active_hands
                or self.completed is None
                or self.completed - self.start < 30
            ):
                return "INSUFFICIENT_EXPOSURE"
            return "PASS"
        if not self.activations:
            return "NOT_ARMED"
        if self.goal.mode.value not in self.modes or (
            self.scenario != "mode" and len(self.modes) != 1
        ):
            return "WRONG_MODE"
        if self.scenario in CONDITIONS:
            if self.scenario == "kamera":
                return "MANUAL_REVIEW"
            if (
                self.rearmed
                or self.last_dragging
                or not self.trigger_seen
                or self.is_armed
            ):
                return "STOP_NOT_CONFIRMED"
            return "PASS"
        if (
            self.stops
            or not self.is_armed
            or self.activations != 1
            or self.invalid_intervals
        ):
            return "DISARMED"
        if self.scenario == "konflik":
            return (
                "MANUAL_REVIEW"
                if self.permitted and self.active_hands
                else "NO_EXPOSURE"
            )
        if tuple(self.sequence) != self.goal.actions or self.last_dragging:
            return "ACTION_MISMATCH"
        return "PASS"

    def row(self, end: float, complete: bool) -> dict:
        status = self.verdict(complete)
        return {
            "trial": self.number,
            "scenario": self.scenario,
            "expected_gesture": self.goal.gesture,
            "actual_gesture": self.recognized,
            "expected_actions": self.goal.actions,
            "actual_actions": self.sequence,
            "status": status,
            "complete": complete,
            "window_s": round(max(0.0, end - self.start), 6),
            "duplicates": self.duplicates,
            "false_activations": self.false_actions,
            "first_action_ms": self.first_action_ms,
            "response_ms": self.first_response,
            "last_dragging": self.last_dragging,
            "pending_release": self.unsafe_release,
            "trigger_seen": self.trigger_seen,
            "error": self.failure,
            **self.metrics(),
        }
