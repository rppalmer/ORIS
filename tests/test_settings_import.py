"""Tests for building the settings file from an existing `.env`."""

from pathlib import Path

import pytest

from oris.config import load_settings
from oris.settings_import import import_settings

ENV = """\
# a comment
LOCAL_LLM_BASE_URL=http://127.0.0.1:8000/v1
LOCAL_LLM_MODEL="Qwen3.5-35B-A3B"
LOCAL_LLM_API_KEY='secret-key'
LOCAL_LLM_TIMEOUT_SECONDS=600
LANGSMITH_TRACING=false
TAVILY_API_KEY=left-over
NET_RAZOR_PYTHON_EXECUTABLE=~/net-razor/.venv/bin/python
"""


def test_every_oris_setting_in_the_env_reaches_the_settings_file(
    tmp_path: Path,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(ENV)
    settings_file = tmp_path / "settings.json"

    ignored = import_settings(env_file, settings_file)

    settings = load_settings(settings_file)
    assert settings.local_llm_model == "Qwen3.5-35B-A3B"
    assert settings.local_llm_api_key.get_secret_value() == "secret-key"
    assert settings.local_llm_timeout_seconds == 600
    assert settings.net_razor_python_executable == (
        Path.home() / "net-razor/.venv/bin/python"
    )
    assert ignored == ["TAVILY_API_KEY"]


def test_an_existing_settings_file_is_never_overwritten(tmp_path: Path) -> None:
    """Running the import twice must not undo changes made on the page."""
    env_file = tmp_path / ".env"
    env_file.write_text(ENV)
    settings_file = tmp_path / "settings.json"
    settings_file.write_text("{}")

    with pytest.raises(FileExistsError):
        import_settings(env_file, settings_file)
    assert settings_file.read_text() == "{}"


def test_langsmith_tracing_in_the_env_is_refused(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        ENV.replace("LANGSMITH_TRACING=false", "LANGSMITH_TRACING=true")
    )

    with pytest.raises(ValueError, match="LangSmith"):
        import_settings(env_file, tmp_path / "settings.json")
    assert not (tmp_path / "settings.json").exists()
