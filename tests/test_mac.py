"""Checks of the macOS parts that need no permissions and no user data."""
import uuid

import pytest
from AppKit import NSImage, NSPasteboard

from glossa import keychain
from glossa.app import MENU_ICON, GlossaApp, KeyStore, menu_label
from glossa.clipboard import Clipboard


@pytest.fixture
def clipboard():
    pasteboard = NSPasteboard.pasteboardWithUniqueName()  # not the user's clipboard
    yield Clipboard(pasteboard)
    pasteboard.releaseGlobally()


def test_clipboard_restores_more_than_text(clipboard):
    clipboard.set_text("before")
    clipboard.pb.setData_forType_(b"\x89PNG", "public.png")
    saved = clipboard.save()
    clipboard.set_text("other")
    clipboard.restore(saved)
    assert clipboard.text() == "before"
    assert bytes(clipboard.pb.dataForType_("public.png")) == b"\x89PNG"


def test_clipboard_restores_empty(clipboard):
    saved = clipboard.save()
    clipboard.set_text("other")
    clipboard.restore(saved)
    assert clipboard.text() == ""


def test_passwords_are_recognized(clipboard):
    clipboard.set_text("hunter2")
    assert not clipboard.is_private()
    clipboard.pb.setString_forType_("", "org.nspasteboard.ConcealedType")
    assert clipboard.is_private()


def test_keychain_round_trip():
    service = f"glossa-test-{uuid.uuid4()}"
    try:
        assert keychain.get_key(service) == ""
        keychain.set_key("first", service)
        keychain.set_key("second", service)
        assert keychain.get_key(service) == "second"
    finally:
        keychain.delete_key(service)
    assert keychain.get_key(service) == ""


def test_menu_label():
    assert menu_label("one\ntwo") == "one two"
    assert menu_label("x" * 60) == "x" * 48 + "…"


class FakeGemini:
    def __init__(self, reply=("Hi", None)):
        self.reply, self.calls = reply, []

    def ask(self, system, user, which):
        self.calls.append((system, user, which))
        return self.reply


class FakeWindow:
    def __init__(self):
        self.calls = []

    def js(self, fn, arg=None):
        self.calls.append((fn, arg))

    def show(self):
        pass


@pytest.fixture
def app(monkeypatch, clipboard):
    monkeypatch.setattr("glossa.app.on_main", lambda fn, *args: fn(*args))
    app = GlossaApp(keys=KeyStore(load=lambda: "k", save=lambda key: None), gemini=FakeGemini(), hotkeys=False)
    app.window, app.clipboard = FakeWindow(), clipboard
    return app


def test_answer_reaches_the_window_and_recent(app):
    app.answer({"cmd": "run", "id": 3, "mode": "translate", "text": "Привет"})
    fn, arg = app.window.calls[-1]
    assert (fn, arg["id"], arg["text"]) == ("result", 3, "Hi")
    assert app.history.items[0]["src"] == "Привет"


def test_recent_shows_texts_with_the_same_start(app):
    for end in "ab":
        app.answer({"cmd": "run", "id": 1, "mode": "translate", "text": "x" * 60 + end})
    labels = [item.title for key, item in app.recent_menu.items() if key.startswith("recent-")]
    assert len(labels) == 2


def test_history_off_keeps_nothing(app):
    app.answer({"cmd": "run", "id": 1, "mode": "translate", "text": "Привет"})
    app.save_settings({"history": "off"})
    app.answer({"cmd": "run", "id": 2, "mode": "translate", "text": "Ещё"})
    assert app.history.items == [] and not app.history.path.exists()


def test_password_in_clipboard_is_not_sent(app):
    app.clipboard.set_text("hunter2")
    app.clipboard.pb.setString_forType_("", "org.nspasteboard.ConcealedType")
    app.process_clipboard("translate")
    state = dict(app.window.calls)["open"]
    assert "hunter2" not in str(app.window.calls)
    assert state["error"] and "auto" not in state


def test_key_never_reaches_the_page(app):
    app.save_settings({"key": "secret-key", "tone": "formal"})
    assert app.keys.get() == "secret-key"
    assert "secret-key" not in str(app.window.calls)


def test_menu_bar_icon_loads():
    size = NSImage.alloc().initWithContentsOfFile_(str(MENU_ICON)).size()
    assert (size.width, size.height) == (18, 14)
