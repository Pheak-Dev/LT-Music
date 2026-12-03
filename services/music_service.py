"""Local library scanning and on-device storage (favorites, playlists...)."""
import hashlib
import json
import logging
import os
import re
import threading

from services.api_service import make_track

log = logging.getLogger(__name__)

AUDIO_EXT = (".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wav", ".wma")
MAX_RECENT = 30


def default_music_dirs():
    """Likely music folders on Android and desktop."""
    home = os.path.expanduser("~")
    dirs = ["/storage/emulated/0/Music", "/storage/emulated/0/Download",
            "/sdcard/Music", os.path.join(home, "Music")]
    seen, out = set(), []
    for d in dirs:
        if d not in seen and os.path.isdir(d):
            seen.add(d)
            out.append(d)
    return out


def _read_tags(path):
    """Best-effort tag reading. Falls back to the file name."""
    title = artist = album = ""
    duration = 0
    try:
        from mutagen import File as MutagenFile
        audio = MutagenFile(path, easy=True)
        if audio is not None:
            tags = audio.tags or {}

            def first(key):
                val = tags.get(key)
                return val[0] if val else ""
            title, artist, album = first("title"), first("artist"), first("album")
            if getattr(audio, "info", None):
                duration = int(getattr(audio.info, "length", 0) or 0)
    except Exception as exc:  # noqa: BLE001 - tags are optional
        log.debug("tag read failed for %s: %s", path, exc)
    if not title:
        stem = os.path.splitext(os.path.basename(path))[0]
        match = re.match(r"^\s*(.+?)\s+-\s+(.+?)\s*$", stem)
        if match and not artist:
            artist, title = match.group(1), match.group(2)
        else:
            title = stem
    return title, artist or "Unknown artist", album or "Unknown album", duration


class Store:
    """Tiny JSON database: settings, favorites, recents, playlists."""

    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, "ltmusic.json")
        self._lock = threading.Lock()
        self.data = {"settings": {}, "favorites": [], "recent": [],
                     "playlists": {}, "local_cache": []}
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except FileNotFoundError:
            pass
        except (ValueError, OSError) as exc:
            log.warning("Could not read store (%s); starting fresh", exc)

    def save(self):
        with self._lock:
            tmp = self.path + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(self.data, fh, ensure_ascii=False)
                os.replace(tmp, self.path)
            except OSError as exc:
                log.error("Could not save store: %s", exc)

    # settings -----------------------------------------------------------
    def get(self, key, default=None):
        return self.data["settings"].get(key, default)

    def set(self, key, value):
        self.data["settings"][key] = value
        self.save()

    # favorites ----------------------------------------------------------
    def is_favorite(self, uid):
        return any(t["uid"] == uid for t in self.data["favorites"])

    def toggle_favorite(self, track):
        favs = self.data["favorites"]
        if self.is_favorite(track["uid"]):
            self.data["favorites"] = [t for t in favs if t["uid"] != track["uid"]]
            state = False
        else:
            favs.insert(0, track)
            state = True
        self.save()
        return state

    # recents ------------------------------------------------------------
    def add_recent(self, track):
        rec = [t for t in self.data["recent"] if t["uid"] != track["uid"]]
        rec.insert(0, track)
        self.data["recent"] = rec[:MAX_RECENT]
        self.save()

    # playlists ----------------------------------------------------------
    def create_playlist(self, name):
        name = (name or "").strip()
        if not name:
            return False
        self.data["playlists"].setdefault(name, [])
        self.save()
        return True

    def delete_playlist(self, name):
        self.data["playlists"].pop(name, None)
        self.save()

    def add_to_playlist(self, name, track):
        items = self.data["playlists"].setdefault(name, [])
        if not any(t["uid"] == track["uid"] for t in items):
            items.append(track)
            self.save()
            return True
        return False

    def remove_from_playlist(self, name, uid):
        items = self.data["playlists"].get(name, [])
        self.data["playlists"][name] = [t for t in items if t["uid"] != uid]
        self.save()


class MusicService:
    """Scans local audio and exposes songs / albums / artists."""

    def __init__(self, store):
        self.store = store
        self.songs = []
        self.scanning = False

    def load_cached(self):
        self.songs = [t for t in self.store.data.get("local_cache", [])
                      if os.path.exists(t["url"])]
        return self.songs

    def scan(self, extra_dirs=None, on_done=None):
        """Scan in a background thread; calls on_done(songs) when finished."""
        if self.scanning:
            return
        self.scanning = True

        def work():
            found = []
            roots = list(default_music_dirs()) + list(extra_dirs or [])
            for root in roots:
                for dirpath, _dirs, files in os.walk(root):
                    for name in files:
                        if not name.lower().endswith(AUDIO_EXT):
                            continue
                        path = os.path.join(dirpath, name)
                        title, artist, album, dur = _read_tags(path)
                        found.append(make_track(
                            "local",
                            hashlib.md5(path.encode("utf-8")).hexdigest()[:12],
                            title, artist, album,
                            "", path, dur))
            found.sort(key=lambda t: t["title"].lower())
            self.songs = found
            self.store.data["local_cache"] = found
            self.store.save()
            self.scanning = False
            if on_done:
                on_done(found)

        threading.Thread(target=work, daemon=True).start()

    def albums(self):
        groups = {}
        for t in self.songs:
            groups.setdefault((t["album"], t["artist"]), []).append(t)
        return [{"album": k[0], "artist": k[1], "tracks": v}
                for k, v in sorted(groups.items())]

    def artists(self):
        groups = {}
        for t in self.songs:
            groups.setdefault(t["artist"], []).append(t)
        return [{"artist": k, "tracks": v} for k, v in sorted(groups.items())]

    def search_local(self, query):
        q = (query or "").strip().lower()
        if not q:
            return []
        return [t for t in self.songs
                if q in t["title"].lower() or q in t["artist"].lower()
                or q in t["album"].lower()]
