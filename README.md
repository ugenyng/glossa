<div align="center">

<img src="docs/images/banner.png" width="860" alt="Glossa: the logo with two quotation marks, and the app window with a Ukrainian message and its English translation">

# Glossa

**A macOS menu-bar translator that puts the reply back where you were typing.**

[![CI](https://github.com/ugenyng/glossa/actions/workflows/ci.yml/badge.svg)](https://github.com/ugenyng/glossa/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3b8cff)
[![MIT License](https://img.shields.io/badge/license-MIT-12295f)](LICENSE)

</div>

Select a message in any app, press a hotkey, read the translation, adjust it if you like, and press **Replace**. The new text takes the place of the old one in the same app.

- **Translate** Russian or Ukrainian into English, and other languages into Russian. There is also an "always into English" setting, and double ⌘C can translate into Ukrainian.
- **Check** grammar, spelling and punctuation without changing the language.
- **Adjust** the result in plain words: "shorter", "friendlier", "more formal".
- **Choose a tone** for English: live chat, casual, neutral, friendly, formal or business.

| Adjusted with "make it friendlier" | Check | Settings |
|---|---|---|
| <img src="docs/images/refine.png" width="245" alt="The same translation in a friendlier tone"> | <img src="docs/images/check.png" width="245" alt="A message with its mistakes corrected"> | <img src="docs/images/settings.png" width="245" alt="The settings screen with the key, permissions and tone"> |

The screenshots show made-up sample data.

## Privacy

**Glossa is not an offline translator. The text you translate or check is sent to Google's Gemini API** with your own API key. When you adjust a result, the original text, the current result and your request are sent. There is no Glossa server, account or analytics.

- **What Google does with it** depends on your plan. On unpaid use, Google may use the content to improve its products, and human reviewers may read it. Google asks people not to submit sensitive, confidential or personal information there. On paid use, Google says it does not use prompts to improve its products and logs them for a limited time to detect abuse. Different rules apply in the EEA, Switzerland and the UK. Read the [Gemini API terms](https://ai.google.dev/gemini-api/terms).
- **One text may be sent more than once.** If a model is slow or fails, Glossa asks another Gemini model for the same text. Each request can count toward your quota or bill.
- **Your key** is stored in the macOS Keychain and sent only to Google.
- **Recent translations** (the last 30) are stored unencrypted in `~/Library/Application Support/Glossa`, in a file only your user account can read. You can clear them from the menu or turn them off in Settings.
- **Clipboard:** double ⌘C and the clipboard hotkeys send the text in the clipboard. Glossa skips content that a password manager marks as private. Not every app sets that mark.
- **Input Monitoring** lets Glossa see key presses, which it needs for global hotkeys. It compares them with its hotkeys and does not store or send them.

## Install

There is no ready-made download yet, so you build the app yourself. It takes a few commands in Terminal.

**You need:**

- A Mac. It has been tested only on Apple silicon with macOS 27.
- Git and Apple's command line tools. If they are missing, run `xcode-select --install`.
- Python 3.11 or newer. The `python3` that comes with Apple's tools is older and will not work. Get a new one from [python.org](https://www.python.org/downloads/macos/) or with `brew install python`, then open a new Terminal window.
- Your own Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

Check the version first. This must print 3.11 or newer:

```bash
python3 --version
```

Then get the code and build the app:

```bash
git clone https://github.com/ugenyng/glossa.git
cd glossa
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
scripts/build.sh
open dist
```

The last command shows `Glossa.app` in Finder. Move it to Applications and open it.

**First launch.** Glossa opens its Settings and adds two quotation marks, like the ones in its logo, to the menu bar. It has no Dock icon.

1. Paste your key, scroll down and press **Save**.
2. Next to **Input Monitoring**, press **Allow…** and turn Glossa on. This is for the hotkeys.
3. Do the same for **Accessibility**. This lets Glossa copy the selection and paste the result.
4. Select some text in any app and press ⌃⌥T.

Without the two permissions you can still type or paste text into the window: choose **Open Glossa** in the menu bar.

**Just want a look, without a key?** After `pip install`, run `python scripts/demo.py translate`. It shows sample data and sends nothing. Press Control-C in Terminal to stop it.

## Hotkeys

| Keys | Action |
|---|---|
| ⌘C ⌘C | Translate the copied text, and copy the result |
| ⌃⌥Space | Open the window |
| ⌃⌥T | Translate the selection |
| ⌃⌥G | Check the selection |
| ⇧⌘1 or ⌃⌥R | Translate the clipboard |
| ⇧⌘2 | Check the clipboard |
| ↵ | Translate or check, in the window |
| ⌘↵ | Replace |
| Esc | Hide the window |

By default the selection hotkeys show the result in the window first. In Settings you can make them replace the text right away. If you switch to another app before the answer arrives, Glossa opens its window instead of pasting there.

After **Replace** the new text also stays in the clipboard, so if an app did not take it, press ⌘V. When the text is replaced right away, your earlier clipboard comes back, and you can find the result under **Recent** in the menu, unless you turned that off.

## Limitations

- It needs an internet connection, a Gemini API key and a [region where the API is available](https://ai.google.dev/gemini-api/docs/available-regions).
- Machine translation makes mistakes. Read the result before you send it.
- Replace pastes plain text, so bold, links and other formatting in the selection are lost.
- Hotkeys cannot be changed yet. ⌃⌥Space can clash with the macOS shortcut for switching the input source.
- Text in other Cyrillic languages, such as Bulgarian, is also translated into English.
- The app is not signed with an Apple Developer ID. After a rebuild macOS may ask for the permissions and Keychain access again.
- Model names are fixed in `glossa/gemini.py`. Google plans to shut down the default one, `gemini-3.1-flash-lite`, on May 7, 2027.

## Development

Run these in the activated environment. The first command starts the app from source, the other two check the code:

```bash
python main.py
ruff check .
pytest
```

The tests use a local fake server, a private clipboard and a temporary Keychain item. They send nothing to Google. `scripts/demo.py` shows sample data without a key, network or hotkeys. It takes `translate`, `refine`, `check` or `settings`. `scripts/make_icon.py` renders the icon from `assets/logo.svg`, and `scripts/make_banner.py` renders the banner.

| Path | What it is |
|---|---|
| `glossa/` | The app: window, hotkeys, clipboard, Keychain, Gemini client, prompts |
| `main.py`, `Glossa.spec` | Entry point and build recipe |
| `scripts/` | Build, demo, icon, banner and license scripts |
| `tests/` | Automatic tests |
| `assets/`, `docs/images/` | Logo, icon, banner and screenshots |

## History

Glossa has been in development since November 2026. The public repository starts from a clean copy made in December 2026, so earlier commits are not here.

## License

[MIT](LICENSE) © 2026 [Yevhenii Zubov](https://lucianforseti.vercel.app)

The built app also contains third-party packages under their own licenses. The build collects the texts in `THIRD_PARTY_LICENSES.txt` inside the app.

Glossa is not affiliated with or endorsed by Google. Gemini is a trademark of Google LLC.
