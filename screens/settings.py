"""Settings, app information and About."""
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivymd.app import MDApp
from kivymd.uix.button import MDRaisedButton

import theme
from widgets import (MUTED, RED, WHITE, BaseScreen, Chip, GlassBox, TLabel,
                     VList, WrapLabel, section_title)

APP_VERSION = "1.0.0"


class SettingsScreen(BaseScreen):
    def __init__(self, **kw):
        super().__init__(name="settings", **kw)
        scroll = ScrollView(bar_width=0)
        self.body = VList(padding=[dp(16), dp(16), dp(16), dp(28)],
                          spacing=dp(12))
        scroll.add_widget(self.body)
        self.add_widget(scroll)
        self._built = False

    @property
    def app(self):
        return MDApp.get_running_app()

    def on_pre_enter(self, *args):
        self.body.clear_widgets()
        self._build()

    # ------------------------------------------------------------ helpers
    def _card(self, accent="blue"):
        box = GlassBox(orientation="vertical", size_hint_y=None,
                       padding=dp(14), spacing=dp(8), accent=accent)
        box.bind(minimum_height=box.setter("height"))
        return box

    def _toggle_row(self, label, hint, value, on_change):
        row = BoxLayout(orientation="horizontal", size_hint_y=None,
                        height=dp(52), spacing=dp(8))
        col = BoxLayout(orientation="vertical")
        col.add_widget(TLabel(text=label, font_size=sp(15)))
        col.add_widget(TLabel(text=hint, font_size=sp(11), color=MUTED))
        row.add_widget(col)
        chip = Chip("On ")
        chip.pos_hint = {"center_y": .5}

        def paint():
            chip.label.text = "On" if chip.active else "Off"

        def tap(*_):
            chip.active = not chip.active
            paint()
            on_change(chip.active)
        chip.active = bool(value)
        paint()
        chip.bind(on_release=tap)
        row.add_widget(chip)
        return row

    # -------------------------------------------------------------- build
    def _build(self):
        store = self.app.store
        b = self.body
        b.add_widget(TLabel(text="Settings", font_size=sp(26), bold=True,
                            size_hint_y=None, height=dp(40)))

        # Theme --------------------------------------------------------
        b.add_widget(section_title("Theme"))
        card = self._card("red")
        card.add_widget(TLabel(text="Red + blue neon", font_size=sp(15),
                               bold=True, size_hint_y=None, height=dp(24)))
        swatches = BoxLayout(orientation="horizontal", size_hint_y=None,
                             height=dp(26), spacing=dp(8))
        for hex_color, name in ((theme.BG, "Black"), (theme.NEON_RED, "Red"),
                                (theme.ELECTRIC_BLUE, "Blue"),
                                (theme.BG_DARK_BLUE, "Navy")):
            chip = TLabel(text="[b]%s[/b]  %s" % (name, hex_color),
                          markup=True, font_size=sp(11), color=MUTED)
            swatches.add_widget(chip)
        card.add_widget(swatches)
        card.add_widget(WrapLabel(
            text="Dark mode is always on. The neon design is built for a "
                 "black background.", font_size=sp(12)))
        b.add_widget(card)

        # Online ---------------------------------------------------------
        b.add_widget(section_title("Online music", "#168BFF"))
        card = self._card("blue")
        card.add_widget(self._toggle_row(
            "Offline mode", "Pause all online features",
            self.app.offline, self._set_offline))
        card.add_widget(WrapLabel(
            text="Worldwide search finds full songs on Audius and 30-second "
                 "previews on Deezer. For more full-length free music, paste "
                 "a Jamendo client ID below (developer.jamendo.com). It is "
                 "saved only on this phone.",
            font_size=sp(12)))
        self.jam = TextInput(
            multiline=False, text=store.get("jamendo_client_id", ""),
            hint_text="Jamendo client ID (optional)", password=False,
            size_hint_y=None, height=dp(44),
            background_color=(1, 1, 1, 0.08), foreground_color=WHITE,
            hint_text_color=MUTED, cursor_color=RED, padding=[dp(10), dp(12)])
        card.add_widget(self.jam)
        save = MDRaisedButton(text="Save client ID",
                              md_bg_color=theme.rgba(theme.ELECTRIC_BLUE))
        save.bind(on_release=lambda *_: self._save_jamendo())
        card.add_widget(save)
        b.add_widget(card)

        # Audio ----------------------------------------------------------
        b.add_widget(section_title("Audio"))
        card = self._card("red")
        card.add_widget(TLabel(text="Default volume", font_size=sp(15),
                               size_hint_y=None, height=dp(24)))
        from screens.player import ReleaseSlider
        vol = ReleaseSlider(min=0, max=1, value=store.get("volume", 0.9),
                            value_track_color=RED, size_hint_y=None,
                            height=dp(36),
                            on_release_value=lambda v: self._set_volume(v))
        card.add_widget(vol)
        card.add_widget(WrapLabel(
            text="Playback keeps the phone awake for audio so music can "
                 "continue with the screen off. Equalizer controls are not "
                 "included in this version.", font_size=sp(12)))
        b.add_widget(card)

        # Library --------------------------------------------------------
        b.add_widget(section_title("Library", "#168BFF"))
        card = self._card("blue")
        n = len(self.app.music.songs)
        card.add_widget(TLabel(text="%d songs on this device" % n,
                               font_size=sp(14), size_hint_y=None,
                               height=dp(24)))
        scan = MDRaisedButton(text="Rescan music",
                              md_bg_color=theme.rgba(theme.NEON_RED))
        scan.bind(on_release=lambda *_: self._rescan())
        card.add_widget(scan)
        b.add_widget(card)

        # About ----------------------------------------------------------
        b.add_widget(section_title("About LT-Music"))
        card = self._card("red")
        card.add_widget(TLabel(
            text="[color=#FF1744]LT[/color][color=#168BFF]-Music[/color]  "
                 "v%s" % APP_VERSION, markup=True, font_size=sp(18),
            bold=True, size_hint_y=None, height=dp(28)))
        card.add_widget(WrapLabel(
            text="A futuristic music player with a local library and "
                 "worldwide online search.\n\n"
                 "Full songs: Audius (artist-shared) and Jamendo (Creative "
                 "Commons). Catalogue data and previews: Deezer. "
                 "LT-Music only plays what "
                 "these services make available and never bypasses "
                 "subscriptions, DRM or access limits.\n\n"
                 "Built with Python, Kivy and KivyMD.", font_size=sp(13)))
        b.add_widget(card)

    # ------------------------------------------------------------ actions
    def _rescan(self):
        self.app.go("library")
        self.app.sm.get_screen("library").scan()

    def _set_offline(self, value):
        self.app.offline = value
        self.app.toast("Offline mode on" if value else "Back online")

    def _save_jamendo(self):
        self.app.store.set("jamendo_client_id", self.jam.text.strip())
        self.app.toast("Saved")

    def _set_volume(self, value):
        self.app.store.set("volume", round(value, 2))
        self.app.audio.set_volume(value)
