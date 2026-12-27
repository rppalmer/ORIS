"""Tests for moving `.env` and `schedules.toml` into the settings file."""

from pathlib import Path

import pytest

from oris.config import Settings, load_settings, save_settings
from oris.settings_import import import_schedule, import_settings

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


SCHEDULE = """\
timezone = "America/Detroit"

[[jobs]]
id = "overnight-podcast-catch-up"
enabled = true
cron = "0 3-6 * * *"
task = "podcast_catch_up"
days = 3
max_episodes = 8
"""


def test_the_jobs_move_into_the_settings_file_once(tmp_path: Path) -> None:
    """The old file goes, and a second run cannot replace jobs edited since."""
    schedule_file = tmp_path / "schedules.toml"
    schedule_file.write_text(SCHEDULE)
    settings_file = tmp_path / "settings.json"
    save_settings(
        Settings(
            local_llm_base_url="http://llm.test/v1",
            local_llm_model="model-a",
            local_llm_api_key="secret-key",
        ),
        settings_file,
    )

    import_schedule(schedule_file, settings_file)

    settings = load_settings(settings_file)
    assert settings.schedule.timezone == "America/Detroit"
    assert settings.schedule.jobs[0].max_episodes == 8
    assert settings.local_llm_api_key.get_secret_value() == "secret-key"
    assert not schedule_file.exists()

    schedule_file.write_text(SCHEDULE.replace("days = 3", "days = 9"))
    with pytest.raises(FileExistsError):
        import_schedule(schedule_file, settings_file)
    assert load_settings(settings_file) == settings
