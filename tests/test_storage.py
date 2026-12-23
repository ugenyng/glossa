import json
import stat

from glossa.storage import HISTORY_LIMIT, History, Settings


def test_defaults():
    settings = Settings()
    assert settings["tone"] == "live"
    assert settings["direction"] == "auto"


def test_settings_survive_restart():
    Settings().update(tone="formal", model="smart")
    assert Settings()["tone"] == "formal"
    assert Settings()["model"] == "smart"


def test_broken_or_unknown_settings_are_ignored(tmp_path):
    (tmp_path / "settings.json").write_text('{"tone": "pirate", "extra": 1, "model": ["fast"]}')
    assert Settings()["tone"] == "live"
    assert Settings()["model"] == "fast"
    (tmp_path / "settings.json").write_text("not json")
    assert Settings()["tone"] == "live"


def test_files_are_readable_only_by_the_user(tmp_path):
    Settings().update(tone="formal")
    History().add("translate", "привет", "hi")
    for name in ("settings.json", "history.json"):
        assert stat.S_IMODE((tmp_path / name).stat().st_mode) == 0o600
    assert sorted(p.name for p in tmp_path.iterdir()) == ["history.json", "settings.json"]  # no temp files left


def test_history_moves_repeats_up_and_is_limited():
    history = History()
    for i in range(HISTORY_LIMIT + 5):
        history.add("translate", f"text {i}", "x")
    history.add("translate", "text 20", "new")
    assert len(history.items) == HISTORY_LIMIT
    assert history.items[0]["out"] == "new"
    assert [h["src"] for h in history.items].count("text 20") == 1
    assert History().items == history.items


def test_history_skips_broken_entries_and_clears(tmp_path):
    good = {"mode": "translate", "src": "a", "out": "b"}
    (tmp_path / "history.json").write_text(json.dumps([good, {"src": "only"}, 7]))
    history = History()
    assert history.items == [good]
    history.clear()
    assert not (tmp_path / "history.json").exists()
    history.clear()  # nothing to delete: no error
