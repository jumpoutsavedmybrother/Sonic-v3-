"""Tests for the modules that hold the program's logic: themes, settings, memory, presets, colours,
ducking, hotkeys, start-with-Windows and the audio helpers. Needs only Pillow (real) plus the fakes in _stubs."""
import colorsys
import importlib
import json
import os
import sys
import types

import _stubs
_stubs.install(ctk=False, pil=False)           # real Pillow: the colour tests use real images

from PIL import Image
import audio, colors, config, ducking, hotkeys, memory, presets, startup, themes
from _stubs import FakeKey, FakeSession, FakeVol, Key


# ================================================================ themes
required = {"mode", "bg_dark", "panel_bg", "scroll_bg", "accent", "hover", "text", "subtext", "button_bg", "button_hover"}
assert set(themes.THEME_ORDER) == set(themes.THEMES), "THEME_ORDER and THEMES must list the same themes"
for name, theme in themes.THEMES.items():
    assert required <= set(theme), name
glass = themes.THEMES["glass"]
assert {"rim", "track", "tint", "tint_alpha", "fallback"} <= set(glass)
assert all(v != themes.KEY_COLOR for v in glass["fallback"].values()), "the fallback colours must be opaque"
print("themes ok")

# ================================================================ settings file
assert config.as_number(None, 5, 0, 10) == 5 and config.as_number(True, 5, 0, 10) == 5
assert config.as_number(-3, 5, 0, 10) == 0.0 and config.as_number(99, 5, 0, 10) == 10.0
assert config.as_str_list("x", ["a"]) == ["a"] and config.as_str_list([1], ["a"]) == ["a"] and config.as_str_list(["A.EXE"], []) == ["a.exe"]
icon = config.resource_path("app_icon.ico")
assert os.path.isfile(icon) and os.path.dirname(icon) == os.path.dirname(os.path.abspath(config.__file__))   # found next to the code
os.chdir(os.path.expanduser("~")); assert config.resource_path("app_icon.ico") == icon                      # ...whatever folder we start from
assert config.load_config() == {}                                                                          # no file yet
config.save_config({"theme": "red", "n": 1}); assert config.load_config() == {"theme": "red", "n": 1}
assert not os.path.exists(config.config_path() + ".tmp")                                                   # temp file swapped in, not left behind
open(config.config_path(), "w").write("{not json"); assert config.load_config() == {}                     # corrupt file: start fresh
open(config.config_path(), "w").write("[1, 2]"); assert config.load_config() == {}                         # wrong kind of JSON
print("config ok")

# ================================================================ remembered volumes
m = memory.VolumeMemory({"a.exe": {"level": 5, "muted": 1}, "b.exe": "x", "c.exe": {"level": True}, "": {"level": .5}, 3: {"level": .5}, "D.EXE": {"level": -1}})
assert m.get("a.exe") == (1.0, True) and m.get("b.exe") is None and m.get("c.exe") is None and m.get("d.exe") == (0.0, False)
assert memory.VolumeMemory(None).to_dict() == {} and memory.VolumeMemory("junk").to_dict() == {}
m.remember("New.exe", muted=True); assert m.get("NEW.exe") == (1.0, True)
m.remember("new.exe", level=0.3); assert m.get("new.exe") == (0.3, True)                 # only the given fields change
m.forget("new.exe"); assert m.get("new.exe") is None
assert memory.VolumeMemory(m.to_dict()).to_dict() == m.to_dict()
print("memory ok")

# ================================================================ presets
p = presets.PresetStore({"1": {"apps": {"Chrome.exe": {"level": 0.5, "muted": True}, "bad": {"level": "x"}, "": {"level": 1}}},
                         "9": {"apps": {"a.exe": {"level": .1}}}, "2": {"apps": {}}, "3": "junk", "4": {"apps": {"a.exe": {"level": 7}}}})
assert p.get("1") == {"chrome.exe": {"level": 0.5, "muted": True}} and p.get("2") is None and p.get("3") is None and p.get("9") is None
assert p.get("4") == {"a.exe": {"level": 1.0, "muted": False}}
assert p.save("2", {"x.exe": {"level": .3}}) == 1 and p.has("2")
assert p.save("2", {}) == 0 and p.has("2")                                               # saving nothing keeps what was there
assert p.save("7", {"x.exe": {"level": .3}}) == 0                                        # not a real slot
copy = p.get("2"); copy["x.exe"]["level"] = 0.9; assert p.get("2")["x.exe"]["level"] == 0.3   # get() returns a copy
p.clear("2"); p.clear("2"); assert not p.has("2")
assert presets.PresetStore(p.to_dict()).to_dict() == p.to_dict()
print("presets ok")

# ================================================================ colours
assert colors.hex_to_rgb("#1DB954") == (29, 185, 84) and colors.rgb_to_hex((29, 185, 84)) == "#1DB954"
assert colors.rgb_to_hex((300, -5, 12.6)) == "#FF000D"                                    # clamped and rounded
assert colors.mix((0, 0, 0), (100, 200, 50), 0.5) == (50, 100, 25)
assert colors.readable_text("#FFFFFF") == "#000000" and colors.readable_text("#101010") == "#FFFFFF"


def stripes(parts):
    img, x = Image.new("RGB", (100, 100)), 0
    for rgb, width in parts:
        for dx in range(width):
            for y in range(100):
                img.putpixel((x + dx, y), rgb)
        x += width
    return img


red = colors.dominant_color(stripes([((0, 0, 0), 70), ((220, 30, 30), 20), ((128, 128, 128), 10)]))
assert red[0] > 150 and red[1] < 90 and red[2] < 90, red                                  # mostly-black cover with a red logo -> red
blue = colors.dominant_color(stripes([((20, 60, 200), 80), ((255, 255, 255), 20)]))
assert blue[2] > 150 and blue[0] < 80, blue
grey = colors.dominant_color(stripes([((120, 120, 120), 100)]))
assert grey is not None and max(grey) - min(grey) < 12
assert colors.dominant_color(Image.new("RGB", (50, 50), (0, 0, 0))) is not None
assert colors.dominant_color(None) is None and colors.dominant_color("not an image") is None
for dark in (True, False):
    for rgb in [(60, 0, 0), (255, 255, 0), (10, 10, 10), (200, 200, 255), (0, 90, 40)]:
        accent, hover = colors.make_accent(rgb, dark)
        v = colorsys.rgb_to_hsv(*(c / 255 for c in colors.hex_to_rgb(accent)))[2]
        v_hover = colorsys.rgb_to_hsv(*(c / 255 for c in colors.hex_to_rgb(hover)))[2]
        assert (0.69 <= v <= 0.96) if dark else (0.34 <= v <= 0.61), (dark, rgb, accent)   # visible on dark / light themes
        assert v_hover < v
grey_accent, _ = colors.make_accent((90, 90, 90), True)
assert colorsys.rgb_to_hsv(*(c / 255 for c in colors.hex_to_rgb(grey_accent)))[1] < 0.2     # grey stays grey
print("colors ok")

# ================================================================ ducking: the timing brain
c = ducking.DuckController(amount=0.3, threshold=0.02, attack_s=0.25, release_s=1.5, fade_down_s=0.3, fade_up_s=1.0)
t = [0.0]


def run(peak, seconds, step=0.05):
    out = []
    for _ in range(int(round(seconds / step))):
        t[0] += step
        out.append(c.update(peak, t[0]))
    return out


run(0.0, 0.5); assert c.factor == 1.0
run(0.5, 0.15); run(0.0, 0.5); assert c.factor == 1.0 and not c.triggered               # a short ping is ignored
run(0.5, 0.2); assert not c.triggered and c.factor == 1.0                                # still inside the attack delay
run(0.5, 0.2); assert c.triggered and 0.3 < c.factor < 1.0                               # fading down
fs = run(0.5, 0.5); assert abs(c.factor - 0.3) < 1e-9 and c.ducked
assert all(fs[i] >= fs[i + 1] - 1e-12 for i in range(len(fs) - 1))                       # never rises while someone talks
run(0.0, 1.0); assert abs(c.factor - 0.3) < 1e-9 and c.triggered                         # short silence: stays ducked
run(0.5, 0.2); run(0.0, 1.0); assert abs(c.factor - 0.3) < 1e-9                          # a pause between words resets the release timer
run(0.0, 1.0); run(0.0, 0.5); assert not c.triggered and 0.3 < c.factor < 1.0            # released: fading back up
run(0.0, 1.0); assert c.factor == 1.0 and not c.ducked
assert ducking.DuckController(amount=-5).amount == 0.0 and ducking.DuckController(amount=9).amount == 1.0
no_duck = ducking.DuckController(amount=1.0); [no_duck.update(1.0, i * 0.1) for i in range(30)]; assert no_duck.factor == 1.0
jump = ducking.DuckController(); jump.update(1, 0); jump.update(1, 0.3); jump.update(1, 1000); assert 0.3 <= jump.factor <= 1.0   # clock jump (sleep)
print("duck controller ok")

# ================================================================ ducking: applying it to real volumes
audio.peak = lambda session: session.peak
clock = [0.0]


def go(d, sessions, seconds, media="spotify.exe", step=0.05):
    for _ in range(int(round(seconds / step))):
        clock[0] += step
        d.tick(sessions, media, now=clock[0])


def setup():
    chat, music, other = FakeSession("Discord.exe", "d", 0.9), FakeSession("Spotify.exe", "s", 0.8), FakeSession("chrome.exe", "c", 0.5)
    reports = []
    d = ducking.Ducker(on_change=reports.append)
    d.enabled = True
    return d, chat, music, other, [chat, music, other], reports


d, chat, music, other, S, reports = setup()
go(d, S, 1.0); assert music.vol.level == 0.8 and reports == []                           # quiet: nothing touched
chat.peak = 0.3; go(d, S, 1.0)
assert abs(music.vol.level - 0.24) < 1e-6 and other.vol.level == 0.5 and chat.vol.level == 0.9   # only the music is ducked
assert reports[-1] == {"spotify.exe": 0.8}                                               # real volume reported (for crash recovery)
chat.peak = 0.0; go(d, S, 4.0); assert music.vol.level == 0.8 and reports[-1] == {}      # restored exactly
chat.peak = 0.3; go(d, S, 1.0); music.vol.level = 0.15; go(d, S, 0.2)                   # the user moves the slider while ducked
assert abs(d._originals["s"]["level"] - 0.5) < 1e-6
chat.peak = 0.0; go(d, S, 4.0); assert abs(music.vol.level - 0.5) < 1e-6                 # ...which becomes the new normal
chat.peak = 0.3; go(d, S, 1.0); go(d, S, 0.1, media="chrome.exe")                        # the media app changes mid-duck
assert music.vol.level == 0.5 and other.vol.level < 0.2 and set(d._originals) == {"c"}
chat.peak = 0.0; go(d, S, 4.0, media="chrome.exe"); assert other.vol.level == 0.5
chat.peak = 0.3; go(d, S, 1.0); d.enabled = False; go(d, S, 0.1)                         # switched off mid-duck
assert music.vol.level == 0.5 and not d._originals and d.factor == 1.0
d.enabled = True; go(d, S, 1.0); go(d, [chat, other], 0.1); assert not d._originals and reports[-1] == {}   # the music app quit
d2 = ducking.Ducker(extra_targets=["Chrome.exe"]); d2.enabled = True
chat, music, other = FakeSession("Discord.exe", "d", 0.9, peak=0.5), FakeSession("Spotify.exe", "s", 0.8), FakeSession("chrome.exe", "c", 0.5)
go(d2, [chat, music, other], 1.5); assert music.vol.level < 0.3 and other.vol.level < 0.2 and chat.vol.level == 0.9
go(d2, [chat, music, other], 1.0, media="discord.exe"); assert chat.vol.level == 0.9   # a trigger app is never ducked
# the volume the user "sees" while ducked vs the real one (used for remembered volumes and presets)
d3, chat, music, other, S3, _ = setup(); assert d3.unduck("spotify.exe", 0.4) == 0.4
chat.peak = 0.3; go(d3, S3, 1.0)
assert abs(d3.unduck("spotify.exe", 0.24) - 0.8) < 1e-6 and d3.unduck("chrome.exe", 0.5) == 0.5
applied = d3.set_real_level("spotify.exe", 0.6); assert abs(applied - 0.18) < 1e-6
music.vol.level = applied; go(d3, S3, 0.1); assert abs(d3._originals["s"]["level"] - 0.6) < 1e-6   # a preset isn't mistaken for a manual change
# crash recovery: the previous run died while the music was ducked
reports = []; d4 = ducking.Ducker(on_change=reports.append)
d4.load_pending({"Spotify.exe": 0.7, "gone.exe": 0.4, "x": "bad", 5: 1, "y.exe": True})
assert d4.pending == {"spotify.exe": 0.7, "gone.exe": 0.4} and d4.busy and not d4.active
music = FakeSession("Spotify.exe", "s", 0.21)                                            # Windows remembered the ducked volume
d4.tick([music], "spotify.exe", now=1.0)                                                 # works even with ducking switched off
assert music.vol.level == 0.7 and d4.pending == {"gone.exe": 0.4} and reports[-1] == {"gone.exe": 0.4}
d4.tick([FakeSession("Gone.exe", "g", 0.1), music], "spotify.exe", now=2.0); assert d4.pending == {} and not d4.busy
# broken sessions never crash a tick
broken = FakeSession("Spotify.exe", "b"); broken._ctl = types.SimpleNamespace(QueryInterface=lambda i: (_ for _ in ()).throw(RuntimeError("dead")))
d5 = ducking.Ducker(); d5.enabled = True
d5.tick([broken, FakeSession("Discord.exe", "d", .9, peak=.5)], "spotify.exe", now=1.0); d5.tick([broken], "spotify.exe", now=2.0)
print("ducker ok")

# ================================================================ audio helpers
spotify, chrome = FakeSession("Spotify.exe", "s", 0.4), FakeSession("chrome.exe", "c", 0.9, muted=True)
helper = FakeSession("spotifywidgetprovider.exe", "w"); second = FakeSession("Spotify.exe", "s2", 0.1)
assert audio.snapshot_levels([spotify, chrome, second, helper]) == {"spotify.exe": {"level": 0.4, "muted": False}, "chrome.exe": {"level": 0.9, "muted": True}}
assert audio.apply_levels([spotify, chrome], {"spotify.exe": {"level": 0.2, "muted": True}}) == 1
assert spotify.vol.level == 0.2 and spotify.vol.muted and chrome.vol.level == 0.9
assert audio.find_session([spotify, chrome], "chrome.exe") is chrome and audio.find_session([spotify], "") is None
assert set(audio.other_sessions([spotify, chrome, helper], exclude_key="s")) == {"c"}


class Endpoint:
    def __init__(self, level, muted): self.l, self.m = level, muted
    def GetMasterVolumeLevelScalar(self): return self.l
    def SetMasterVolumeLevelScalar(self, v, ctx): self.l = v
    def GetMute(self): return self.m
    def SetMute(self, v, ctx): self.m = int(v)


class Device:
    def __init__(self, ident, name): self.id, self.FriendlyName, self.EndpointVolume = ident, name, Endpoint(0.3, 0)


speakers = Device("spk", "Speakers")


class FakeAudioUtilities:
    default_set = None
    @staticmethod
    def GetSpeakers(): return speakers
    @staticmethod
    def GetAllDevices(data_flow=None, device_state=None): FakeAudioUtilities.args = (data_flow, device_state); return [speakers, Device("hp", "Headphones"), Device("x", "")]
    @staticmethod
    def SetDefaultDevice(ident): FakeAudioUtilities.default_set = ident


real = importlib.reload(audio)                                                           # undo the fakes patched in above
real.AudioUtilities = FakeAudioUtilities
real.EDataFlow = types.SimpleNamespace(eRender=types.SimpleNamespace(value=0))
real.DEVICE_STATE = types.SimpleNamespace(ACTIVE=types.SimpleNamespace(value=1))
assert real.read_master() == {"level": 0.3, "muted": False, "id": "spk", "name": "Speakers"}
real.set_master_volume(0.75); assert speakers.EndpointVolume.l == 0.75
real.toggle_master_mute(); assert real.read_master()["muted"] is True
assert real.list_output_devices() == [("spk", "Speakers"), ("hp", "Headphones")] and FakeAudioUtilities.args == (0, 1)   # unnamed device skipped
assert real.set_default_device("hp") is True and FakeAudioUtilities.default_set == "hp"
vol = FakeVol(0.5); real.set_mute(vol, True); assert vol.muted; real.set_mute(None, True)
real.IAudioMeterInformation = type("Meter", (), {})
meter_session = FakeSession("a.exe", "k"); meter_session._ctl = types.SimpleNamespace(QueryInterface=lambda i: types.SimpleNamespace(GetPeakValue=lambda: 0.37))
assert abs(real.peak(meter_session) - 0.37) < 1e-6
meter_session._ctl = types.SimpleNamespace(QueryInterface=lambda i: (_ for _ in ()).throw(RuntimeError())); assert real.peak(meter_session) == 0.0
real.IAudioMeterInformation = None; assert real.peak(meter_session) == 0.0               # no meter on this system: reads as silent
# Windows errors never crash the program
FakeAudioUtilities.GetSpeakers = staticmethod(lambda: (_ for _ in ()).throw(RuntimeError("no device")))
assert real.read_master() is None; real.set_master_volume(1); real.toggle_master_mute()
FakeAudioUtilities.GetAllDevices = staticmethod(lambda **k: (_ for _ in ()).throw(RuntimeError("boom"))); assert real.list_output_devices() == []
FakeAudioUtilities.SetDefaultDevice = staticmethod(lambda i: (_ for _ in ()).throw(RuntimeError("boom"))); assert real.set_default_device("x") is False
real.DEVICE_STATE = None; assert real.list_output_devices() == []                        # an older pycaw without device listing
print("audio ok")

# ================================================================ hotkeys
assert hotkeys.format_hotkey("<ctrl>+<shift>+m") == "Ctrl+Shift+M" and hotkeys.format_hotkey("<alt>+<f5>") == "Alt+F5"
for text, ok in [("<ctrl>+<shift>+m", True), ("<alt>+q", True), ("<ctrl>+<f5>", True), ("m", False), ("<ctrl>+<nonsense>", False), ("", False)]:
    assert hotkeys.hotkey_is_valid(text) is ok, text
assert hotkeys.key_to_tag(Key.ctrl_r) == "<ctrl>" and hotkeys.key_to_tag(Key.shift_l) == "<shift>" and hotkeys.key_to_tag(Key.alt_gr) == "<alt>"
assert hotkeys.key_to_tag(FakeKey(vk=0x4C, char="\x0c")) == "l"                          # Ctrl held: the char is a control code, vk still works
assert hotkeys.key_to_tag(FakeKey(vk=0x35)) == "5" and hotkeys.key_to_tag(Key.f5) == "<f5>" and hotkeys.key_to_tag(FakeKey(char="é")) == "é"
assert hotkeys.key_to_tag(FakeKey()) is None
print("hotkeys ok")

# ================================================================ start with Windows (fake registry)
store = {}


class RegKey:
    def __enter__(self): return self
    def __exit__(self, *a): return False


def missing(*a): raise FileNotFoundError()


fake_winreg = types.SimpleNamespace(
    HKEY_CURRENT_USER=1, KEY_READ=1, KEY_SET_VALUE=2, REG_SZ=1, OpenKey=lambda *a: RegKey(),
    SetValueEx=lambda k, name, r, t, value: store.__setitem__(name, value),
    QueryValueEx=lambda k, name: (store[name], 1) if name in store else missing(),
    DeleteValue=lambda k, name: store.pop(name) if name in store else missing())
sys.modules["winreg"] = fake_winreg
assert startup.is_enabled() is False
assert startup.set_enabled(True) and startup.is_enabled() and "Sonic" in store
assert startup.set_enabled(False) and not startup.is_enabled() and startup.set_enabled(False)   # switching off twice is fine
old_argv = sys.argv[:]
sys.argv = [r"C:\Apps\Sonic\Sonic.exe"]; cmd = startup.launch_command(); assert cmd.startswith('"') and cmd.endswith('Sonic.exe"')
sys.argv = ["/home/u/sonic/src/sonic.py"]; cmd = startup.launch_command(); assert cmd.endswith('sonic.py"') and cmd.count('"') == 4   # python + script, both quoted
sys.argv = old_argv
sys.modules["winreg"] = None                                                             # "not Windows": import fails
assert startup.is_enabled() is False and startup.set_enabled(True) is False
print("startup ok")
print("LOGIC TESTS PASSED")
