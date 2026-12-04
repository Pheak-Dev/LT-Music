"""LT-Music launcher: starts the app, or shows the error on screen if it crashes."""
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# Kivy caps rendering at 60 fps by default; allow up to 120 (set before Window).
from kivy.config import Config  # noqa: E402
Config.set("graphics", "maxfps", "120")


def show_crash(text):
    print(text)
    try:
        with open(os.path.join(HERE, "crash.txt"), "w") as fh:
            fh.write(text)
    except Exception:  # noqa: BLE001
        pass
    from kivy.app import App
    from kivy.core.window import Window
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView

    class CrashApp(App):
        title = "LT-Music error"

        def build(self):
            Window.clearcolor = (0.03, 0.04, 0.07, 1)
            label = Label(
                text="LT-Music could not start.\n"
                     "Take a screenshot of this screen and send it.\n\n" + text,
                size_hint_y=None, halign="left", valign="top",
                font_size="11sp", color=(1, 0.35, 0.45, 1))
            label.bind(width=lambda w, v: setattr(w, "text_size", (v - 20, None)),
                       texture_size=lambda w, v: setattr(w, "height", v[1] + 40))
            scroll = ScrollView()
            scroll.add_widget(label)
            return scroll

    CrashApp().run()


try:
    from ltapp import LTMusicApp
    LTMusicApp().run()
except Exception:  # noqa: BLE001
    show_crash(traceback.format_exc())
