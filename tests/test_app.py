"""Where the result goes: only into the app the text came from."""
from types import SimpleNamespace

import pytest

from glossa import app as app_module
from glossa.app import GlossaApp


class FakeClipboard:
    def __init__(self):
        self.content = "old"

    def copy_selection(self):
        return "Дякую"

    def save(self):
        return self.content

    def set_text(self, text):
        self.content = text

    def restore(self, saved):
        self.content = saved


def running_app(pid):
    return SimpleNamespace(processIdentifier=lambda: pid, activateWithOptions_=lambda options: None)


@pytest.fixture
def glossa(monkeypatch):
    state = SimpleNamespace(front=running_app(1), typing_in_glossa=False, pasted=[], opened=[])
    app = GlossaApp.__new__(GlossaApp)  # without the menu bar and the window
    app.clipboard = FakeClipboard()
    app.settings = {"selection": "replace", "history": "off"}
    app.permissions = lambda: {"listen": True, "post": True}
    app.window = SimpleNamespace(has_keyboard=lambda: state.typing_in_glossa,
                                 show=lambda: state.opened.append("show"), js=lambda *a: state.opened.append(a))
    app.open_window = lambda *args, **kw: state.opened.append(kw)
    app.ask = lambda m: ("Thanks", None)
    app.state = state
    monkeypatch.setattr(app_module, "front_app", lambda: state.front)
    monkeypatch.setattr(app_module, "on_main", lambda fn, *args: fn(*args))
    monkeypatch.setattr(app_module, "wait_for_modifiers_up", lambda: None)
    monkeypatch.setattr(app_module, "press_command", lambda key, target: state.pasted.append(
        (key, target.processIdentifier(), app.clipboard.content)))
    monkeypatch.setattr(app_module, "time", SimpleNamespace(sleep=lambda s: None, monotonic=lambda: 0))
    return app


def test_replaces_the_selection_and_keeps_the_clipboard(glossa):
    glossa.process_selection("translate")
    assert glossa.state.pasted == [("v", 1, "Thanks")]
    assert glossa.clipboard.content == "old"
    assert glossa.state.opened == []


def test_does_not_paste_into_another_app(glossa):
    def slow_answer(m):
        glossa.state.front = running_app(2)
        return "Thanks", None
    glossa.ask = slow_answer
    glossa.process_selection("translate")
    assert glossa.state.pasted == []
    assert glossa.clipboard.content == "old"
    assert glossa.state.opened == [{"result": "Thanks"}]


def test_replace_button_pastes_into_the_original_app(glossa):
    glossa.target_app = glossa.state.front
    glossa.paste_into_target("Thanks")
    assert glossa.state.pasted == [("v", 1, "Thanks")]


def test_replace_button_keeps_the_text_when_the_app_is_not_in_front(glossa):
    glossa.target_app = running_app(3)
    glossa.paste_into_target("Thanks")
    assert glossa.state.pasted == []
    assert glossa.clipboard.content == "Thanks"
    assert "show" in glossa.state.opened


def test_does_not_paste_into_the_glossa_window(glossa):
    def answer_while_glossa_is_open(m):
        glossa.state.typing_in_glossa = True
        return "Thanks", None
    glossa.ask = answer_while_glossa_is_open
    glossa.process_selection("translate")
    assert glossa.state.pasted == []


def test_text_selected_in_glossa_has_nowhere_to_be_pasted(glossa):
    glossa.state.typing_in_glossa = True
    assert glossa.typing_target() is None
