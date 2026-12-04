"""Search: worldwide (Deezer + optional Jamendo) and local songs."""
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.clock import Clock

from widgets import (MUTED, RED, WHITE, BaseScreen, Chip, GlassBox, PosterCard,
                     Shelf, TLabel, VList, icon_button, notice, section_title)
from kivymd.app import MDApp


class SearchScreen(BaseScreen):
    def __init__(self, **kw):
        super().__init__(name="search", **kw)
        self.mode = "web"
        self._token = 0
        root = BoxLayout(orientation="vertical", padding=[dp(16), dp(16)],
                         spacing=dp(12))

        root.add_widget(TLabel(text="Search", font_size=sp(26), bold=True,
                               size_hint_y=None, height=dp(40)))

        bar = GlassBox(orientation="horizontal", size_hint_y=None,
                       height=dp(52), padding=[dp(14), 0, dp(4), 0],
                       accent="blue")
        self.input = TextInput(
            multiline=False, hint_text="Song, artist or album",
            background_color=(0, 0, 0, 0), foreground_color=WHITE,
            hint_text_color=MUTED, cursor_color=RED, font_size=sp(16),
            padding=[0, dp(15), 0, 0], write_tab=False)
        self.input.bind(on_text_validate=lambda *_: self.run_search())
        go = icon_button("magnify", WHITE, "26sp", size_hint=(None, None),
                         size=(dp(44), dp(44)), pos_hint={"center_y": .5})
        go.bind(on_release=lambda *_: self.run_search())
        bar.add_widget(self.input)
        bar.add_widget(go)
        root.add_widget(bar)

        chips = BoxLayout(orientation="horizontal", size_hint_y=None,
                          height=dp(38), spacing=dp(8))
        self.chip_web = Chip("Worldwide")
        self.chip_local = Chip("My music")
        self.chip_web.bind(on_release=lambda *_: self.set_mode("web"))
        self.chip_local.bind(on_release=lambda *_: self.set_mode("local"))
        chips.add_widget(self.chip_web)
        chips.add_widget(self.chip_local)
        chips.add_widget(BoxLayout())
        root.add_widget(chips)

        scroll = ScrollView(bar_width=0)
        self.results = VList(padding=[0, 0, 0, dp(16)])
        scroll.add_widget(self.results)
        root.add_widget(scroll)
        self.add_widget(root)
        self.set_mode("web", search=False)
        self._hint()

    @property
    def app(self):
        return MDApp.get_running_app()

    def _hint(self):
        self.results.clear_widgets()
        self.results.add_widget(notice(
            "Search the world's catalogue by song, artist or album. "
            "FULL results are complete songs from Audius (and Jamendo if you "
            "add a client ID in Settings). Results marked 30s are licensed "
            "previews from Deezer."))

    def set_mode(self, mode, search=True):
        self.mode = mode
        self.chip_web.active = mode == "web"
        self.chip_local.active = mode == "local"
        if search and self.input.text.strip():
            self.run_search()

    def on_pre_enter(self, *args):
        Clock.schedule_once(lambda dt: setattr(self.input, "focus", False), 0)

    def run_search(self):
        query = self.input.text.strip()
        if not query:
            self._hint()
            return
        self.input.focus = False
        self._token += 1
        token = self._token
        self.results.clear_widgets()

        if self.mode == "local":
            self._show_tracks(self.app.music.search_local(query), [], token,
                              empty="No songs on this device match that.")
            return
        if self.app.offline:
            self.results.add_widget(notice(
                "Offline mode is on, so worldwide search is paused. "
                "Showing songs from this device.", RED))
            self._show_tracks(self.app.music.search_local(query), [], token,
                              empty="No local songs match that.", keep=True)
            return

        self.results.add_widget(notice("Searching..."))
        api = self.app.api

        def work():
            tracks, warnings = api.search_all(query, 25)
            try:
                artists = api.search_artists(query, 8)
            except Exception:  # noqa: BLE001 - artists are a bonus
                artists = []
            return tracks, warnings, artists

        def ok(result):
            tracks, warnings, artists = result
            if token != self._token:
                return
            self.results.clear_widgets()
            for w in warnings:
                self.results.add_widget(notice(w, RED))
            if artists:
                self.results.add_widget(section_title("Artists", "#168BFF"))
                shelf = Shelf()
                for a in artists:
                    shelf.add_card(PosterCard(
                        a["picture"], a["name"], "%s fans" % format(
                            a["fans"], ","),
                        lambda aid=a["id"], name=a["name"]:
                        self._open_artist(aid, name), accent="blue"))
                self.results.add_widget(shelf)
            self._show_tracks(tracks, warnings, token,
                              empty="No songs found. Try another spelling.",
                              keep=True)

        def fail(exc):
            if token != self._token:
                return
            self.results.clear_widgets()
            self.results.add_widget(notice(str(exc), RED))
            self.results.add_widget(notice(
                "Check your connection and search again, or use My music."))

        self.app.run_async(work, ok, fail)

    def _show_tracks(self, tracks, warnings, token, empty="", keep=False):
        if token != self._token:
            return
        if not keep:
            self.results.clear_widgets()
        if not tracks:
            self.results.add_widget(notice(empty))
            return
        self.results.add_widget(section_title("Songs"))
        for t in tracks:
            self.results.add_widget(self.app.make_row(t, tracks))

    def _open_artist(self, artist_id, name):
        self._token += 1
        token = self._token
        self.results.clear_widgets()
        self.results.add_widget(notice("Loading top songs by %s..." % name))
        api = self.app.api

        def ok(tracks):
            if token != self._token:
                return
            self.results.clear_widgets()
            self.results.add_widget(section_title(name, "#168BFF"))
            for t in tracks:
                self.results.add_widget(self.app.make_row(t, tracks))
            if not tracks:
                self.results.add_widget(notice("No playable songs found."))

        def fail(exc):
            if token == self._token:
                self.results.clear_widgets()
                self.results.add_widget(notice(str(exc), RED))

        self.app.run_async(lambda: api.artist_top_tracks(artist_id), ok, fail)
