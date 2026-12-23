"""Makes docs/images/banner.png from the logo and the real window screenshot (macOS only)."""
import base64
import time
from pathlib import Path

from AppKit import NSApplication, NSBitmapImageRep, NSPNGFileType
from Foundation import NSDate, NSMakeRect, NSRunLoop
from WebKit import WKSnapshotConfiguration, WKWebView

ROOT = Path(__file__).resolve().parent.parent
WIDTH, HEIGHT = 1280, 640  # the size GitHub recommends for a social preview


def data(kind, path):
    return f"data:image/{kind};base64," + base64.b64encode((ROOT / path).read_bytes()).decode()


PAGE = f"""<!doctype html><meta charset="utf-8"><style>
*{{margin:0;box-sizing:border-box}}
body{{width:{WIDTH}px;height:{HEIGHT}px;overflow:hidden;position:relative;color:#fff;
 font-family:"Helvetica Neue",Arial,sans-serif;background:linear-gradient(180deg,#12326f,#081a40)}}
.text{{position:absolute;left:72px;top:0;height:100%;width:440px;display:flex;flex-direction:column;justify-content:center}}
.text img{{width:148px}}
h1{{font-size:76px;letter-spacing:-2px;line-height:1;margin:34px 0 20px}}
p{{font-size:27px;line-height:1.35;color:#d3e2ff}}
.shot{{position:absolute;right:-6px;top:-8px;width:716px}}
</style>
<div class="text"><img src="{data("svg+xml", "assets/logo.svg")}"><h1>Glossa</h1>
<p>A Mac translator that puts the reply back where you were typing</p></div>
<img class="shot" src="{data("png", "docs/images/translate.png")}">"""


def wait(seconds):
    NSRunLoop.currentRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(seconds))


NSApplication.sharedApplication().setActivationPolicy_(2)  # no Dock icon, never takes focus
web = WKWebView.alloc().initWithFrame_(NSMakeRect(0, 0, WIDTH, HEIGHT))
web.loadHTMLString_baseURL_(PAGE, None)
wait(1.5)
config = WKSnapshotConfiguration.alloc().init()
config.setRect_(NSMakeRect(0, 0, WIDTH, HEIGHT))
images = []
web.takeSnapshotWithConfiguration_completionHandler_(config, lambda image, error: images.append(image))
deadline = time.time() + 20
while not images and time.time() < deadline:
    wait(0.1)
if not images or images[0] is None:
    raise SystemExit("The banner was not rendered")
png = NSBitmapImageRep.imageRepWithData_(images[0].TIFFRepresentation())
png.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(
    str(ROOT / "docs/images/banner.png"), True)
