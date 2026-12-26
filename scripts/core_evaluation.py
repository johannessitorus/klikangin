"""Evaluasi satu skenario latihan per proses, tanpa menyimpan citra."""

import argparse
import csv
import json
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

from core_metrics import Metrics, describe
from core_prototype import MODEL, MODES, practice_profile, run
from core_trials import TARGETS, Trial

from klikangin.control.core import FrameReport
from klikangin.vision.camera import CameraError
from klikangin.vision.hand_tracker import TrackingError

OUTPUT = Path(__file__).resolve().parents[1] / "artifacts/evaluation"

SCENARIOS = {
    "diam": "Jangan aktifkan. Gerakkan tangan selama 30 detik. Harapan: nol aksi.",
    "kursor": "Mode 1. Tunjuk tengah lalu gerakkan ke empat tepi. Periksa arah dan loncatan.",
    "klik": "Mode 1. Gerakkan telunjuk sebelum setiap percobaan. Pinch sesuai target selama 350 ms lalu buka telapak. INDEX kiri, MIDDLE kanan, RING ganda.",
    "konflik": "Mode 1. Rapatkan ibu jari dengan dua jari bersamaan lalu buka. Harapan: nol klik dan seret.",
    "seret": "Mode 1. Gerakkan telunjuk, pinch telunjuk satu detik, geser dan buka. Harapan: satu awal dan akhir, nol klik.",
    "gulir": "Mode 1. Bentuk V, naik dan turun lalu diam. Periksa arah, tidak ada perpindahan kursor.",
    "presentasi": "Mode 2. Satu sapuan sesuai target per T. Sesudah N, kepalkan sebentar untuk reset dan buka telapak.",
    "media": "Mode 3. Satu sapuan sesuai target per T. Sesudah N, kepalkan sebentar untuk reset dan buka telapak.",
    "putar": "Mode 3. Sesudah aktivasi, buka telapak, kepalkan satu detik, buka. Harapan: satu play/pause.",
    "hilang": "Mode 1. Saat seret aktif, sembunyikan tangan lalu kembalikan. Harapan: tombol lepas dan perlu aktivasi ulang.",
    "dua": "Mode 1. Saat aktif, tampilkan tangan kedua. Harapan: izin dicabut.",
    "mode": "Saat seret aktif tekan 2. Harapan: seret berhenti dan presentasi menunggu aktivasi.",
    "darurat": "Saat seret aktif pindah fokus dan tekan Ctrl+Alt+F10. Periksa status darurat sebelum reset.",
    "kamera": "Cabut kamera eksternal saat latihan. Periksa penutupan dan mulai ulang tanpa aktivasi.",
}


class Summary(Metrics):
    """Sesi tunggal. Hanya tombol T dan N yang membatasi percobaan."""

    def __init__(
        self,
        scenario: str = "diam",
        target: str | None = None,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        super().__init__()
        if scenario not in TARGETS:
            raise ValueError("Skenario tidak dikenal")
        options = TARGETS[scenario]
        if target and target not in [g.gesture for g in options]:
            raise ValueError("Target tidak sesuai skenario")
        self.goal = (
            options[0]
            if target is None
            else next(g for g in options if g.gesture == target)
        )
        self.scenario = scenario
        self.clock = clock
        self.trial: Trial | None = None
        self.rows: list[dict] = []
        self.outside: Counter[str] = Counter()
        self.error: str | None = None

    def handle(self, key: int) -> None:
        if ord("A") <= key <= ord("Z"):
            key += 32
        if key == ord("t") and self.trial is None:
            self.trial = Trial(
                len(self.rows) + 1, self.scenario, self.goal, self.clock()
            )
        elif key == ord("n") and self.trial:
            self.finish(True)
        elif key in (ord("e"), ord("r"), ord("p"), 32, *MODES):
            control = "SPACE" if key == 32 else chr(key).upper()
            self.controls[control] += 1
            if self.trial:
                self.trial.controls[control] += 1

    def status(self) -> str:
        label = (
            f"#{self.trial.number} aktif | N selesai"
            if self.trial
            else f"T mulai #{len(self.rows) + 1}"
        )
        if self.trial is None and self.rows:
            label = f"{self.rows[-1]['status']} | {label}"
        return f"{self.scenario} | {self.goal.gesture} | {label}"

    def finish(self, complete: bool) -> None:
        if self.trial is not None:
            row = self.trial.row(self.clock(), complete)
            self.rows.append(row)
            self.trial = None
            print(f"Percobaan {row['trial']}: {row['status']}", flush=True)

    def observe(self, report: FrameReport) -> None:
        super().observe(report)
        if self.trial:
            self.trial.observe(report)
        elif report.simulated and report.intent:
            self.outside[report.intent.action.value] += 1

    def save(self, scenario: str, finished: bool, directory: Path) -> Path:
        if scenario not in SCENARIOS or scenario != self.scenario:
            raise ValueError("Skenario tidak cocok")
        self.finish(False)
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        path = directory / f"{stamp}-{scenario}.json"
        counts = Counter(row["status"] for row in self.rows)
        pending = counts["INCOMPLETE"] + counts["MANUAL_REVIEW"]
        result = {
            "schema_version": 2,
            "scenario": scenario,
            "practice": True,
            "normal_exit": finished,
            "error": self.error,
            **self.metrics(),
            "expected_gesture": self.goal.gesture,
            "expected_actions": self.goal.actions,
            "trials": len(self.rows),
            "response_ms": describe(
                [
                    row["response_ms"]
                    for row in self.rows
                    if row["response_ms"] is not None
                ]
            ),
            "successful": counts["PASS"],
            "failed": len(self.rows) - counts["PASS"] - pending,
            "unscored": pending,
            "verdict_counts": counts,
            "duplicates": sum(r["duplicates"] for r in self.rows),
            "false_activations": sum(r["false_activations"] for r in self.rows),
            "actions_outside_trials": self.outside,
            "manual_verdict": None,
            "trials_csv": path.with_suffix(".csv").name,
        }
        with path.with_suffix(".csv").open("x", encoding="utf-8", newline="") as file:
            columns = (
                list(self.rows[0])
                if self.rows
                else list(Trial(0, scenario, self.goal, 0.0).row(0.0, False))
            )
            writer = csv.DictWriter(file, fieldnames=columns)
            writer.writeheader()
            for row in self.rows:
                writer.writerow(
                    {
                        key: json.dumps(
                            value, ensure_ascii=False, separators=(",", ":")
                        )
                        if isinstance(value, (dict, list, tuple))
                        else value
                        for key, value in row.items()
                    }
                )
        with path.open("x", encoding="utf-8") as file:
            json.dump(result, file, indent=2, allow_nan=False)
        return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--camera", type=int)
    parser.add_argument("--profile", default="active", help="active atau ID profil")
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument(
        "--target", type=str.upper, help="Pilih satu gesture yang akan diuji"
    )
    args = parser.parse_args()
    targets = [goal.gesture for goal in TARGETS[args.scenario]]
    if args.target and args.target not in targets:
        parser.error("Target yang tersedia: " + ", ".join(targets))
    profile = practice_profile(args.profile)
    camera = (
        args.camera if args.camera is not None else profile.camera_id if profile else 0
    )
    summary = Summary(args.scenario, args.target)
    print("Latihan lokal | Satu target per percobaan")
    print(SCENARIOS[args.scenario])
    print("Pilihan target:", ", ".join(targets))
    print("Target sesi:", summary.goal.gesture)
    if args.scenario in ("klik", "seret", "hilang", "mode", "darurat", "konflik"):
        print(
            "Gerakkan telunjuk sampai MOVE sebelum T. Setelah T lakukan satu percobaan tanpa menggeser kursor terlebih dahulu."
        )
    if args.scenario != "diam":
        print("Pilih mode lalu tekan E, kepalkan dan buka telapak hingga ARMED.")
    print("T mulai satu percobaan, N akhiri, Q keluar. Aksi selalu disimulasikan.")
    finished = False
    try:
        run(
            camera,
            args.model,
            summary.observe,
            profile=profile,
            on_key=summary.handle,
            status=summary.status,
        )
        finished = True
    except BaseException as error:
        summary.error = type(error).__name__
        if isinstance(error, (CameraError, TrackingError)):
            fault = (
                "CAMERA_ERROR" if isinstance(error, CameraError) else "TRACKING_ERROR"
            )
            summary.stops[fault] += 1
            if summary.trial:
                summary.trial.stops[fault] += 1
                summary.trial.failure = fault
        raise
    finally:
        if summary.frames or summary.error or summary.trial or summary.rows:
            print(summary.save(args.scenario, finished, OUTPUT))


if __name__ == "__main__":
    main()
