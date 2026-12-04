"""LT-Music app (Kivy + KivyMD). Started from main.py."""
import logging
import os
import sys
import threading
import webbrowser

# Make sibling packages importable no matter where the app is launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import FadeTransition, ScreenManager
from kivy.utils import platform
from kivymd.app import MDApp
from kivymd.uix.button import MDFlatButton
from kivymd.uix.dialog import MDDialog

from screens.home import HomeScreen
from screens.library import LibraryScreen
from screens.player import PlayerScreen
from screens.search import SearchScreen
from screens.settings import SettingsScreen
from services.api_service import ApiService
from services.audio_service import AudioService
from services.music_service import MusicService, Store
from widgets import (BG, MUTED, RED, WHITE, Art, GlassBox, TapCard, TLabel,
                     TrackRow, icon_button)

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ltmusic")

if platform == "android":
    try:  # HTTPS certificates for requests / image loading
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:  # noqa: BLE001
        log.warning("certifi missing; HTTPS may fail")

NAV = [("home", "home-variant", "Home"), ("search", "magnify", "Search"),
       ("library", "music-box-multiple", "Library"),
       ("settings", "cog", "Settings")]


class MiniPlayer(TapCard):
    """Compact player docked above the navigation bar."""

    def __init__(self, app, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=0,
                         opacity=0, padding=dp(6), spacing=dp(8),
                         accent="red", **kw)
        self.app = app
        self.art = Art(source="", size_hint_x=None, width=dp(48))
        col = BoxLayout(orientation="vertical")
        self.title = TLabel(text="", font_size=sp(14), bold=True)
        self.sub = TLabel(text="", font_size=sp(11), color=MUTED)
        col.add_widget(self.title)
        col.add_widget(self.sub)
        self.play = icon_button("play", RED, "28sp", size_hint=(None, None),
                                size=(dp(44), dp(44)),
                                pos_hint={"center_y": .5})
        self.nxt = icon_button("skip-next", WHITE, "26sp",
                               size_hint=(None, None), size=(dp(44), dp(44)),
                               pos_hint={"center_y": .5})
        self.play.bind(on_release=lambda *_: app.audio.toggle())
        self.nxt.bind(on_release=lambda *_: app.audio.next())
        for w in (self.art, col, self.play, self.nxt):
            self.add_widget(w)
        self.bind(on_release=lambda *_: app.go("player"))
        self._uid = None

    def refresh(self):
        audio = self.app.audio
        track = audio.current
        if track is None or self.app.sm.current == "player":
            self.height, self.opacity = 0, 0
            return
        self.height, self.opacity = dp(64), 1
        if track["uid"] != self._uid:
            self._uid = track["uid"]
            self.art.source = track.get("artwork", "")
            self.title.text = track["title"]
            self.sub.text = track["artist"]
        self.play.icon = "pause" if audio.is_playing() else "play"


class NavBar(GlassBox):
    def __init__(self, app, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None,
                         height=dp(58), padding=[dp(6), dp(4)],
                         accent="blue", radius=dp(18), **kw)
        self.app = app
        self.buttons = {}
        for name, icon, label in NAV:
            col = TapCard(orientation="vertical", accent="none", glow=False,
                          radius=dp(12))
            ic = icon_button(icon, MUTED, "24sp", size_hint=(None, None),
                             size=(dp(36), dp(32)),
                             pos_hint={"center_x": .5})
            lab = TLabel(text=label, halign="center", font_size=sp(10),
                         color=MUTED, size_hint_y=None, height=dp(14))
            col.add_widget(ic)
            col.add_widget(lab)
            ic.bind(on_release=lambda *_, n=name: app.go(n))
            col.bind(on_release=lambda *_, n=name: app.go(n))
            self.buttons[name] = (ic, lab)
            self.add_widget(col)

    def select(self, name):
        for key, (ic, lab) in self.buttons.items():
            on = key == name
            ic.text_color = RED if on else MUTED
            lab.color = WHITE if on else MUTED


class LTMusicApp(MDApp):
    title = "LT-Music"

    # ------------------------------------------------------------- build
    def build(self):
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Red"
        self.theme_cls.accent_palette = "Blue"
        Window.clearcolor = BG
        if platform == "android":
            Window.softinput_mode = "below_target"
        else:
            Window.size = (390, 780)

        data_dir = self.user_data_dir
        self.store = Store(data_dir)
        self.api = ApiService(self.store)
        self.music = MusicService(self.store)
        self.music.load_cached()
        self.audio = AudioService(self.store, os.path.join(data_dir, "cache"))
        self.audio.set_volume(self.store.get("volume", 0.9))
        self.audio.add_listener(self._on_audio)
        self._history = ["home"]
        self._dialog = None

        self.sm = ScreenManager(transition=FadeTransition(duration=0.15))
        self.sm.add_widget(HomeScreen())
        self.sm.add_widget(SearchScreen())
        self.sm.add_widget(LibraryScreen())
        self.sm.add_widget(PlayerScreen())
        self.sm.add_widget(SettingsScreen())

        self.mini = MiniPlayer(self)
        self.nav = NavBar(self)
        column = BoxLayout(orientation="vertical", padding=[dp(8), 0, dp(8),
                                                            dp(8)],
                           spacing=dp(6))
        column.add_widget(self.sm)
        column.add_widget(self.mini)
        column.add_widget(self.nav)

        self._toast = TLabel(text="", halign="center", opacity=0,
                             size_hint=(None, None), size=(dp(300), dp(44)),
                             pos_hint={"center_x": .5}, y=dp(140),
                             font_size=sp(14), color=WHITE, shorten=False)
        root = FloatLayout()
        root.add_widget(column)
        root.add_widget(self._toast)
        Window.bind(on_keyboard=self._on_key)
        self.sm.bind(current=lambda *_: self.mini.refresh())
        self.nav.select("home")
        return root

    def on_start(self):
        self._request_high_refresh()

    def _request_high_refresh(self):
        """Ask Android for the display's highest refresh rate (90/120 Hz)."""
        if platform != "android":
            return
        try:
            from android.runnable import run_on_ui_thread
            from jnius import autoclass
        except Exception as exc:  # noqa: BLE001
            log.warning("refresh-rate request unavailable: %s", exc)
            return

        @run_on_ui_thread
        def apply():
            try:
                activity = autoclass("org.kivy.android.PythonActivity").mActivity
                window = activity.getWindow()
                display = activity.getWindowManager().getDefaultDisplay()
                current = display.getMode()
                best = current
                modes = display.getSupportedModes()
                for i in range(len(modes)):
                    mode = modes[i]
                    same_size = (
                        mode.getPhysicalWidth() == current.getPhysicalWidth()
                        and mode.getPhysicalHeight() == current.getPhysicalHeight())
                    if same_size and mode.getRefreshRate() > best.getRefreshRate():
                        best = mode
                params = window.getAttributes()
                params.preferredDisplayModeId = best.getModeId()
                params.preferredRefreshRate = float(best.getRefreshRate())
                window.setAttributes(params)
                log.info("Requested %.0f Hz display mode", best.getRefreshRate())
            except Exception as exc:  # noqa: BLE001
                log.warning("refresh-rate request failed: %s", exc)
        apply()

    def on_pause(self):
        return True  # keep running (and playing) when the app is backgrounded

    def on_resume(self):
        pass

    def on_stop(self):
        self.audio.shutdown()

    # --------------------------------------------------------- properties
    @property
    def offline(self):
        return bool(self.store.get("offline", False))

    @offline.setter
    def offline(self, value):
        self.store.set("offline", bool(value))

    # --------------------------------------------------------- navigation
    def go(self, name):
        if self.sm.current != name:
            self._history.append(name)
            self._history = self._history[-12:]
            self.sm.current = name
        self.nav.select(name if name != "player" else self._history[-2]
                        if len(self._history) > 1 else "home")

    def back(self):
        if len(self._history) > 1:
            self._history.pop()
            target = self._history[-1]
        else:
            target = "home"
        self.sm.current = target
        self.nav.select(target)

    def _on_key(self, window, key, *args):
        if key == 27:  # Android back button / Esc
            if self.sm.current != "home":
                self.back() if len(self._history) > 1 else self.go("home")
                return True
        return False

    # ------------------------------------------------------------ helpers
    def run_async(self, work, ok, fail):
        """Run work() off the UI thread, then ok(result) or fail(exc)."""
        def runner():
            try:
                result = work()
            except Exception as exc:  # noqa: BLE001
                err = exc
                log.warning("async work failed: %s", err)
                Clock.schedule_once(lambda dt: fail(err), 0)
                return
            Clock.schedule_once(lambda dt: ok(result), 0)
        threading.Thread(target=runner, daemon=True).start()

    def ui(self, fn):
        Clock.schedule_once(lambda dt: fn(), 0)

    def toast(self, text):
        label = self._toast
        Animation.cancel_all(label)
        label.text = text
        label.opacity = 0
        (Animation(opacity=1, duration=0.15) + Animation(duration=1.8)
         + Animation(opacity=0, duration=0.4)).start(label)

    def request_audio_permission(self, then):
        """Ask for audio access (Android), then call then() on the UI thread."""
        if platform != "android":
            then()
            return
        try:
            from android.permissions import request_permissions

            def done(permissions, grants):
                if not any(grants):
                    self.ui(lambda: self.toast(
                        "Allow music access in Android settings to scan."))
                self.ui(then)
            request_permissions(["android.permission.READ_MEDIA_AUDIO",
                                 "android.permission.READ_EXTERNAL_STORAGE"],
                                done)
        except Exception as exc:  # noqa: BLE001
            log.warning("permission request failed: %s", exc)
            then()

    def _on_audio(self):
        self.mini.refresh()
        self.sm.get_screen("player").refresh()

    # ----------------------------------------------------------- tracks
    def make_row(self, track, queue, accent="blue"):
        return TrackRow(track, on_play=lambda t, q=queue: self.play_from(q, t),
                        on_fav=self.toggle_fav, on_more=self.track_menu,
                        is_fav=self.store.is_favorite(track["uid"]),
                        accent=accent)

    def play_from(self, queue, track):
        index = next((i for i, t in enumerate(queue)
                      if t["uid"] == track["uid"]), 0)
        self.audio.play_queue(queue, index)

    def toggle_fav(self, track):
        state = self.store.toggle_favorite(track)
        self.toast("Added to favorites" if state else "Removed from favorites")
        return state

    # ---------------------------------------------------------- dialogs
    def _open_dialog(self, title, buttons):
        if self._dialog is not None:
            self._dialog.dismiss()
        box = BoxLayout(orientation="vertical", size_hint_y=None,
                        spacing=dp(4))
        box.height = dp(46) * len(buttons)
        for text, action in buttons:
            btn = MDFlatButton(text=text, theme_text_color="Custom",
                               text_color=WHITE, size_hint_x=1)
            btn.bind(on_release=lambda *_, a=action: self._run_action(a))
            box.add_widget(btn)
        self._dialog = MDDialog(title=title, type="custom", content_cls=box)
        self._dialog.open()

    def _run_action(self, action):
        if self._dialog is not None:
            self._dialog.dismiss()
            self._dialog = None
        action()

    def track_menu(self, track):
        fav = self.store.is_favorite(track["uid"])
        items = [("Add to playlist",
                  lambda: self.add_to_playlist_dialog(track)),
                 ("Remove from favorites" if fav else "Add to favorites",
                  lambda: self.toggle_fav(track))]
        if track.get("page"):
            items.append(("Open on the music service",
                          lambda: webbrowser.open(track["page"])))
        self._open_dialog(track["title"][:40], items)

    def add_to_playlist_dialog(self, track):
        lists = list(self.store.data["playlists"].keys())

        def add(name):
            added = self.store.add_to_playlist(name, track)
            self.toast("Added to %s" % name if added
                       else "Already in %s" % name)

        items = [(name, lambda n=name: add(n)) for name in lists]
        library = self.sm.get_screen("library")
        items.append(("+ New playlist",
                      lambda: library.ask_new_playlist(then=add)))
        self._open_dialog("Add to playlist", items)

