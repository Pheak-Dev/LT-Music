"""Full-screen music player."""
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.slider import Slider
from kivymd.app import MDApp

from widgets import (BLUE, MUTED, RED, WHITE, Art, BaseScreen, EqBars,
                     GlassBox, TLabel, fmt_time, icon_button)


class ReleaseSlider(Slider):
    """Slider that calls on_release_value(value) when the finger lifts."""
    dragging = BooleanProperty(False)

    def __init__(self, on_release_value=None, **kw):
        kw.setdefault("cursor_size", (dp(22), dp(22)))
        kw.setdefault("value_track", True)
        kw.setdefault("value_track_color", RED)
        kw.setdefault("value_track_width", dp(3))
        kw.setdefault("padding", dp(12))
        super().__init__(**kw)
        self.on_release_value = on_release_value

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self.dragging = True
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self and self.dragging:
            self.dragging = False
            if self.on_release_value:
                self.on_release_value(self.value)
        return super().on_touch_up(touch)


class PlayerScreen(BaseScreen):
    def __init__(self, **kw):
        super().__init__(name="player", **kw)
        self._uid = None
        root = BoxLayout(orientation="vertical", padding=[dp(20), dp(12)],
                         spacing=dp(8))

        top = BoxLayout(orientation="horizontal", size_hint_y=None,
                        height=dp(44))
        back = icon_button("chevron-down", WHITE, "30sp",
                           size_hint=(None, None), size=(dp(44), dp(44)))
        back.bind(on_release=lambda *_: self.app.back())
        top.add_widget(back)
        top.add_widget(TLabel(text="NOW PLAYING", halign="center",
                              color=BLUE, font_size=sp(13), bold=True))
        self.more = icon_button("playlist-plus", WHITE, "26sp",
                                size_hint=(None, None), size=(dp(44), dp(44)))
        self.more.bind(on_release=lambda *_: self._add_to_playlist())
        top.add_widget(self.more)
        root.add_widget(top)

        frame = GlassBox(orientation="vertical", padding=dp(6), accent="red",
                         radius=dp(22), size_hint=(1, 1))
        self.art = Art(source="")
        frame.add_widget(self.art)
        root.add_widget(frame)

        self.title = TLabel(text="Nothing playing", font_size=sp(22),
                            bold=True, size_hint_y=None, height=dp(34))
        self.artist = TLabel(text="Pick a song from Home, Search or Library",
                             font_size=sp(14), color=MUTED,
                             size_hint_y=None, height=dp(24))
        self.status = TLabel(text="", font_size=sp(12), color=RED,
                             size_hint_y=None, height=dp(20))
        root.add_widget(self.title)
        root.add_widget(self.artist)
        root.add_widget(self.status)
        self.eq = EqBars(size_hint_y=None, height=dp(40))
        root.add_widget(self.eq)

        self.seek = ReleaseSlider(min=0, max=1, value=0,
                                  on_release_value=self._seek,
                                  size_hint_y=None, height=dp(36))
        root.add_widget(self.seek)
        times = BoxLayout(orientation="horizontal", size_hint_y=None,
                          height=dp(18))
        self.t_pos = TLabel(text="0:00", font_size=sp(12), color=MUTED)
        self.t_len = TLabel(text="0:00", font_size=sp(12), color=MUTED,
                            halign="right")
        times.add_widget(self.t_pos)
        times.add_widget(self.t_len)
        root.add_widget(times)

        ctl = BoxLayout(orientation="horizontal", size_hint_y=None,
                        height=dp(76), spacing=dp(4))

        def big(icon, color, font, box):
            return icon_button(icon, color, font, size_hint=(None, None),
                               size=(dp(box), dp(box)))
        self.btn_shuffle = big("shuffle-variant", MUTED, "26sp", 46)
        self.btn_prev = big("skip-previous", WHITE, "36sp", 54)
        self.btn_play = big("play-circle", RED, "64sp", 76)
        self.btn_next = big("skip-next", WHITE, "36sp", 54)
        self.btn_repeat = big("repeat-off", MUTED, "26sp", 46)
        self.btn_shuffle.bind(on_release=lambda *_: self.app.audio.toggle_shuffle())
        self.btn_prev.bind(on_release=lambda *_: self.app.audio.previous())
        self.btn_play.bind(on_release=lambda *_: self.app.audio.toggle())
        self.btn_next.bind(on_release=lambda *_: self.app.audio.next())
        self.btn_repeat.bind(on_release=lambda *_: self.app.audio.cycle_repeat())
        for b in (self.btn_shuffle, self.btn_prev, self.btn_play,
                  self.btn_next, self.btn_repeat):
            slot = AnchorLayout(anchor_x="center", anchor_y="center")
            slot.add_widget(b)
            ctl.add_widget(slot)
        root.add_widget(ctl)

        vol = BoxLayout(orientation="horizontal", size_hint_y=None,
                        height=dp(40), spacing=dp(6))
        vol.add_widget(icon_button("volume-low", MUTED, "20sp",
                                   size_hint=(None, None),
                                   size=(dp(36), dp(36)),
                                   pos_hint={"center_y": .5}))
        self.volume = ReleaseSlider(min=0, max=1, value=0.9,
                                    value_track_color=BLUE,
                                    on_release_value=self._save_volume)
        self.volume.bind(value=lambda _w, v: self.app.audio.set_volume(v))
        vol.add_widget(self.volume)
        vol.add_widget(icon_button("volume-high", MUTED, "20sp",
                                   size_hint=(None, None),
                                   size=(dp(36), dp(36)),
                                   pos_hint={"center_y": .5}))
        self.fav = icon_button("heart-outline", RED, "26sp",
                               size_hint=(None, None), size=(dp(44), dp(44)),
                               pos_hint={"center_y": .5})
        self.fav.bind(on_release=lambda *_: self._toggle_fav())
        vol.add_widget(self.fav)
        root.add_widget(vol)
        self.add_widget(root)

    @property
    def app(self):
        return MDApp.get_running_app()

    # ------------------------------------------------------------ actions
    def _seek(self, value):
        self.app.audio.seek(value)

    def _save_volume(self, value):
        self.app.store.set("volume", round(value, 2))

    def _toggle_fav(self):
        track = self.app.audio.current
        if track is None:
            return
        state = self.app.toggle_fav(track)
        self.fav.icon = "heart" if state else "heart-outline"

    def _add_to_playlist(self):
        if self.app.audio.current is not None:
            self.app.add_to_playlist_dialog(self.app.audio.current)

    # ------------------------------------------------------------ refresh
    def on_pre_enter(self, *args):
        self.volume.value = self.app.audio.backend.volume
        self._uid = None
        self.refresh()

    def on_leave(self, *args):
        self.eq.playing = False

    def refresh(self):
        if self.manager is None or self.manager.current != "player":
            return
        audio = self.app.audio
        track = audio.current
        if track is None:
            return
        if track["uid"] != self._uid:
            self._uid = track["uid"]
            self.art.source = track.get("artwork", "")
            self.title.text = track["title"]
            self.artist.text = track["artist"]
            self.fav.icon = ("heart" if self.app.store.is_favorite(track["uid"])
                             else "heart-outline")
        if audio.loading:
            self.status.text = "Loading..."
        elif audio.error:
            self.status.text = audio.error
        elif track.get("preview"):
            self.status.text = "30-second licensed preview"
        else:
            self.status.text = ""
        pos, dur = audio.position(), audio.duration()
        if not self.seek.dragging:
            self.seek.max = max(dur, 1)
            self.seek.value = min(pos, self.seek.max)
        self.t_pos.text = fmt_time(pos)
        self.t_len.text = fmt_time(dur)
        self.eq.playing = audio.is_playing()
        self.btn_play.icon = ("pause-circle" if audio.is_playing()
                              else "play-circle")
        self.btn_shuffle.text_color = RED if audio.shuffle else MUTED
        self.btn_repeat.icon = {"off": "repeat-off", "all": "repeat",
                                "one": "repeat-once"}[audio.repeat]
        self.btn_repeat.text_color = MUTED if audio.repeat == "off" else RED
