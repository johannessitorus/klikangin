from threading import Event, get_ident

from klikangin.platform.windows.hotkey import EmergencyHotkey


class Pump:
    def __init__(self):
        self.ids = []
        self.key = True

    def register(self):
        self.ids.append(get_ident())
        return True

    def pressed(self):
        key = self.key
        self.key = False
        return key

    def unregister(self):
        self.ids.append(get_ident())
        return True


def test_background_pump():
    event = Event()
    pump = Pump()
    hotkey = EmergencyHotkey(event.set, lambda: pump)
    try:
        assert hotkey.start()
        assert event.wait(1)
    finally:
        hotkey.close()
    assert pump.ids[0] == pump.ids[1] != get_ident()
    assert not hotkey.registered


def test_collision(monkeypatch):
    event = Event()
    pump = Pump()
    monkeypatch.setattr(pump, "register", lambda: False)
    hotkey = EmergencyHotkey(event.set, lambda: pump)
    assert not hotkey.start()
    hotkey.close()
    assert event.is_set() and hotkey.error and not pump.ids
