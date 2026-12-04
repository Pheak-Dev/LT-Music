"""Home: welcome, search shortcut, recents, playlists, picks, albums."""
from kivy.metrics import dp, sp
from kivy.uix.scrollview import ScrollView
from kivymd.app import MDApp
from kivymd.uix.button import MDRaisedButton

import theme
from widgets import (MUTED, RED, BaseScreen, PosterCard, Shelf, TapCard,
                     TLabel, VList, notice, section_title)


def greeting():
    import datetime
    hour = datetime.datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


class HomeScreen(BaseScreen):
    def __init__(self, **kw):
        super().__init__(name="home", **kw)
        self.loaded_state = None   # offline flag the content was built for
        scroll = ScrollView(bar_width=0)
        self.body = VList(padding=[dp(16), dp(16), dp(16), dp(24)],
                          spacing=dp(14))
        scroll.add_widget(self.body)
        self.add_widget(scroll)
        self._build_static()

    @property
    def app(self):
        return MDApp.get_running_app()

    def _build_static(self):
        self.body.add_widget(TLabel(
            text="[color=#FF1744]LT[/color][color=#168BFF]-Music[/color]",
            markup=True, font_size=sp(30), bold=True,
            size_hint_y=None, height=dp(44)))
        self.hello = TLabel(text=greeting() + ". What are we playing?",
                            font_size=sp(15), color=MUTED,
                            size_hint_y=None, height=dp(24))
        self.body.add_widget(self.hello)

        bar = TapCard(orientation="horizontal", size_hint_y=None,
                      height=dp(52), padding=[dp(16), 0], accent="blue")
        bar.add_widget(TLabel(text="Search songs and artists worldwide",
                              color=MUTED, font_size=sp(14)))
        bar.bind(on_release=lambda *_: self.app.go("search"))
        self.body.add_widget(bar)

        self.recent_box = VList(spacing=dp(8))
        self.dynamic = VList(spacing=dp(14))
        self.body.add_widget(self.recent_box)
        self.body.add_widget(self.dynamic)

    def on_pre_enter(self, *args):
        self.refresh_recent()
        if self.loaded_state != self.app.offline:
            self.load_online()

    def refresh_recent(self):
        self.recent_box.clear_widgets()
        recent = self.app.store.data["recent"][:10]
        if not recent:
            return
        self.recent_box.add_widget(section_title("Recently played", "#168BFF"))
        shelf = Shelf()
        for i, t in enumerate(recent):
            shelf.add_card(PosterCard(
                t["artwork"], t["title"], t["artist"],
                lambda idx=i: self.app.audio.play_queue(recent, idx),
                accent="blue"))
        self.recent_box.add_widget(shelf)

    def load_online(self):
        self.dynamic.clear_widgets()
        if self.app.offline:
            self.loaded_state = True
            self.dynamic.add_widget(notice(
                "Offline mode is on. Open your Library to play local music, "
                "or turn offline mode off in Settings."))
            return
        self.dynamic.add_widget(notice("Loading music from around the world..."))
        api = self.app.api

        def work():
            try:
                trending = api.trending_audius(15)
            except Exception:  # noqa: BLE001 - optional shelf
                trending = []
            return {"trending": trending,
                    "playlists": api.chart_playlists(10),
                    "albums": api.chart_albums(10),
                    "tracks": api.chart_tracks(15)}
        self.app.run_async(work, self._show_online, self._show_error)

    def _show_error(self, exc):
        self.dynamic.clear_widgets()
        self.dynamic.add_widget(notice(str(exc), RED))
        btn = MDRaisedButton(text="Try again",
                             md_bg_color=theme.rgba(theme.NEON_RED))
        btn.bind(on_release=lambda *_: self.load_online())
        self.dynamic.add_widget(btn)

    def _show_online(self, data):
        self.loaded_state = False
        self.dynamic.clear_widgets()

        if data.get("trending"):
            self.dynamic.add_widget(section_title("Trending full songs",
                                                  "#168BFF"))
            for t in data["trending"]:
                self.dynamic.add_widget(self.app.make_row(t, data["trending"]))

        self.dynamic.add_widget(section_title("Popular playlists"))
        shelf = Shelf()
        for p in data["playlists"]:
            shelf.add_card(PosterCard(
                p["picture"], p["title"], "%s tracks" % p["tracks"],
                lambda pid=p["id"]: self._play_remote(
                    lambda: self.app.api.playlist_tracks(pid))))
        self.dynamic.add_widget(shelf)

        self.dynamic.add_widget(section_title("Featured albums", "#168BFF"))
        shelf2 = Shelf()
        for a in data["albums"]:
            shelf2.add_card(PosterCard(
                a["cover"], a["title"], a["artist"],
                lambda aid=a["id"]: self._play_remote(
                    lambda: self.app.api.album_tracks(aid)), accent="blue"))
        self.dynamic.add_widget(shelf2)

        self.dynamic.add_widget(section_title("Recommended for you"))
        for t in data["tracks"]:
            self.dynamic.add_widget(self.app.make_row(t, data["tracks"]))

    def _play_remote(self, fetch):
        self.app.toast("Loading...")
        self.app.run_async(fetch, self._start_queue,
                           lambda exc: self.app.toast(str(exc)))

    def _start_queue(self, tracks):
        if tracks:
            self.app.audio.play_queue(tracks, 0)
            self.app.go("player")
        else:
            self.app.toast("No playable tracks found.")
