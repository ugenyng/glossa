"""The menu-bar app: menu, hotkeys, and what each action does."""
import threading
import time
from pathlib import Path

import Quartz
import rumps
from AppKit import NSImage, NSWorkspace
from Foundation import NSURL

from glossa import APP_NAME, keychain, prompts
from glossa.clipboard import Clipboard, press_command, wait_for_modifiers_up
from glossa.gemini import Gemini
from glossa.hotkeys import HotkeyListener
from glossa.storage import CHOICES, History, Settings, log_exception
from glossa.window import TranslatorWindow, install_edit_menu, on_main

MENU_ICON = Path(__file__).with_name("menubar.svg")
PRIVACY_PANE = "x-apple.systempreferences:com.apple.preference.security?Privacy_"
RECENT_SHOWN = 15


def in_background(fn, *args):
    def run():
        try:
            fn(*args)
        except Exception:
            log_exception()
    threading.Thread(target=run, daemon=True).start()


def front_app():
    return NSWorkspace.sharedWorkspace().frontmostApplication()


def menu_label(text, limit=48):
    text = " ".join(text.split())
    return text[:limit] + "…" if len(text) > limit else text


class KeyStore:
    """Reads the Keychain once, so macOS does not ask for access on every translation."""

    def __init__(self, load=keychain.get_key, save=keychain.set_key):
        self.load, self.save, self.value = load, save, None

    def get(self):
        if self.value is None:
            self.value = self.load()
        return self.value

    def set(self, key):
        self.save(key)
        self.value = key


class GlossaApp(rumps.App):
    def __init__(self, keys=None, gemini=None, hotkeys=True):
        super().__init__(APP_NAME, title="G", quit_button=None)
        self.settings = Settings()
        self.history = History()
        self.keys = keys or KeyStore()
        self.gemini = gemini or Gemini(self.keys.get)
        self.clipboard = Clipboard()
        self.target_app = None  # the app that Replace pastes into
        self.window = None
        self.listener = HotkeyListener(self.on_hotkey) if hotkeys else None
        self.shown_permissions = None

        self.recent_menu = rumps.MenuItem("Recent")
        self.ukrainian_item = rumps.MenuItem("Double ⌘C → Ukrainian", callback=self.toggle_ukrainian)
        self.menu = [
            rumps.MenuItem("Open Glossa   ⌃⌥Space", callback=lambda _: self.open_window("translate")),
            None,
            rumps.MenuItem("Translate Selection   ⌃⌥T",
                           callback=lambda _: in_background(self.process_selection, "translate")),
            rumps.MenuItem("Check Selection   ⌃⌥G",
                           callback=lambda _: in_background(self.process_selection, "check")),
            rumps.MenuItem("Translate Clipboard   ⇧⌘1", callback=lambda _: self.process_clipboard("translate")),
            rumps.MenuItem("Check Clipboard   ⇧⌘2", callback=lambda _: self.process_clipboard("check")),
            self.ukrainian_item,
            None,
            self.recent_menu,
            None,
            rumps.MenuItem("Settings…", callback=lambda _: self.open_settings(), key=","),
            rumps.MenuItem(f"Quit {APP_NAME}", callback=lambda _: rumps.quit_application(), key="q"),
        ]
        self.refresh_menu()
        self.setup_timer = rumps.Timer(self.finish_setup, 0.3)
        self.setup_timer.start()
        self.permission_timer = rumps.Timer(self.check_permissions, 2)

    def finish_setup(self, timer):
        """Runs once, after NSApp exists."""
        timer.stop()
        try:
            install_edit_menu()
            image = NSImage.alloc().initWithContentsOfFile_(str(MENU_ICON))
            if image:
                image.setTemplate_(True)  # macOS picks black or white to suit the menu bar
                image.setAccessibilityDescription_(APP_NAME)
                button = self._nsapp.nsstatusitem.button()
                button.setImage_(image)
                button.setTitle_("")
            self.window = TranslatorWindow(self.on_message)
            self.check_permissions()
            self.permission_timer.start()
            if not self.keys.get():
                self.open_settings()
        except Exception:
            log_exception()

    # ---------- permissions ----------

    def permissions(self):
        return {"listen": bool(Quartz.CGPreflightListenEventAccess()),
                "post": bool(Quartz.CGPreflightPostEventAccess())}

    def check_permissions(self, _=None):
        """Starts the hotkeys as soon as access is granted, without a restart."""
        now = self.permissions()
        if self.listener and now["listen"]:
            self.listener.start()
        if self.window and now != self.shown_permissions:
            self.shown_permissions = now
            self.window.js("permissions", now)

    def request_permission(self, which):
        if which == "listen":
            Quartz.CGRequestListenEventAccess()
        else:
            Quartz.CGRequestPostEventAccess()
        pane = PRIVACY_PANE + ("ListenEvent" if which == "listen" else "Accessibility")
        NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(pane))

    # ---------- menu ----------

    def refresh_menu(self):
        self.ukrainian_item.state = self.settings["double_copy"] == "uk"
        if self.recent_menu._menu is not None:
            self.recent_menu.clear()
        if not self.history.items:
            self.recent_menu["empty"] = rumps.MenuItem("Nothing here yet")
            return
        for i, entry in enumerate(self.history.items[:RECENT_SHOWN]):
            self.recent_menu[f"recent-{i}"] = rumps.MenuItem(
                menu_label(entry["src"]), callback=lambda _, e=entry: self.open_recent(e))
        self.recent_menu["separator"] = rumps.separator
        self.recent_menu["clear"] = rumps.MenuItem("Clear Recent", callback=lambda _: self.clear_history())

    def clear_history(self):
        self.history.clear()
        self.refresh_menu()

    def toggle_ukrainian(self, _):
        self.settings.update(double_copy="en" if self.settings["double_copy"] == "uk" else "uk")
        self.settings_changed()

    def open_recent(self, entry):
        self.open_window(entry["mode"], entry["src"], result=entry["out"])

    # ---------- window ----------

    def settings_changed(self):
        self.refresh_menu()
        if self.window:
            self.window.js("settings", {**self.settings.values, "hasKey": bool(self.keys.get())})

    def open_window(self, mode, text=None, target=None, **state):
        """state: auto (translate at once), autocopy, lang, result, error."""
        if not self.window:
            return
        self.target_app = target
        self.settings_changed()
        state.update(mode=mode, canReplace=target is not None)
        if text is not None:
            state["text"] = text
        self.window.js("open", state)
        self.window.show()

    def open_settings(self):
        self.open_window("translate")
        if self.window:
            self.window.js("showSettings")

    def on_message(self, m):
        cmd = m.get("cmd")
        if cmd == "ready":
            self.window.flush()
        elif cmd in ("run", "refine"):
            in_background(self.answer, m)
        elif cmd == "copy":
            self.clipboard.set_text(m["text"])
        elif cmd == "replace":
            self.window.hide()
            in_background(self.paste_into_target, m["text"])
        elif cmd == "hide":
            self.window.hide()
        elif cmd == "permission":
            self.request_permission(m.get("which"))
        elif cmd == "settings":
            self.save_settings(m)

    def save_settings(self, m):
        self.settings.update(**{name: m[name] for name in CHOICES if name in m})
        if self.settings["history"] == "off":
            self.history.clear()
        if m.get("key"):
            try:
                self.keys.set(str(m["key"]))
            except Exception:
                log_exception()
                self.window.js("toast", "Couldn't save the key to the Keychain")
        self.settings_changed()

    def ask(self, m):
        mode, text = m["mode"], m["text"]
        system = prompts.system_prompt(mode, text, self.settings["tone"], self.settings["direction"], m.get("lang"))
        user = text
        if m["cmd"] == "refine":
            user = prompts.refine_message(text, m["result"], m["instruction"])
        else:
            system += prompts.TEXT_ONLY
        return self.gemini.ask(system, user, self.settings["model"])

    def remember(self, mode, text, result):
        if self.settings["history"] == "on":
            self.history.add(mode, text, result)
            self.refresh_menu()

    def answer(self, m):
        """Answers the window. It ignores answers to anything but its latest request."""
        started = time.monotonic()
        try:
            text, error = self.ask(m)
        except Exception:
            log_exception()
            text, error = None, "Something went wrong. Details are in the Glossa error log."
        if error:
            on_main(self.window.js, "error", {"id": m.get("id"), "text": error})
            return
        on_main(self.window.js, "result", {"id": m.get("id"), "text": text,
                                           "seconds": round(time.monotonic() - started, 1)})
        on_main(self.remember, m["mode"], m["text"], text)

    # ---------- actions ----------

    def on_hotkey(self, action):
        if action == "open":
            on_main(self.open_window, "translate")
        elif action in ("translate_clipboard", "check_clipboard"):
            on_main(self.process_clipboard, action.split("_")[0])
        elif action in ("translate_selection", "check_selection"):
            in_background(self.process_selection, action.split("_")[0])
        elif action == "double_copy":
            in_background(self.process_double_copy)

    def typing_target(self):
        """The app the user is typing in, or None when that is Glossa itself."""
        return None if self.window.has_keyboard() else front_app()

    def is_typing_in(self, app):
        front = front_app()
        return (front is not None and front.processIdentifier() == app.processIdentifier()
                and not self.window.has_keyboard())

    def process_double_copy(self):
        target = self.typing_target()
        time.sleep(0.25)  # let the second ⌘C land in the clipboard
        lang = "uk" if self.settings["double_copy"] == "uk" else None
        on_main(self.process_clipboard, "translate", target, True, lang)

    def process_clipboard(self, mode, target=None, autocopy=False, lang=None):
        if self.clipboard.is_private():
            self.open_window(mode, "", error="The clipboard holds a password or other private data. "
                                             "Glossa did not read or send it.")
            return
        text = self.clipboard.text()
        if not text.strip():
            self.open_window(mode, "", error="There is no text in the clipboard.")
            return
        self.open_window(mode, text, target, auto=True, autocopy=autocopy, lang=lang)

    def process_selection(self, mode):
        if not self.permissions()["post"]:
            on_main(self.open_settings)
            return
        target = self.typing_target()
        wait_for_modifiers_up()
        text = self.clipboard.copy_selection()
        if not text.strip():
            on_main(self.open_window, mode)
            return
        if self.settings["selection"] == "window" or target is None:
            on_main(lambda: self.open_window(mode, text, target, auto=True))
            return
        result, error = self.ask({"cmd": "run", "mode": mode, "text": text})
        if error:
            on_main(lambda: self.open_window(mode, text, target, error=error))
            return
        on_main(self.remember, mode, text, result)
        saved = self.clipboard.save()
        self.clipboard.set_text(result)
        time.sleep(0.03)
        if not self.is_typing_in(target):  # the user has switched away: never paste into another app
            self.clipboard.restore(saved)
            on_main(lambda: self.open_window(mode, text, target, result=result))
            return
        press_command("v", target)
        time.sleep(0.5)  # let the app read it before the old clipboard comes back
        self.clipboard.restore(saved)

    def paste_into_target(self, text):
        self.clipboard.set_text(text)
        target, self.target_app = self.target_app, None
        if target is None:
            return
        if not self.permissions()["post"]:
            on_main(self.window.show)
            on_main(self.window.js, "toast", "Copied. Allow Accessibility in Settings to paste automatically")
            return

        def give_focus_back():
            # Glossa's panel never takes the front place, so usually hiding it is enough.
            front = front_app()
            if front is None or front.processIdentifier() != target.processIdentifier():
                target.activateWithOptions_(0)
        on_main(give_focus_back)
        for _ in range(60):  # up to ~1.5 s
            time.sleep(0.025)
            if self.is_typing_in(target):
                time.sleep(0.08)
                if self.is_typing_in(target):  # still there after the pause
                    press_command("v", target)
                    return
        on_main(self.window.show)
        on_main(self.window.js, "toast", "The app did not come back. The text is copied")


def main():
    GlossaApp().run()
