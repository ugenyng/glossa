"""Settings, recent translations and the error log. All of it stays on this Mac."""
import json
import os
import tempfile
import time
import traceback
from pathlib import Path

HISTORY_LIMIT = 30

# The first value of each setting is its default.
CHOICES = {
    "tone": ("live", "casual", "neutral", "friendly", "formal", "business"),
    "selection": ("window", "replace"),
    "direction": ("auto", "en"),
    "model": ("fast", "smart"),
    "double_copy": ("en", "uk"),
    "history": ("on", "off"),
}


def data_dir():
    custom = os.environ.get("GLOSSA_DATA_DIR")
    return Path(custom) if custom else Path.home() / "Library/Application Support/Glossa"


def log_path():
    custom = os.environ.get("GLOSSA_DATA_DIR")
    return Path(custom) / "error.log" if custom else Path.home() / "Library/Logs/Glossa/error.log"


def log_exception():
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("\n%Y-%m-%d %H:%M:%S\n"))
            traceback.print_exc(file=f)
    except OSError:
        pass


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return default
    return data if isinstance(data, type(default)) else default


def write_json(path, data):
    """Atomic write; the file is readable only by the current user from the start."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name)  # mkstemp creates 0600 files
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


class Settings:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "settings.json"
        self.values = {name: options[0] for name, options in CHOICES.items()}
        self._apply(read_json(self.path, {}))

    def _apply(self, changes):
        for name, value in changes.items():
            if name in CHOICES and value in CHOICES[name]:  # ignores unknown or broken values
                self.values[name] = value

    def __getitem__(self, name):
        return self.values[name]

    def update(self, **changes):
        self._apply(changes)
        write_json(self.path, self.values)


class History:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_dir() / "history.json"
        self.items = [h for h in read_json(self.path, [])
                      if isinstance(h, dict) and all(isinstance(h.get(k), str) for k in ("mode", "src", "out"))]

    def add(self, mode, src, out):
        entry = {"mode": mode, "src": src, "out": out, "t": int(time.time())}
        self.items = [entry] + [h for h in self.items if (h["mode"], h["src"]) != (mode, src)]
        self.items = self.items[:HISTORY_LIMIT]
        write_json(self.path, self.items)

    def clear(self):
        self.items = []
        self.path.unlink(missing_ok=True)
