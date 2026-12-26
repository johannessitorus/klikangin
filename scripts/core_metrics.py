"""Statistik waktu monotonik dan keputusan simulasi tanpa menyimpan frame."""

from collections import Counter
from math import ceil, isfinite
from statistics import fmean

from klikangin.control.core import FrameReport
from klikangin.gestures.safety_controller import SafetyState


def describe(samples: list[float]) -> dict[str, float | None]:
    """Persentil peringkat terdekat. Sampel kosong tetap tidak terukur."""
    if not samples:
        return dict.fromkeys(("min", "mean", "p95", "max"))
    ordered = sorted(samples)
    return {
        "min": round(ordered[0], 3),
        "mean": round(fmean(ordered), 3),
        "p95": round(ordered[ceil(0.95 * len(ordered)) - 1], 3),
        "max": round(ordered[-1], 3),
    }


class Metrics:
    """Satu jendela pengukuran, baik sesi lengkap maupun satu percobaan."""

    def __init__(self) -> None:
        self.frames = 0
        self.controls: Counter[str] = Counter()
        self.stop_events: list[dict] = []
        self.frame_ages: list[float] = []
        self.action_times: dict[str, list[float]] = {}
        self.first: float | None = None
        self.last: float | None = None
        self.completed: float | None = None
        self.invalid_intervals = 0
        self.inference: list[float] = []
        self.gaps: list[float] = []
        self.latencies: list[float] = []
        self.states: Counter[str] = Counter()
        self.selection: Counter[str] = Counter()
        self.raw: Counter[str] = Counter()
        self.stable: Counter[str] = Counter()
        self.motion: Counter[str] = Counter()
        self.actions: Counter[str] = Counter()
        self.intents: Counter[str] = Counter()
        self.stops: Counter[str] = Counter()
        self.losses: Counter[str] = Counter()
        self.trips: Counter[str] = Counter()
        self.modes: Counter[str] = Counter()
        self.transitions: list[str] = []
        self.rejected = 0
        self.previous_stop = None
        self.previous_track: int | None = None
        self.is_armed = False
        self.activations = 0
        self.permitted = 0
        self.mapping: Counter[str] = Counter()
        self.trips_by_watchdog: Counter[str] = Counter()

    def observe(self, report: FrameReport) -> None:
        tracking = report.tracking
        capture = tracking.captured_at_ns / 1e9
        if self.first is None:
            self.first = capture
        previous_capture = self.last
        if self.last is not None:
            if capture > self.last:
                self.gaps.append(1000 * (capture - self.last))
            else:
                self.invalid_intervals += 1
        self.last = capture
        self.completed = report.completed_at
        self.frames += 1
        if isfinite(tracking.inference_ms) and tracking.inference_ms >= 0:
            self.inference.append(tracking.inference_ms)
        result = report.result
        state = result.safety.state
        if report.completed_at is not None and report.completed_at >= capture:
            self.frame_ages.append((report.completed_at - capture) * 1000)
        self.mapping[report.mapping_status] += 1
        self.modes[report.mode.value] += 1
        self.states[state.value] += 1
        changed = not self.transitions or self.transitions[-1] != state.value
        if changed:
            self.transitions.append(state.value)
        armed = state is SafetyState.ARMED
        if armed and not self.is_armed:
            self.activations += 1
        self.is_armed = armed
        if result.safety.can_start_action:
            self.permitted += 1
        status = result.selection_status.value
        self.selection[status] += 1
        if state not in (SafetyState.DISABLED, SafetyState.EMERGENCY_STOP):
            if self.previous_track is not None:
                if status != "ACTIVE":
                    self.losses[status] += 1
                elif result.safety.track_id != self.previous_track:
                    self.losses["TRACK_CHANGED"] += 1
            self.previous_track = result.safety.track_id if status == "ACTIVE" else None
            self.raw[result.raw_gesture.value] += 1
            self.stable[result.stable_gesture.value] += 1
            if result.motion_event:
                self.motion[result.motion_event.gesture.value] += 1
        else:
            self.previous_track = None
        if report.stop_reason and report.stop_reason != self.previous_stop:
            self.stops[report.stop_reason] += 1
            self.stop_events.append(
                {
                    "frame": self.frames,
                    "offset_ms": round((capture - self.first) * 1000, 3),
                    "source": report.stop_reason,
                    "state": state.value,
                    "selection": status,
                    "watchdog": result.watchdog.reason.value
                    if result.watchdog.reason
                    else None,
                    "gap_ms": round(1000 * (capture - previous_capture), 3)
                    if previous_capture is not None and capture > previous_capture
                    else None,
                    "inference_ms": round(tracking.inference_ms, 3)
                    if isfinite(tracking.inference_ms)
                    else None,
                }
            )
        self.previous_stop = report.stop_reason
        if state is SafetyState.EMERGENCY_STOP and changed:
            self.trips[report.stop_reason or "UNKNOWN"] += 1
            if result.watchdog.reason:
                self.trips_by_watchdog[result.watchdog.reason.value] += 1
        if report.intent:
            name = report.intent.action.value
            self.intents[name] += 1
            if report.simulated:
                self.actions[name] += 1
                if report.completed_at is not None and report.completed_at >= capture:
                    latency = 1000 * (report.completed_at - capture)
                    self.latencies.append(latency)
                    self.action_times.setdefault(name, []).append(latency)
            else:
                self.rejected += 1

    def metrics(self) -> dict:
        interval = self.last - self.first if self.frames else 0.0
        duration = (
            max(
                0.0,
                (self.completed if self.completed is not None else self.last)
                - self.first,
            )
            if self.frames
            else 0.0
        )
        timing = describe(self.inference)
        return {
            "frames": self.frames,
            "controls": self.controls,
            "capture_to_report_ms": describe(self.frame_ages),
            "action_latency_ms": {k: describe(v) for k, v in self.action_times.items()},
            "stop_events": self.stop_events,
            "duration_s": round(duration, 6),
            "average_fps": round((self.frames - 1) / interval, 3)
            if interval > 0 and not self.invalid_intervals
            else None,
            "invalid_intervals": self.invalid_intervals,
            "inference_ms": timing,
            "mean_inference_ms": timing["mean"],
            "frame_gap_ms": describe(self.gaps),
            "gaps_over_150_ms": sum(d > 150.000001 for d in self.gaps),
            "capture_to_action_ms": describe(self.latencies),
            "safety_frames": self.states,
            "activation_path": self.transitions,
            "activated": bool(self.activations),
            "armed_periods": self.activations,
            "permitted_frames": self.permitted,
            "selection_frames": self.selection,
            "tracking_losses": self.losses,
            "stop_reasons": self.stops,
            "emergency_reasons": self.trips,
            "watchdog_reasons": self.trips_by_watchdog,
            "mapping_frames": self.mapping,
            "mode_frames": self.modes,
            "raw_gestures": self.raw,
            "stable_gestures": self.stable,
            "motion_events": self.motion,
            "actions": self.actions,
            "intents": self.intents,
            "rejected": self.rejected,
        }
