"""Library: local songs, albums, artists, favorites, recents, playlists."""
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivymd.app import MDApp
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.dialog import MDDialog

import theme
from widgets import (MUTED, RED, WHITE, BaseScreen, Chip, TapCard, TLabel,
                     VList, icon_button, notice, section_title)

TABS = ["Songs", "Albums", "Artists", "Favorites", "Recent", "Playlists"]


class LibraryScreen(BaseScreen):
    def __init__(self, **kw):
        super().__init__(name="library", **kw)
        self.tab = "Songs"
        self.sub = None            # (kind, name) when drilled into a group
        self._dialog = None
        root = BoxLayout(orientation="vertical", padding=[dp(16), dp(16)],
                         spacing=dp(10))

        head = BoxLayout(orientation="horizontal", size_hint_y=None,
                         height=dp(44))
        head.add_widget(TLabel(text="Library", font_size=sp(26), bold=True))
        self.scan_btn = icon_button("folder-search", WHITE, "26sp",
                                    size_hint=(None, None),
                                    size=(dp(44), dp(44)))
        self.scan_btn.bind(on_release=lambda *_: self.scan())
        head.add_widget(self.scan_btn)
        root.add_widget(head)

        tabs_scroll = ScrollView(size_hint_y=None, height=dp(42),
                                 do_scroll_y=False, bar_width=0)
        row = BoxLayout(orientation="horizontal", size_hint_x=None,
                        spacing=dp(8))
        row.bind(minimum_width=row.setter("width"))
        self.chips = {}
        for name in TABS:
            chip = Chip(name)
            chip.bind(on_release=lambda w, n=name: self.set_tab(n))
            self.chips[name] = chip
            row.add_widget(chip)
        tabs_scroll.add_widget(row)
        root.add_widget(tabs_scroll)

        scroll = ScrollView(bar_width=0)
        self.content = VList(padding=[0, 0, 0, dp(16)])
        scroll.add_widget(self.content)
        root.add_widget(scroll)
        self.add_widget(root)

    @property
    def app(self):
        return MDApp.get_running_app()

    def on_pre_enter(self, *args):
        self.render()

    def set_tab(self, name):
        self.tab, self.sub = name, None
        self.render()

    # ------------------------------------------------------------ scanning
    def scan(self):
        self.app.toast("Scanning music on this device...")
        self.app.request_audio_permission(self._start_scan)

    def _start_scan(self):
        self.app.music.scan(on_done=lambda songs: self.app.ui(
            lambda: self._scan_done(len(songs))))

    def _scan_done(self, count):
        self.app.toast("Found %d songs" % count)
        self.render()

    # ------------------------------------------------------------- render
    def render(self):
        for name, chip in self.chips.items():
            chip.active = name == self.tab
        self.content.clear_widgets()
        store, music = self.app.store, self.app.music
        if self.sub:
            self._render_sub()
            return
        if self.tab == "Songs":
            songs = music.songs or music.load_cached()
            if not songs:
                self.content.add_widget(notice(
                    "No songs yet. Tap the folder icon to scan this device "
                    "for music. Android may ask for permission first."))
            for t in songs:
                self.content.add_widget(self.app.make_row(t, songs, "blue"))
        elif self.tab == "Albums":
            self._groups(music.albums(), "album", "artist", "Albums")
        elif self.tab == "Artists":
            self._groups(music.artists(), "artist", None, "Artists")
        elif self.tab == "Favorites":
            self._tracks(store.data["favorites"],
                         "Tap the heart on any song to keep it here.")
        elif self.tab == "Recent":
            self._tracks(store.data["recent"], "Songs you play show up here.")
        elif self.tab == "Playlists":
            self._playlists()

    def _tracks(self, tracks, empty):
        if not tracks:
            self.content.add_widget(notice(empty))
        for t in tracks:
            self.content.add_widget(self.app.make_row(t, tracks))

    def _groups(self, groups, key, sub_key, title):
        if not groups:
            self.content.add_widget(notice(
                "Scan your device first to see %s." % title.lower()))
            return
        for g in groups:
            subtitle = (g[sub_key] if sub_key else "%d songs" % len(g["tracks"]))
            card = TapCard(orientation="horizontal", size_hint_y=None,
                           height=dp(60), padding=[dp(14), 0], accent="blue")
            card.add_widget(TLabel(text="%s  [color=#8FA0C0]%s[/color]" % (
                g[key], subtitle), markup=True, font_size=sp(15)))
            card.bind(on_release=lambda *_, grp=g: self._open_group(grp, key))
            self.content.add_widget(card)

    def _open_group(self, group, key):
        self.sub = ("group", group[key], group["tracks"])
        self.render()

    def _render_sub(self):
        kind, name, tracks = self.sub
        back = Chip("< Back")
        back.bind(on_release=lambda *_: self._leave_sub())
        self.content.add_widget(back)
        self.content.add_widget(section_title(name, "#168BFF"))
        if kind == "playlist":
            tracks = self.app.store.data["playlists"].get(name, [])
        if not tracks:
            self.content.add_widget(notice("Nothing here yet."))
        for t in tracks:
            self.content.add_widget(self.app.make_row(t, tracks))
        if kind == "playlist":
            btn = MDFlatButton(text="Delete playlist",
                               theme_text_color="Custom", text_color=RED)
            btn.bind(on_release=lambda *_: self._delete_playlist(name))
            self.content.add_widget(btn)

    def _leave_sub(self):
        self.sub = None
        self.render()

    # ---------------------------------------------------------- playlists
    def _playlists(self):
        new = MDRaisedButton(text="New playlist",
                             md_bg_color=theme.rgba(theme.NEON_RED))
        new.bind(on_release=lambda *_: self.ask_new_playlist())
        self.content.add_widget(new)
        lists = self.app.store.data["playlists"]
        if not lists:
            self.content.add_widget(notice(
                "Create a playlist, then use the dots on any song to add it."))
        for name, tracks in lists.items():
            card = TapCard(orientation="horizontal", size_hint_y=None,
                           height=dp(60), padding=[dp(14), 0], accent="red")
            card.add_widget(TLabel(text="%s  [color=#8FA0C0]%d songs[/color]" %
                                   (name, len(tracks)), markup=True,
                                   font_size=sp(15)))
            card.bind(on_release=lambda *_, n=name: self._open_pl(n))
            self.content.add_widget(card)

    def _open_pl(self, name):
        self.sub = ("playlist", name, [])
        self.render()

    def _delete_playlist(self, name):
        self.app.store.delete_playlist(name)
        self.sub = None
        self.render()

    def ask_new_playlist(self, then=None):
        field = TextInput(multiline=False, hint_text="Playlist name",
                          size_hint_y=None, height=dp(44),
                          background_color=(1, 1, 1, 0.08),
                          foreground_color=WHITE, hint_text_color=MUTED,
                          cursor_color=RED, padding=[dp(10), dp(12)])

        def create(*_):
            name = field.text.strip()
            if name and self.app.store.create_playlist(name):
                self._dialog.dismiss()
                if then:
                    then(name)
                elif self.tab == "Playlists":
                    self.render()

        box = BoxLayout(orientation="vertical", size_hint_y=None,
                        height=dp(60), padding=[0, dp(8)])
        box.add_widget(field)
        self._dialog = MDDialog(
            title="New playlist", type="custom", content_cls=box,
            buttons=[MDFlatButton(text="Cancel",
                                  on_release=lambda *_: self._dialog.dismiss()),
                     MDRaisedButton(text="Create", on_release=create,
                                    md_bg_color=theme.rgba(theme.NEON_RED))])
        self._dialog.open()
