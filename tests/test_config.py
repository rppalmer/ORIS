"""Tests for validated application configuration."""

import stat
from pathlib import Path

import pytest
from pydantic import ValidationError

from oris.config import ORIS_HOME, Settings, load_settings, save_settings

VALID_TEST_SETTINGS = {
    "local_llm_base_url": "http://llm.test/v1",
    "local_llm_model": "local-test-model",
    "local_llm_api_key": "local-test-key",
    "local_llm_timeout_seconds": "45",
}


def test_settings_accept_valid_explicit_values() -> None:
    """Tests construct settings directly, without reading any file."""
    settings = Settings(**VALID_TEST_SETTINGS)

    assert str(settings.local_llm_base_url) == "http://llm.test/v1"
    assert settings.local_llm_model == "local-test-model"
    assert settings.local_llm_timeout_seconds == 45
    assert settings.local_tracing_enabled is False
    assert str(settings.phoenix_collector_endpoint) == (
        "http://127.0.0.1:6006/v1/traces"
    )
    assert settings.checkpoint_database_path == ORIS_HOME / "data/checkpoints.sqlite"
    assert settings.knowledge_database_path == ORIS_HOME / "data/knowledge.sqlite"
    assert settings.net_razor_python_executable is None


def test_a_misspelt_setting_is_refused() -> None:
    """Ignored, it would leave the person believing a setting had changed."""
    with pytest.raises(ValidationError, match="local_llm_timeout"):
        Settings(**VALID_TEST_SETTINGS, local_llm_timeout=10)


def test_a_server_that_is_off_offers_no_interpreter() -> None:
    """Off means never started, even with a path configured."""
    settings = Settings(
        **VALID_TEST_SETTINGS,
        net_razor_python_executable="/path/to/net-razor/.venv/bin/python",
        net_razor_enabled=False,
        threatsyft_python_executable="/path/to/threatsyft/.venv/bin/python",
    )

    assert settings.net_razor_executable is None
    assert settings.threatsyft_executable == Path(
        "/path/to/threatsyft/.venv/bin/python"
    )


def test_secrets_are_masked_in_settings_representation() -> None:
    """Secret values do not appear in routine settings diagnostics."""
    settings = Settings(**VALID_TEST_SETTINGS)

    assert "local-test-key" not in repr(settings)


def test_missing_settings_name_each_required_setting() -> None:
    """Startup errors identify all missing required configuration."""
    with pytest.raises(ValidationError) as error:
        Settings()

    error_text = str(error.value)
    assert "local_llm_base_url" in error_text
    assert "local_llm_model" in error_text
    assert "local_llm_api_key" in error_text
    assert "net_syphon_python_executable" not in error_text


def test_langsmith_tracing_in_the_environment_stops_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The LangSmith library reads this variable itself, past any settings file."""
    path = tmp_path / "settings.json"
    save_settings(Settings(**VALID_TEST_SETTINGS), path)
    monkeypatch.setenv("LANGSMITH_TRACING", "true")

    with pytest.raises(RuntimeError, match="LANGSMITH_TRACING"):
        load_settings(path)


def test_local_llm_timeout_must_be_positive() -> None:
    """A non-positive timeout cannot disable the request boundary."""
    values = {**VALID_TEST_SETTINGS, "local_llm_timeout_seconds": "0"}

    with pytest.raises(ValidationError, match="local_llm_timeout_seconds"):
        Settings(**values)


def test_validation_errors_hide_raw_input_values() -> None:
    """Configuration failures do not echo credentials from the input."""
    values = {**VALID_TEST_SETTINGS, "local_llm_timeout_seconds": "0"}

    with pytest.raises(ValidationError) as error:
        Settings(**values)

    error_text = str(error.value)
    assert "local-test-key" not in error_text
    assert "input_value" not in error_text


def test_a_missing_settings_file_names_the_import_command(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="oris-settings import"):
        load_settings(tmp_path / "settings.json")


def test_saved_settings_come_back_whole_and_private(tmp_path: Path) -> None:
    """The key is masked everywhere but the file, and the file is owner-only."""
    path = tmp_path / "settings.json"
    settings = Settings(**VALID_TEST_SETTINGS, net_syphon_enabled=False)

    save_settings(settings, path)

    assert load_settings(path) == settings
    assert load_settings(path).local_llm_api_key.get_secret_value() == (
        "local-test-key"
    )
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert not path.with_name("settings.json.tmp").exists()


def test_the_trace_database_follows_the_phoenix_directory() -> None:
    """One directory setting keeps the reader and the collector together."""
    settings = Settings(**VALID_TEST_SETTINGS)
    moved = Settings(**VALID_TEST_SETTINGS, phoenix_working_directory="/var/phoenix")

    assert settings.trace_database_path == ORIS_HOME / "traces/phoenix/phoenix.db"
    assert moved.trace_database_path == Path("/var/phoenix/phoenix.db")


def test_storage_paths_do_not_depend_on_the_working_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Two ORIS processes must reach one store however they were started.

    The interactive session runs from wherever the user happens to be and the
    scheduler runs from its LaunchAgent's directory. While the defaults were
    relative each of them built a private conversation history and knowledge
    index, and nothing reported it: `/recall` just stopped finding answers.
    """
    from_the_project = Settings(**VALID_TEST_SETTINGS)
    monkeypatch.chdir(tmp_path)
    from_elsewhere = Settings(**VALID_TEST_SETTINGS)

    for name in (
        "checkpoint_database_path",
        "knowledge_database_path",
        "threat_report_directory",
        "phoenix_working_directory",
    ):
        assert getattr(from_the_project, name).is_absolute()
        assert getattr(from_the_project, name) == getattr(from_elsewhere, name)


def test_a_configured_path_expands_a_leading_home_shortcut() -> None:
    """`~/…` is how these paths get written, and Path keeps `~` literal.

    Unexpanded it names a directory called `~` beside the working directory,
    which is the same invisible split the absolute defaults exist to close.
    """
    settings = Settings(
        **VALID_TEST_SETTINGS,
        knowledge_database_path="~/elsewhere/knowledge.sqlite",
    )

    assert (
        settings.knowledge_database_path == Path.home() / "elsewhere/knowledge.sqlite"
    )


def test_the_phoenix_url_is_derived_from_the_collector_endpoint() -> None:
    """One address is configured; the UI is the same server without the path."""
    settings = Settings(
        **VALID_TEST_SETTINGS,
        phoenix_collector_endpoint="http://127.0.0.1:7000/v1/traces",
    )

    assert settings.phoenix_url == "http://127.0.0.1:7000"
