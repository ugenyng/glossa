"""Collects the licenses of everything bundled into Glossa.app."""
import sys
import sysconfig
from importlib.metadata import distribution
from pathlib import Path

BUNDLED = ["certifi", "charset-normalizer", "idna", "pyobjc-core", "pyobjc-framework-Cocoa",
           "pyobjc-framework-Quartz", "pyobjc-framework-Security", "pyobjc-framework-WebKit",
           "requests", "rumps", "urllib3", "pyinstaller"]


def license_texts(name):
    dist = distribution(name)
    texts = [dist.locate_file(f).read_text(encoding="utf-8", errors="replace") for f in dist.files or ()
             if ".dist-info" in str(f) and Path(f).name.upper().startswith(("LICEN", "COPYING", "NOTICE"))]
    if not texts and name.startswith("pyobjc-"):  # some PyObjC wheels leave out the shared license file
        texts = license_texts("pyobjc-framework-Cocoa")[1]
    meta = dist.metadata
    title = f"{meta['Name']} {meta['Version']} ({meta.get('License-Expression') or meta.get('License') or 'see below'})"
    return title.splitlines()[0], texts


def python_license():
    candidates = [Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt"]
    return [p.read_text(encoding="utf-8") for p in candidates if p.exists()][:1]


sections = [(f"Python {sys.version.split()[0]} (PSF-2.0)", python_license())]
sections += [license_texts(name) for name in BUNDLED]
missing = [title for title, texts in sections if not texts]
out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
line = "=" * 78
out.write_text("\n\n".join(f"{line}\n{title}\n{line}\n\n" + "\n\n".join(texts) for title, texts in sections),
               encoding="utf-8")
if missing:
    sys.exit("No license text found for: " + ", ".join(missing))
