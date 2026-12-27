"""Manual execution and durable history for configured scheduled jobs."""

import argparse
import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from langgraph.graph.state import CompiledStateGraph
from pydantic import AwareDatetime, BaseModel, ConfigDict

from oris.config import load_settings
from oris.knowledge import KnowledgeDocument, KnowledgeRepository
from oris.podcast_catch_up import (
    PreparedPodcastCatchUpOutput,
    record_podcast_reads,
)
from oris.read_state import ProcessedItem, ProcessedItemStore
from oris.scheduled_run_history import DEFAULT_ROOT
from oris.schedules import (
    CommunityResearchScheduledJob,
    ConfiguredScheduledJob,
    JobId,
    PodcastCatchUpScheduledJob,
    ScheduleConfig,
    WebResearchScheduledJob,
)
from oris.search import SearchCategory


class ScheduledRunRecordBase(BaseModel):
    """History fields shared by every scheduled-job attempt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    job_id: JobId
    run_id: UUID
    started_at: AwareDatetime
    status: Literal["running", "succeeded", "failed", "cancelled"]
    finished_at: AwareDatetime | None = None
    report_path: str | None = None
    error: str | None = None


class ScheduledRunRecord(ScheduledRunRecordBase):
    """Durable history for one scheduled Web Research attempt."""

    task: Literal["web_research"]
    prompt: str
    search_category: SearchCategory
    start_date: date
    end_date: date


class PodcastCatchUpScheduledRunRecord(ScheduledRunRecordBase):
    """Durable history for one scheduled Podcast Catch-up attempt."""

    task: Literal["podcast_catch_up"]
    days: int
    max_episodes: int


class CommunityResearchScheduledRunRecord(ScheduledRunRecordBase):
    """Durable history for one scheduled Community Research attempt."""

    task: Literal["community_research"]
    terms: tuple[str, ...]


PodcastCatchUpBuilder = Callable[[], Awaitable[CompiledStateGraph]]
CommunityResearchBuilder = Callable[[], Awaitable[CompiledStateGraph]]


def _write_text_atomically(path: Path, content: str) -> None:
    """Replace a local run file without exposing partially written content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    try:
        temporary_path.write_text(content, encoding="utf-8")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def _write_run_record(
    path: Path,
    record: ScheduledRunRecordBase,
) -> None:
    """Persist one run record as readable JSON."""
    _write_text_atomically(path, f"{record.model_dump_json(indent=2)}\n")


def _format_web_research_report(
    job: WebResearchScheduledJob,
    run_id: UUID,
    start_date: date,
    end_date: date,
    result: dict,
) -> str:
    """Format a successful Web Research result as Markdown."""
    source_lines = "\n".join(
        f"{number}. [{source.title}]({source.url})"
        for number, source in enumerate(result["sources"], start=1)
    )
    return (
        f"# Scheduled research: {job.id}\n\n"
        f"- Run ID: `{run_id}`\n"
        f"- Prompt: {job.prompt}\n"
        f"- Search category: `{job.search_category}`\n"
        f"- Date range: `{start_date}` through `{end_date}` (end exclusive)\n\n"
        f"## Answer\n\n{result['answer'].answer}\n\n"
        f"## Sources\n\n{source_lines}\n"
    )


async def _run_scheduled_web_research_job(
    job: WebResearchScheduledJob,
    web_research_graph: CompiledStateGraph,
    knowledge_repository: KnowledgeRepository,
    *,
    current_date: date,
    artifact_root: Path = DEFAULT_ROOT,
) -> ScheduledRunRecord:
    """Run one enabled Web Research job and retain its outputs."""
    if not job.enabled:
        raise ValueError(f"Scheduled job is disabled: {job.id}")

    start_date = current_date - timedelta(days=1)
    end_date = current_date
    run_id = uuid4()
    started_at = datetime.now(UTC)
    run_stem = f"{started_at:%Y%m%dT%H%M%SZ}-{run_id}"
    job_directory = artifact_root / job.id
    record_path = job_directory / f"{run_stem}.json"
    report_path = job_directory / f"{run_stem}.md"
    relative_report_path = Path(job.id) / report_path.name

    record = ScheduledRunRecord(
        job_id=job.id,
        run_id=run_id,
        task=job.task,
        prompt=job.prompt,
        search_category=job.search_category,
        start_date=start_date,
        end_date=end_date,
        started_at=started_at,
        status="running",
    )
    _write_run_record(record_path, record)

    try:
        # The search this reaches is asynchronous so that it has a deadline at
        # all; an unbounded one here holds the job's only slot and every later
        # firing is skipped without a word.
        result = await web_research_graph.ainvoke(
            {
                "query": job.prompt,
                "search_category": job.search_category,
                "start_date": start_date,
                "end_date": end_date,
            }
        )
        report = _format_web_research_report(
            job,
            run_id,
            start_date,
            end_date,
            result,
        )
        _write_text_atomically(report_path, report)

        finished_at = datetime.now(UTC)
        knowledge_repository.add(
            KnowledgeDocument(
                document_id=str(run_id),
                source_type="scheduled_run",
                source_ref=str(relative_report_path),
                created_at=finished_at,
                title=f"Scheduled research: {job.id}",
                content=report,
            )
        )
    except asyncio.CancelledError:
        # Stopped on purpose, and recorded as such. A cancelled run that left
        # its record saying "running" would sit in `/runs` forever looking like
        # a job that never came back, which is the one thing a person reads
        # that list to find out.
        report_path.unlink(missing_ok=True)
        _write_run_record(
            record_path,
            record.model_copy(
                update={
                    "finished_at": datetime.now(UTC),
                    "status": "cancelled",
                    "error": "Stopped from the interface.",
                }
            ),
        )
        raise
    except Exception as error:
        report_path.unlink(missing_ok=True)
        failed_record = record.model_copy(
            update={
                "finished_at": datetime.now(UTC),
                "status": "failed",
                "error": f"{type(error).__name__}: {error}",
            }
        )
        _write_run_record(record_path, failed_record)
        raise

    succeeded_record = record.model_copy(
        update={
            "finished_at": finished_at,
            "status": "succeeded",
            "report_path": str(relative_report_path),
        }
    )
    _write_run_record(record_path, succeeded_record)
    return succeeded_record


async def run_scheduled_job_async(
    job: ConfiguredScheduledJob,
    web_research_graph: CompiledStateGraph,
    knowledge_repository: KnowledgeRepository,
    read_state: ProcessedItemStore,
    *,
    current_date: date,
    artifact_root: Path = DEFAULT_ROOT,
    build_podcast_catch_up: PodcastCatchUpBuilder | None = None,
    build_community_research: CommunityResearchBuilder | None = None,
) -> ScheduledRunRecordBase:
    """Run one configured job through its fixed specialist path.

    Asynchronous all the way down so that a caller can stop it. Both paths
    ultimately await a graph, and an `asyncio.run` in the middle of that turned
    the whole job into one uninterruptible block: an interface had to run it on
    a thread, and Python cannot interrupt a thread. Awaiting instead
    means cancellation reaches the graph and the record says cancelled.
    """
    if isinstance(job, WebResearchScheduledJob):
        return await _run_scheduled_web_research_job(
            job,
            web_research_graph,
            knowledge_repository,
            current_date=current_date,
            artifact_root=artifact_root,
        )
    if isinstance(job, CommunityResearchScheduledJob):
        if build_community_research is None:
            raise ValueError("Community Research dependencies are not configured")
        return await run_scheduled_community_research_job(
            job,
            build_community_research,
            knowledge_repository,
            read_state,
            artifact_root=artifact_root,
        )
    if build_podcast_catch_up is None:
        raise ValueError("Podcast Catch-up dependencies are not configured")
    return await run_scheduled_podcast_catch_up_job(
        job,
        build_podcast_catch_up,
        knowledge_repository,
        read_state,
        artifact_root=artifact_root,
    )


async def run_scheduled_community_research_job(
    job: CommunityResearchScheduledJob,
    build_community_research: CommunityResearchBuilder,
    knowledge_repository: KnowledgeRepository,
    read_state: ProcessedItemStore,
    *,
    artifact_root: Path = DEFAULT_ROOT,
) -> CommunityResearchScheduledRunRecord:
    """Research each term, keep one report, then remember what it reported.

    A term that fails gets a section saying so and the other terms still run.
    Its items are not remembered, so they come back next time. The run fails
    only when every term did.
    """
    if not job.enabled:
        raise ValueError(f"Scheduled job is disabled: {job.id}")

    run_id = uuid4()
    started_at = datetime.now(UTC)
    run_stem = f"{started_at:%Y%m%dT%H%M%SZ}-{run_id}"
    job_directory = artifact_root / job.id
    record_path = job_directory / f"{run_stem}.json"
    report_path = job_directory / f"{run_stem}.md"
    relative_report_path = Path(job.id) / report_path.name

    record = CommunityResearchScheduledRunRecord(
        job_id=job.id,
        run_id=run_id,
        task=job.task,
        terms=job.terms,
        started_at=started_at,
        status="running",
    )
    _write_run_record(record_path, record)

    try:
        graph = await build_community_research()
        sections: list[str] = []
        new_item_ids: list[str] = []
        failures: list[str] = []
        for term in job.terms:
            try:
                result = await graph.ainvoke({"topic": term, "new_items_only": True})
            except Exception as error:  # noqa: BLE001 -- reported in its section
                failures.append(f"{term}: {type(error).__name__}: {error}")
                sections.append(
                    f"## {term}\n\nThis term failed: {type(error).__name__}: "
                    f"{error}. Its items will be looked at again next run."
                )
                continue
            sections.append(f"## {term}\n\n{result['answer']}")
            new_item_ids.extend(result.get("new_item_ids", []))
        if len(failures) == len(job.terms):
            raise RuntimeError("; ".join(failures))

        report = (
            f"# Scheduled community research: {job.id}\n\n"
            f"- Run ID: `{run_id}`\n"
            f"- Terms: {', '.join(job.terms)}\n\n" + "\n\n".join(sections) + "\n"
        )
        _write_text_atomically(report_path, report)
        knowledge_repository.add(
            KnowledgeDocument(
                document_id=str(run_id),
                source_type="scheduled_run",
                source_ref=str(relative_report_path),
                created_at=datetime.now(UTC),
                title=f"Scheduled community research: {job.id}",
                content=report,
            )
        )
        # Last, after the report and the archive row have landed, so a crash
        # brings items back rather than hiding them unreported.
        read_state.record(
            ProcessedItem(source="community", item_id=item_id)
            for item_id in new_item_ids
        )
    except Exception as error:
        report_path.unlink(missing_ok=True)
        _write_run_record(
            record_path,
            record.model_copy(
                update={
                    "finished_at": datetime.now(UTC),
                    "status": "failed",
                    "error": f"{type(error).__name__}: {error}",
                }
            ),
        )
        raise

    succeeded_record = record.model_copy(
        update={
            "finished_at": datetime.now(UTC),
            "status": "succeeded",
            "report_path": str(relative_report_path),
        }
    )
    _write_run_record(record_path, succeeded_record)
    return succeeded_record


class UnknownScheduledJob(LookupError):
    """The named job is not in the schedule, or is switched off in it."""


def _resolve_job(
    job_id: str,
    schedule: ScheduleConfig,
) -> ConfiguredScheduledJob:
    """Find one runnable job by name, or say why it is not one.

    Naming a job and running it is wanted from several places -- the command
    line, the web site's Run now button, and `oris-run-scheduled` -- and each
    was one plausible re-derivation away from disagreeing about what "unknown
    job" means or whether a disabled job runs when asked for directly. It does not:
    disabled is a statement about the job, not about the scheduler.
    """
    job = next((item for item in schedule.jobs if item.id == job_id), None)
    if job is None:
        raise UnknownScheduledJob(f"Unknown scheduled job: {job_id}")
    if not job.enabled:
        raise UnknownScheduledJob(f"Scheduled job is disabled: {job_id}")
    return job


async def run_job_by_id_async(
    job_id: str,
    schedule: ScheduleConfig,
) -> ScheduledRunRecordBase:
    """Run one configured job by name from inside a running event loop."""
    job = _resolve_job(job_id, schedule)

    from oris.web_research_app import (
        build_community_research_graph,
        build_podcast_catch_up_preparation,
        knowledge_repository,
        read_state_store,
        web_research_graph,
    )

    return await run_scheduled_job_async(
        job,
        web_research_graph,
        knowledge_repository,
        read_state_store,
        current_date=datetime.now(ZoneInfo(schedule.timezone)).date(),
        build_podcast_catch_up=build_podcast_catch_up_preparation,
        build_community_research=build_community_research_graph,
    )


def run_job_by_id(job_id: str, schedule: ScheduleConfig) -> ScheduledRunRecordBase:
    """Run one configured job by name, for a caller with no event loop."""
    return asyncio.run(run_job_by_id_async(job_id, schedule))


def main() -> None:
    """Run one named job manually without starting a scheduler."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("job_id", help="Enabled job ID from the schedule setting")
    args = parser.parse_args()

    try:
        record = run_job_by_id(args.job_id, load_settings().schedule)
    except UnknownScheduledJob as error:
        parser.error(str(error))
    print(f"Scheduled run succeeded: {record.report_path}")


def _format_podcast_catch_up_report(
    job: PodcastCatchUpScheduledJob,
    run_id: UUID,
    result: PreparedPodcastCatchUpOutput,
) -> str:
    """Format one validated Podcast Catch-up result as Markdown.

    Every episode states where its transcript came from. A machine transcript
    gets names, acronyms, and version numbers wrong, and a reader who cannot
    tell which episodes were machine-transcribed will weigh a mangled product
    name exactly as heavily as one the publisher wrote down.
    """
    # The graph already rendered these, and chat prints the same string.
    # Rendering them again here would be the same document built twice from one
    # source, which is how the provenance wording came to exist in two places.
    episodes = result["answer"]

    titles_by_url = {episode["url"]: episode["title"] for episode in result["episodes"]}
    sources = (
        "\n".join(
            f"{number}. [{titles_by_url.get(url, url)}]({url})"
            for number, url in enumerate(result["cited_urls"], start=1)
        )
        or "No sources were cited."
    )
    caveats = "\n".join(f"- {caveat}" for caveat in result["caveats"]) or "None."

    return (
        f"# Scheduled podcast catch-up: {job.id}\n\n"
        f"- Run ID: `{run_id}`\n"
        f"- Lookback: `{job.days}` days\n"
        f"- Maximum episodes: `{job.max_episodes}`\n\n"
        f"## Episodes\n\n{episodes}\n\n"
        f"## Sources\n\n{sources}\n\n"
        f"## Caveats\n\n{caveats}\n"
    )


async def run_scheduled_podcast_catch_up_job(
    job: PodcastCatchUpScheduledJob,
    build_podcast_catch_up: PodcastCatchUpBuilder,
    knowledge_repository: KnowledgeRepository,
    read_state: ProcessedItemStore,
    *,
    artifact_root: Path = DEFAULT_ROOT,
) -> PodcastCatchUpScheduledRunRecord:
    """Run one podcast job, persist its report, then record what it read."""
    if not job.enabled:
        raise ValueError(f"Scheduled job is disabled: {job.id}")

    run_id = uuid4()
    started_at = datetime.now(UTC)
    run_stem = f"{started_at:%Y%m%dT%H%M%SZ}-{run_id}"
    job_directory = artifact_root / job.id
    record_path = job_directory / f"{run_stem}.json"
    report_path = job_directory / f"{run_stem}.md"
    relative_report_path = Path(job.id) / report_path.name

    record = PodcastCatchUpScheduledRunRecord(
        job_id=job.id,
        run_id=run_id,
        task=job.task,
        days=job.days,
        max_episodes=job.max_episodes,
        started_at=started_at,
        status="running",
    )
    _write_run_record(record_path, record)

    retained_record = record
    phase = "building Podcast Catch-up"
    try:
        preparation_graph = await build_podcast_catch_up()
        phase = "preparing Podcast Catch-up"
        result = await preparation_graph.ainvoke(
            {"days": job.days, "max_episodes": job.max_episodes}
        )

        phase = "formatting podcast report"
        report = _format_podcast_catch_up_report(job, run_id, result)
        phase = "writing podcast report"
        _write_text_atomically(report_path, report)

        retained_record = record.model_copy(
            update={"report_path": str(relative_report_path)}
        )
        phase = "recording podcast report path"
        _write_run_record(record_path, retained_record)

        phase = "indexing podcast report"
        knowledge_repository.add(
            KnowledgeDocument(
                document_id=str(run_id),
                source_type="scheduled_run",
                source_ref=str(relative_report_path),
                created_at=datetime.now(UTC),
                title=f"Scheduled podcast catch-up: {job.id}",
                content=report,
            )
        )

        # Last, and after the report and the knowledge row have both landed.
        # Crash before here and the episodes appear again; record earlier and a
        # later failure would leave them read but unreadable. The store is its
        # own database file and cannot join those writes in one transaction, so
        # ordering is what gives the safe failure direction rather than atomicity.
        phase = "recording podcast episodes as read"
        record_podcast_reads(read_state, result["completed_reads"])
    except Exception as error:
        if retained_record.report_path is None:
            report_path.unlink(missing_ok=True)
        failed_record = retained_record.model_copy(
            update={
                "finished_at": datetime.now(UTC),
                "status": "failed",
                "error": f"{phase}: {type(error).__name__}: {error}",
            }
        )
        _write_run_record(record_path, failed_record)
        raise

    succeeded_record = retained_record.model_copy(
        update={"finished_at": datetime.now(UTC), "status": "succeeded"}
    )
    _write_run_record(record_path, succeeded_record)
    return succeeded_record
