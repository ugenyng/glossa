"""Global hotkeys. Physical key codes are used, so they work on any keyboard layout."""
import time

import Quartz

from glossa.clipboard import SYNTHETIC
from glossa.storage import log_exception

CMD, SHIFT = Quartz.kCGEventFlagMaskCommand, Quartz.kCGEventFlagMaskShift
CTRL, ALT = Quartz.kCGEventFlagMaskControl, Quartz.kCGEventFlagMaskAlternate
MODIFIERS = CMD | SHIFT | CTRL | ALT
KEY_C = 8
DOUBLE_PRESS = 0.5  # seconds between two ⌘C

HOTKEYS = {
    (CTRL | ALT, 17): "translate_selection",  # ⌃⌥T
    (CTRL | ALT, 5): "check_selection",       # ⌃⌥G
    (CTRL | ALT, 15): "translate_clipboard",  # ⌃⌥R
    (CTRL | ALT, 49): "open",                 # ⌃⌥Space
    (CMD | SHIFT, 18): "translate_clipboard",  # ⇧⌘1
    (CMD | SHIFT, 19): "check_clipboard",     # ⇧⌘2
}


class Matcher:
    """Turns key presses into action names. Has no system calls, so it is easy to test."""

    def __init__(self):
        self.last_copy = None

    def press(self, keycode, flags, now, repeat=False):
        if repeat:  # a held key is not a second press
            return None
        mods = flags & MODIFIERS
        previous, self.last_copy = self.last_copy, None
        if (mods, keycode) == (CMD, KEY_C):
            if previous is not None and now - previous < DOUBLE_PRESS:
                return "double_copy"
            self.last_copy = now
            return None
        return HOTKEYS.get((mods, keycode))


class HotkeyListener:
    """Listen-only event tap on the main run loop. Needs the Input Monitoring permission."""

    def __init__(self, on_action):
        self.on_action = on_action
        self.matcher = Matcher()
        self.tap = None

    def start(self):
        if self.tap is not None:
            return True
        self.tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap, Quartz.kCGHeadInsertEventTap, Quartz.kCGEventTapOptionListenOnly,
            Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown), self._on_event, None)
        if self.tap is None:
            return False
        source = Quartz.CFMachPortCreateRunLoopSource(None, self.tap, 0)
        Quartz.CFRunLoopAddSource(Quartz.CFRunLoopGetMain(), source, Quartz.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(self.tap, True)
        return True

    def _on_event(self, proxy, type_, event, refcon):
        try:
            if type_ in (Quartz.kCGEventTapDisabledByTimeout, Quartz.kCGEventTapDisabledByUserInput):
                Quartz.CGEventTapEnable(self.tap, True)
            elif Quartz.CGEventGetIntegerValueField(event, Quartz.kCGEventSourceUserData) != SYNTHETIC:
                action = self.matcher.press(
                    Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode),
                    Quartz.CGEventGetFlags(event), time.monotonic(),
                    bool(Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventAutorepeat)))
                if action:
                    self.on_action(action)
        except Exception:
            log_exception()
        return event
