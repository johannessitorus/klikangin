import pytest

from klikangin.gestures.watchdog import (
    SafetyWatchdog,
    WatchdogConfig,
    WatchdogReason,
    WatchdogStatus,
)


class FakeClock:
    """Jam simulasi untuk pengujian deterministik."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def watchdog():
    clock = FakeClock()

    worker = SafetyWatchdog(
        WatchdogConfig(
            timeout=0.30,
            poll_interval=0.10,
        ),
        clock=clock,
    )

    try:
        yield worker, clock

    finally:
        worker.stop()


def test_initial_stopped(watchdog):
    worker, _ = watchdog

    assert worker.snapshot().status == WatchdogStatus.STOPPED
    assert not worker.heartbeat()


def test_start_monitoring(watchdog):
    worker, _ = watchdog

    assert worker.start()

    assert worker.snapshot().status == WatchdogStatus.MONITORING


def test_heartbeat_extends_deadline(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = 0.20
    assert worker.heartbeat()

    clock.now = 0.40

    assert worker.check().status == WatchdogStatus.MONITORING

    clock.now = 0.51

    assert worker.check().status == WatchdogStatus.TRIPPED


def test_timeout_boundary(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = 0.30
    result = worker.check()

    assert result.status == WatchdogStatus.TRIPPED
    assert result.reason == WatchdogReason.FRAME_TIMEOUT


def test_late_heartbeat_rejected(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = 0.31

    assert not worker.heartbeat()
    assert worker.snapshot().status == WatchdogStatus.TRIPPED


def test_repeated_start_does_not_refresh(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = 0.20

    assert worker.start()

    clock.now = 0.31

    assert worker.check().status == WatchdogStatus.TRIPPED


def test_manual_stop_before_start(watchdog):
    worker, _ = watchdog

    result = worker.emergency_stop()

    assert result.status == WatchdogStatus.TRIPPED
    assert result.reason == WatchdogReason.MANUAL_STOP
    assert not worker.start()


def test_manual_stop_while_running(watchdog):
    worker, _ = watchdog
    worker.start()

    result = worker.emergency_stop()

    assert result.status == WatchdogStatus.TRIPPED
    assert result.reason == WatchdogReason.MANUAL_STOP

    assert worker.wait_for_trip(timeout=0.01)
    assert not worker.heartbeat()


def test_no_restart_until_reset(watchdog):
    worker, _ = watchdog
    worker.start()

    worker.emergency_stop()
    worker.stop()

    assert not worker.start()


def test_reset_running_rejected(watchdog):
    worker, _ = watchdog
    worker.start()

    assert not worker.reset()

    assert worker.snapshot().status == WatchdogStatus.MONITORING


def test_reset_tripped_thread_requires_stop(watchdog):
    worker, _ = watchdog
    worker.start()

    worker.emergency_stop()

    assert not worker.reset()


def test_reset_after_stop_allows_start(watchdog):
    worker, _ = watchdog
    worker.start()

    worker.emergency_stop()
    worker.stop()

    assert worker.reset()
    assert not worker.wait_for_trip(timeout=0.01)

    assert worker.snapshot().status == WatchdogStatus.STOPPED

    assert worker.start()
    assert worker.heartbeat()


def test_stop_preserves_trip(watchdog):
    worker, _ = watchdog
    worker.start()

    worker.emergency_stop()
    worker.stop()

    result = worker.snapshot()

    assert result.status == WatchdogStatus.TRIPPED
    assert result.reason == WatchdogReason.MANUAL_STOP


def test_normal_stop(watchdog):
    worker, _ = watchdog
    worker.start()

    worker.stop()
    worker.stop()

    result = worker.snapshot()

    assert result.status == WatchdogStatus.STOPPED
    assert result.reason is None
    assert not worker.heartbeat()
    assert not worker.wait_for_trip(timeout=0.01)


def test_stop_restart(watchdog):
    worker, _ = watchdog

    assert worker.start()

    worker.stop()

    assert worker.start()
    assert worker.heartbeat()


def test_first_reason_preserved(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = 0.31
    worker.check()

    result = worker.emergency_stop()

    assert result.status == WatchdogStatus.TRIPPED
    assert result.reason == WatchdogReason.FRAME_TIMEOUT


@pytest.mark.parametrize(
    "timestamp",
    [
        -1.0,
        float("nan"),
        float("inf"),
    ],
)
def test_invalid_initial_clock(watchdog, timestamp):
    worker, clock = watchdog

    clock.now = timestamp

    assert not worker.start()
    assert worker.snapshot().reason == WatchdogReason.INVALID_CLOCK


def test_clock_regression(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = 0.20
    worker.check()

    clock.now = 0.10

    assert not worker.heartbeat()
    assert worker.snapshot().reason == WatchdogReason.INVALID_CLOCK


def test_invalid_clock_during_heartbeat(watchdog):
    worker, clock = watchdog
    worker.start()

    clock.now = float("nan")

    assert not worker.heartbeat()
    assert worker.snapshot().reason == WatchdogReason.INVALID_CLOCK


def test_clock_exception():
    def failing_clock():
        raise RuntimeError("Clock error")

    worker = SafetyWatchdog(
        clock=failing_clock,
    )

    try:
        assert not worker.start()

        assert worker.snapshot().reason == WatchdogReason.INVALID_CLOCK

    finally:
        worker.stop()


def test_background_watchdog_detects_timeout():
    worker = SafetyWatchdog(
        WatchdogConfig(
            timeout=0.10,
            poll_interval=0.01,
        )
    )

    try:
        assert worker.start()

        # Tidak memanggil check atau heartbeat.
        # Background thread harus mendeteksi timeout sendiri.
        assert worker.wait_for_trip(timeout=2.0)

        result = worker.snapshot()

        assert result.status == WatchdogStatus.TRIPPED
        assert result.reason == WatchdogReason.FRAME_TIMEOUT

    finally:
        worker.stop()


@pytest.mark.parametrize(
    "config",
    [
        {"timeout": 0.0},
        {"timeout": -0.1},
        {"timeout": float("nan")},
        {"poll_interval": 0.0},
        {"poll_interval": float("inf")},
        {"timeout": 0.10, "poll_interval": 0.20},
    ],
)
def test_invalid_watchdog_config(config):
    with pytest.raises(ValueError):
        WatchdogConfig(**config)
