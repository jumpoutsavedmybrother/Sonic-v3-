"""Tests for the Windows media-session watcher, using fake WinRT objects (no Windows needed)."""
import asyncio
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from media import MediaWatcher, aumid_to_process, friendly_app_name


# ---------------------------------------------------------------- fakes
class PS:
    STOPPED, PLAYING, PAUSED = 3, 4, 5


class Props:
    def __init__(self, title, artist, album, thumbnail): self.title, self.artist, self.album_title, self.thumbnail = title, artist, album, thumbnail


class Controls:
    def __init__(self, seek): self.is_playback_position_enabled = seek


class Info:
    def __init__(self, status, seek=True): self.playback_status, self.controls = status, Controls(seek)


class Timeline:
    def __init__(self, start=0, end=200, pos=60, ago=5, tz=True):
        self.start_time, self.end_time, self.position = (dt.timedelta(seconds=x) for x in (start, end, pos))
        when = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=ago)
        self.last_updated_time = when if tz else when.replace(tzinfo=None)


class Session:
    def __init__(self, aumid, status, props, timeline=None, seek=True):
        self.source_app_user_model_id, self._status, self._props, self._i = aumid, status, props, 0
        self._timeline, self._seek, self.log = timeline or Timeline(), seek, []

    def get_playback_info(self): return Info(self._status, self._seek)

    def get_timeline_properties(self):
        if isinstance(self._timeline, Exception):
            raise self._timeline
        return self._timeline

    async def try_get_media_properties_async(self):
        props = self._props[min(self._i, len(self._props) - 1)]
        self._i += 1
        return props

    async def try_toggle_play_pause_async(self): self.log.append("toggle")
    async def try_skip_next_async(self): self.log.append("next")
    async def try_skip_previous_async(self): self.log.append("prev")
    async def try_change_playback_position_async(self, ticks): self.log.append(("seek", ticks))


class Manager:
    def __init__(self, sessions, current=None): self._s, self._c = sessions, current
    def get_sessions(self): return self._s
    def get_current_session(self): return self._c


def watcher():
    w = MediaWatcher()
    w._PlaybackStatus = PS

    async def read_art(props):
        return props.thumbnail
    w._read_thumbnail = read_art
    return w


# ---------------------------------------------------------------- app-id mapping
for aumid, process in [("Spotify.exe", "spotify.exe"), ("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify", "spotify.exe"),
                       ("Chrome", "chrome.exe"), ("MSEdge", "msedge.exe"), ("Brave", "brave.exe"),
                       ("OperaGX", "opera.exe"), ("Opera GX Stable", "opera.exe"), ("Opera_GX", "opera.exe"),
                       ("vlc.exe", "vlc.exe"), ("Microsoft.ZuneMusic_8wekyb3d8bbwe!Microsoft.ZuneMusic", None)]:
    assert aumid_to_process(aumid) == process, aumid
assert friendly_app_name("Microsoft.ZuneMusic_8wekyb3d8bbwe!Microsoft.ZuneMusic", None) == "ZuneMusic"
assert friendly_app_name("x", "spotify.exe") == "Spotify"


async def main():
    # ---- first track, stable art id
    w, sp = watcher(), Session("Spotify.exe", PS.PLAYING, [Props("A", "x", "alb1", b"artA")])
    mgr = Manager([sp])
    s = await w._snapshot(mgr)
    assert s.present and s.title == "A" and s.thumb == b"artA" and s.status == "playing" and s.is_spotify and s.process == "spotify.exe"
    first_id = s.art_id
    assert (await w._snapshot(mgr)).art_id == first_id

    # ---- track change while Windows still returns the old cover: shown at once, swapped when it changes
    sp._props, sp._i = [Props("B", "x", "alb2", b"artA")] * 2 + [Props("B", "x", "alb2", b"artB")], 0
    assert (await w._snapshot(mgr)).thumb == b"artA"
    assert (await w._snapshot(mgr)).thumb == b"artA"
    s = await w._snapshot(mgr)
    assert s.thumb == b"artB" and s.art_id > first_id

    # ---- same album on the next track: stops re-reading after ART_RETRIES
    sp._props, sp._i = [Props("C", "x", "alb2", b"artB")], 0
    for _ in range(8):
        s = await w._snapshot(mgr)
    assert s.thumb == b"artB" and not s.art_pending and w._art_attempts == w.ART_RETRIES

    # ---- no cover at all: pending for a while, then gives up
    sp._props, sp._i = [Props("D", "x", "alb3", None)], 0
    s = await w._snapshot(mgr)
    assert s.thumb is None and s.art_pending
    for _ in range(6):
        s = await w._snapshot(mgr)
    assert s.thumb is None and not s.art_pending

    # ---- which session is shown
    chrome = Session("Chrome", PS.PAUSED, [Props("Video", "", "", None)])
    s = await watcher()._snapshot(Manager([chrome], current=chrome))
    assert s.status == "paused" and s.process == "chrome.exe" and not s.is_spotify          # no Spotify: the system's current session
    paused, playing = Session("Spotify.exe", PS.PAUSED, [Props("P1", "", "", None)]), Session("Spotify.exe", PS.PLAYING, [Props("P2", "", "", None)])
    assert (await watcher()._snapshot(Manager([paused, playing]))).title == "P2"             # prefers the one that's playing
    assert not (await watcher()._snapshot(Manager([]))).present

    # ---- commands
    ctl = Session("Spotify.exe", PS.PLAYING, [Props("T", "", "", None)])
    w = watcher(); await w._snapshot(Manager([ctl]))
    for name in ("toggle", "next", "previous"):
        await w._do_command(name)
    assert ctl.log == ["toggle", "next", "prev"]
    assert MediaWatcher().toggle_play_pause() is False                                       # not started yet: nothing to control

    # ---- playback position
    P = [Props("A", "x", "alb", None)]
    async def snap(status, timeline, seek=True, current=False):
        sess = Session("Spotify.exe", status, P, timeline, seek)
        return await watcher()._snapshot(Manager([sess], current=sess if current else None))
    s = await snap(PS.PLAYING, Timeline(pos=60, ago=5))
    assert abs(s.position_s - 65) < 1 and s.duration_s == 200 and s.can_seek and s.stamp > 0      # playing: adds the time since the update
    assert abs((await snap(PS.PAUSED, Timeline(pos=60, ago=5))).position_s - 60) < 0.01           # paused: frozen
    assert (await snap(PS.PLAYING, Timeline(pos=195, ago=30))).position_s == 200                  # never past the end
    assert abs((await snap(PS.PLAYING, Timeline(pos=60, ago=5, tz=False))).position_s - 65) < 1   # naive timestamps count as UTC
    assert abs((await snap(PS.PLAYING, Timeline(pos=60, ago=10**8))).position_s - 60) < 0.01      # a never-set timestamp is ignored
    s = await snap(PS.PLAYING, Timeline(start=30, end=230, pos=90, ago=0))
    assert abs(s.position_s - 60) < 1 and s.duration_s == 200                                     # relative to the start time
    assert (await snap(PS.PLAYING, Timeline(), seek=False)).can_seek is False
    s = await snap(PS.PLAYING, RuntimeError("no timeline"))
    assert (s.position_s, s.duration_s) == (0.0, 0.0) and s.present                               # apps without a timeline still work

    # ---- seeking: seconds -> 100 ns ticks, offset by the track's start time
    ts = Session("Spotify.exe", PS.PLAYING, P, Timeline(start=10, end=210, pos=20, ago=0))
    w = watcher(); await w._snapshot(Manager([ts])); await w._do_command("seek", 100)
    assert ts.log == [("seek", 110 * 10_000_000)]

asyncio.run(main())
print("media ok")
