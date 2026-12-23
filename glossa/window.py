"""The floating window: a WKWebView with ui.html and a small message bridge."""
import json
from pathlib import Path

import objc
from AppKit import (
    NSApp,
    NSAppearance,
    NSBackingStoreBuffered,
    NSColor,
    NSEvent,
    NSFloatingWindowLevel,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSPanel,
    NSScreen,
    NSViewHeightSizable,
    NSViewWidthSizable,
    NSWindowCollectionBehaviorMoveToActiveSpace,
    NSWindowStyleMaskClosable,
    NSWindowStyleMaskFullSizeContentView,
    NSWindowStyleMaskNonactivatingPanel,
    NSWindowStyleMaskResizable,
    NSWindowStyleMaskTitled,
    NSWindowTitleHidden,
)
from Foundation import NSObject
from PyObjCTools import AppHelper
from WebKit import WKUserContentController, WKWebView, WKWebViewConfiguration

from glossa.storage import log_exception

UI_PATH = Path(__file__).with_name("ui.html")


def on_main(fn, *args):
    AppHelper.callAfter(fn, *args)


class GlossaBridge(NSObject):
    def initWithHandler_(self, handler):
        self = objc.super(GlossaBridge, self).init()
        self.handler = handler
        return self

    def userContentController_didReceiveScriptMessage_(self, controller, message):
        try:
            self.handler(dict(message.body()))
        except Exception:
            log_exception()


class GlossaPanel(NSPanel):
    """Takes the keyboard without activating Glossa, so the user's app stays in front."""

    def canBecomeKeyWindow(self):
        return True


class TranslatorWindow:
    WIDTH, HEIGHT = 520, 470

    def __init__(self, on_message):
        self.ready = False
        self.pending = []
        frame = NSMakeRect(0, 0, self.WIDTH, self.HEIGHT)
        style = (NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskResizable
                 | NSWindowStyleMaskFullSizeContentView | NSWindowStyleMaskNonactivatingPanel)
        win = GlossaPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            frame, style, NSBackingStoreBuffered, False)
        win.setTitle_("Glossa")
        win.setTitlebarAppearsTransparent_(True)
        win.setTitleVisibility_(NSWindowTitleHidden)
        win.setMovableByWindowBackground_(True)
        win.setReleasedWhenClosed_(False)
        win.setHidesOnDeactivate_(False)
        win.setLevel_(NSFloatingWindowLevel)
        win.setCollectionBehavior_(NSWindowCollectionBehaviorMoveToActiveSpace)
        win.setBackgroundColor_(NSColor.colorWithCalibratedRed_green_blue_alpha_(0.11, 0.11, 0.118, 1))
        win.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameDarkAqua"))
        win.setMinSize_((420, 380))

        config = WKWebViewConfiguration.alloc().init()
        controller = WKUserContentController.alloc().init()
        self.bridge = GlossaBridge.alloc().initWithHandler_(on_message)
        controller.addScriptMessageHandler_name_(self.bridge, "app")
        config.setUserContentController_(controller)
        web = WKWebView.alloc().initWithFrame_configuration_(frame, config)
        web.setValue_forKey_(False, "drawsBackground")
        web.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
        win.setContentView_(web)
        web.loadHTMLString_baseURL_(UI_PATH.read_text(encoding="utf-8"), None)
        self.win, self.web = win, web
        if not win.setFrameUsingName_("GlossaMain"):
            self.center_on_mouse()
        win.setFrameAutosaveName_("GlossaMain")

    def center_on_mouse(self):
        point = NSEvent.mouseLocation()
        for screen in NSScreen.screens():
            f = screen.visibleFrame()
            if (f.origin.x <= point.x <= f.origin.x + f.size.width
                    and f.origin.y <= point.y <= f.origin.y + f.size.height):
                self.win.setFrameOrigin_((f.origin.x + (f.size.width - self.WIDTH) / 2,
                                          f.origin.y + (f.size.height - self.HEIGHT) / 2 + 80))
                return
        self.win.center()

    def js(self, fn, arg=None):
        """Calls window.app.<fn>(arg) in the page; queued until the page is loaded."""
        code = f"window.app.{fn}({json.dumps(arg) if arg is not None else ''})"
        if self.ready:
            self.web.evaluateJavaScript_completionHandler_(code, None)
        else:
            self.pending.append(code)

    def flush(self):
        self.ready = True
        for code in self.pending:
            self.web.evaluateJavaScript_completionHandler_(code, None)
        self.pending = []

    def show(self):
        self.win.makeKeyAndOrderFront_(None)
        self.win.makeFirstResponder_(self.web)

    def hide(self):
        self.win.orderOut_(None)

    def has_keyboard(self):
        return bool(self.win.isKeyWindow())

    def is_visible(self):
        return bool(self.win.isVisible())


def install_edit_menu():
    """Menu-bar apps have no main menu, so ⌘C/⌘V/⌘A/⌘Z need one to work in text fields."""
    main = NSMenu.alloc().init()
    main.addItem_(NSMenuItem.alloc().init())
    edit_item = NSMenuItem.alloc().init()
    main.addItem_(edit_item)
    edit = NSMenu.alloc().initWithTitle_("Edit")
    for title, action, key in (("Undo", "undo:", "z"), ("Redo", "redo:", "Z"), ("Cut", "cut:", "x"),
                               ("Copy", "copy:", "c"), ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")):
        edit.addItemWithTitle_action_keyEquivalent_(title, action, key)
    edit_item.setSubmenu_(edit)
    NSApp().setMainMenu_(main)
