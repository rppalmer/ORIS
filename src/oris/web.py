"""The ORIS web site, served by ORIS itself to the local network.

The whole site is behind one password, served over HTTPS (ADR 003). Nothing
but the login and setup pages is reachable without logging in.

The site is being built one feature at a time. Chat goes through the same graph
the other interfaces use, so the router, the specialists, the system prompt,
history limits, tracing and saved conversations all come from there. Each turn
streams the steps it takes and can be stopped. Beside it
is the list of every saved conversation, from any interface, where one can be
opened again or deleted. Tools looks up an indicator, CVE or threat actor with
ThreatSyft and shows what came back, with no model involved. Runs shows the
scheduled jobs, what they did, and the reports they wrote. Search looks through
Hacker News, X, arXiv and GitHub with Net-Razor, also with no model.
Troubleshooting says whether the services and ThreatSyft are working, and shows
what each traced run did, from the traces Phoenix collected.
"""

import argparse
import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

import uvicorn
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph.state import CompiledStateGraph
from markdown_it import MarkdownIt
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import (
    FileResponse,
    JSONResponse,
    RedirectResponse,
    Response,
    StreamingResponse,
)
from starlette.routing import Route

from oris.chat import REQUEST_FAILURE_MESSAGE, run_turn
from oris.commands import phase_label, working_label
from oris.config import ORIS_HOME, SETTINGS_FILE, Settings, load_settings
from oris.knowledge import KnowledgeRepository
from oris.launch_agent import SERVICES, LaunchAgentPaths, restart, service_state
from oris.net_razor import call_net_razor_tool
from oris.observability import (
    match_evidence,
    newest_trace_at,
    recent_traces,
    spans_for_trace,
    system_prompts_for_trace,
)
from oris.scheduled_run_history import DEFAULT_ROOT, ScheduledRun, ScheduledRunHistory
from oris.scheduled_runs import (
    ScheduledRunRecordBase,
    UnknownScheduledJob,
    run_job_by_id_async,
)
from oris.schedules import (
    DEFAULT_SCHEDULE_FILE,
    job_next_run,
    load_schedule_config,
)
from oris.sessions import delete_session, list_sessions, session_transcript
from oris.threat_intel import call_tool
from oris.threat_reports import ThreatReportStore
from oris.web_login import WebLogin, login_middleware, login_routes
from oris.web_settings import served_models, settings_routes

HOST = "0.0.0.0"
PORT = 8420
TLS_DIRECTORY = ORIS_HOME / "tls"
CERTIFICATE = TLS_DIRECTORY / "cert.pem"
CERTIFICATE_KEY = TLS_DIRECTORY / "key.pem"
CHAT_PAGE = Path(__file__).with_name("web_chat.html")
TOOLS_PAGE = Path(__file__).with_name("web_tools.html")
TROUBLESHOOTING_PAGE = Path(__file__).with_name("web_troubleshooting.html")
RUNS_PAGE = Path(__file__).with_name("web_runs.html")
SEARCH_PAGE = Path(__file__).with_name("web_search.html")
STYLES = Path(__file__).with_name("web.css")
NAVIGATION = Path(__file__).with_name("web.js")
LOOKUP_TOOLS = frozenset({"enrich", "lookup"})
"""The ThreatSyft tools the Tools page offers, and the only ones it can reach."""
_RECORDED_RUNS = ScheduledRunHistory(DEFAULT_ROOT)
PAGE_SIZES = (20, 50, 100)
"""How many runs one page of the Runs list can show."""
TRACE_LIMIT = 50
"""How many traced runs the Troubleshooting page lists."""
REPORT_LIMIT = 200
"""How many stored evidence reports are searched for a run's evidence."""
# The checkout this module was installed from, where `orisctl` installed the
# services from. Only each service's label and installed file are read here.
_PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Answers can carry text from the open web, and the page inserts this output as
# HTML, so raw HTML stays off. Images stay off as well: a browser fetches one the
# moment it appears, so an address planted by a web page could carry text from
# the conversation to whoever runs that server. They are shown as links instead.
_markdown = MarkdownIt("commonmark", {"html": False}).enable("table").disable("image")


# Said when a turn is cancelled. Anything the turn already sent out, such as a
# provider lookup, has happened and cannot be taken back.
STOPPED_MESSAGE = (
    "Stopped. Any provider calls already made were made; nothing was archived."
)


def _line(outcome: dict[str, Any]) -> str:
    return json.dumps(outcome) + "\n"


def _message(role: str, text: str) -> dict[str, str]:
    """One saved message, as the page shows it."""
    if role == "you":
        return {"role": role, "text": text}
    return {"role": role, "html": _markdown.render(text)}


def _file(path: Path, media_type: str) -> Callable[[Request], FileResponse]:
    """A route that serves one of the site's own files."""

    def serve(_request: Request) -> FileResponse:
        # Without this, a browser may keep using an old copy for days after an
        # update, because a file with no caching rule is guessed to be fresh.
        # That showed a removed page's link in the menu. "no-cache" still
        # caches; it only makes the browser ask whether the copy changed.
        return FileResponse(
            path, media_type=media_type, headers={"Cache-Control": "no-cache"}
        )

    return serve


def _threatsyft_failed(error: Exception) -> JSONResponse:
    return JSONResponse(
        {"error": f"ThreatSyft could not answer: {error}"},
        status_code=502,
    )


def _schedule(path: Path) -> dict[str, Any]:
    """The configured jobs and when each next fires.

    A file that cannot be read is reported rather than raised, because the
    history of past runs is still worth showing without it.
    """
    try:
        config = load_schedule_config(path)
    except (OSError, ValueError) as error:
        return {"jobs": [], "schedule_error": f"Could not read {path}: {error}"}

    now = datetime.now(ZoneInfo(config.timezone))
    jobs = []
    for job in config.jobs:
        next_run = problem = None
        try:
            fires = job_next_run(job, config.timezone, after=now)
            next_run = fires.isoformat() if fires else None
        except ValueError as error:
            problem = str(error)
        jobs.append(
            {
                "id": job.id,
                "task": job.task,
                "cron": job.cron,
                "enabled": job.enabled,
                "next_run": next_run,
                "problem": problem,
            }
        )
    return {"jobs": jobs, "schedule_error": None}


def _whole_number(value: str | None, default: int) -> int:
    """Read a number from the address, which anyone can edit by hand."""
    try:
        number = int(value or "")
    except ValueError:
        return default
    return number if number >= 1 else default


def _run(run: ScheduledRun) -> dict[str, Any]:
    """One recorded run, as the page shows it."""
    return {
        "run_id": run.run_id,
        "short_id": run.short_id,
        "job_id": run.job_id,
        "task": run.task,
        "status": run.status,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "duration_seconds": run.duration_seconds,
        "error": run.error,
        "has_report": run.has_report,
    }


def create_app(
    graph: CompiledStateGraph,
    checkpoint_database_path: Path,
    load_threatsyft: Callable[[], Awaitable[dict[str, BaseTool]]],
    load_search: Callable[[], Awaitable[BaseTool]],
    load_podcast_shows: Callable[[], Awaitable[BaseTool]],
    knowledge: KnowledgeRepository,
    evidence: ThreatReportStore,
    trace_database_path: Path,
    runs: ScheduledRunHistory = _RECORDED_RUNS,
    schedule_file: Path = DEFAULT_SCHEDULE_FILE,
    services: dict[str, LaunchAgentPaths] | None = None,
    run_job: Callable[[str], Awaitable[ScheduledRunRecordBase]] | None = None,
    phoenix_url: str = "",
    *,
    login: WebLogin,
    settings_file: Path = SETTINGS_FILE,
    running_settings: Settings | None = None,
    restart_service: Callable[[str], None] | None = None,
    list_models: Callable[[Settings], Awaitable[list[str]]] = served_models,
) -> Starlette:
    """Build the site around one compiled graph and its conversation store.

    ThreatSyft and Net-Razor are loaded on first use rather than here, so the
    site still starts and chats on a machine where either is missing or broken.
    """
    threatsyft: dict[str, BaseTool] | None = None
    research: BaseTool | None = None
    feeds: BaseTool | None = None
    if run_job is None:

        def run_job(job_id: str) -> Awaitable[ScheduledRunRecordBase]:
            return run_job_by_id_async(job_id, schedule_file=schedule_file)

    if services is None:
        services = {
            name: LaunchAgentPaths.from_project_root(_PROJECT_ROOT, name)
            for name in SERVICES
        }
    if restart_service is None:

        def restart_service(name: str) -> None:
            restart(services[name])

    def new_conversation(_request: Request) -> RedirectResponse:
        # The server picks the ID because browsers only offer random UUIDs on
        # HTTPS or localhost, and other devices reach this over plain HTTP.
        return RedirectResponse(f"/chat/{uuid4()}", status_code=303)

    def conversation(request: Request) -> JSONResponse:
        transcript = session_transcript(
            checkpoint_database_path,
            str(request.path_params["conversation_id"]),
        )
        return JSONResponse(
            {"messages": [_message(role, text) for role, text in transcript]}
        )

    def conversations(_request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "conversations": [
                    {
                        "id": summary.thread_id,
                        "title": summary.title,
                        "last_active": (
                            summary.last_active.isoformat()
                            if summary.last_active
                            else None
                        ),
                    }
                    for summary in list_sessions(checkpoint_database_path)
                ]
            }
        )

    def forget(request: Request) -> Response:
        # A conversation's archived answers and stored evidence go with it.
        # Left behind, `/recall` would still find answers from a conversation
        # that no longer exists, and the evidence files are the most sensitive
        # ones ORIS writes. Phoenix traces stay: they are Phoenix's data, with
        # their own retention.
        thread_id = str(request.path_params["conversation_id"])
        delete_session(checkpoint_database_path, thread_id)
        knowledge.delete_by_source_ref(thread_id)
        evidence.delete_for_thread(thread_id)
        return Response(status_code=204)

    # One running turn per conversation, so Stop knows what to cancel. A turn
    # runs as its own task rather than inside the response, so closing the tab
    # does not stop it: the answer is still saved and archived when it lands.
    running: dict[str, asyncio.Task[dict[str, Any]]] = {}

    async def send_message(request: Request) -> Response:
        thread_id = str(request.path_params["conversation_id"])
        if thread_id in running:
            return JSONResponse(
                {"error": "This conversation is still answering."}, status_code=409
            )
        body = await request.json()
        text = body["text"]
        mode = body.get("mode", "auto")
        steps: asyncio.Queue[str] = asyncio.Queue()

        async def turn() -> dict[str, Any]:
            result = await run_turn(
                graph,
                {"messages": [HumanMessage(content=text)], "mode": mode},
                {"configurable": {"thread_id": thread_id}},
                on_step=steps.put_nowait,
            )
            if not result.get("request_succeeded", True):
                return {"error": result.get("request_error") or REQUEST_FAILURE_MESSAGE}
            answer = str(result["messages"][-1].text)
            selected = result.get("selected_mode", mode)
            knowledge.add_exchange(
                thread_id=thread_id,
                request=text,
                answer=answer,
                selected_mode=selected,
            )
            return {
                "html": _markdown.render(answer),
                "route": selected,
                "chosen": mode == "auto",
            }

        task = asyncio.create_task(turn())
        running[thread_id] = task
        task.add_done_callback(lambda _: running.pop(thread_id, None))

        async def progress() -> AsyncIterator[str]:
            # Each line is one JSON object: steps as they begin, then the
            # outcome. The page reads them as they arrive.
            yield _line({"step": working_label(mode)})
            while not task.done():
                next_step = asyncio.ensure_future(steps.get())
                try:
                    await asyncio.wait(
                        {next_step, task}, return_when=asyncio.FIRST_COMPLETED
                    )
                finally:
                    next_step.cancel()
                if next_step.done() and not next_step.cancelled():
                    yield _line({"step": phase_label(next_step.result())})
            if task.cancelled():
                yield _line({"stopped": STOPPED_MESSAGE})
            else:
                yield _line(task.result())

        return StreamingResponse(progress(), media_type="application/x-ndjson")

    def stop(request: Request) -> Response:
        task = running.get(str(request.path_params["conversation_id"]))
        if task is None:
            return JSONResponse({"error": "Nothing is running."}, status_code=404)
        task.cancel()
        return Response(status_code=204)

    async def connected() -> dict[str, BaseTool]:
        nonlocal threatsyft
        if threatsyft is None:
            threatsyft = await load_threatsyft()
        return threatsyft

    async def look_up(request: Request) -> JSONResponse:
        name = request.path_params["tool"]
        if name not in LOOKUP_TOOLS:
            return JSONResponse({"error": f"No tool named {name}."}, status_code=404)
        try:
            tool = (await connected())[name]
            return JSONResponse(await call_tool(tool, await request.json()))
        except Exception as error:  # noqa: BLE001 - a failed lookup is not a crash
            return _threatsyft_failed(error)

    async def status(_request: Request) -> JSONResponse:
        try:
            tools = await connected()
            enrichment, knowledge = await asyncio.gather(
                call_tool(tools["enrichment_status"], {}),
                call_tool(tools["knowledge_status"], {}),
            )
        except Exception as error:  # noqa: BLE001 - this page reports exactly this
            return _threatsyft_failed(error)
        return JSONResponse({"enrichment": enrichment, "knowledge": knowledge})

    def run_list(request: Request) -> JSONResponse:
        size = _whole_number(request.query_params.get("size"), PAGE_SIZES[0])
        if size not in PAGE_SIZES:
            size = PAGE_SIZES[0]
        page = _whole_number(request.query_params.get("page"), 1)
        job = request.query_params.get("job") or None
        listing = runs.recent(size, job_id=job, offset=(page - 1) * size)
        return JSONResponse(
            {
                **_schedule(schedule_file),
                "runs": [_run(run) for run in listing.runs],
                "total": listing.total,
                "page": page,
                "size": size,
                "job": job,
                "job_ids": list(runs.job_ids()),
                "page_sizes": list(PAGE_SIZES),
            }
        )

    # Jobs started from this page, so the same one is not started twice at once.
    jobs_running: dict[str, asyncio.Task[ScheduledRunRecordBase]] = {}

    async def run_now(request: Request) -> JSONResponse:
        job_id = request.path_params["job_id"]
        if job_id in jobs_running:
            return JSONResponse(
                {"error": f"{job_id} is already running."}, status_code=409
            )
        job = asyncio.create_task(run_job(job_id))
        jobs_running[job_id] = job
        job.add_done_callback(lambda _: jobs_running.pop(job_id, None))
        try:
            # Shielded so that leaving the page does not stop the job: it
            # finishes and records itself, the same as a scheduled run.
            record = await asyncio.shield(job)
        except UnknownScheduledJob as error:
            return JSONResponse({"error": str(error)}, status_code=404)
        except Exception as error:  # noqa: BLE001 - a failed job is not a crash
            return JSONResponse({"error": f"{job_id} failed: {error}"}, status_code=502)
        return JSONResponse(
            {
                "run_id": str(record.run_id),
                "status": record.status,
                "error": record.error,
            }
        )

    async def search(request: Request) -> JSONResponse:
        nonlocal research
        try:
            if research is None:
                research = await load_search()
            body = await request.json()
            # Net-Razor checks these choices and reports each source's failure.
            return JSONResponse(
                await call_net_razor_tool(
                    research,
                    {
                        "topic": body["query"],
                        "sources": body["sources"],
                        "days": body["days"],
                        "max_results_per_source": body["limit"],
                    },
                )
            )
        except Exception as error:  # noqa: BLE001 - a failed search is not a crash
            return JSONResponse(
                {"error": f"Net-Razor could not answer: {error}"},
                status_code=502,
            )

    async def podcast_shows(_request: Request) -> JSONResponse:
        # The Podcasts menu offers the shows by name, because the name is what
        # narrowing a catch-up matches on and the feed list itself holds URLs.
        nonlocal feeds
        try:
            if feeds is None:
                feeds = await load_podcast_shows()
            listing = await call_net_razor_tool(feeds, {})
        except Exception as error:  # noqa: BLE001 - the menu falls back to "all"
            return JSONResponse(
                {"error": f"Net-Razor could not list the shows: {error}"},
                status_code=502,
            )
        return JSONResponse(
            {"shows": [show["show_title"] for show in listing.get("shows", [])]}
        )

    def run_detail(request: Request) -> JSONResponse:
        wanted = request.path_params["run_id"]
        # `find` matches on a prefix for people typing short IDs. A link always
        # carries the whole ID, so anything less is not this run.
        run = next((r for r in runs.find(wanted) if r.run_id == wanted), None)
        if run is None:
            return JSONResponse({"error": "No such run."}, status_code=404)
        report = runs.read_report(run)
        return JSONResponse(
            {
                "run": _run(run),
                "html": None if report is None else _markdown.render(report),
            }
        )

    def service_list(_request: Request) -> JSONResponse:
        upcoming = [
            job
            for job in _schedule(schedule_file)["jobs"]
            if job["enabled"] and job["next_run"]
        ]
        newest = newest_trace_at(trace_database_path)
        return JSONResponse(
            {
                "scheduler": {
                    "state": service_state(services["scheduler"]),
                    "next_job": min(upcoming, key=lambda job: job["next_run"])
                    if upcoming
                    else None,
                },
                "phoenix": {
                    "state": service_state(services["phoenix"]),
                    "newest_trace": newest.isoformat() if newest else None,
                    # Phoenix listens only on the machine running ORIS, so the
                    # page says its links open there and nowhere else.
                    "address": phoenix_url,
                },
            }
        )

    def activity(request: Request) -> JSONResponse:
        traces = recent_traces(
            trace_database_path,
            TRACE_LIMIT,
            thread_id=request.query_params.get("conversation") or None,
        )
        matched = match_evidence(traces, evidence.recent(REPORT_LIMIT))
        newest = newest_trace_at(trace_database_path)
        return JSONResponse(
            {
                "runs": [
                    {
                        "trace_id": trace.trace_id,
                        "started_at": trace.started_at.isoformat(),
                        "request": trace.request,
                        "mode": trace.mode,
                        "conversation": trace.thread_id,
                        "elapsed_seconds": trace.elapsed_seconds,
                        "prompt_tokens": trace.prompt_tokens,
                        "failed": trace.failed,
                        "evidence_id": matched.get(trace.trace_id),
                    }
                    for trace in traces
                ],
                "newest": newest.isoformat() if newest else None,
            }
        )

    def run_steps(request: Request) -> JSONResponse:
        trace_id = request.path_params["trace_id"]
        return JSONResponse(
            {
                "steps": [
                    {
                        "name": span.name,
                        "kind": span.kind,
                        "depth": span.depth,
                        "elapsed_seconds": span.elapsed_seconds,
                        "prompt_tokens": span.prompt_tokens,
                        "failed": span.status.upper() == "ERROR",
                    }
                    for span in spans_for_trace(trace_database_path, trace_id)
                ],
                "prompts": [
                    {"step": prompt.span_name, "content": prompt.content}
                    for prompt in system_prompts_for_trace(
                        trace_database_path, trace_id
                    )
                ],
            }
        )

    def evidence_report(request: Request) -> JSONResponse:
        document = evidence.load(request.path_params["report_id"])
        if document is None:
            return JSONResponse(
                {
                    "error": "That evidence is no longer stored. Reports are "
                    f"kept {evidence.retention_days} days."
                },
                status_code=404,
            )
        return JSONResponse(document)

    return Starlette(
        routes=[
            *login_routes(login),
            *settings_routes(
                settings_file,
                running_settings,
                lambda: restart_service("scheduler"),
                lambda: restart_service("web"),
                list_models,
            ),
            Route("/", new_conversation),
            Route("/web.css", _file(STYLES, "text/css")),
            Route("/web.js", _file(NAVIGATION, "text/javascript")),
            Route("/tools", _file(TOOLS_PAGE, "text/html")),
            Route("/troubleshooting", _file(TROUBLESHOOTING_PAGE, "text/html")),
            Route("/api/status", status),
            Route("/api/services", service_list),
            Route("/api/activity", activity),
            Route("/api/activity/{trace_id}", run_steps),
            Route("/api/evidence/{report_id}", evidence_report),
            Route("/runs", _file(RUNS_PAGE, "text/html")),
            Route("/runs/{run_id}", _file(RUNS_PAGE, "text/html")),
            Route("/api/runs", run_list),
            Route("/api/runs/{run_id}", run_detail),
            Route("/api/jobs/{job_id}/run", run_now, methods=["POST"]),
            Route("/api/tools/{tool}", look_up, methods=["POST"]),
            Route("/search", _file(SEARCH_PAGE, "text/html")),
            Route("/api/search", search, methods=["POST"]),
            Route("/chat/{conversation_id:uuid}", _file(CHAT_PAGE, "text/html")),
            Route("/api/chat/{conversation_id:uuid}", conversation),
            Route("/api/conversations", conversations),
            Route("/api/podcasts", podcast_shows),
            Route(
                "/api/chat/{conversation_id:uuid}",
                forget,
                methods=["DELETE"],
            ),
            Route(
                "/api/chat/{conversation_id:uuid}",
                send_message,
                methods=["POST"],
            ),
            Route(
                "/api/chat/{conversation_id:uuid}/stop",
                stop,
                methods=["POST"],
            ),
        ],
        middleware=login_middleware(login),
    )


async def _serve() -> None:
    """Compile the graph and serve the site until stopped."""
    if not (CERTIFICATE.is_file() and CERTIFICATE_KEY.is_file()):
        raise SystemExit(
            f"The site needs an HTTPS certificate at {CERTIFICATE} and its key at "
            f"{CERTIFICATE_KEY}. Without them the password would cross the network "
            'unencrypted. See "Web site" in the README for the mkcert steps.'
        )
    settings = load_settings()
    database_path = settings.checkpoint_database_path
    database_path.parent.mkdir(parents=True, exist_ok=True)

    # Imported here because importing it loads the settings and builds the
    # model, which should not happen merely by importing this module.
    from oris.web_research_app import (
        build_oris_graph,
        knowledge_repository,
        load_podcast_shows_tool,
        load_research_tool,
        load_threatsyft_by_name,
        threat_report_store,
    )

    async with AsyncSqliteSaver.from_conn_string(str(database_path)) as checkpointer:
        graph = await build_oris_graph(checkpointer)
        app = create_app(
            graph,
            database_path,
            load_threatsyft_by_name,
            load_research_tool,
            load_podcast_shows_tool,
            knowledge_repository,
            threat_report_store,
            settings.trace_database_path,
            phoenix_url=settings.phoenix_url,
            login=WebLogin(),
            running_settings=settings,
        )
        config = uvicorn.Config(
            app,
            host=HOST,
            port=PORT,
            ssl_certfile=str(CERTIFICATE),
            ssl_keyfile=str(CERTIFICATE_KEY),
        )
        await uvicorn.Server(config).serve()


def main() -> None:
    """Start the ORIS web site, or reset its password."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="delete the stored password, so the setup page returns",
    )
    if parser.parse_args().reset_password:
        WebLogin().reset()
        print(
            "Password deleted. Restart the site to log out every device:\n"
            "    .venv/bin/orisctl web restart\n"
            "Then open the site and set a new password."
        )
        return
    asyncio.run(_serve())
