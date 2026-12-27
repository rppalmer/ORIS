"""`oris-settings`: move older settings files into `settings.json`, once each.

Run as the account that runs ORIS (ADR 004). `import` builds the settings file
from `.env`, and `import-schedule` adds the jobs from `schedules.toml`. Neither
overwrites what it would replace, so running one twice cannot undo changes made
on the Settings page since.
"""

import argparse
import tomllib
from pathlib import Path

from pydantic import ValidationError

from oris.config import ORIS_HOME, SETTINGS_FILE, Settings, load_settings, save_settings

ENV_FILE = ORIS_HOME / ".env"
SCHEDULE_FILE = ORIS_HOME / "schedules.toml"

SETTING_FOR_VARIABLE = {
    "LOCAL_LLM_BASE_URL": "local_llm_base_url",
    "LOCAL_LLM_MODEL": "local_llm_model",
    "LOCAL_LLM_API_KEY": "local_llm_api_key",
    "LOCAL_LLM_TIMEOUT_SECONDS": "local_llm_timeout_seconds",
    "LOCAL_LLM_MAX_HISTORY_TOKENS": "local_llm_max_history_tokens",
    "LOCAL_TRACING_ENABLED": "local_tracing_enabled",
    "PHOENIX_COLLECTOR_ENDPOINT": "phoenix_collector_endpoint",
    "NET_SYPHON_PYTHON_EXECUTABLE": "net_syphon_python_executable",
    "NET_RAZOR_PYTHON_EXECUTABLE": "net_razor_python_executable",
    "THREATSYFT_PYTHON_EXECUTABLE": "threatsyft_python_executable",
    "THREATSYFT_ROOT": "threatsyft_root",
    "ORIS_THREAT_REPORT_RETENTION_DAYS": "threat_report_retention_days",
    "PHOENIX_WORKING_DIR": "phoenix_working_directory",
    "ORIS_CHECKPOINT_DB_PATH": "checkpoint_database_path",
    "ORIS_KNOWLEDGE_DB_PATH": "knowledge_database_path",
    "ORIS_READ_STATE_DB_PATH": "read_state_database_path",
    "ORIS_THREAT_REPORT_DIR": "threat_report_directory",
}
"""Each `.env` variable ORIS read, and the setting it becomes."""


def read_env_file(path: Path) -> dict[str, str]:
    """The `KEY=value` lines of a `.env` file, as ORIS's `.env` files wrote them."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.removeprefix("export ").partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[name.strip()] = value
    return values


def import_settings(env_file: Path, settings_file: Path) -> list[str]:
    """Write the settings file from `env_file`, and name what was left behind.

    Raises `FileExistsError` if the settings file exists, and `ValueError` if
    the `.env` asked for LangSmith tracing, which ORIS never allowed.
    """
    if settings_file.exists():
        raise FileExistsError(f"{settings_file} already exists; nothing was changed.")
    variables = read_env_file(env_file)
    if variables.get("LANGSMITH_TRACING", "false").strip().lower() not in {
        "",
        "0",
        "false",
        "f",
        "no",
        "n",
        "off",
    }:
        raise ValueError("The .env turns LangSmith tracing on, which ORIS refuses.")
    settings = Settings(
        **{
            SETTING_FOR_VARIABLE[name]: value
            for name, value in variables.items()
            if name in SETTING_FOR_VARIABLE
        }
    )
    save_settings(settings, settings_file)
    return sorted(
        name
        for name in variables
        if name not in SETTING_FOR_VARIABLE and name != "LANGSMITH_TRACING"
    )


def import_schedule(schedule_file: Path, settings_file: Path) -> None:
    """Add the jobs in `schedule_file` to the settings file, then delete it.

    Raises `FileExistsError` if the settings file already has jobs. Only jobs
    count: every save writes the schedule section, empty or not.
    """
    settings = load_settings(settings_file)
    if settings.schedule.jobs:
        raise FileExistsError(f"{settings_file} already has jobs; nothing was changed.")
    with schedule_file.open("rb") as file:
        schedule = tomllib.load(file)
    save_settings(
        Settings.model_validate({**settings.model_dump(), "schedule": schedule}),
        settings_file,
    )
    schedule_file.unlink()


def main() -> None:
    """Manage ORIS's settings file."""
    parser = argparse.ArgumentParser(prog="oris-settings", description=main.__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import", help=f"build {SETTINGS_FILE} once from {ENV_FILE}")
    commands.add_parser(
        "import-schedule", help=f"move the jobs in {SCHEDULE_FILE} into {SETTINGS_FILE}"
    )
    command = parser.parse_args().command

    if command == "import-schedule":
        try:
            import_schedule(SCHEDULE_FILE, SETTINGS_FILE)
        except (FileExistsError, FileNotFoundError, tomllib.TOMLDecodeError) as error:
            raise SystemExit(str(error)) from None
        except ValidationError as error:
            raise SystemExit(
                f"{SCHEDULE_FILE} has jobs ORIS cannot use:\n{error}"
            ) from None
        print(f"Moved the jobs into {SETTINGS_FILE} and deleted {SCHEDULE_FILE}.")
        print("Restart the scheduler and the site to use them.")
        return

    try:
        ignored = import_settings(ENV_FILE, SETTINGS_FILE)
    except (FileExistsError, FileNotFoundError, ValueError) as error:
        raise SystemExit(str(error)) from None
    except ValidationError as error:
        raise SystemExit(f"The .env has settings ORIS cannot use:\n{error}") from None
    print(f"Wrote {SETTINGS_FILE}.")
    if ignored:
        print(f"Not ORIS settings, so not copied: {', '.join(ignored)}.")
    print(f"Check the Settings page, then delete {ENV_FILE}; ORIS no longer reads it.")
