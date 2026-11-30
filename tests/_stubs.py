"""Fake GUI / keyboard / audio libraries so the tests run anywhere: no Windows, no display, no real settings.

Usage (at the top of a test file, before importing anything from src/):
    import _stubs
    _stubs.install(ctk=True, pil=True)
"""
import os
import sys
import tempfile
import types
from unittest import mock

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")


# ---------------------------------------------------------------- fake customtkinter
class FakeWidget:
    """Records what the program does to it (configure calls, bindings) instead of drawing anything."""
    def __init__(self, master=None, *args, **kw):
        self.master, self.kw, self.children, self.destroyed = master, dict(kw), [], False
        self.bindings, self._cbs, self._val, self.gridded = {}, {}, 0.0, False
        if master is not None and hasattr(master, "children"):
            master.children.append(self)

    def configure(self, **kw): self.kw.update(kw)
    def cget(self, key): return self.kw.get(key)
    def pack(self, *a, **k): pass
    def place(self, *a, **k): pass
    def grid(self, *a, **k): self.gridded, self.grid_args = True, k
    def grid_remove(self): self.gridded = False
    def grid_columnconfigure(self, *a, **k): pass
    def grid_rowconfigure(self, *a, **k): pass
    def get(self): return self._val
    def set(self, value): self._val = value
    def winfo_children(self): return list(self.children)

    def bind(self, seq, fn, add=None):
        self._cbs.setdefault(seq, []).append(fn)
        self.bindings[seq] = lambda e=None, seq=seq: [f(e) for f in self._cbs[seq]]

    def destroy(self):
        self.destroyed = True
        if self.master is not None and self in self.master.children:
            self.master.children.remove(self)


class FakeRoot(FakeWidget):
    """Stands in for the main window. after(0, fn) runs at once; other delays are queued for fire_jobs()."""
    def __init__(self):
        super().__init__(None)
        self.queue, self._jobs, self.geo, self.all_bindings = [], 0, None, {}

    def title(self, *a): pass
    def geometry(self, *a): self.geo = a
    def attributes(self, *a): pass
    def overrideredirect(self, *a): pass
    def wm_attributes(self, *a): pass
    def iconbitmap(self, *a): raise RuntimeError("no icon in tests")
    def withdraw(self): pass
    def deiconify(self): pass
    def update_idletasks(self): pass
    def winfo_id(self): return 77
    def winfo_x(self): return 0
    def winfo_y(self): return 0
    def winfo_screenwidth(self): return 1920
    def winfo_screenheight(self): return 1080
    def bind_all(self, seq, fn, add=None): self.all_bindings[seq] = fn
    def mainloop(self): pass

    def after(self, ms, fn=None, *a):
        if ms == 0:
            fn()
            return "now"
        self._jobs += 1
        self.queue.append((self._jobs, fn))
        return self._jobs

    def after_cancel(self, job): self.queue = [(j, f) for j, f in self.queue if j != job]

    def fire_jobs(self):
        jobs, self.queue = self.queue, []
        for _, fn in jobs:
            fn()


def _fake_customtkinter():
    ctk = types.ModuleType("customtkinter")
    ctk.CTk = FakeRoot
    for name in ("CTkFrame", "CTkLabel", "CTkButton", "CTkSlider", "CTkScrollableFrame", "CTkScrollbar", "CTkOptionMenu"):
        setattr(ctk, name, type(name, (FakeWidget,), {}))      # distinct classes, so isinstance() checks mean something
    ctk.CTkImage = lambda **kw: types.SimpleNamespace(**kw)
    ctk.set_appearance_mode = lambda mode: None
    ctk.ThemeManager = types.SimpleNamespace(theme={"CTkSlider": {"fg_color": ["#939BA2", "#4A4D50"]}})
    return ctk


# ---------------------------------------------------------------- fake pynput
class FakeKey:
    def __init__(self, name=None, vk=None, char=None): self.name, self.vk, self.char = name, vk, char


class Key:
    pass


for _n in ("ctrl", "ctrl_l", "ctrl_r", "shift", "shift_l", "shift_r", "alt", "alt_l", "alt_r", "alt_gr", "esc", "f5", "space"):
    setattr(Key, _n, FakeKey(_n))


class FakeListener:
    made = []

    def __init__(self, on_press=None):
        self.running = False
        FakeListener.made.append(self)

        def wrapped(key):
            result = on_press(key)
            if result is False:
                self.running = False                           # real pynput stops the listener here
            return result
        self.on_press = wrapped if on_press else None

    def start(self): self.running = True
    def stop(self): self.running = False


class FakeGlobalHotKeys(FakeListener):
    def __init__(self, mapping):
        super().__init__()
        self.mapping = mapping


class HotKey:
    @staticmethod
    def parse(text):
        for token in text.split("+"):
            if token.startswith("<"):
                if token not in ("<ctrl>", "<shift>", "<alt>", "<f5>", "<space>"):
                    raise ValueError(token)
            elif len(token) != 1:
                raise ValueError(token)
        return []


# ---------------------------------------------------------------- fake audio sessions
class FakeVol:
    """Mimics the little part of Windows' per-app volume interface that Sonic uses."""
    def __init__(self, level=0.5, muted=False): self.level, self.muted = level, muted
    def GetMasterVolume(self): return self.level
    def GetMute(self): return int(self.muted)
    def SetMasterVolume(self, value, ctx): self.level = value
    def SetMute(self, value, ctx): self.muted = bool(value)


class FakeSession:
    def __init__(self, proc, ident, level=0.5, muted=False, state=1, peak=0.0):
        self.Process = types.SimpleNamespace(name=lambda: proc)
        self.InstanceIdentifier, self.ProcessId, self.State, self.peak = ident, hash(ident) % 1000, state, peak
        self.vol = FakeVol(level, muted)
        self._ctl = types.SimpleNamespace(QueryInterface=lambda iface: self.vol)


def install(ctk=False, pil=False):
    """Make src/ importable and replace the libraries that need Windows or a screen."""
    os.environ["APPDATA"] = tempfile.mkdtemp()                 # never touch the real settings
    if SRC not in sys.path:
        sys.path.insert(0, SRC)
    for name in ("pycaw", "pycaw.pycaw", "pycaw.constants", "pycaw.api", "pycaw.api.endpointvolume"):
        sys.modules[name] = mock.MagicMock()
    keyboard = types.SimpleNamespace(Key=Key, Listener=FakeListener, GlobalHotKeys=FakeGlobalHotKeys, HotKey=HotKey)
    pynput = types.ModuleType("pynput")
    pynput.keyboard = keyboard
    sys.modules["pynput"], sys.modules["pynput.keyboard"] = pynput, keyboard
    if ctk:
        sys.modules["customtkinter"] = _fake_customtkinter()
    if pil:
        for name in ("PIL", "PIL.Image", "PIL.ImageDraw"):
            sys.modules[name] = mock.MagicMock()
