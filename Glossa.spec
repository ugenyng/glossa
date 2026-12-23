# PyInstaller recipe for Glossa.app. Run it through scripts/build.sh.
import re
from pathlib import Path

version = re.search(r'__version__ = "(.+?)"', Path("glossa/__init__.py").read_text()).group(1)

a = Analysis(
    ["main.py"],
    datas=[
        ("glossa/ui.html", "glossa"),
        ("glossa/menubar.svg", "glossa"),
        ("LICENSE", "."),
        ("build/THIRD_PARTY_LICENSES.txt", "."),
    ],
    excludes=["tkinter", "unittest", "pydoc", "setuptools", "pkg_resources"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Glossa", console=False)
coll = COLLECT(exe, a.binaries, a.datas, name="Glossa")
app = BUNDLE(
    coll,
    name="Glossa.app",
    icon="assets/Glossa.icns",
    bundle_identifier="io.github.ugenyng.glossa",
    version=version,
    info_plist={
        "CFBundleDisplayName": "Glossa",
        "CFBundleVersion": version,
        "LSUIElement": True,
        "LSApplicationCategoryType": "public.app-category.productivity",
        "NSHumanReadableCopyright": "© 2026 Yevhenii Zubov. MIT License.",
    },
)
