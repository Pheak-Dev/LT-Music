"""Audio playback: queue, shuffle, repeat, seek, volume.

Backends
--------
* AndroidBackend: android.media.MediaPlayer through pyjnius. Streams http(s)
  URLs directly and plays local files. Keeps a partial wake lock so music
  continues with the screen off.
* DesktopBackend: Kivy SoundLoader (for testing on a PC). Remote URLs are
  downloaded to a cache folder first.
"""
import hashlib
import logging
import os
import random
import threading

import requests
from kivy.clock import Clock
from kivy.utils import platform

log = logging.getLogger(__name__)

REPEAT_OFF, REPEAT_ALL, REPEAT_ONE = "off", "all", "one"


class AndroidBackend:
    def __init__(self):
        from jnius import autoclass
        self._MediaPlayer = autoclass("android.media.MediaPlayer")
        self._PythonActivity = autoclass("org.kivy.android.PythonActivity")
        self.mp = None
        self.ready = False
        self.paused = False
        self.volume = 1.0
        self._token = 0

    def load(self, source, on_ready, on_error):
        self.stop()
        self._token += 1
        token = self._token
        self.mp = self._MediaPlayer()

        def work():
            try:
                mp = self.mp
                mp.setDataSource(source)
                try:
                    mp.setWakeMode(self._PythonActivity.mActivity, 1)
                except Exception:  # noqa: BLE001 - wake lock is optional
                    pass
                mp.prepare()
                if token != self._token:
                    return
                mp.setVolume(self.volume, self.volume)
                mp.start()
                self.ready, self.paused = True, False
                Clock.schedule_once(lambda dt: on_ready(), 0)
            except Exception as exc:  # noqa: BLE001
                log.error("Android load failed: %s", exc)
                if token == self._token:
                    Clock.schedule_once(lambda dt: on_error(str(exc)), 0)

        threading.Thread(target=work, daemon=True).start()

    def play(self):
        if self.mp and self.ready:
            self.mp.start()
            self.paused = False

    def pause(self):
        if self.mp and self.ready:
            self.mp.pause()
            self.paused = True

    def stop(self):
        self._token += 1
        if self.mp is not None:
            try:
                self.mp.release()
            except Exception:  # noqa: BLE001
                pass
        self.mp, self.ready, self.paused = None, False, False

    def seek(self, seconds):
        if self.mp and self.ready:
            self.mp.seekTo(int(seconds * 1000))

    def position(self):
        if self.mp and self.ready:
            try:
                return self.mp.getCurrentPosition() / 1000.0
            except Exception:  # noqa: BLE001
                return 0.0
        return 0.0

    def length(self):
        if self.mp and self.ready:
            try:
                return self.mp.getDuration() / 1000.0
            except Exception:  # noqa: BLE001
                return 0.0
        return 0.0

    def is_playing(self):
        try:
            return bool(self.mp and self.ready and self.mp.isPlaying())
        except Exception:  # noqa: BLE001
            return False

    def set_volume(self, vol):
        self.volume = vol
        if self.mp and self.ready:
            self.mp.setVolume(vol, vol)


class DesktopBackend:
    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self.sound = None
        self.ready = False
        self.paused = False
        self.volume = 1.0
        self._token = 0
        self._pos = 0.0

    def _fetch(self, url):
        name = hashlib.md5(url.encode("utf-8")).hexdigest() + ".mp3"
        path = os.path.join(self.cache_dir, name)
        if not os.path.exists(path):
            resp = requests.get(url, timeout=20)
            resp.raise_for_status()
            with open(path, "wb") as fh:
                fh.write(resp.content)
        return path

    def load(self, source, on_ready, on_error):
        from kivy.core.audio import SoundLoader
        self.stop()
        self._token += 1
        token = self._token

        def work():
            try:
                path = self._fetch(source) if source.startswith("http") else source
                if token != self._token:
                    return

                def finish(dt):
                    snd = SoundLoader.load(path)
                    if snd is None:
                        on_error("Unsupported audio file")
                        return
                    self.sound = snd
                    snd.volume = self.volume
                    snd.play()
                    self.ready, self.paused = True, False
                    on_ready()
                Clock.schedule_once(finish, 0)
            except Exception as exc:  # noqa: BLE001
                Clock.schedule_once(lambda dt: on_error(str(exc)), 0)

        threading.Thread(target=work, daemon=True).start()

    def play(self):
        if self.sound:
            self.sound.play()
            self.sound.seek(self._pos)
            self.paused = False

    def pause(self):
        if self.sound:
            self._pos = self.sound.get_pos()
            self.sound.stop()
            self.paused = True

    def stop(self):
        self._token += 1
        if self.sound:
            self.sound.stop()
            self.sound.unload()
        self.sound, self.ready, self.paused, self._pos = None, False, False, 0.0

    def seek(self, seconds):
        if self.sound:
            self.sound.seek(seconds)
            self._pos = seconds

    def position(self):
        if self.sound and self.ready:
            return self._pos if self.paused else self.sound.get_pos()
        return 0.0

    def length(self):
        return self.sound.length if self.sound else 0.0

    def is_playing(self):
        return bool(self.sound and self.ready and not self.paused
                    and self.sound.state == "play")

    def set_volume(self, vol):
        self.volume = vol
        if self.sound:
            self.sound.volume = vol


class AudioService:
    """Queue-aware player. Screens register listeners to stay in sync."""

    def __init__(self, store, cache_dir):
        self.store = store
        self.backend = (AndroidBackend() if platform == "android"
                        else DesktopBackend(cache_dir))
        self.queue = []
        self.order = []        # play order (indexes into queue)
        self.pos = -1          # position inside self.order
        self.shuffle = False
        self.repeat = REPEAT_OFF
        self.current = None
        self.loading = False
        self.error = ""
        self._listeners = []
        self._gen = 0          # bumps on every track start (drops stale loads)
        self._ticker = Clock.schedule_interval(self._tick, 0.5)

    # listeners ----------------------------------------------------------
    def add_listener(self, fn):
        if fn not in self._listeners:
            self._listeners.append(fn)

    def _notify(self):
        for fn in list(self._listeners):
            try:
                fn()
            except Exception:  # noqa: BLE001
                log.exception("listener failed")

    # queue --------------------------------------------------------------
    def _build_order(self, start_index):
        idx = list(range(len(self.queue)))
        if self.shuffle:
            rest = [i for i in idx if i != start_index]
            random.shuffle(rest)
            self.order = [start_index] + rest
        else:
            self.order = idx
        self.pos = self.order.index(start_index)

    def play_queue(self, tracks, index=0):
        if not tracks:
            return
        self.queue = list(tracks)
        index = max(0, min(index, len(self.queue) - 1))
        self._build_order(index)
        self._start(self.queue[index])

    def _start(self, track):
        self.current = track
        self.loading = True
        self.error = ""
        self.store.add_recent(track)
        self._gen += 1
        gen = self._gen
        self._notify()
        if track.get("source") == "audius":
            # the stream URL redirects to a storage node: resolve it first
            threading.Thread(target=self._resolve, args=(track, gen),
                             daemon=True).start()
        else:
            self.backend.load(track["url"], self._on_ready, self._on_error)

    def _resolve(self, track, gen):
        url = track["url"]
        try:
            resp = requests.get(url, stream=True, timeout=10,
                                headers={"User-Agent": "LT-Music/1.0"})
            final, status = resp.url, resp.status_code
            resp.close()
            if status >= 400:
                raise ValueError("HTTP %s" % status)
            url = final
        except Exception as exc:  # noqa: BLE001
            err = str(exc)
            Clock.schedule_once(lambda dt: self._fail_if_current(gen, err), 0)
            return
        Clock.schedule_once(lambda dt: self._load_if_current(gen, url), 0)

    def _load_if_current(self, gen, url):
        if gen == self._gen:
            self.backend.load(url, self._on_ready, self._on_error)

    def _fail_if_current(self, gen, err):
        if gen == self._gen:
            self._on_error(err)

    def _on_ready(self):
        self.loading = False
        self._notify()

    def _on_error(self, msg):
        self.loading = False
        self.error = "Could not play this track: %s" % msg
        self._notify()

    # transport ----------------------------------------------------------
    def toggle(self):
        if self.current is None:
            return
        if self.backend.is_playing():
            self.backend.pause()
        else:
            self.backend.play()
        self._notify()

    def next(self, auto=False):
        if not self.queue:
            return
        if self.repeat == REPEAT_ONE and auto:
            self._start(self.current)
            return
        if self.pos + 1 < len(self.order):
            self.pos += 1
        elif self.repeat == REPEAT_ALL or not auto:
            self.pos = 0
        else:
            self.backend.stop()
            self._notify()
            return
        self._start(self.queue[self.order[self.pos]])

    def previous(self):
        if not self.queue:
            return
        if self.backend.position() > 4:
            self.backend.seek(0)
            return
        self.pos = (self.pos - 1) % len(self.order)
        self._start(self.queue[self.order[self.pos]])

    def seek(self, seconds):
        self.backend.seek(seconds)

    def set_volume(self, vol):
        self.backend.set_volume(max(0.0, min(1.0, vol)))

    def toggle_shuffle(self):
        self.shuffle = not self.shuffle
        if self.queue and self.current:
            cur = self.order[self.pos] if self.order else 0
            self._build_order(cur)
        self._notify()
        return self.shuffle

    def cycle_repeat(self):
        modes = [REPEAT_OFF, REPEAT_ALL, REPEAT_ONE]
        self.repeat = modes[(modes.index(self.repeat) + 1) % 3]
        self._notify()
        return self.repeat

    # state --------------------------------------------------------------
    def is_playing(self):
        return self.backend.is_playing()

    def position(self):
        return self.backend.position()

    def duration(self):
        length = self.backend.length()
        if length <= 0 and self.current:
            return float(self.current.get("duration", 0))
        return length

    def _tick(self, dt):
        if self.current is None or self.loading:
            return
        b = self.backend
        if b.ready and not b.paused and not b.is_playing():
            self.next(auto=True)
            return
        self._notify()

    def shutdown(self):
        self._ticker.cancel()
        self.backend.stop()
