from dataclasses import replace

import pytest
from test_action_mapping import make_result

from klikangin.control.action_mapping import ActionIntent, ControlMode
from klikangin.control.action_mapping import ActionType as A
from klikangin.control.cursor_mapping import CursorPosition
from klikangin.control.dispatcher import ActionDispatcher, PracticeBackend

move = ActionIntent(A.MOVE, ControlMode.POINTER, 1.0, 1, CursorPosition(0.5, 0.4))


@pytest.mark.parametrize(
    "args",
    [
        dict(timestamp=0.8),
        dict(timestamp=1.1),
        dict(timestamp=float("nan")),
        dict(track_id=True),
        dict(target=None),
        dict(action="MOVE"),
        dict(notches=1),
        dict(mode=ControlMode.MEDIA),
    ],
)
def test_block_invalid(args):
    d = ActionDispatcher(clock=lambda: 1.0)
    assert not d.dispatch(replace(move, **args), make_result(1.0), d.begin(move.mode))
    assert not d.backend.batches


def test_generation_and_duplicate():
    d = ActionDispatcher(clock=lambda: 1.0)
    old = d.begin(move.mode)
    session = d.begin(move.mode)
    assert not d.dispatch(move, make_result(1.0), old)
    assert d.dispatch(move, make_result(1.0), session)
    assert not d.dispatch(move, make_result(1.0), session)
    assert list(d.backend.batches) == [1]


def test_partial_and_failed_release():
    d = ActionDispatcher(PracticeBackend([1, 1, 0, 0, 0, 1]), clock=lambda: 1.0)
    session = d.begin(move.mode)
    assert not d.dispatch(replace(move, action=A.LEFT_CLICK), make_result(1.0), session)
    assert d.fault and d.mouse.pending_release
    with pytest.raises(RuntimeError):
        d.begin(move.mode)
    assert d.recover()
    assert not d.dispatch(move, make_result(1.0), session)


def test_real_backend_blocked():
    with pytest.raises(ValueError):
        ActionDispatcher(object())
