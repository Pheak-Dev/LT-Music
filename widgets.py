"""Reusable neon / glassmorphism widgets for LT-Music."""
import random

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, NumericProperty, OptionProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import AsyncImage
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivymd.uix.button import MDIconButton

import theme

RED = theme.rgba(theme.NEON_RED)
BLUE = theme.rgba(theme.ELECTRIC_BLUE)
WHITE = theme.rgba(theme.WHITE)
MUTED = theme.rgba(theme.MUTED)
BG = theme.rgba(theme.BG)
PANEL = theme.rgba(theme.BG_DARK_BLUE, 0.78)


GLOW_SCALES = (1.0, 0.82, 0.65, 0.5, 0.36, 0.24)


def fmt_time(seconds):
    seconds = int(max(0, seconds or 0))
    return "%d:%02d" % (seconds // 60, seconds % 60)


class TLabel(Label):
    """Single-line label that truncates with an ellipsis."""

    def __init__(self, **kw):
        kw.setdefault("color", WHITE)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "middle")
        kw.setdefault("shorten", True)
        kw.setdefault("shorten_from", "right")
        super().__init__(**kw)
        self.bind(size=self._fit)
        self._fit()

    def _fit(self, *args):
        self.text_size = (self.width, self.height)


class WrapLabel(Label):
    """Multi-line label whose height follows its text."""

    def __init__(self, **kw):
        kw.setdefault("color", MUTED)
        kw.setdefault("halign", "left")
        kw.setdefault("valign", "top")
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        self.bind(width=self._wrap, texture_size=self._grow)

    def _wrap(self, *args):
        self.text_size = (self.width, None)

    def _grow(self, *args):
        self.height = self.texture_size[1] + dp(4)


class GlassBox(BoxLayout):
    """Rounded translucent panel with a glowing neon outline."""
    accent = OptionProperty("red", options=["red", "blue", "none"])
    radius = NumericProperty(dp(16))
    glow = BooleanProperty(True)

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            self._fill_color = Color(*PANEL)
            self._fill = RoundedRectangle(pos=self.pos, size=self.size,
                                          radius=[self.radius])
            self._rings = []
            for width, alpha in ((dp(5), 0.06), (dp(3), 0.12), (dp(1.2), 0.9)):
                col = Color(1, 1, 1, alpha)
                line = Line(rounded_rectangle=(0, 0, 10, 10, self.radius),
                            width=width)
                self._rings.append((col, line, alpha))
        self.bind(pos=self._redraw, size=self._redraw, accent=self._redraw,
                  radius=self._redraw, glow=self._redraw)
        self._redraw()

    def _redraw(self, *args):
        self._fill.pos, self._fill.size = self.pos, self.size
        rad = max(1.0, min(self.radius, self.width / 2.0, self.height / 2.0))
        self._fill.radius = [rad]
        base = {"red": RED, "blue": BLUE}.get(self.accent)
        for idx, (col, line, alpha) in enumerate(self._rings):
            if base is None or (idx < 2 and not self.glow):
                col.a = 0
            else:
                col.rgba = (base[0], base[1], base[2], alpha)
            line.rounded_rectangle = (self.x, self.y, self.width,
                                      self.height, rad)


class Art(AsyncImage):
    """Album artwork with a dark placeholder while loading."""

    def __init__(self, **kw):
        kw.setdefault("fit_mode", "cover")
        super().__init__(**kw)
        with self.canvas.before:
            Color(*theme.rgba(theme.BG_DARK_BLUE))
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._sync, size=self._sync)

    def _sync(self, *args):
        self._bg.pos, self._bg.size = self.pos, self.size


def icon_button(icon, color=WHITE, font="26sp", **kw):
    """Icon button. `font` is the icon size; pass size=(w, h) for the box.

    Styling is applied after creation and tolerates property names that differ
    between KivyMD versions (a wrong name is ignored instead of crashing).
    """
    btn = MDIconButton(icon=icon, **kw)
    for name, value in (("theme_text_color", "Custom"), ("text_color", color),
                        ("user_font_size", font), ("icon_size", font)):
        try:
            setattr(btn, name, value)
        except Exception:  # noqa: BLE001
            pass
    return btn


class TrackRow(ButtonBehavior, GlassBox):
    """One song in a list. Tap to play, heart to favourite, dots for more."""

    def __init__(self, track, on_play, on_fav, on_more, is_fav=False,
                 accent="blue", **kw):
        super().__init__(orientation="horizontal", size_hint_y=None,
                         height=dp(72), padding=dp(8), spacing=dp(10),
                         accent=accent, **kw)
        self.track = track
        self._on_play, self._on_fav, self._on_more = on_play, on_fav, on_more
        self.add_widget(Art(source=track.get("artwork", ""),
                            size_hint_x=None, width=dp(56)))
        col = BoxLayout(orientation="vertical", spacing=dp(2))
        if track.get("preview"):
            tag = "  [color=#FF1744]30s[/color]"
        elif track.get("source") in ("audius", "jamendo"):
            tag = "  [color=#168BFF]FULL[/color]"
        else:
            tag = ""
        title = TLabel(text=track["title"], font_size=sp(15), bold=True)
        sub = TLabel(text=track["artist"] + (" - " + track["album"]
                     if track.get("album") else "") + tag,
                     font_size=sp(12), color=MUTED, markup=True)
        col.add_widget(title)
        col.add_widget(sub)
        self.add_widget(col)
        self.fav = icon_button("heart" if is_fav else "heart-outline",
                               RED, "22sp", size_hint=(None, None),
                               size=(dp(40), dp(40)),
                               pos_hint={"center_y": .5})
        self.fav.bind(on_release=lambda *_: self._toggle_fav())
        more = icon_button("dots-vertical", MUTED, "22sp",
                           size_hint=(None, None), size=(dp(40), dp(40)),
                           pos_hint={"center_y": .5})
        more.bind(on_release=lambda *_: self._on_more(self.track))
        self.add_widget(self.fav)
        self.add_widget(more)
        self.bind(on_release=lambda *_: self._on_play(self.track))

    def _toggle_fav(self):
        state = self._on_fav(self.track)
        self.fav.icon = "heart" if state else "heart-outline"


class PosterCard(ButtonBehavior, GlassBox):
    """Square artwork card for horizontal shelves."""

    def __init__(self, image, title, subtitle, on_tap, accent="red", **kw):
        super().__init__(orientation="vertical", size_hint=(None, None),
                         size=(dp(138), dp(184)), padding=dp(6),
                         spacing=dp(4), accent=accent, **kw)
        self.add_widget(Art(source=image, size_hint_y=None, height=dp(124)))
        self.add_widget(TLabel(text=title, font_size=sp(13), bold=True,
                               size_hint_y=None, height=dp(22)))
        self.add_widget(TLabel(text=subtitle, font_size=sp(11), color=MUTED,
                               size_hint_y=None, height=dp(18)))
        self.bind(on_release=lambda *_: on_tap())


class Shelf(ScrollView):
    """Horizontal scrolling row of cards."""

    def __init__(self, **kw):
        super().__init__(do_scroll_y=False, size_hint_y=None,
                         height=dp(196), bar_width=0, **kw)
        self.row = BoxLayout(orientation="horizontal", size_hint_x=None,
                             spacing=dp(12), padding=[dp(2), dp(4)])
        self.row.bind(minimum_width=self.row.setter("width"))
        super().add_widget(self.row)

    def add_card(self, widget):
        self.row.add_widget(widget)

    def clear(self):
        self.row.clear_widgets()


class VList(BoxLayout):
    """Vertical list that grows with its content (put inside a ScrollView)."""

    def __init__(self, **kw):
        kw.setdefault("spacing", dp(10))
        super().__init__(orientation="vertical", size_hint_y=None, **kw)
        self.bind(minimum_height=self.setter("height"))


def section_title(text, accent="#FF1744"):
    return TLabel(text="[color=%s]|[/color] %s" % (accent, text),
                  markup=True, font_size=sp(18), bold=True,
                  size_hint_y=None, height=dp(34))


def notice(text, color=MUTED):
    return WrapLabel(text=text, color=color, font_size=sp(13))


class TapCard(ButtonBehavior, GlassBox):
    """Glass panel that reacts to taps (fires on_release, scroll-safe)."""


class Chip(ButtonBehavior, GlassBox):
    """Small tab / filter pill. `active` lights it up in neon red."""
    active = BooleanProperty(False)

    def __init__(self, text, **kw):
        super().__init__(size_hint=(None, None), height=dp(36),
                         width=dp(28) + len(text) * dp(8.5), radius=dp(18),
                         accent="none", glow=False, **kw)
        self.label = TLabel(text=text, halign="center", font_size=sp(13),
                            color=MUTED)
        self.add_widget(self.label)
        self.bind(active=self._paint)
        self._paint()

    def _paint(self, *args):
        self.accent = "red" if self.active else "none"
        self.glow = self.active
        self.label.color = WHITE if self.active else MUTED


class BaseScreen(Screen):
    """Black screen with soft red / blue neon ambience."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self._rings_r, self._rings_b = [], []
        with self.canvas.before:
            Color(*BG)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            # stacked translucent discs give a soft radial neon glow
            Color(1, 0.09, 0.27, 0.035)
            for _ in GLOW_SCALES:
                self._rings_r.append(Ellipse(pos=self.pos, size=(1, 1)))
            Color(0.09, 0.545, 1, 0.035)
            for _ in GLOW_SCALES:
                self._rings_b.append(Ellipse(pos=self.pos, size=(1, 1)))
        self.bind(pos=self._sync, size=self._sync)

    @staticmethod
    def _place(rings, cx, cy, radius):
        for ring, scale in zip(rings, GLOW_SCALES):
            d = radius * 2 * scale
            ring.size = (d, d)
            ring.pos = (cx - d / 2, cy - d / 2)

    def _sync(self, *args):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._place(self._rings_r, self.x + dp(20), self.top - dp(60), dp(210))
        self._place(self._rings_b, self.right - dp(20), self.y + dp(60),
                    dp(230))


class EqBars(Widget):
    """Animated neon equalizer bars (decorative, not real audio analysis).

    Bars dance while `playing` is True and settle down when it is False.
    """
    playing = BooleanProperty(False)

    def __init__(self, bars=28, **kw):
        super().__init__(**kw)
        self.count = bars
        self.levels = [0.08] * bars
        self.targets = [0.08] * bars
        self._tick = None
        self._rects = []
        with self.canvas:
            for i in range(bars):
                mix = i / max(1, bars - 1)
                Color(RED[0] * (1 - mix) + BLUE[0] * mix,
                      RED[1] * (1 - mix) + BLUE[1] * mix,
                      RED[2] * (1 - mix) + BLUE[2] * mix, 0.95)
                self._rects.append(RoundedRectangle(pos=(0, 0), size=(1, 1),
                                                    radius=[dp(2)]))
        self.bind(pos=self._layout, size=self._layout)
        self._layout()

    def on_playing(self, *args):
        if self._tick is None:
            self._tick = Clock.schedule_interval(self._step, 1 / 30.0)

    def _step(self, dt):
        moving = False
        for i in range(self.count):
            if self.playing:
                if abs(self.levels[i] - self.targets[i]) < 0.06:
                    centre = 1 - abs(i - self.count / 2.0) / (self.count / 2.0)
                    self.targets[i] = random.uniform(0.12, 0.35 + 0.65 * centre)
            else:
                self.targets[i] = 0.08
            self.levels[i] += (self.targets[i] - self.levels[i]) * 0.35
            if abs(self.levels[i] - self.targets[i]) > 0.01:
                moving = True
        self._layout()
        if not self.playing and not moving and self._tick is not None:
            self._tick.cancel()
            self._tick = None

    def _layout(self, *args):
        if not self._rects:
            return
        gap = dp(3)
        w = max(1.0, (self.width - gap * (self.count - 1)) / self.count)
        for i, rect in enumerate(self._rects):
            h = max(dp(3), self.height * self.levels[i])
            rect.size = (w, h)
            rect.pos = (self.x + i * (w + gap), self.center_y - h / 2)
