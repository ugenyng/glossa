import pytest

from glossa import prompts


@pytest.mark.parametrize("text, expected", [
    ("Привет, как дела?", True),
    ("Дякую за оновлення!", True),
    ("Закинь это в Slack", True),
    ("Hello there", False),
    ("你好", False),
    ("123 !?", False),
    ("", False),
])
def test_is_cyrillic(text, expected):
    assert prompts.is_cyrillic(text) is expected


def test_direction():
    assert "into English" in prompts.system_prompt("translate", "Привет")
    assert prompts.system_prompt("translate", "Hello") == prompts.TO_RUSSIAN
    assert "into English" in prompts.system_prompt("translate", "Hola", direction="en")
    assert prompts.system_prompt("translate", "Hello", lang="uk") == prompts.TO_UKRAINIAN


def test_check_keeps_the_language_even_with_a_target_language():
    assert prompts.system_prompt("check", "Привет", lang="uk") == prompts.CHECK


def test_tone():
    assert "formal tone" in prompts.system_prompt("translate", "Привет", tone="formal")
    assert prompts.LIVE_STYLE in prompts.system_prompt("translate", "Привет", tone="live")


def test_refine_sends_both_versions_and_the_request():
    message = prompts.refine_message("Привет", "Hello", "shorter")
    assert all(part in message for part in ("Привет", "Hello", "shorter"))
