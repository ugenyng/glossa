"""Clipboard access and simulated ⌘C / ⌘V."""
import time

import Quartz
from AppKit import NSPasteboard, NSPasteboardItem, NSPasteboardTypeString

SYNTHETIC = 0x610554  # marks our own key events, so the hotkey listener skips them
KEYCODES = {"c": 8, "v": 9}
MODIFIERS = (Quartz.kCGEventFlagMaskCommand | Quartz.kCGEventFlagMaskControl
             | Quartz.kCGEventFlagMaskAlternate | Quartz.kCGEventFlagMaskShift)
PRIVATE_TYPES = {"org.nspasteboard.ConcealedType"}  # set by password managers


class Clipboard:
    def __init__(self, pasteboard=None):
        self.pb = pasteboard or NSPasteboard.generalPasteboard()

    def text(self):
        return self.pb.stringForType_(NSPasteboardTypeString) or ""

    def set_text(self, text):
        self.pb.clearContents()
        self.pb.setString_forType_(text, NSPasteboardTypeString)

    def is_private(self):
        return bool(PRIVATE_TYPES & set(self.pb.types() or ()))

    def save(self):
        """Everything on the clipboard, images and files included."""
        saved = []
        for item in self.pb.pasteboardItems() or ():
            saved.append([(t, data) for t in item.types() if (data := item.dataForType_(t)) is not None])
        return saved

    def restore(self, saved):
        self.pb.clearContents()
        items = []
        for contents in saved:
            item = NSPasteboardItem.alloc().init()
            for type_, data in contents:
                item.setData_forType_(data, type_)
            items.append(item)
        if items:
            self.pb.writeObjects_(items)

    def copy_selection(self):
        """⌘C in the front app. Returns the copied text and leaves the clipboard as it was."""
        saved, count = self.save(), self.pb.changeCount()
        press_command("c")
        for _ in range(40):  # up to ~0.4 s
            time.sleep(0.01)
            if self.pb.changeCount() != count:
                break
        else:
            return ""  # nothing was selected
        time.sleep(0.02)
        text = "" if self.is_private() else self.text()
        self.restore(saved)
        return text


def press_command(key, app=None):
    """⌘+key by physical keycode, so it works on any keyboard layout.

    With an app, the keys go only to it: no other window can receive them by mistake.
    """
    source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    code = KEYCODES[key]
    for keycode, down in ((55, True), (code, True), (code, False), (55, False)):
        event = Quartz.CGEventCreateKeyboardEvent(source, keycode, down)
        Quartz.CGEventSetFlags(event, Quartz.kCGEventFlagMaskCommand if (down or keycode != 55) else 0)
        Quartz.CGEventSetIntegerValueField(event, Quartz.kCGEventSourceUserData, SYNTHETIC)
        if app is None:
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
        else:
            Quartz.CGEventPostToPid(app.processIdentifier(), event)
        time.sleep(0.01)


def wait_for_modifiers_up(timeout=1.0):
    """The user still holds the hotkey: wait, or ⌘C would arrive as ⌃⌥⌘C."""
    end = time.time() + timeout
    while time.time() < end:
        if not Quartz.CGEventSourceFlagsState(Quartz.kCGEventSourceStateHIDSystemState) & MODIFIERS:
            return
        time.sleep(0.02)
