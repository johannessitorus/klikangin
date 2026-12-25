from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from threading import Event, Lock, Thread
from time import monotonic


class WatchdogStatus(StrEnum):
    """Status pemantauan watchdog."""

    STOPPED = "STOPPED"
    MONITORING = "MONITORING"
    TRIPPED = "TRIPPED"


class WatchdogReason(StrEnum):
    """Alasan penghentian keamanan."""

    FRAME_TIMEOUT = "FRAME_TIMEOUT"
    MANUAL_STOP = "MANUAL_STOP"
    INVALID_CLOCK = "INVALID_CLOCK"
    INTERNAL_ERROR = "INTERNAL_ERROR"


@dataclass(frozen=True, slots=True)
class WatchdogConfig:
    """Konfigurasi pemantauan heartbeat."""

    timeout: float = 0.30
    poll_interval: float = 0.02

    def __post_init__(self) -> None:
        if not (isfinite(self.timeout) and self.timeout > 0):
            raise ValueError("Watchdog timeout tidak valid.")

        if not (
            isfinite(self.poll_interval) and 0 < self.poll_interval <= self.timeout
        ):
            raise ValueError("Interval watchdog tidak valid.")


@dataclass(frozen=True, slots=True)
class WatchdogSnapshot:
    """Informasi status watchdog."""

    status: WatchdogStatus
    reason: WatchdogReason | None = None


class SafetyWatchdog:
    """Memantau heartbeat melalui background thread."""

    def __init__(
        self,
        config: WatchdogConfig | None = None,
        *,
        clock: Callable[[], float] = monotonic,
        on_trip: Callable[[], None] | None = None,
    ) -> None:
        self.config = config or WatchdogConfig()

        self._clock = clock
        self._on_trip = on_trip
        self._lock = Lock()

        self._wake_event = Event()
        self._trip_event = Event()

        self._thread: Thread | None = None
        self._running = False

        self._reason: WatchdogReason | None = None
        self._last_heartbeat: float | None = None
        self._last_clock: float | None = None

    def _snapshot_locked(self) -> WatchdogSnapshot:
        if self._reason is not None:
            return WatchdogSnapshot(
                status=WatchdogStatus.TRIPPED,
                reason=self._reason,
            )

        if self._running:
            return WatchdogSnapshot(
                status=WatchdogStatus.MONITORING,
            )

        return WatchdogSnapshot(
            status=WatchdogStatus.STOPPED,
        )

    def snapshot(self) -> WatchdogSnapshot:
        """Mengambil status watchdog secara thread-safe."""

        with self._lock:
            return self._snapshot_locked()

    def _trip_locked(
        self,
        reason: WatchdogReason,
    ) -> None:
        # Pertahankan penyebab pertama penghentian.
        if self._reason is None:
            self._reason = reason

        self._running = False

        self._wake_event.set()
        self._trip_event.set()

    def _read_clock_locked(self) -> float | None:
        try:
            timestamp = self._clock()

            valid = (
                isfinite(timestamp)
                and timestamp >= 0
                and (self._last_clock is None or timestamp >= self._last_clock)
            )

        except Exception:
            valid = False

        if not valid:
            self._trip_locked(
                WatchdogReason.INVALID_CLOCK,
            )
            return None

        self._last_clock = timestamp

        return timestamp

    def _check_locked(self) -> float | None:
        if not self._running:
            return None

        timestamp = self._read_clock_locked()

        if timestamp is None:
            return None

        if self._last_heartbeat is None:
            self._trip_locked(
                WatchdogReason.INTERNAL_ERROR,
            )
            return None

        elapsed = timestamp - self._last_heartbeat

        if elapsed >= self.config.timeout:
            self._trip_locked(
                WatchdogReason.FRAME_TIMEOUT,
            )
            return None

        return timestamp

    def check(self) -> WatchdogSnapshot:
        """Memeriksa timeout secara langsung."""

        with self._lock:
            self._check_locked()

            return self._snapshot_locked()

    def _monitor(self) -> None:
        """Melakukan pemeriksaan secara independen."""

        while not self._wake_event.wait(self.config.poll_interval):
            result = self.check()

            if result.status != WatchdogStatus.MONITORING:
                break

        if self._trip_event.is_set() and self._on_trip:
            self._on_trip()

    def start(self) -> bool:
        """Memulai pemantauan heartbeat."""

        with self._lock:
            if self._reason is not None:
                return False

            if self._running:
                return True

            if self._thread is not None:
                return False

            self._last_heartbeat = None
            self._last_clock = None

            timestamp = self._read_clock_locked()

            if timestamp is None:
                return False

            self._last_heartbeat = timestamp

            self._wake_event.clear()
            self._running = True

            self._thread = Thread(
                target=self._monitor,
                name="KlikAngin-Watchdog",
                daemon=True,
            )

            try:
                self._thread.start()

            except RuntimeError:
                self._thread = None

                self._trip_locked(
                    WatchdogReason.INTERNAL_ERROR,
                )

                return False

            return True

    def heartbeat(self) -> bool:
        """Memperbarui heartbeat apabila watchdog masih aman."""

        with self._lock:
            timestamp = self._check_locked()

            if timestamp is None:
                return False

            self._last_heartbeat = timestamp

            return True

    def emergency_stop(self) -> WatchdogSnapshot:
        """Memicu penghentian darurat secara manual."""

        with self._lock:
            self._trip_locked(
                WatchdogReason.MANUAL_STOP,
            )

            return self._snapshot_locked()

    def wait_for_trip(
        self,
        timeout: float | None = None,
    ) -> bool:
        """Menunggu sinyal penghentian darurat."""

        return self._trip_event.wait(timeout)

    def stop(self) -> None:
        """Menghentikan dan membersihkan background thread."""

        with self._lock:
            self._running = False
            self._wake_event.set()

            thread = self._thread

        if thread is not None:
            thread.join()

        with self._lock:
            if self._thread is thread:
                self._thread = None

    def reset(self) -> bool:
        """Mereset watchdog setelah dihentikan secara manual."""

        with self._lock:
            if self._running or self._thread is not None:
                return False

            self._reason = None
            self._last_heartbeat = None
            self._last_clock = None

            self._trip_event.clear()

            return True
