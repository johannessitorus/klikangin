"""Evaluasi satu skenario latihan per proses, tanpa menyimpan citra."""

import argparse
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from core_prototype import MODEL, run

from klikangin.control.core import FrameReport

OUTPUT = Path(__file__).resolve().parents[1] / "artifacts/evaluation"

SCENARIOS = {
    "diam": "Jangan aktifkan. Gerakkan tangan selama 30 detik. Harapan: nol aksi.",
    "kursor": "Mode 1. Tunjuk tengah lalu gerakkan ke empat tepi. Periksa arah dan loncatan.",
    "klik": "Mode 1. Gerakkan telunjuk sebelum setiap percobaan. Pinch telunjuk, tengah, lalu manis selama 350 ms, buka telapak sesudah masing-masing. Harapan: kiri, kanan, ganda.",
    "konflik": "Mode 1. Rapatkan ibu jari dengan dua jari bersamaan lalu buka. Harapan: nol klik dan seret.",
    "seret": "Mode 1. Gerakkan telunjuk, pinch telunjuk satu detik, geser dan buka. Harapan: satu awal dan akhir, nol klik.",
    "gulir": "Mode 1. Bentuk V, naik dan turun lalu diam. Periksa arah, tidak ada perpindahan kursor.",
    "presentasi": "Mode 2. Sapukan telapak ke kanan, kepalkan sebentar, lalu sapu kiri. Harapan: maju dan mundur sekali.",
    "media": "Mode 3. Sapu kanan, kiri, atas, bawah. Reset dengan kepalan di antara sapuan dan sesudah sapuan terakhir. Periksa satu perintah tiap sapuan.",
    "putar": "Mode 3. Sesudah aktivasi, buka telapak, kepalkan satu detik, buka. Harapan: satu play/pause.",
    "hilang": "Mode 1. Saat seret aktif, sembunyikan tangan lalu kembalikan. Harapan: tombol lepas dan perlu aktivasi ulang.",
    "dua": "Mode 1. Saat aktif, tampilkan tangan kedua. Harapan: izin dicabut.",
    "mode": "Saat seret aktif tekan 2. Harapan: seret berhenti dan presentasi menunggu aktivasi.",
    "darurat": "Saat seret aktif pindah fokus dan tekan Ctrl+Alt+F10. Periksa status darurat sebelum reset.",
    "kamera": "Cabut kamera eksternal saat latihan. Periksa penutupan dan mulai ulang tanpa aktivasi.",
}


class Summary:
    def __init__(self) -> None:
        self.frames = 0
        self.total_ms = 0.0
        self.actions: Counter[str] = Counter()
        self.states: Counter[str] = Counter()
        self.rejected = 0

    def observe(self, report: FrameReport) -> None:
        self.frames += 1
        self.total_ms += report.tracking.inference_ms
        self.states[report.result.safety.state.value] += 1
        if report.intent:
            if report.simulated:
                self.actions[report.intent.action.value] += 1
            else:
                self.rejected += 1

    def save(self, scenario: str, finished: bool, directory: Path) -> Path:
        if scenario not in SCENARIOS:
            raise ValueError("Skenario tidak dikenal")
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        path = directory / f"{stamp}-{scenario}.json"
        result = {
            "scenario": scenario,
            "practice": True,
            "normal_exit": finished,
            "frames": self.frames,
            "mean_inference_ms": round(self.total_ms / self.frames, 3)
            if self.frames
            else None,
            "actions": self.actions,
            "rejected": self.rejected,
            "safety_frames": self.states,
            "manual_verdict": None,
        }
        with path.open("x", encoding="utf-8") as file:
            json.dump(result, file, indent=2)
        return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", type=Path, default=MODEL)
    args = parser.parse_args()
    print(SCENARIOS[args.scenario])
    print("Untuk aktivasi tekan E, kepalkan tangan lalu buka telapak. Q selesai.")
    summary = Summary()
    finished = False
    try:
        run(args.camera, args.model, summary.observe)
        finished = True
    finally:
        if summary.frames:
            print(summary.save(args.scenario, finished, OUTPUT))


if __name__ == "__main__":
    main()
