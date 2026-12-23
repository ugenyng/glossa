import Quartz

from glossa.clipboard import SYNTHETIC
from glossa.hotkeys import ALT, CMD, CTRL, KEY_C, SHIFT, HotkeyListener, Matcher

CAPS_LOCK = 1 << 16


def test_double_copy():
    m = Matcher()
    assert m.press(KEY_C, CMD, 1.0) is None
    assert m.press(KEY_C, CMD, 1.3) == "double_copy"
    assert m.press(KEY_C, CMD, 1.5) is None  # the third press starts a new pair


def test_slow_copies_are_not_a_double():
    m = Matcher()
    m.press(KEY_C, CMD, 1.0)
    assert m.press(KEY_C, CMD, 1.8) is None


def test_holding_the_key_is_not_a_double():
    m = Matcher()
    m.press(KEY_C, CMD, 1.0)
    assert m.press(KEY_C, CMD, 1.3, repeat=True) is None


def test_another_key_in_between_cancels_the_double():
    m = Matcher()
    m.press(KEY_C, CMD, 1.0)
    m.press(9, CMD, 1.1)
    assert m.press(KEY_C, CMD, 1.2) is None


def test_hotkeys_need_exact_modifiers():
    m = Matcher()
    assert m.press(17, CTRL | ALT, 1.0) == "translate_selection"
    assert m.press(17, CTRL | ALT | CAPS_LOCK, 1.0) == "translate_selection"
    assert m.press(17, CTRL | ALT | CMD, 1.0) is None
    assert m.press(18, CMD | SHIFT, 1.0) == "translate_clipboard"
    assert m.press(19, CMD | SHIFT, 1.0) == "check_clipboard"
    assert m.press(KEY_C, CMD | SHIFT, 1.0) is None


def test_listener_reads_real_key_events():
    actions = []
    listener = HotkeyListener(actions.append)

    def press(keycode, flags, synthetic=False):  # the event goes to the listener only, never to the system
        event = Quartz.CGEventCreateKeyboardEvent(None, keycode, True)
        Quartz.CGEventSetFlags(event, flags)
        if synthetic:
            Quartz.CGEventSetIntegerValueField(event, Quartz.kCGEventSourceUserData, SYNTHETIC)
        listener._on_event(None, Quartz.kCGEventKeyDown, event, None)

    for keycode, flags in ((17, CTRL | ALT), (5, CTRL | ALT), (15, CTRL | ALT), (49, CTRL | ALT),
                           (18, CMD | SHIFT), (19, CMD | SHIFT), (KEY_C, CMD), (KEY_C, CMD)):
        press(keycode, flags)
    press(17, CTRL | ALT, synthetic=True)  # Glossa's own key presses are ignored
    assert actions == ["translate_selection", "check_selection", "translate_clipboard", "open",
                       "translate_clipboard", "check_clipboard", "double_copy"]
