"""Validated application configuration, read from one settings file."""

import json
import os
from pathlib import Path
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    StringConstraints,
    field_validator,
)

from oris.prompts import PROMPTS, shipped_prompt
from oris.schedules import ScheduleConfig

NonEmptyString = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]
NonEmptySecret = Annotated[SecretStr, Field(min_length=1)]
ConfiguredPath = Annotated[Path, AfterValidator(Path.expanduser)]
"""A configured path, with a leading `~` resolved to the home directory.

`Path` keeps `~` as an ordinary character, so an override written the way people
actually write it would silently create a directory named `~` beside whatever
the process was started in — the same invisible split this file exists to close.
"""

ORIS_HOME = Path.home() / ".oris"
"""Where ORIS keeps the data and credentials it owns, and the one fixed anchor.

A relative default resolves against whatever directory the process was started
in, so the interactive session, the scheduler under its LaunchAgent, and a
shell one level down each quietly built their own conversation history and
knowledge index. Nothing reported the split; `/recall` simply stopped finding
yesterday's answers. Every path below is absolute for that reason, and the
settings file can still point one elsewhere, which is how an existing
installation keeps the directories it already has.
"""

SETTINGS_FILE = ORIS_HOME / "settings.json"
"""Every ORIS setting, in one file the web site's Settings page reads and writes.

Nothing else overrides it, so the page always shows what ORIS is using
(ADR 004). It holds the model API key, so it is readable only by its owner.
"""

DEFAULT_LLM_TIMEOUT_SECONDS = 600.0
"""How long one model call may take before the client gives up.

Raised from 120 on 2026-08-27 after measuring the Community Research synthesis
call. It prefills about 12,000 evidence tokens and then generates up to a few
thousand. Observed wall times for the same request on the same evidence ranged
from 58 to 108 seconds, which put the old default inside the run-to-run spread
rather than above it.

Raised again to 600 on 2026-09-08, when Web Research overtook it. Measured on
the deployed Qwen3.5-35B-A3B, synthesising real evidence batches: 8,026 input
tokens took 29 seconds, 18,551 took 58, and 44,867 took 170. Cost tracks total
input tokens and nothing else -- two pages at 50,000 characters and five at
20,000 are the same token count and finish within four seconds of each other.

What ORIS actually sends is the 18,551 token batch, so this is not sized to a
call it makes every day. It is sized so that the slowest call the hardware will
accept still completes. That bound is memory rather than time: oMLX's prefill
guard rejected the 44,867 token prompt outright on a later attempt, and 170
seconds is what one costs when it is accepted. See
`oris.net_syphon.MAX_CONTEXT_CHARACTERS_PER_PAGE`.

A timeout that fires mid-generation loses the whole call: there is no partial
answer to keep, and the fan-out that produced the evidence has already been
paid for. This is a backstop against a hung server, so it belongs well clear of
normal variation rather than close to it.
"""

DEFAULT_MAX_HISTORY_TOKENS = 8000
"""Conversation tokens sent to the model per turn, excluding the system prompt.

Sized for the smallest context window ORIS is expected to run against, leaving
room for the system prompt and the reserved completion budget.
"""


class Settings(BaseModel):
    """Every ORIS setting. The field names are the settings file's keys."""

    # A misspelt key is an error rather than silently ignored, so a setting the
    # person thinks they changed cannot quietly keep its default.
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    local_llm_base_url: HttpUrl
    local_llm_model: NonEmptyString
    local_llm_api_key: NonEmptySecret
    local_llm_timeout_seconds: float = Field(default=DEFAULT_LLM_TIMEOUT_SECONDS, gt=0)
    local_llm_max_history_tokens: int = Field(default=DEFAULT_MAX_HISTORY_TOKENS, gt=0)
    local_tracing_enabled: bool = False
    phoenix_collector_endpoint: HttpUrl = HttpUrl("http://127.0.0.1:6006/v1/traces")
    # A server that is off is never started; the feature that needs it says so.
    net_syphon_enabled: bool = True
    net_syphon_python_executable: ConfiguredPath | None = None
    net_razor_enabled: bool = True
    net_razor_python_executable: ConfiguredPath | None = None
    threatsyft_enabled: bool = True
    threatsyft_python_executable: ConfiguredPath | None = None
    threatsyft_root: ConfiguredPath | None = None
    threat_report_retention_days: int = Field(default=30, ge=1)
    # The single definition of the trace directory: `oris-phoenix` derives the
    # collector's environment from it, so the directory ORIS reads and the one
    # the collector writes cannot drift.
    phoenix_working_directory: ConfiguredPath = ORIS_HOME / "traces" / "phoenix"
    checkpoint_database_path: ConfiguredPath = ORIS_HOME / "data" / "checkpoints.sqlite"
    knowledge_database_path: ConfiguredPath = ORIS_HOME / "data" / "knowledge.sqlite"
    read_state_database_path: ConfiguredPath = ORIS_HOME / "data" / "read_state.sqlite"
    threat_report_directory: ConfiguredPath = ORIS_HOME / "artifacts" / "threat"
    # The scheduled jobs. A new installation has none until some are added.
    schedule: ScheduleConfig = ScheduleConfig()
    # Only the system prompts that differ from the shipped ones (ADR 005).
    prompts: dict[str, NonEmptyString] = {}

    @field_validator("prompts")
    @classmethod
    def keep_only_edited_prompts(cls, prompts: dict[str, str]) -> dict[str, str]:
        """Refuse a name ORIS does not use, and drop text equal to the shipped prompt.

        Dropping it is what makes Reset work: the page puts the shipped text
        back, and the next save forgets the edit.
        """
        unknown = sorted(set(prompts) - set(PROMPTS))
        if unknown:
            raise ValueError(f"Not a prompt ORIS uses: {', '.join(unknown)}")
        return {
            name: text for name, text in prompts.items() if text != shipped_prompt(name)
        }

    @property
    def net_syphon_executable(self) -> Path | None:
        """Net-Syphon's interpreter, or None while it is off or unset."""
        return self.net_syphon_python_executable if self.net_syphon_enabled else None

    @property
    def net_razor_executable(self) -> Path | None:
        """Net-Razor's interpreter, or None while it is off or unset."""
        return self.net_razor_python_executable if self.net_razor_enabled else None

    @property
    def threatsyft_executable(self) -> Path | None:
        """ThreatSyft's interpreter, or None while it is off or unset."""
        return self.threatsyft_python_executable if self.threatsyft_enabled else None

    @property
    def trace_database_path(self) -> Path:
        """Phoenix's SQLite file, whether or not Phoenix is currently running."""
        return self.phoenix_working_directory / "phoenix.db"

    @property
    def phoenix_url(self) -> str:
        """The Phoenix UI, derived from the endpoint traces are already sent to."""
        endpoint = str(self.phoenix_collector_endpoint)
        return endpoint.removesuffix("/v1/traces").rstrip("/")


def settings_json(settings: Settings) -> str:
    """The settings as the file stores them, with the API key in the clear.

    The key is masked everywhere else, so writing it is the one place it is
    revealed, and only into a file readable by its owner.
    """
    values = settings.model_dump(mode="json")
    values["local_llm_api_key"] = settings.local_llm_api_key.get_secret_value()
    return json.dumps(values, indent=2) + "\n"


def save_settings(settings: Settings, path: Path = SETTINGS_FILE) -> None:
    """Replace the settings file in one step, readable only by its owner.

    Written beside the real file and renamed over it, so a crash mid-save
    leaves the old settings rather than half of the new ones.
    """
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(settings_json(settings))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def refuse_langsmith_tracing() -> None:
    """Refuse to start if the environment would send traces to LangSmith.

    `LANGSMITH_TRACING` is read by the LangSmith library itself, straight from
    the process environment, so the settings file cannot override it. ORIS
    keeps traces on this machine (ADR 001).
    """
    value = os.environ.get("LANGSMITH_TRACING", "").strip().lower()
    if value in {"1", "true", "t", "yes", "y", "on"}:
        raise RuntimeError(
            "LANGSMITH_TRACING is set in the environment. ORIS keeps traces on "
            "this machine, so unset it before starting ORIS."
        )


def load_settings(path: Path = SETTINGS_FILE) -> Settings:
    """Load and validate settings explicitly at application startup."""
    refuse_langsmith_tracing()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise FileNotFoundError(
            f"No settings file at {path}. Run `oris-settings import` once to build "
            "it from your existing .env."
        ) from None
    return Settings.model_validate_json(text)
