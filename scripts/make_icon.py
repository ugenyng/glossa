"""Renders assets/logo.svg into assets/logo.png and assets/Glossa.icns (macOS only).

The logo fills its canvas. App icons on macOS have an empty margin, so the icon gets it here.
"""
import subprocess
import tempfile
from pathlib import Path

from AppKit import NSBitmapImageRep, NSColorSpace, NSDeviceRGBColorSpace, NSGraphicsContext, NSImage, NSPNGFileType
from Foundation import NSMakeRect

ASSETS = Path(__file__).resolve().parent.parent / "assets"
ICON_MARGIN = 100 / 1024  # Apple's icon grid: an 824 px shape on a 1024 px canvas


def render(svg, size, out, margin=0.0):
    image = NSImage.alloc().initWithContentsOfFile_(str(svg))
    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(  # noqa: E501
        None, size, size, 8, 4, True, False, NSDeviceRGBColorSpace, 0, 0)
    rep = rep.bitmapImageRepByRetaggingWithColorSpace_(NSColorSpace.sRGBColorSpace())
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep))
    inset = size * margin
    image.drawInRect_(NSMakeRect(inset, inset, size - 2 * inset, size - 2 * inset))
    NSGraphicsContext.restoreGraphicsState()
    rep.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(str(out), True)


with tempfile.TemporaryDirectory(suffix=".iconset") as iconset:
    for points in (16, 32, 128, 256, 512):
        render(ASSETS / "logo.svg", points, Path(iconset) / f"icon_{points}x{points}.png", ICON_MARGIN)
        render(ASSETS / "logo.svg", points * 2, Path(iconset) / f"icon_{points}x{points}@2x.png", ICON_MARGIN)
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", str(ASSETS / "Glossa.icns")], check=True)
render(ASSETS / "logo.svg", 512, ASSETS / "logo.png")
