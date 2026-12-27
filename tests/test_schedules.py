"""Tests for project-owned schedule configuration."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from oris.schedules import ScheduleConfig, next_run_time


def _news_job(**changes: Any) -> dict[str, Any]:
    return {
        "id": "weekday-ai-news",
        "enabled": False,
        "cron": "0 7 * * mon-fri",
        "task": "web_research",
        "prompt": "Research important AI-agent developments from yesterday.",
        "date_window": "previous_day",
        "search_category": "news",
    } | changes


def test_example_settings_hold_a_valid_schedule() -> None:
    """A user who copies the example gets jobs the scheduler accepts."""
    example = Path(__file__).parents[1] / "settings.example.json"

    config = ScheduleConfig.model_validate(json.loads(example.read_text())["schedule"])

    assert config.timezone == "America/Detroit"
    assert [job.task for job in config.jobs] == [
        "web_research",
        "podcast_catch_up",
        "community_research",
    ]


def test_a_web_research_job_is_read_into_immutable_settings() -> None:
    """A valid Web Research job keeps every field it was given."""
    config = ScheduleConfig.model_validate(
        {"timezone": "America/Detroit", "jobs": [_news_job()]}
    )

    job = config.jobs[0]
    assert job.task == "web_research"
    assert job.enabled is False
    assert job.date_window == "previous_day"
    assert job.search_category == "news"


def test_a_podcast_job_states_its_own_run_budget() -> None:
    """A podcast job's cost is visible in the settings rather than in the code."""
    config = ScheduleConfig.model_validate(
        {
            "jobs": [
                {
                    "id": "nightly-podcasts",
                    "enabled": True,
                    "cron": "0 6 * * *",
                    "task": "podcast_catch_up",
                    "days": 1,
                    "max_episodes": 5,
                }
            ]
        }
    )

    assert config.jobs[0].max_episodes == 5


def test_a_community_job_needs_at_least_one_term() -> None:
    """A term list is the job; an empty one would run and report nothing."""
    job = {
        "id": "daily",
        "enabled": True,
        "cron": "0 2 * * *",
        "task": "community_research",
    }

    config = ScheduleConfig.model_validate({"jobs": [job | {"terms": ["LangGraph"]}]})

    assert config.jobs[0].terms == ("LangGraph",)
    with pytest.raises(ValidationError, match="at least 1"):
        ScheduleConfig.model_validate({"jobs": [job | {"terms": []}]})


def test_schedule_rejects_duplicate_job_ids() -> None:
    """Every job must have an unambiguous identifier."""
    with pytest.raises(ValidationError, match="Duplicate job IDs: weekday-ai-news"):
        ScheduleConfig.model_validate(
            {"jobs": [_news_job(), _news_job(cron="0 8 * * *")]}
        )


def test_schedule_rejects_unknown_timezone() -> None:
    """Schedule calculations require a known time zone."""
    with pytest.raises(ValidationError, match="Unknown timezone"):
        ScheduleConfig.model_validate({"timezone": "Not/A-Time-Zone"})


def test_schedule_rejects_unapproved_tasks() -> None:
    """Configuration cannot name arbitrary executables or callables."""
    with pytest.raises(ValidationError, match="web_research"):
        ScheduleConfig.model_validate({"jobs": [_news_job(task="shell_command")]})


def test_schedule_rejects_a_cron_it_cannot_read() -> None:
    """A bad cron is refused when it is saved, not found when the scheduler starts."""
    with pytest.raises(ValidationError, match="Wrong number of fields"):
        ScheduleConfig.model_validate({"jobs": [_news_job(cron="not a cron")]})


def test_next_run_time_is_in_the_schedule_timezone() -> None:
    """A schedule written for Detroit must not be answered in UTC."""
    detroit = ZoneInfo("America/Detroit")

    when = next_run_time(
        "0 7 * * mon-fri",
        "America/Detroit",
        after=datetime(2026, 8, 31, 8, 0, tzinfo=detroit),
    )

    assert when == datetime(2026, 9, 1, 7, 0, tzinfo=detroit)


def test_next_run_time_skips_the_weekend_for_a_weekday_job() -> None:
    """The point of showing it is catching a cron that means something else."""
    detroit = ZoneInfo("America/Detroit")

    when = next_run_time(
        "0 7 * * mon-fri",
        "America/Detroit",
        after=datetime(2026, 9, 4, 8, 0, tzinfo=detroit),
    )

    assert when.strftime("%a") == "Mon"
