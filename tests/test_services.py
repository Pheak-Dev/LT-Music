"""Logic tests for the non-UI services. Run: python -m unittest discover -s tests

Kivy is stubbed when it is not installed, so these also run on a bare Python.
"""
import os
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    import kivy  # noqa: F401
except ImportError:
    kivy_mod = types.ModuleType("kivy")
    clock_mod = types.ModuleType("kivy.clock")
    utils_mod = types.ModuleType("kivy.utils")

    class _Ev:
        def cancel(self):
            pass

    class _Clock:
        @staticmethod
        def schedule_interval(fn, dt):
            return _Ev()

        @staticmethod
        def schedule_once(fn, dt=0):
            fn(0)
            return _Ev()

    clock_mod.Clock = _Clock
    utils_mod.platform = "linux"
    kivy_mod.clock, kivy_mod.utils = clock_mod, utils_mod
    sys.modules.update({"kivy": kivy_mod, "kivy.clock": clock_mod,
                        "kivy.utils": utils_mod})

import requests  # noqa: E402

from services import api_service  # noqa: E402
from services.api_service import ApiError, ApiService  # noqa: E402
from services import audio_service  # noqa: E402
from services.audio_service import AudioService  # noqa: E402
from services.music_service import MusicService, Store  # noqa: E402


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            err = requests.exceptions.HTTPError("boom")
            err.response = self
            raise err

    def json(self):
        return self.payload


DEEZER_SEARCH = {"data": [
    {"id": 1, "title": "Song A", "duration": 200, "preview": "https://p/1.mp3",
     "link": "https://deezer/1", "artist": {"name": "Artist A"},
     "album": {"title": "Album A", "cover_big": "https://img/a.jpg"}},
    {"id": 2, "title": "No preview", "preview": "",
     "artist": {"name": "Artist B"}, "album": {}},
]}
JAMENDO = {"results": [
    {"id": "9", "name": "Free Song", "artist_name": "Indie", "album_name": "EP",
     "image": "https://img/j.jpg", "audio": "https://j/9.mp3", "duration": 180,
     "shareurl": "https://jamendo/9"}]}


AUDIUS = {"data": [
    {"id": "D7KyD", "title": "Free Track", "duration": 210,
     "is_streamable": True, "permalink": "/artistau/free-track",
     "artwork": {"480x480": "https://img/au.jpg"}, "user": {"name": "Artist Au"}},
    {"id": "gated", "title": "Premium", "is_streamable": True,
     "access": {"stream": False}, "user": {"name": "X"}},
    {"id": "gated2", "title": "Gated", "is_streamable": True,
     "stream_conditions": {"usdc_purchase": {}}, "user": {"name": "X"}},
    {"id": "off", "title": "Off", "is_streamable": False, "user": {"name": "X"}},
]}


def routed_get(url, params=None, **kw):
    if "audius" in url:
        return FakeResponse(AUDIUS)
    if "jamendo" in url:
        return FakeResponse(JAMENDO)
    return FakeResponse(DEEZER_SEARCH)


class ApiTests(unittest.TestCase):
    def setUp(self):
        os.environ.pop("JAMENDO_CLIENT_ID", None)

    def test_deezer_normalises_and_filters(self):
        with mock.patch.object(api_service.requests, "get",
                               return_value=FakeResponse(DEEZER_SEARCH)):
            tracks = ApiService().search_tracks("song")
        self.assertEqual(len(tracks), 1)
        t = tracks[0]
        self.assertEqual((t["uid"], t["title"], t["artist"], t["album"]),
                         ("deezer:1", "Song A", "Artist A", "Album A"))
        self.assertTrue(t["preview"])
        self.assertEqual(t["artwork"], "https://img/a.jpg")

    def test_empty_query_makes_no_request(self):
        with mock.patch.object(api_service.requests, "get") as get:
            self.assertEqual(ApiService().search_tracks("   "), [])
            get.assert_not_called()

    def test_cache_avoids_second_request(self):
        with mock.patch.object(api_service.requests, "get",
                               return_value=FakeResponse(DEEZER_SEARCH)) as get:
            svc = ApiService()
            svc.search_tracks("song")
            svc.search_tracks("song")
            self.assertEqual(get.call_count, 1)

    def test_network_errors_become_friendly(self):
        cases = [
            (requests.exceptions.ConnectionError(), "internet"),
            (requests.exceptions.Timeout(), "too long"),
        ]
        for exc, word in cases:
            with mock.patch.object(api_service.requests, "get", side_effect=exc):
                with self.assertRaises(ApiError) as ctx:
                    ApiService().search_tracks("x")
                self.assertIn(word, str(ctx.exception))

    def test_http_error_and_api_error_payload(self):
        with mock.patch.object(api_service.requests, "get",
                               return_value=FakeResponse({}, 503)):
            with self.assertRaises(ApiError) as ctx:
                ApiService().search_tracks("x")
            self.assertIn("503", str(ctx.exception))
        payload = {"error": {"message": "Quota limit exceeded"}}
        with mock.patch.object(api_service.requests, "get",
                               return_value=FakeResponse(payload)):
            with self.assertRaises(ApiError) as ctx:
                ApiService().search_tracks("y")
            self.assertIn("Quota", str(ctx.exception))

    def test_jamendo_needs_client_id_and_is_merged(self):
        svc = ApiService()
        self.assertFalse(svc.has_jamendo())
        self.assertEqual(svc.search_jamendo("x"), [])
        os.environ["JAMENDO_CLIENT_ID"] = "abc123"
        self.addCleanup(os.environ.pop, "JAMENDO_CLIENT_ID", None)

        with mock.patch.object(api_service.requests, "get", side_effect=routed_get):
            tracks, warnings = ApiService().search_all("song")
        self.assertEqual([t["source"] for t in tracks],
                         ["audius", "jamendo", "deezer"])
        self.assertFalse(tracks[0]["preview"])
        self.assertEqual(warnings, [])

    def test_audius_keeps_only_free_streamable_tracks(self):
        with mock.patch.object(api_service.requests, "get", side_effect=routed_get):
            tracks = ApiService().search_audius("free")
        self.assertEqual(len(tracks), 1)
        t = tracks[0]
        self.assertEqual((t["uid"], t["title"], t["artist"]),
                         ("audius:D7KyD", "Free Track", "Artist Au"))
        self.assertTrue(t["url"].endswith("/tracks/D7KyD/stream?app_name=LT-Music"))
        self.assertFalse(t["preview"])
        self.assertEqual(t["page"], "https://audius.co/artistau/free-track")
        self.assertEqual(t["artwork"], "https://img/au.jpg")

    def test_search_all_lists_full_songs_before_previews(self):
        with mock.patch.object(api_service.requests, "get", side_effect=routed_get):
            tracks, warnings = ApiService().search_all("song")
        self.assertEqual([t["source"] for t in tracks], ["audius", "deezer"])
        self.assertEqual(warnings, [])

    def test_audius_trending_and_failure_is_a_warning(self):
        with mock.patch.object(api_service.requests, "get", side_effect=routed_get):
            self.assertEqual(len(ApiService().trending_audius()), 1)

        def flaky(url, params=None, **kw):
            if "audius" in url:
                raise requests.exceptions.Timeout()
            return FakeResponse(DEEZER_SEARCH)
        with mock.patch.object(api_service.requests, "get", side_effect=flaky):
            tracks, warnings = ApiService().search_all("song")
        self.assertEqual(len(tracks), 1)
        self.assertTrue(warnings[0].startswith("Audius"))

    def test_jamendo_failure_is_a_warning_when_deezer_works(self):
        os.environ["JAMENDO_CLIENT_ID"] = "abc123"
        self.addCleanup(os.environ.pop, "JAMENDO_CLIENT_ID", None)

        def fake_get(url, params=None, **kw):
            if "jamendo" in url:
                raise requests.exceptions.Timeout()
            return routed_get(url, params)
        with mock.patch.object(api_service.requests, "get", side_effect=fake_get):
            tracks, warnings = ApiService().search_all("song")
        self.assertEqual([t["source"] for t in tracks], ["audius", "deezer"])
        self.assertEqual(len(warnings), 1)


def track(n, source="local"):
    return api_service.make_track(source, n, "T%s" % n, "A", "Al",
                                  url="/x/%s.mp3" % n)


class StoreTests(unittest.TestCase):
    def test_favorites_playlists_recents_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Store(tmp)
            self.assertTrue(s.toggle_favorite(track(1)))
            self.assertTrue(s.is_favorite("local:1"))
            self.assertFalse(s.toggle_favorite(track(1)))
            self.assertTrue(s.create_playlist("Gym"))
            self.assertFalse(s.create_playlist("  "))
            self.assertTrue(s.add_to_playlist("Gym", track(2)))
            self.assertFalse(s.add_to_playlist("Gym", track(2)))
            for i in range(40):
                s.add_recent(track(i))
            s.add_recent(track(5))
            s.set("offline", True)
            again = Store(tmp)
            self.assertEqual(len(again.data["recent"]), 30)
            self.assertEqual(again.data["recent"][0]["uid"], "local:5")
            self.assertEqual(len(again.data["playlists"]["Gym"]), 1)
            self.assertTrue(again.get("offline"))
            again.remove_from_playlist("Gym", "local:2")
            again.delete_playlist("Gym")
            self.assertNotIn("Gym", again.data["playlists"])

    def test_corrupt_file_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "ltmusic.json"), "w") as fh:
                fh.write("{not json")
            self.assertEqual(Store(tmp).data["favorites"], [])


class MusicServiceTests(unittest.TestCase):
    def test_scan_albums_artists_search(self):
        with tempfile.TemporaryDirectory() as lib, \
                tempfile.TemporaryDirectory() as data:
            for name in ("Daft Punk - Around.mp3", "Plain Song.flac", "notes.txt"):
                open(os.path.join(lib, name), "wb").close()
            svc = MusicService(Store(data))
            done = threading.Event()
            svc.scan(extra_dirs=[lib], on_done=lambda s: done.set())
            self.assertTrue(done.wait(10))
            titles = sorted(t["title"] for t in svc.songs
                            if t["url"].startswith(lib))
            self.assertEqual(titles, ["Around", "Plain Song"])
            self.assertTrue(any(a["artist"] == "Daft Punk" for a in svc.artists()))
            self.assertEqual(len(svc.search_local("around")), 1)
            self.assertEqual(svc.search_local(""), [])
            self.assertTrue(svc.albums())
            reloaded = MusicService(Store(data)).load_cached()
            self.assertEqual(len(reloaded), len(svc.songs))


class FakeBackend:
    def __init__(self):
        self.loaded, self.volume = [], 1.0
        self.ready = self.paused = False
        self.playing = False
        self.pos = 0.0

    def load(self, source, ok, err):
        self.loaded.append(source)
        self.ready, self.paused, self.playing = True, False, True
        ok()

    def play(self):
        self.playing, self.paused = True, False

    def pause(self):
        self.playing, self.paused = False, True

    def stop(self):
        self.ready = self.playing = False

    def seek(self, s):
        self.pos = s

    def position(self):
        return self.pos

    def length(self):
        return 100.0

    def is_playing(self):
        return self.playing

    def set_volume(self, v):
        self.volume = v


class AudioTests(unittest.TestCase):
    def make(self, n=4):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        svc = AudioService(Store(self.tmp.name), os.path.join(self.tmp.name, "c"))
        svc.backend = FakeBackend()
        svc.play_queue([track(i) for i in range(n)], 1)
        return svc

    def test_play_next_previous_wrap(self):
        a = self.make()
        self.assertEqual(a.current["uid"], "local:1")
        a.next()
        a.next()
        self.assertEqual(a.current["uid"], "local:3")
        a.next()  # manual next wraps
        self.assertEqual(a.current["uid"], "local:0")
        a.previous()
        self.assertEqual(a.current["uid"], "local:3")
        self.assertEqual(a.store.data["recent"][0]["uid"], "local:3")

    def test_previous_restarts_after_four_seconds(self):
        a = self.make()
        a.backend.pos = 10
        a.previous()
        self.assertEqual(a.current["uid"], "local:1")
        self.assertEqual(a.backend.pos, 0)

    def test_repeat_modes_on_auto_advance(self):
        a = self.make(2)  # at index 1 (last)
        a.next(auto=True)  # repeat off: stops, stays on last
        self.assertFalse(a.backend.ready)
        a.repeat = "one"
        a.next(auto=True)
        self.assertEqual(a.current["uid"], "local:1")
        a.repeat = "all"
        a.next(auto=True)
        self.assertEqual(a.current["uid"], "local:0")
        self.assertEqual(a.cycle_repeat(), "one")

    def test_shuffle_keeps_current_first_and_plays_everything(self):
        a = self.make(8)
        a.toggle_shuffle()
        self.assertEqual(sorted(a.order), list(range(8)))
        self.assertEqual(a.order[a.pos], 1)
        seen = {a.current["uid"]}
        for _ in range(7):
            a.next()
            seen.add(a.current["uid"])
        self.assertEqual(len(seen), 8)

    def _wait(self, cond):
        import time
        for _ in range(100):
            if cond():
                return True
            time.sleep(0.02)
        return False

    def test_audius_stream_url_is_resolved_before_playing(self):
        class Resp:
            url, status_code = "https://node.example/x.mp3", 200

            def close(self):
                pass
        a = self.make()
        song = api_service.make_track(
            "audius", "abc", "Full", "Artist", url="https://api.audius.co/v1/tracks/abc/stream?app_name=LT-Music")
        with mock.patch.object(audio_service.requests, "get", return_value=Resp()):
            a.play_queue([song], 0)
            self.assertTrue(self._wait(lambda: "https://node.example/x.mp3" in a.backend.loaded))
        self.assertFalse(a.loading)

    def test_audius_http_error_is_reported(self):
        class Resp:
            url, status_code = "x", 404

            def close(self):
                pass
        a = self.make()
        song = api_service.make_track("audius", "zzz", "Gone", "A", url="https://api.audius.co/s")
        with mock.patch.object(audio_service.requests, "get", return_value=Resp()):
            a.play_queue([song], 0)
            self.assertTrue(self._wait(lambda: "404" in a.error))

    def test_toggle_volume_and_errors(self):
        a = self.make()
        a.toggle()
        self.assertFalse(a.is_playing())
        a.toggle()
        self.assertTrue(a.is_playing())
        a.set_volume(5)
        self.assertEqual(a.backend.volume, 1.0)
        a._on_error("bad file")
        self.assertIn("bad file", a.error)


if __name__ == "__main__":
    unittest.main()
