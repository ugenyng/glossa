"""Runs Glossa with sample data and canned answers: no key, no network, no hotkeys.

Used for the screenshots in the README:  python scripts/demo.py [translate|refine|check|settings]
"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["GLOSSA_DATA_DIR"] = tempfile.mkdtemp(prefix="glossa-demo-")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rumps  # noqa: E402
from PyObjCTools import AppHelper  # noqa: E402

from glossa.app import GlossaApp, KeyStore, front_app  # noqa: E402

MESSAGE = "Дякую за оновлення! Чи можемо перенести дзвінок на п’ятницю? Мені потрібен час, щоб перевірити нову збірку."
TRANSLATION = "Thanks for the update! Can we move the call to Friday? I need time to check the new build."
FRIENDLIER = ("Thanks so much for the update! Would Friday work for our call instead? "
              "I'd love a bit more time to try the new build.")
TYPO = "Hi Alex, the new build dont start on my laptop. Can you sent me the log's?"
FIXED = "Hi Alex, the new build doesn't start on my laptop. Can you send me the logs?"


class CannedGemini:
    def ask(self, system, user, which="fast"):
        time.sleep(0.8)
        if "Rewrite the current version" in user:
            return FRIENDLIER, None
        return (FIXED if user == TYPO else TRANSLATION), None


def main(scene):
    app = GlossaApp(keys=KeyStore(load=lambda: "demo", save=lambda key: None), gemini=CannedGemini(), hotkeys=False)

    def play(timer):
        timer.stop()
        if scene == "settings":
            app.open_settings()
        elif scene == "check":
            app.open_window("check", TYPO, front_app(), auto=True)
        else:
            app.open_window("translate", MESSAGE, front_app(), auto=True)
        if scene == "refine":
            AppHelper.callLater(2, refine)  # after the translation has arrived

    def refine():
        app.window.web.evaluateJavaScript_completionHandler_(
            "document.getElementById('refine').value='make it friendlier'; refine()", None)

    rumps.Timer(play, 1).start()
    app.run()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "translate")
