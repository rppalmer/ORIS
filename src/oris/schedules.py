"""Validated configuration for scheduled ORIS jobs, the `schedule` setting."""

from datetime import datetime
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apscheduler.triggers.cron import CronTrigger
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from oris.search import SearchCategory

JobId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]


def _readable_cron(value: str) -> str:
    # Checked here so a bad line is refused when it is saved, not found when
    # the scheduler next starts.
    CronTrigger.from_crontab(value, timezone="UTC")
    return value


Cron = Annotated[str, AfterValidator(_readable_cron)]
Prompt = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ScheduledJob(BaseModel):
    """Settings shared by every allowlisted scheduled job."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    id: JobId
    enabled: bool
    cron: Cron


class WebResearchScheduledJob(ScheduledJob):
    """One scheduled Web Research job."""

    task: Literal["web_research"]
    prompt: Prompt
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


class CommunityResearchScheduledJob(ScheduledJob):
    """One scheduled Community Research job over a list of terms.

    Each term is researched on its own and gets its own section, because one
    busy subject crowds the rest out of a shared call. Each item is reported
    once per term: a run leaves out what an earlier run already reported.
    """

    task: Literal["community_research"]
    terms: tuple[Prompt, ...] = Field(min_length=1)


ConfiguredScheduledJob = Annotated[
    WebResearchScheduledJob
    | PodcastCatchUpScheduledJob
    | CommunityResearchScheduledJob,
    Field(discriminator="task"),
]


class ScheduleConfig(BaseModel):
    """Complete project-owned schedule configuration."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    timezone: str = "UTC"
    jobs: tuple[ConfiguredScheduledJob, ...] = ()

    @field_validator("timezone")
    @classmethod
    def require_known_timezone(cls, value: str) -> str:
        """Reject time zones unavailable to the local runtime."""
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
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


def next_run_time(cron: str, timezone: str, *, after: datetime) -> datetime:
    """When a cron expression next fires, in its own timezone.

    Raises `ValueError` for an expression that never fires, such as one for
    30 February, which reads correctly and so passes the schedule's checks.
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
    that never fires, as `next_run_time` does.
    """
    if not job.enabled:
        return None
    return next_run_time(job.cron, timezone, after=after)
