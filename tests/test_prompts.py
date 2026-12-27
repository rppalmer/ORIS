"""Tests for choosing between a shipped system prompt and the user's edit."""

from collections.abc import Iterator

import pytest

from oris.prompts import PROMPTS, shipped_prompt, system_prompt, use_edited_prompts


@pytest.fixture(autouse=True)
def _no_edits_left_behind() -> Iterator[None]:
    yield
    use_edited_prompts({})


def test_every_listed_prompt_ships_with_text() -> None:
    """The page lists these names, so each must have a non-empty shipped file."""
    assert all(shipped_prompt(name) for name in PROMPTS)


def test_an_edit_replaces_only_its_own_prompt() -> None:
    use_edited_prompts({"routing": "Edited routing."})

    assert system_prompt("routing") == "Edited routing."
    assert system_prompt("direct_chat") == shipped_prompt("direct_chat")
