# Sonic

A small always-on-top volume mixer for **Windows 10 / 11**. Press a hotkey and a compact overlay pops up with
a slider for every app, a master volume, and now-playing controls for Spotify (or whatever is playing).

<!-- Add a screenshot: save it as docs/screenshot.png, then delete this line and the next one's comment markers.
![Sonic](docs/screenshot.png)
-->

## Features

- **Per-app volume and mute**: one slider and mute button per app. Muted and paused buttons turn red.
- **Master volume and output device**: change the volume, or switch speakers/headphones, without opening Windows settings.
- **Now playing**: cover art, title, a progress bar you can click to seek, and previous / play-pause / next.
  Works with Spotify and anything else that shows up in the Windows media controls (browsers, video players...).
- **Remembers volumes**: set Discord to 40% once and it comes back at 40% next time.
- **Four presets**: save the current mix and recall it with one click (for example "gaming" and "focus").
- **Album-art colours**: the interface takes its accent colour from the current cover.
- **Auto-duck**: lowers the music while Discord, Teams, Zoom (and similar) are making sound, then fades it back.
- **System tray icon** and optional **start with Windows**.
- **Themes**: six colour themes plus a **liquid glass** theme due to many requests.

## Download and run

### Option 1: the ready-made app (no Python needed)
Go to the **Releases** page of this repository and download `Sonic.exe`.
Windows may show a "protected your PC" (SmartScreen) warning because the app isn't code-signed:
click **More info**, then **Run anyway**.

### Option 2: run from source
1. Install [Python](https://www.python.org/downloads/) **3.11 or newer** (tick *Add python.exe to PATH* in the installer).
2. Download this repository (green **Code** button, then **Download ZIP**) and unzip it.
3. Double-click **`setup.bat`** once. It installs the libraries Sonic needs.
4. Double-click **`run_sonic.bat`** to start Sonic.

Prefer the command line?
```
python -m pip install -r requirements.txt
python src/sonic.py
```

> **Nothing appears when it starts. That's normal.** Sonic runs in the background. Press **Ctrl+Shift+M**
> or left-click its tray icon to show the overlay.

## Using it

| Do this | To get this |
|---|---|
| **Ctrl+Shift+M** (or tray icon) | show / hide the overlay (click *Hotkey* in the overlay to change it) |
| Drag a slider / click the speaker button | change / mute that app |
| Click the progress bar | jump to that point in the song |
| Click **1-4** next to "Other Audio Sources" | apply a preset |
| **Right-click** 1-4 | save the current mix into that preset |
| **Shift + right-click** 1-4 | clear that preset |
| **Colours: Album** | accent colour follows the cover art |
| **Duck: On** | lower the music while a chat/call app is talking |
| **Theme** | cycle through the themes |
| Drag anywhere that isn't a slider or button | move the window |
| **Close Overlay** / **Quit** | hide it / exit completely |

The tray menu also has **Start with Windows**.

## Build your own .exe

Double-click **`build.bat`** (needs Python on PATH). The result is `dist\Sonic.exe`.
Run `build.bat debug` to keep a console window open so you can see error messages.

To share it: on GitHub open **Releases, then Draft a new release**, attach `Sonic.exe` and publish.

## Settings

Everything is saved in `%APPDATA%\Sonic\config.json` (theme, hotkey, remembered volumes, presets...).
Delete that file to reset Sonic. These optional keys can be edited by hand (quit Sonic first):

| Key | Default | Meaning |
|---|---|---|
| `duck_triggers` | discord, teams, zoom, skype, slack | apps whose sound makes the music duck (lower-case `.exe` names) |
| `duck_apps` | `[]` | apps to duck as well as the one playing media |
| `duck_amount` | `0.3` | how quiet the music gets: `0.3` means 30% of normal |
| `duck_threshold` | `0.02` | how loud a trigger app must be (0 to 1) before ducking starts |

## Troubleshooting

| Problem | Fix |
|---|---|
| The song area says *can't import winrt...* | The media libraries aren't installed for the Python you're using. Run `setup.bat` again, or `python -m pip install -r requirements.txt`. Python 3.11+ is needed. |
| The master box says *no output device* | Update pycaw: `python -m pip install -U pycaw`. |
| *Auto-duck unavailable: no loudness meter* | Windows didn't provide the per-app loudness meter on this PC, so ducking can't hear anything. |
| The hotkey does nothing | Another program may be using it. Click the *Hotkey* button in the overlay and press a new combination. |
| Chrome's volume changes affect every tab | Windows controls volume per program, not per tab. |
| In the glass theme I can't grab the window | Use the capsule handle at the top. Blank see-through areas are click-through in Windows. |
| Windows or antivirus warns about `Sonic.exe` | Apps built with PyInstaller and not code-signed often trigger this. You can build it yourself with `build.bat` to be sure what's inside. |

## Privacy

- Sonic collects nothing and has no accounts. Settings stay on your computer.
- The only network request is an optional **cover-art lookup** (Deezer, then iTunes) that happens *only* when
  Windows provides no cover for the current song. It sends the song title and artist.
- **Start with Windows** adds one entry to your user's `Run` registry key (and removing the tick removes it).

## How it's built

```
src/
  sonic.py     entry point
  ui.py        main window, theming, polling, ties everything together
  panels.py    progress bar, master volume + device picker, preset bar
  widgets.py   per-app row, mute-button styling, icon
  audio.py     all Windows volume code (pycaw), incl. master volume and loudness meter
  media.py     Windows now-playing session (title, cover, position, seek) on a background thread
  ducking.py   auto-ducking: timing logic + crash-safe restore
  colors.py    dominant colour of a cover, accent colours
  presets.py   the four saved mixes          memory.py   remembered per-app volumes
  hotkeys.py   global hotkey + remapping     tray.py     system tray icon
  startup.py   start with Windows            winfx.py    glass blur / rounded corners
  themes.py    colour themes                 config.py   settings file helpers
  artwork.py   web cover-art fallback
tests/         automated tests (run anywhere, no Windows needed)
```

Python, [customtkinter](https://github.com/TomSchimansky/CustomTkinter) for the interface,
[pycaw](https://github.com/AndreMiras/pycaw) for Windows audio, the WinRT media-control APIs for now-playing,
[pynput](https://github.com/moses-palmer/pynput) for the global hotkey and
[pystray](https://github.com/moses-palmer/pystray) for the tray icon.

## Tests

```
python -m pip install Pillow
python tests/run_all.py
```

The tests use fake versions of the GUI and Windows libraries, so they run on any operating system and are
re-run automatically by GitHub on every push (see `.github/workflows/tests.yml`).

## License

[MIT](LICENSE)
