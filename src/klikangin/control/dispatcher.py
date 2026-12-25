"""Eksekusi serial khusus simulasi. Jalur input asli dikunci."""

from collections import deque
from collections.abc import Callable, Iterable
from math import isfinite
from threading import Event, RLock
from time import monotonic

from klikangin.control.action_mapping import (
    ActionIntent,
    ControlMode,
    GestureActionMapper,
)
from klikangin.control.action_mapping import ActionType as A
from klikangin.control.cursor_mapping import CursorPosition
from klikangin.control.keyboard_controller import KeyboardController
from klikangin.control.media_controller import MediaAction, MediaController
from klikangin.control.mouse_controller import MouseController
from klikangin.control.scroll_controller import MAX_SCROLL_NOTCHES
from klikangin.gestures.safety_controller import SafetyState
from klikangin.gestures.safety_pipeline import PipelineResult
from klikangin.platform.windows.input_backend import (
    INPUT,
    InputSendError,
    MouseButton,
    build_normalized_move,
)


class PracticeBackend:
    """Mencatat ukuran paket terbaru dan menyimulasikan jumlah input terkirim."""

    def __init__(self, counts: Iterable[int] = ()) -> None:
        self.batches: deque[int] = deque(maxlen=64)
        self.counts = deque(counts)

    def send(self, events: Iterable[INPUT]) -> int:
        size = len(tuple(events))
        self.batches.append(size)
        sent = self.counts.popleft() if self.counts else size
        if sent != size:
            raise InputSendError(size, sent, 0)
        return size


MEDIA = {A.NEXT_TRACK, A.PREVIOUS_TRACK, A.VOLUME_UP, A.VOLUME_DOWN, A.PLAY_PAUSE}
SLIDES = {A.NEXT_SLIDE, A.PREVIOUS_SLIDE}
TARGETS = {
    A.MOVE,
    A.DRAG_START,
    A.DRAG_MOVE,
    A.LEFT_CLICK,
    A.RIGHT_CLICK,
    A.DOUBLE_CLICK,
}


class ActionDispatcher:
    """Memvalidasi satu instruksi per frame. Stop menutup gerbang sebelum menunggu kunci."""

    def __init__(
        self,
        backend: PracticeBackend | None = None,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if backend is not None and type(backend) is not PracticeBackend:
            raise ValueError("Hanya simulasi yang diizinkan")
        self.backend = backend or PracticeBackend()
        self.mouse = MouseController(self.backend)
        self.keyboard = KeyboardController(self.backend)
        self.media = MediaController(self.keyboard)
        self.clock = clock
        self._lock = RLock()
        self._stop = Event()
        self._stop.set()
        self.generation = 0
        self.fault = False
        self._last = -1.0

    def begin(self, mode: ControlMode) -> int:
        with self._lock:
            self.stop()
            if self.fault or not isinstance(mode, ControlMode):
                raise RuntimeError("Sesi diblokir")
            self.mode = mode
            self._track = None
            self._since = self.clock()
            self._stop.clear()
            return self.generation

    def stop(self) -> None:
        self._stop.set()
        with self._lock:
            self._stop.set()
            self.generation += 1
            for release in (self.mouse.release_all, self.keyboard.release_all):
                try:
                    release()
                except RuntimeError:
                    self.fault = True

    def recover(self) -> bool:
        with self._lock:
            self.stop()
            self.fault = bool(
                self.mouse.pending_release
                or self.keyboard.pending_release
                or self.mouse.is_dragging
            )
            return not self.fault

    def _valid(self, i: ActionIntent, r: PipelineResult) -> bool:
        action = i.action
        if (
            not isinstance(action, A)
            or i.mode is not self.mode
            or type(i.track_id) is not int
            or i.track_id != r.safety.track_id
            or (self._track is not None and self._track != i.track_id)
        ):
            return False
        if (
            not GestureActionMapper._valid_tracking(r)
            or r.safety.state is not SafetyState.ARMED
            or r.safety.cancel_required
            or (not r.safety.can_start_action and action is not A.DRAG_END)
        ):
            return False
        if (
            type(i.timestamp) not in (int, float)
            or not isfinite(i.timestamp)
            or not (
                self._since <= i.timestamp
                and self._last < i.timestamp
                and 0 <= self.clock() - i.timestamp < 0.15
            )
        ):
            return False
        if (
            type(i.notches) is not int
            or (action is A.SCROLL and not 1 <= abs(i.notches) <= MAX_SCROLL_NOTCHES)
            or (action is not A.SCROLL and i.notches != 0)
        ):
            return False
        if action in TARGETS:
            if type(i.target) is not CursorPosition:
                return False
        elif i.target is not None:
            return False
        if self.mouse.is_dragging != (
            action in (A.DRAG_MOVE, A.DRAG_END, A.DRAG_CANCEL)
        ):
            return False
        if action in MEDIA:
            return self.mode is ControlMode.MEDIA
        if action in SLIDES:
            return self.mode is ControlMode.PRESENTATION
        return self.mode is ControlMode.POINTER and (
            action in TARGETS or action in (A.SCROLL, A.DRAG_END, A.DRAG_CANCEL)
        )

    def dispatch(
        self, intent: ActionIntent, result: PipelineResult, generation: int
    ) -> bool:
        with self._lock:
            if (
                self._stop.is_set()
                or self.fault
                or type(generation) is not int
                or generation != self.generation
            ):
                return False
            if (
                not isinstance(intent, ActionIntent)
                or not self._valid(intent, result)
                or self._stop.is_set()
            ):
                self.stop()
                return False
            self._last = intent.timestamp
            self._track = intent.track_id
            try:
                self._send(intent)
            except (RuntimeError, ValueError):
                self.fault = True
                self.stop()
                return False
            return True

    def _send(self, i: ActionIntent) -> None:
        action = i.action
        if action in MEDIA:
            self.media.execute(MediaAction(action.value))
        elif action is A.NEXT_SLIDE:
            self.keyboard.next_slide()
        elif action is A.PREVIOUS_SLIDE:
            self.keyboard.previous_slide()
        elif action is A.SCROLL:
            self.mouse.scroll(i.notches)
        elif action is A.DRAG_START:
            self.mouse.start_drag(i.target)
        elif action is A.DRAG_MOVE:
            self.mouse.move_drag(i.target)
        elif action in (A.DRAG_END, A.DRAG_CANCEL):
            self.mouse.end_drag()
        else:
            self.backend.send([build_normalized_move(i.target.x, i.target.y)])
            if action is A.DOUBLE_CLICK:
                self.mouse.double_click()
            elif action in (A.LEFT_CLICK, A.RIGHT_CLICK):
                self.mouse.click(
                    MouseButton.LEFT if action is A.LEFT_CLICK else MouseButton.RIGHT
                )
