"""Online music search through legitimate public APIs.

Sources
-------
* Deezer public API (no key needed): worldwide catalogue metadata, artwork and
  30-second licensed preview clips. Full tracks are NOT available and we never
  try to get them.
* Audius public API (no key needed): full-length tracks that artists chose to
  make streamable through the API. Gated / premium tracks are skipped.
* Jamendo API (optional, free client id): full-length tracks that artists have
  released under Creative Commons licences for streaming. The client id is read
  from the JAMENDO_CLIENT_ID environment variable or from the app settings
  (stored on the device). It is never committed to GitHub.

Nothing here bypasses subscriptions, DRM or access restrictions.
"""
import logging
import time

import requests

log = logging.getLogger(__name__)

DEEZER = "https://api.deezer.com"
JAMENDO = "https://api.jamendo.com/v3.0"
AUDIUS = "https://api.audius.co/v1"
APP_NAME = "LT-Music"
TIMEOUT = 10
CACHE_TTL = 300  # seconds
HEADERS = {"User-Agent": "LT-Music/1.0 (Android; Kivy)"}


class ApiError(Exception):
    """Raised with a user-friendly message when an API call fails."""


def make_track(source, track_id, title, artist, album="", artwork="",
               url="", duration=0, preview=False, page=""):
    """Normalised track dictionary used everywhere in the app."""
    return {
        "uid": "%s:%s" % (source, track_id),
        "source": source,
        "title": title or "Unknown title",
        "artist": artist or "Unknown artist",
        "album": album or "",
        "artwork": artwork or "",
        "url": url or "",
        "duration": int(duration or 0),
        "preview": bool(preview),
        "page": page or "",
    }


class ApiService:
    def __init__(self, settings=None):
        self.settings = settings
        self._cache = {}

    # ------------------------------------------------------------------ http
    def _jamendo_id(self):
        import os
        cid = os.environ.get("JAMENDO_CLIENT_ID", "")
        if not cid and self.settings is not None:
            cid = self.settings.get("jamendo_client_id", "")
        return (cid or "").strip()

    def has_jamendo(self):
        return bool(self._jamendo_id())

    def _get(self, url, params=None):
        key = (url, tuple(sorted((params or {}).items())))
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < CACHE_TTL:
            return hit[1]
        try:
            resp = requests.get(url, params=params, headers=HEADERS,
                                timeout=TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.ConnectionError:
            raise ApiError("No internet connection. Switch to offline mode "
                           "or try again.")
        except requests.exceptions.Timeout:
            raise ApiError("The music service took too long to answer.")
        except requests.exceptions.HTTPError as exc:
            raise ApiError("Music service error (%s)." %
                           exc.response.status_code)
        except ValueError:
            raise ApiError("The music service sent an unreadable answer.")
        except requests.exceptions.RequestException as exc:
            raise ApiError("Network problem: %s" % exc)
        if isinstance(data, dict) and data.get("error"):
            err = data["error"]
            msg = err.get("message") if isinstance(err, dict) else str(err)
            raise ApiError("Music service says: %s" % msg)
        self._cache[key] = (time.time(), data)
        return data

    # ---------------------------------------------------------------- deezer
    @staticmethod
    def _deezer_track(item):
        artist = (item.get("artist") or {}).get("name", "")
        album = item.get("album") or {}
        art = (album.get("cover_big") or album.get("cover_medium")
               or album.get("cover") or "")
        return make_track(
            "deezer", item.get("id"), item.get("title"), artist,
            album.get("title", ""), art, item.get("preview", ""),
            item.get("duration", 0), preview=True, page=item.get("link", ""))

    def search_tracks(self, query, limit=25):
        """Search songs worldwide. Returns a list of normalised tracks."""
        query = (query or "").strip()
        if not query:
            return []
        data = self._get(DEEZER + "/search", {"q": query, "limit": limit})
        tracks = [self._deezer_track(i) for i in data.get("data", [])]
        return [t for t in tracks if t["url"]]

    def search_artists(self, query, limit=10):
        query = (query or "").strip()
        if not query:
            return []
        data = self._get(DEEZER + "/search/artist",
                         {"q": query, "limit": limit})
        return [{"id": a.get("id"), "name": a.get("name", ""),
                 "picture": a.get("picture_medium", ""),
                 "fans": a.get("nb_fan", 0)} for a in data.get("data", [])]

    def artist_top_tracks(self, artist_id, limit=25):
        data = self._get("%s/artist/%s/top" % (DEEZER, artist_id),
                         {"limit": limit})
        tracks = [self._deezer_track(i) for i in data.get("data", [])]
        return [t for t in tracks if t["url"]]

    def chart_tracks(self, limit=20):
        data = self._get(DEEZER + "/chart/0/tracks", {"limit": limit})
        tracks = [self._deezer_track(i) for i in data.get("data", [])]
        return [t for t in tracks if t["url"]]

    def chart_playlists(self, limit=10):
        data = self._get(DEEZER + "/chart/0/playlists", {"limit": limit})
        return [{"id": p.get("id"), "title": p.get("title", ""),
                 "picture": p.get("picture_big") or p.get("picture_medium", ""),
                 "tracks": p.get("nb_tracks", 0)} for p in data.get("data", [])]

    def chart_albums(self, limit=10):
        data = self._get(DEEZER + "/chart/0/albums", {"limit": limit})
        return [{"id": a.get("id"), "title": a.get("title", ""),
                 "artist": (a.get("artist") or {}).get("name", ""),
                 "cover": a.get("cover_big") or a.get("cover_medium", "")}
                for a in data.get("data", [])]

    def playlist_tracks(self, playlist_id, limit=25):
        data = self._get("%s/playlist/%s/tracks" % (DEEZER, playlist_id),
                         {"limit": limit})
        tracks = [self._deezer_track(i) for i in data.get("data", [])]
        return [t for t in tracks if t["url"]]

    def album_tracks(self, album_id):
        album = self._get("%s/album/%s" % (DEEZER, album_id))
        cover = album.get("cover_big", "")
        artist = (album.get("artist") or {}).get("name", "")
        out = []
        for item in (album.get("tracks") or {}).get("data", []):
            if not item.get("preview"):
                continue
            out.append(make_track(
                "deezer", item.get("id"), item.get("title"),
                (item.get("artist") or {}).get("name", artist),
                album.get("title", ""), cover, item["preview"],
                item.get("duration", 0), preview=True,
                page=item.get("link", "")))
        return out

    # --------------------------------------------------------------- audius
    @staticmethod
    def _audius_track(item):
        """Return a track dict for a freely streamable Audius track, else None."""
        if not item.get("is_streamable") or item.get("id") is None:
            return None
        access = item.get("access")
        if isinstance(access, dict) and not access.get("stream", True):
            return None
        if item.get("stream_conditions") or item.get("is_stream_gated"):
            return None
        art = item.get("artwork") or {}
        artwork = art.get("480x480") or art.get("1000x1000") or art.get("150x150") or ""
        user = item.get("user") or {}
        permalink = item.get("permalink") or ""
        return make_track(
            "audius", item["id"], item.get("title"), user.get("name"),
            "", artwork,
            "%s/tracks/%s/stream?app_name=%s" % (AUDIUS, item["id"], APP_NAME),
            item.get("duration", 0), preview=False,
            page=("https://audius.co" + permalink) if permalink else "")

    def search_audius(self, query, limit=25):
        """Full-length tracks from Audius (no key needed)."""
        query = (query or "").strip()
        if not query:
            return []
        data = self._get(AUDIUS + "/tracks/search",
                         {"query": query, "app_name": APP_NAME})
        tracks = [self._audius_track(i) for i in data.get("data", [])]
        return [t for t in tracks if t][:limit]

    def trending_audius(self, limit=15):
        data = self._get(AUDIUS + "/tracks/trending",
                         {"time": "week", "app_name": APP_NAME})
        tracks = [self._audius_track(i) for i in data.get("data", [])]
        return [t for t in tracks if t][:limit]

    # --------------------------------------------------------------- jamendo
    def search_jamendo(self, query, limit=25):
        """Full-length Creative Commons tracks (needs a free client id)."""
        cid = self._jamendo_id()
        if not cid:
            return []
        params = {"client_id": cid, "format": "json", "limit": limit,
                  "audioformat": "mp32", "include": "musicinfo"}
        if query:
            params["search"] = query
        else:
            params["order"] = "popularity_week"
        data = self._get(JAMENDO + "/tracks/", params)
        out = []
        for item in data.get("results", []):
            if not item.get("audio"):
                continue
            out.append(make_track(
                "jamendo", item.get("id"), item.get("name"),
                item.get("artist_name"), item.get("album_name"),
                item.get("image") or item.get("album_image", ""),
                item["audio"], item.get("duration", 0), preview=False,
                page=item.get("shareurl", "")))
        return out

    def search_all(self, query, limit=25):
        """Audius + Jamendo (full songs) then Deezer (30s previews).

        Returns (tracks, warnings). Raises ApiError only when nothing at all
        could be loaded.
        """
        tracks, warnings = [], []
        for name, fn in (("Audius", self.search_audius),
                         ("Jamendo", self.search_jamendo)):
            try:
                tracks.extend(fn(query, limit))
            except ApiError as exc:
                warnings.append("%s: %s" % (name, exc))
        try:
            tracks.extend(self.search_tracks(query, limit))
        except ApiError as exc:
            if not tracks:
                raise
            warnings.append("Deezer: %s" % exc)
        return tracks, warnings
