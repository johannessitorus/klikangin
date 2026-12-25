"""Pintasan darurat Ctrl+Alt+F10 milik thread dengan antrean pesan sendiri."""

import ctypes
from collections.abc import Callable
from ctypes import wintypes as w
from threading import Event, Thread
from typing import Protocol


class MessagePump(Protocol):
    def register(self) -> bool: ...
    def pressed(self) -> bool: ...
    def unregister(self) -> bool: ...


class WindowsPump:
    KEY_ID = 0x4B41

    def __init__(self) -> None:
        api = ctypes.WinDLL("user32", use_last_error=True)
        self.register_key = api.RegisterHotKey
        self.register_key.argtypes = [w.HWND, ctypes.c_int, w.UINT, w.UINT]
        self.register_key.restype = w.BOOL
        self.unregister_key = api.UnregisterHotKey
        self.unregister_key.argtypes = [w.HWND, ctypes.c_int]
        self.unregister_key.restype = w.BOOL
        self.peek = api.PeekMessageW
        self.peek.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]
        self.peek.restype = w.BOOL

    def register(self) -> bool:
        return bool(self.register_key(None, self.KEY_ID, 0x4003, 0x79))

    def pressed(self) -> bool:
        msg = w.MSG()
        if self.peek(ctypes.byref(msg), None, 0, 0, 1):
            if msg.message == 0x12:
                raise RuntimeError("Antrean pesan ditutup")
            return msg.message == 0x312 and msg.wParam == self.KEY_ID
        return False

    def unregister(self) -> bool:
        return bool(self.unregister_key(None, self.KEY_ID))


class EmergencyHotkey:
    """Kegagalan registrasi atau loop menghentikan sesi."""

    def __init__(
        self, stop: Callable[[], None], factory: Callable[[], MessagePump] = WindowsPump
    ) -> None:
        self.stop = stop
        self.factory = factory
        self._quit = Event()
        self._ready = Event()
        self.registered = False
        self.error: str | None = None
        self._thread = Thread(target=self._run, daemon=True, name="KlikAngin-Hotkey")

    def start(self) -> bool:
        self._thread.start()
        if not self._ready.wait(2):
            self.error = "Registrasi melewati batas waktu"
            self._quit.set()
            self.stop()
            return False
        return self.registered

    def _run(self) -> None:
        try:
            pump = self.factory()
            if not pump.register():
                raise OSError("Pintasan tidak tersedia")
            try:
                self.registered = True
                self._ready.set()
                while not self._quit.wait(0.01):
                    if pump.pressed():
                        self.stop()
            finally:
                self.registered = False
                if not pump.unregister():
                    raise OSError("Pelepasan pintasan gagal")
        except Exception as error:
            self.error = str(error)
            self.stop()
        finally:
            self._ready.set()

    def close(self) -> None:
        self._quit.set()
        if self._thread.ident is not None:
            self._thread.join(2)
            if self._thread.is_alive():
                self.error = "Thread pintasan belum berhenti"
                self.stop()
