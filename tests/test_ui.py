"""Drives the real main window (ui.py and the panels/widgets it builds) against fake widgets and fake
Windows calls, so wiring mistakes show up without needing Windows or a screen."""
import ctypes
import json
import sys
import types

import _stubs
_stubs.install(ctk=True, pil=True)

import audio, colors, config, ducking, media, panels, themes, ui, winfx
from _stubs import FakeGlobalHotKeys, FakeKey, FakeListener, FakeSession, FakeWidget, Key

CFG = config.config_path()
audio.IAudioMeterInformation = type("Meter", (), {})            # a real Windows PC has the loudness meter
audio.peak = lambda session: session.peak


# ---------------------------------------------------------------- fakes
class FakeWatcher:
    def __init__(self): self.state, self.cmds, self.stopped = media.MediaState(), [], False
    def start(self): pass
    def stop(self): self.stopped = True
    def get_state(self): return self.state
    def toggle_play_pause(self): self.cmds.append("toggle"); return True
    def next(self): self.cmds.append("next"); return True
    def previous(self): self.cmds.append("prev"); return False             # False: the app falls back to the media key
    def seek(self, seconds): self.cmds.append(("seek", seconds)); return True


ui.MediaWatcher = FakeWatcher

MASTER = {"level": 0.4, "muted": False, "id": "dev-spk", "name": "Speakers"}
DEVICES = [("dev-spk", "Speakers"), ("dev-hp", "Headphones")]
audio.read_master = lambda: dict(MASTER) if MASTER else None
audio.set_master_volume = lambda v: MASTER.update(level=v)
audio.toggle_master_mute = lambda: MASTER.update(muted=not MASTER["muted"])
audio.list_output_devices = lambda: list(DEVICES)
audio.set_default_device = lambda ident: (MASTER.update(id=ident, name=dict(DEVICES)[ident]), True)[1]

glass_calls = []


def set_windll(accept=True):
    def compose(hwnd, data):
        glass_calls.append(ctypes.cast(data._obj.Data, ctypes.POINTER(winfx._AccentPolicy)).contents.AccentState)
        return 1 if accept else 0
    ctypes.windll = types.SimpleNamespace(
        user32=types.SimpleNamespace(SetWindowCompositionAttribute=compose, GetAncestor=lambda h, f: h, keybd_event=lambda *a: None),
        dwmapi=types.SimpleNamespace(DwmSetWindowAttribute=lambda *a: 0))


def new_app(sessions=None):
    if sessions is not None:
        audio.list_sessions = lambda: sessions
    return ui.CompactVolumeMixer()


def mk_sessions():
    return FakeSession("Spotify.exe", "s1", 0.8), FakeSession("chrome.exe", "c1", 0.5), FakeSession("Discord.exe", "d1", 0.9, muted=True)


def click_event(widget, x=1, y=1): return types.SimpleNamespace(widget=widget, x_root=x, y_root=y)


set_windll(True)
config.save_config({})
audio.list_sessions = lambda: []

# ================================================================ start-up, themes, settings
app = new_app()
assert app.theme_btn.kw["text"] == "🎨 Theme: Green" and app.hotkey_btn.kw["text"] == "Hotkey: Ctrl+Shift+M (Click to Remap)"
assert any(isinstance(x, FakeGlobalHotKeys) and x.running for x in FakeListener.made)
shown = []
for _ in themes.THEME_ORDER:
    app.cycle_theme()
    shown.append(app.theme_btn.kw["text"])
assert shown[-1] == "🎨 Theme: Green" and "🎨 Theme: Glass" in shown, shown
assert json.load(open(CFG))["theme"] == "green"
config.save_config({"theme": "purple", "hotkey": "<alt>+q"})
app = new_app(); assert app.theme_btn.kw["text"] == "🎨 Theme: Purple" and app.hotkeys.hotkey == "<alt>+q"        # remembered
config.save_config({"theme": "nope", "hotkey": "q"})
app = new_app(); assert app.theme_btn.kw["text"] == "🎨 Theme: Green" and app.hotkeys.hotkey == config.DEFAULT_HOTKEY   # junk -> defaults
config.save_config({"future": {"x": 1}}); app = new_app(); app.save_settings()
assert json.load(open(CFG))["future"] == {"x": 1}                                                                 # unknown settings survive a save
print("themes + settings ok")

# ================================================================ glass theme, dragging
config.save_config({})
app = new_app()
while themes.THEME_ORDER[app.current_theme_idx] != "glass":
    app.cycle_theme()
assert app.glass_mode == "blur" and app.main_wrapper.kw["fg_color"] == themes.KEY_COLOR and app.left_panel.kw["border_width"] == 1
assert app.grip.gridded and app.grip.grid_args["row"] == 0 and app.left_panel.grid_args["row"] == 1             # drag handle above the panels
app.show_window()
assert app.glass_blur_ok is True and app.glass.active and glass_calls[-1] == winfx.ACCENT_ACRYLIC
assert set(app.all_bindings) == {"<Button-1>", "<B1-Motion>", "<ButtonRelease-1>"}                              # one window-wide binding
label = ui.ctk.CTkLabel(app.right_panel)
app.start_move(click_event(FakeWidget(label), 400, 300))
app.do_move(types.SimpleNamespace(x_root=410, y_root=305))
assert glass_calls[-1] == winfx.ACCENT_TRANSPARENTGRADIENT and app.geo == ("+10+5",)                             # cheap tint + moved by the mouse delta
app.end_move(); assert glass_calls[-1] == winfx.ACCENT_ACRYLIC and app.glass.active
app.do_move(types.SimpleNamespace(x_root=999, y_root=999)); assert app.geo == ("+10+5",)                        # no drag after release
for kind in (ui.ctk.CTkSlider, ui.ctk.CTkButton, ui.ctk.CTkScrollbar, ui.ctk.CTkOptionMenu):                    # these never move the window
    for w in (kind(app.left_panel), FakeWidget(FakeWidget(kind(app.left_panel)))):
        app.start_move(click_event(w)); assert app._drag_active is False
for kind in (ui.ctk.CTkFrame, ui.ctk.CTkLabel, ui.ctk.CTkScrollableFrame):
    app.start_move(click_event(FakeWidget(kind(app.right_panel)))); assert app._drag_active is True
app.cycle_theme(); assert not app.glass.used and glass_calls[-1] == winfx.ACCENT_DISABLED and not app.grip.gridded
glass_calls.clear(); set_windll(False)
app = new_app()                                                                                                   # Windows refuses the blur
while themes.THEME_ORDER[app.current_theme_idx] != "glass":
    app.cycle_theme()
app.show_window()
assert app.glass_blur_ok is False and app.glass_mode == "solid" and app.main_wrapper.kw["fg_color"] == "#1B2030"   # solid colours, never invisible
set_windll(True)
print("glass + dragging ok")

# ================================================================ app list, remembered volumes
config.save_config({})
sp, ch, di = mk_sessions(); sessions = [sp, ch, di]
app = new_app(sessions); app.show_window()
assert set(app.rows) == {"c1", "d1"} and app.spot_vol is sp.vol and app.spot_title_label.kw["text"] == "Spotify App"
assert app.rows["d1"].muted and app.rows["d1"].mute_btn.kw["fg_color"] == "#D32F2F"                              # muted = red
app.rows["c1"].mute_btn.kw["command"](); assert ch.vol.muted and app.rows["c1"].mute_btn.kw["text"] == "🔇 MUTED"
app.rows["c1"].slider.kw["command"](0.25); assert ch.vol.level == 0.25
assert app.memory.get("chrome.exe") == (0.25, True) and app._save_job is not None                              # remembered, saved a moment later
app.fire_jobs(); assert json.load(open(CFG))["app_volumes"]["chrome.exe"] == {"level": 0.25, "muted": True}
app.spot_slider.kw["command"](0.6); app.spot_mute_btn.kw["command"]()
assert sp.vol.level == 0.6 and sp.vol.muted and app.spot_media_mute_btn.kw["fg_color"] == "#D32F2F" and app.memory.get("spotify.exe") == (0.6, True)
app.spot_slider.bindings["<ButtonPress-1>"](None); sp.vol.level = 0.1; app.refresh_sessions()
assert abs(app.spot_slider.get() - 0.1) > 0.005                                                                  # holding a slider: not overwritten
app.spot_slider.bindings["<ButtonRelease-1>"](None); app.refresh_sessions(); assert abs(app.spot_slider.get() - 0.1) < 1e-9
chrome_row = app.rows["c1"]; sessions[:] = [sp, ch, FakeSession("Zoom.exe", "z1")]
app.refresh_sessions(); assert set(app.rows) == {"c1", "z1"} and app.rows["c1"] is chrome_row                    # rows added/removed, not rebuilt
app.cycle_theme(); assert app.rows["c1"] is not chrome_row                                                        # a theme change does rebuild them
audio.list_sessions = lambda: None; app.refresh_sessions(); assert set(app.rows) == {"c1", "z1"}                  # Windows hiccup: list kept
app.quit_app()
sp, ch, di = mk_sessions(); sessions = [sp, ch, di]                                                               # next launch
app = new_app(sessions); app.show_window()
assert (ch.vol.level, ch.vol.muted) == (0.25, True) and (sp.vol.level, sp.vol.muted) == (0.6, True)             # remembered volumes applied...
assert (di.vol.level, di.vol.muted) == (0.9, True)                                                                # ...untouched apps left alone
ch.vol.level = 0.9; app.refresh_sessions(); assert ch.vol.level == 0.9                                           # ...and only once per app session
print("app list + memory ok")

# ================================================================ now playing, progress bar, master volume
config.save_config({}); sp, ch, di = mk_sessions(); sessions = [sp, ch, di]
app = new_app(sessions); app.show_window(); w = app.watcher


def st(**kw):
    base = dict(present=True, title="Fever", artist="Buckshot", status="playing", process="spotify.exe", app_name="Spotify", is_spotify=True,
                thumb=b"cover", art_id=1, position_s=65, duration_s=200, can_seek=True, stamp=__import__("time").monotonic())
    base.update(kw)
    return media.MediaState(**base)


w.state = st(); app.update_track_info()
assert app.song_label.kw["text"] == "Fever - Buckshot" and app.shown_art_id == 1 and app.cover_label.kw["text"] == ""
w.state = st(status="paused"); app.update_track_info()
assert app.is_paused and app.play_btn.kw["fg_color"] == "#D32F2F"
app.cycle_theme(); assert app.play_btn.kw["fg_color"] == "#D32F2F"                                               # still red after a theme change
app.toggle_play_pause(); assert w.cmds[-1] == "toggle" and not app.is_paused
app.update_track_info(); assert not app.is_paused                                                                 # a stale "paused" doesn't undo the click
app.skip(w.next, 0xB0); assert w.cmds[-1] == "next"
app.skip(w.previous, 0xB1); assert w.cmds[-1] == "prev"                                                           # refused -> media-key fallback, no crash
w.state = st(process="chrome.exe", app_name="Chrome", is_spotify=False); app._ignore_state_until = 0
app.update_track_info(); app.refresh_sessions()
assert app.spot_title_label.kw["text"] == "Chrome (all tabs)" and "c1" not in app.rows                           # volume box follows the playing app
w.state = st(process=None, app_name="ZuneMusic"); app.update_track_info(); app.refresh_sessions()
assert app.spot_title_label.kw["text"] == "ZuneMusic (no volume control)"
w.state = media.MediaState(error="Install winrt"); app.update_track_info(); assert app.song_label.kw["text"] == "Install winrt"

# progress bar
now = __import__("time").monotonic()
bar = app.progress
bar.update(st()); assert bar.left.kw["text"] == "1:05" and bar.right.kw["text"] == "3:20" and abs(bar.slider.get() - 65 / 200) < 0.01
bar.update(st(stamp=now - 10)); assert bar.left.kw["text"] == "1:15"                                             # playing: the time moves on by itself
bar.update(st(status="paused", stamp=now - 10)); assert bar.left.kw["text"] == "1:05"                            # paused: frozen
bar.update(st(position_s=999)); assert bar.left.kw["text"] == "3:20"                                             # clamped to the length
bar.update(st(duration_s=3725, position_s=3700)); assert bar.right.kw["text"] == "1:02:05"
bar.update(st(can_seek=False)); assert bar.slider.kw["state"] == "disabled"
bar.update(st(duration_s=0)); assert bar.right.kw["text"] == "--:--" and bar.slider.get() == 0
bar.update(st()); bar.slider.set(0.5); bar.slider.bindings["<ButtonRelease-1>"](None)
assert w.cmds[-1] == ("seek", 100.0)                                                                             # released at 50% of 200 s
bar.update(st(position_s=65)); assert bar.left.kw["text"] == "1:40"                                              # target shown while the app catches up
bar.update(st(can_seek=False)); n = len(w.cmds); bar.slider.bindings["<ButtonRelease-1>"](None); assert len(w.cmds) == n
assert panels.format_time(0) == "0:00" and panels.format_time(59.9) == "0:59" and panels.format_time(3600) == "1:00:00"
app.hide_window(); assert app._progress_job is None and app._poll_job is None                                    # timers stop while hidden

# master volume + output device
app.show_window(); box = app.master_box
assert abs(box.slider.get() - 0.4) < 1e-9 and box.device_menu.kw["values"] == ["Speakers", "Headphones"] and box.device_menu.get() == "Speakers"
box.slider.kw["command"](0.8); assert MASTER["level"] == 0.8
box.mute_btn.kw["command"](); assert MASTER["muted"] and box.mute_btn.kw["fg_color"] == "#D32F2F"
box.device_menu.kw["command"]("Headphones"); assert MASTER["id"] == "dev-hp" and box.device_menu.get() == "Headphones"
DEVICES[:] = [("a", "USB DAC"), ("b", "USB DAC"), ("c", "HDMI")]; MASTER.update(id="b", muted=False); box.refresh(force_devices=True)
assert box.device_menu.kw["values"] == ["USB DAC", "USB DAC (2)", "HDMI"] and box.device_menu.get() == "USB DAC (2)"     # duplicate names numbered
backup = dict(MASTER); MASTER.clear(); box.refresh(); assert box.title.kw["text"] == "Master (no output device)"
MASTER.update(backup); DEVICES[:] = [("dev-spk", "Speakers"), ("dev-hp", "Headphones")]
print("now playing + progress + master ok")

# ================================================================ presets
config.save_config({}); sp, ch, di = mk_sessions(); sessions = [sp, ch, di]
app = new_app(sessions); app.show_window(); bar = app.preset_bar
bar.buttons["2"].kw["command"](); assert "empty" in bar.label.kw["text"]
app.fire_jobs(); assert bar.label.kw["text"] == "Other Audio Sources"                                            # message goes away by itself
bar.buttons["2"].bindings["<Button-3>"](types.SimpleNamespace(state=0))                                          # right-click saves
assert bar.label.kw["text"] == "Saved preset 2 (3 apps)" and app.presets.has("2")
assert bar.buttons["2"].kw["border_width"] == 1 and bar.buttons["1"].kw["border_width"] == 0
app.fire_jobs(); assert json.load(open(CFG))["presets"]["2"]["apps"]["discord.exe"] == {"level": 0.9, "muted": True}
sp.vol.level, ch.vol.level, di.vol.muted = 0.1, 0.2, False
bar.buttons["2"].kw["command"]()                                                                                  # click applies
assert (sp.vol.level, ch.vol.level, di.vol.muted) == (0.8, 0.5, True) and app.memory.get("chrome.exe") == (0.5, False)
bar.buttons["3"].bindings["<Button-3>"](types.SimpleNamespace(state=0)); bar.buttons["3"].bindings["<Button-3>"](types.SimpleNamespace(state=1))   # shift+right-click clears
assert not app.presets.has("3") and bar.buttons["3"].kw["border_width"] == 0
sessions[:] = []; bar.buttons["4"].bindings["<Button-3>"](types.SimpleNamespace(state=0)); assert bar.label.kw["text"] == "Nothing playing to save"
sessions[:] = [sp, ch, di]; app.quit_app()
assert new_app(sessions).presets.has("2")                                                                         # survives a restart
print("presets ok")

# ================================================================ album colours
RGB = [(200, 40, 40)]
colors.dominant_color = lambda img: RGB[0] if img is not None else None
config.save_config({}); sp, ch, di = mk_sessions(); sessions = [sp, ch, di]
app = new_app(sessions); app.show_window(); w = app.watcher
base = themes.THEMES["green"]["accent"]
app.show_thumbnail(b"cover"); assert app.current_theme["accent"] == base and app.colors_btn.kw["text"] == "🎨 Colours: Theme"   # off: ignored
app.colors_btn.kw["command"]()                                                                                    # on: uses the cover already showing
accent, hover = colors.make_accent(RGB[0], True)
assert app.current_theme["accent"] == accent != base and app.current_theme["hover"] == hover
for widget in (app.spot_title_label, app.master_box.title):
    assert widget.kw["text_color"] == accent
assert app.spot_slider.kw["progress_color"] == accent and app.progress.slider.kw["progress_color"] == accent and app.rows["c1"].slider.kw["progress_color"] == accent
assert app.colors_btn.kw["fg_color"] == accent and app.colors_btn.kw["text_color"] == colors.readable_text(accent)
row = app.rows["c1"]; RGB[0] = (30, 60, 220); app.show_thumbnail(b"cover2")                                       # next song, new colour
accent2, _ = colors.make_accent(RGB[0], True)
assert app.current_theme["accent"] == accent2 and app.rows["c1"] is row and row.slider.kw["progress_color"] == accent2   # recoloured, not rebuilt
w.state = media.MediaState(); app.update_track_info(); assert app.current_theme["accent"] == base               # nothing playing: back to the theme
app.colors_btn.kw["command"](); assert not app.album_colors_on and json.load(open(CFG))["album_colors"] is False
app.colors_btn.kw["command"](); assert json.load(open(CFG))["album_colors"] is True
while themes.THEME_ORDER[app.current_theme_idx] != "glass":
    app.cycle_theme()
glass_calls.clear(); RGB[0] = (220, 30, 30); app.show_thumbnail(b"c3")                                            # glass: tint + rim follow the cover
g = app.current_theme
assert g["tint"] != themes.THEMES["glass"]["tint"] and g["rim"] != themes.THEMES["glass"]["rim"] and glass_calls[-1] == winfx.ACCENT_ACRYLIC
assert app.left_panel.kw["border_color"] == g["rim"]
app.glass.dragging = True; glass_calls.clear(); RGB[0] = (30, 200, 30); app.show_thumbnail(b"c4"); assert not glass_calls   # never fights a drag
app.quit_app(); assert new_app(sessions).album_colors_on
print("album colours ok")

# ================================================================ auto-ducking
clock = [100.0]
ducking.time = types.SimpleNamespace(monotonic=lambda: clock[0])


def run_loop(app, seconds, step=0.1):
    for _ in range(int(round(seconds / step))):
        clock[0] += step
        app.fire_jobs()


config.save_config({}); sp, ch, di = mk_sessions(); sessions = [sp, ch, di]
app = new_app(sessions); assert not app.ducker.enabled and app._duck_job is None and app.duck_btn.kw["text"] == "🔉 Duck: Off"
app.duck_btn.kw["command"]()
assert app.ducker.enabled and app._duck_job is not None and app.duck_btn.kw["text"] == "🔉 Duck: On" and json.load(open(CFG))["duck_enabled"]
run_loop(app, 1.0); assert sp.vol.level == 0.8
di.peak = 0.3; run_loop(app, 1.0)                                                                                 # the overlay is hidden the whole time
assert abs(sp.vol.level - 0.24) < 1e-6 and ch.vol.level == 0.5 and di.vol.level == 0.9
assert json.load(open(CFG))["duck_restore"] == {"spotify.exe": 0.8}                                              # real volume on disk at once (crash safety)
app.show_window(); app.hide_window(); assert app._duck_job is not None                                           # showing/hiding never stops ducking
app.spot_slider.kw["command"](0.15); assert abs(app.memory.get("spotify.exe")[0] - 0.5) < 1e-6                   # remembered as the real (un-ducked) level
app.preset_bar.buttons["1"].bindings["<Button-3>"](types.SimpleNamespace(state=0)); assert abs(app.presets.get("1")["spotify.exe"]["level"] - 0.5) < 1e-6
di.peak = 0.0; run_loop(app, 4.0); assert abs(sp.vol.level - 0.5) < 1e-6 and app.ducker.factor == 1.0
app.fire_jobs(); assert json.load(open(CFG))["duck_restore"] == {}
di.peak = 0.3; run_loop(app, 1.0); app.duck_btn.kw["command"](); run_loop(app, 0.3)                              # switch off mid-duck
assert sp.vol.level == 0.5 and not app.ducker.enabled and app._duck_job is None
app.set_ducking(True); run_loop(app, 1.0); assert sp.vol.level < 0.2
app.quit_app(); assert sp.vol.level == 0.5 and json.load(open(CFG))["duck_restore"] == {}                       # quitting mid-duck restores the volume
# a previous run crashed mid-duck
config.save_config({"duck_restore": {"spotify.exe": 0.7}}); sp, ch, di = mk_sessions(); sp.vol.level = 0.21; sessions[:] = [sp, ch, di]
app = new_app(); assert sp.vol.level == 0.7 and not app.ducker.pending and app._duck_job is None                  # app already running: fixed at once
config.save_config({"duck_restore": {"spotify.exe": 0.7}}); sessions[:] = [FakeSession("chrome.exe", "c1", 0.5)]; sp.vol.level = 0.21
app = new_app(); assert app.ducker.pending and app._duck_job is not None and not app.ducker.active               # not running yet: slow check
assert json.load(open(CFG))["duck_restore"] == {"spotify.exe": 0.7}
sessions.append(sp); app._duck_sessions_at = 0.0; run_loop(app, 0.3)
assert sp.vol.level == 0.7 and not app.ducker.pending and app._duck_job is None
# odd values in the settings file
config.save_config({"duck_amount": "loud", "duck_threshold": True, "duck_triggers": [1, 2], "duck_apps": ["Chrome.EXE"]})
d = new_app(sessions).ducker
assert d.controller.amount == 0.3 and d.controller.threshold == 0.02 and d.triggers == set(ducking.DEFAULT_TRIGGERS) and d.extra_targets == {"chrome.exe"}
# no loudness meter: refuses to switch on, and says why
config.save_config({}); app = new_app(sessions); meter = audio.IAudioMeterInformation
audio.IAudioMeterInformation = None; app.duck_btn.kw["command"]()
assert not app.ducker.enabled and "unavailable" in app.preset_bar.label.kw["text"]
audio.IAudioMeterInformation = meter
print("ducking ok")

# ================================================================ hotkey remapping
config.save_config({}); app = new_app([])
FakeListener.made.clear(); app.hotkey_btn.kw["command"]()
rec = FakeListener.made[-1]; assert "Esc cancels" in app.hotkey_btn.kw["text"]
rec.on_press(FakeKey("x", vk=0x4C, char="\x0c")); assert app.hotkey_btn.kw["text"] == "Hold Ctrl, Shift or Alt first"      # needs a modifier
rec.on_press(Key.ctrl); assert rec.on_press(FakeKey("x", vk=0x4C, char="\x0c")) is False
assert app.hotkeys.hotkey == "<ctrl>+l" and "Ctrl+L" in app.hotkey_btn.kw["text"] and json.load(open(CFG))["hotkey"] == "<ctrl>+l"
app.hotkey_btn.kw["command"](); rec = FakeListener.made[-1]; rec.on_press(Key.ctrl); rec.on_press(Key.f5)
assert app.hotkeys.hotkey == "<ctrl>+<f5>"                                                                         # named keys get angle brackets
app.hotkey_btn.kw["command"](); rec = FakeListener.made[-1]; assert rec.on_press(Key.esc) is False and app.hotkeys.hotkey == "<ctrl>+<f5>"
app.hotkey_btn.kw["command"](); rec = FakeListener.made[-1]; rec.on_press(Key.ctrl); rec.on_press(FakeKey("weird"))
assert app.hotkey_btn.kw["text"] == "That key can't be used" and app.hotkeys.hotkey == "<ctrl>+<f5>"
print("hotkeys ok")

# ================================================================ tray icon and quit
class MenuItem:
    def __init__(self, text, action, checked=None, radio=False, default=False): self.text, self.action, self.checked, self.default = text, action, checked, default


class Menu:
    SEPARATOR = object()
    def __init__(self, *items): self.items = items


class Icon:
    made = []
    def __init__(self, name, image, title, menu): self.menu, self.ran, self.stopped = menu, False, False; Icon.made.append(self)
    def run(self): self.ran = True
    def stop(self): self.stopped = True


sys.modules["pystray"] = types.SimpleNamespace(Icon=Icon, Menu=Menu, MenuItem=MenuItem)
autostart = {"on": False}
ui.startup.is_enabled = lambda: autostart["on"]
ui.startup.set_enabled = lambda value: autostart.update(on=value) or True
config.save_config({}); app = new_app([])
import time as _t; _t.sleep(0.05)
icon = Icon.made[-1]; items = [i for i in icon.menu.items if i is not Menu.SEPARATOR]
assert [i.text for i in items] == ["Show / Hide", "Album colours", "Auto-duck", "Start with Windows", "Quit"] and items[0].default and icon.ran
items[0].action(icon, items[0]); assert app.is_visible
items[0].action(icon, items[0]); assert not app.is_visible
items[3].action(icon, items[3]); assert autostart["on"] and items[3].checked(items[3]) is True
items[1].action(icon, items[1]); assert app.album_colors_on and items[1].checked(items[1]) is True              # tick-boxes flip the real settings
items[2].action(icon, items[2]); assert app.ducker.enabled and items[2].checked(items[2]) is True
items[4].action(icon, items[4]); assert app.destroyed and icon.stopped and app.watcher.stopped                  # Quit closes everything
del sys.modules["pystray"]
app = new_app([]); assert app.tray.available is False                                                           # no pystray: still works
app.show_window(); assert app.is_visible
print("tray + quit ok")
print("UI TESTS PASSED")
