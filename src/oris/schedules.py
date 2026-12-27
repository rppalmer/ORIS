"""Validated configuration for scheduled ORIS jobs."""

import tomllib
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apscheduler.triggers.cron import CronTrigger
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from oris.config import ORIS_HOME, NonEmptyString
from oris.search import SearchCategory

JobId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]


class ScheduledJob(BaseModel):
    """Settings shared by every allowlisted scheduled job."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    id: JobId
    enabled: bool
    cron: NonEmptyString


class WebResearchScheduledJob(ScheduledJob):
    """One scheduled Web Research job."""

    task: Literal["web_research"]
    prompt: NonEmptyString
    date_window: Literal["previous_day"]
    search_category: SearchCategory


class PodcastCatchUpScheduledJob(ScheduledJob):
    """One scheduled Podcast Catch-up job.

    `max_episodes` is an ORIS budget rather than a Net-Razor one: Net-Razor caps
    per feed and cannot know what a single run can afford. It is stated here so
    the cost of a run is visible in the schedule file and in its history, and
    because it and the cron interval are related — a run that transcribes its
    whole budget can last a long time, and a job still running when its next
    firing is due has that firing skipped in silence.
    """

    task: Literal["podcast_catch_up"]
    days: int
    max_episodes: int


ConfiguredScheduledJob = Annotated[
    WebResearchScheduledJob | PodcastCatchUpScheduledJob,
    Field(discriminator="task"),
]


class ScheduleConfig(BaseModel):
    """Complete project-owned schedule configuration."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    timezone: NonEmptyString
    jobs: tuple[ConfiguredScheduledJob, ...] = ()

    @field_validator("timezone")
    @classmethod
    def require_known_timezone(cls, value: str) -> str:
        """Reject time zones unavailable to the local runtime."""
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"Unknown timezone: {value}") from error
        return value

    @model_validator(mode="after")
    def require_unique_job_ids(self) -> Self:
        """Keep job identifiers unambiguous."""
        job_ids = [job.id for job in self.jobs]
        duplicate_ids = sorted(
            job_id for job_id in set(job_ids) if job_ids.count(job_id) > 1
        )
        if duplicate_ids:
            raise ValueError(f"Duplicate job IDs: {', '.join(duplicate_ids)}")
        return self


DEFAULT_SCHEDULE_FILE = ORIS_HOME / "schedules.toml"
"""Where the schedule lives: beside `settings.json`, because the jobs are each user's own.

The repository carries `schedules.example.toml` to copy from, the way it
carries `settings.example.json`. Kept out of the checkout so editing a job never makes
the checkout differ from the repository.

One constant rather than the same literal in each caller, so a command that
shows the schedule cannot end up reading a different file from the one the
scheduler runs.
"""


def next_run_time(cron: str, timezone: str, *, after: datetime) -> datetime:
    """When a cron expression next fires, in its own timezone.

    Raises `ValueError` for an expression this cannot read. The schedule file
    only checks that `cron` is a non-empty string, so a malformed one loads
    happily and fails later when the scheduler starts. Anything showing a
    schedule has to be able to name the line that is wrong rather than fall
    over on it.
    """
    trigger = CronTrigger.from_crontab(cron, timezone=ZoneInfo(timezone))
    when = trigger.get_next_fire_time(None, after)
    if when is None:
        raise ValueError(f"Cron expression never fires: {cron}")
    return when


def job_next_run(
    job: ScheduledJob,
    timezone: str,
    *,
    after: datetime,
) -> datetime | None:
    """When a job next fires, or None for a job that is switched off.

    A disabled job gets no time at all. Computing one would be accurate about
    the cron and wrong about what will happen. Raises `ValueError` for a cron
    this cannot read, as `next_run_time` does.
    """
    if not job.enabled:
        return None
    return next_run_time(job.cron, timezone, after=after)


def load_schedule_config(path: Path = DEFAULT_SCHEDULE_FILE) -> ScheduleConfig:
    """Load and validate a TOML schedule file."""
    with path.open("rb") as schedule_file:
        values = tomllib.load(schedule_file)
    return ScheduleConfig.model_validate(values)
