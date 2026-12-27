"""The Settings, Schedules and Prompts pages: read, check and save `settings.json`.

See ADR 004 and ADR 005. Saving changes the file only. ORIS reads its settings when each service starts,
so the page says when a restart is needed and offers one.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfoNotFoundError

import httpx
from pydantic import ValidationError
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route

from oris.config import Settings, load_settings, save_settings
from oris.prompts import PROMPTS, shipped_prompt
from oris.schedules import next_run_time

SETTINGS_PAGE = Path(__file__).with_name("web_settings.html")
PROMPTS_PAGE = Path(__file__).with_name("web_prompts.html")
SCHEDULES_PAGE = Path(__file__).with_name("web_schedules.html")

EDITABLE = frozenset(
    {
        "local_llm_base_url",
        "local_llm_model",
        "local_llm_timeout_seconds",
        "local_llm_max_history_tokens",
        "local_tracing_enabled",
        "phoenix_collector_endpoint",
        "threat_report_retention_days",
        "net_syphon_enabled",
        "net_syphon_python_executable",
        "net_razor_enabled",
        "net_razor_python_executable",
        "threatsyft_enabled",
        "threatsyft_python_executable",
        "threatsyft_root",
        "schedule",
    }
)
"""What the page may change. The API key is changed separately and never shown."""

STORAGE = frozenset(
    {
        "phoenix_working_directory",
        "checkpoint_database_path",
        "knowledge_database_path",
        "read_state_database_path",
        "threat_report_directory",
    }
)
"""Shown but not editable: a wrong one can stop the site that would fix it."""

MODEL_LIST_TIMEOUT_SECONDS = 5.0


async def served_models(settings: Settings) -> list[str]:
    """The model names the configured server reports, from its `/models` list."""
    address = str(settings.local_llm_base_url).rstrip("/") + "/models"
    key = settings.local_llm_api_key.get_secret_value()
    async with httpx.AsyncClient(timeout=MODEL_LIST_TIMEOUT_SECONDS) as client:
        response = await client.get(address, headers={"Authorization": f"Bearer {key}"})
        response.raise_for_status()
    return sorted(model["id"] for model in response.json()["data"])


def _problems(error: ValidationError) -> list[dict[str, str]]:
    found = []
    for problem in error.errors():
        setting, *inside = [*map(str, problem["loc"])] or [""]
        # A problem inside the schedule says where, such as `jobs → 0 → cron`.
        where = " → ".join(inside)
        message = f"{where}: {problem['msg']}" if where else problem["msg"]
        found.append({"setting": setting, "problem": message})
    return found


def settings_routes(
    settings_file: Path,
    running: Settings | None,
    restart_scheduler: Callable[[], None],
    restart_site: Callable[[], None],
    list_models: Callable[[Settings], Awaitable[list[str]]] = served_models,
) -> list[Route]:
    """The page and its data. `running` is what this process started with."""

    def saved() -> Settings:
        return load_settings(settings_file)

    def page(_request: Request) -> FileResponse:
        return FileResponse(SETTINGS_PAGE, media_type="text/html")

    def read(_request: Request) -> JSONResponse:
        try:
            current = saved()
        except (OSError, ValueError) as error:
            return JSONResponse({"error": str(error)}, status_code=500)
        return JSONResponse(
            {
                "values": current.model_dump(mode="json", include=EDITABLE),
                "storage": current.model_dump(mode="json", include=STORAGE),
                "restart_needed": running is not None and current != running,
            }
        )

    async def save(request: Request) -> JSONResponse:
        body: Any = await request.json()
        values = body.get("values", {}) if isinstance(body, dict) else {}
        refused = sorted(set(values) - EDITABLE)
        if refused:
            return JSONResponse(
                {
                    "errors": [
                        {"setting": name, "problem": "Not editable here."}
                        for name in refused
                    ]
                },
                status_code=400,
            )
        try:
            current = saved()
        except (OSError, ValueError) as error:
            return JSONResponse({"error": str(error)}, status_code=500)
        merged = {**current.model_dump(), **values}
        api_key = str(body.get("api_key") or "").strip()
        if api_key:
            merged["local_llm_api_key"] = api_key
        try:
            updated = Settings.model_validate(merged)
        except ValidationError as error:
            return JSONResponse({"errors": _problems(error)}, status_code=400)
        save_settings(updated, settings_file)
        return JSONResponse(
            {"restart_needed": running is not None and updated != running}
        )

    async def models(_request: Request) -> JSONResponse:
        try:
            names = await list_models(saved())
        except Exception as error:  # noqa: BLE001 -- any failure is shown, none is fatal
            return JSONResponse(
                {"error": f"Could not list the server's models: {error}"},
                status_code=502,
            )
        return JSONResponse({"models": names})

    def schedules_page(_request: Request) -> FileResponse:
        return FileResponse(SCHEDULES_PAGE, media_type="text/html")

    def next_runs(request: Request) -> JSONResponse:
        """The next three times a cron fires, or why it cannot be read."""
        cron = request.query_params.get("cron", "")
        timezone = request.query_params.get("timezone", "")
        try:
            after = datetime.now().astimezone()
            runs = []
            for _ in range(3):
                after = next_run_time(cron, timezone, after=after)
                runs.append(after.isoformat())
                after += timedelta(seconds=1)
        except (ValueError, ZoneInfoNotFoundError) as error:
            problem = (
                f"Unknown timezone: {timezone}"
                if isinstance(error, ZoneInfoNotFoundError)
                else str(error)
            )
            return JSONResponse({"error": problem}, status_code=400)
        return JSONResponse({"runs": runs})

    def prompts_page(_request: Request) -> FileResponse:
        return FileResponse(PROMPTS_PAGE, media_type="text/html")

    def read_prompts(_request: Request) -> JSONResponse:
        try:
            edited = saved().prompts
        except (OSError, ValueError) as error:
            return JSONResponse({"error": str(error)}, status_code=500)
        return JSONResponse(
            {
                "prompts": [
                    {
                        "name": name,
                        "label": label,
                        "purpose": purpose,
                        "decides": decides,
                        "default": shipped_prompt(name),
                        "text": edited.get(name, shipped_prompt(name)),
                    }
                    for name, (label, purpose, decides) in PROMPTS.items()
                ]
            }
        )

    async def save_prompts(request: Request) -> JSONResponse:
        body: Any = await request.json()
        prompts = body.get("prompts") if isinstance(body, dict) else None
        try:
            current = saved()
        except (OSError, ValueError) as error:
            return JSONResponse({"error": str(error)}, status_code=500)
        try:
            updated = Settings.model_validate(
                {**current.model_dump(), "prompts": prompts}
            )
        except ValidationError as error:
            return JSONResponse({"errors": _problems(error)}, status_code=400)
        save_settings(updated, settings_file)
        return JSONResponse(
            {
                "edited": sorted(updated.prompts),
                "restart_needed": running is not None and updated != running,
            }
        )

    def restart(_request: Request) -> JSONResponse:
        # The scheduler first, so a failure is reported while the site is still
        # here to report it. The site restarts itself after this answer is sent.
        try:
            restart_scheduler()
        except Exception as error:  # noqa: BLE001 -- shown to the person who asked
            return JSONResponse(
                {"error": f"Could not restart the scheduler: {error}"},
                status_code=500,
            )
        return JSONResponse({}, background=BackgroundTask(restart_site))

    return [
        Route("/settings", page),
        Route("/api/settings", read),
        Route("/api/settings", save, methods=["POST"]),
        Route("/api/settings/models", models),
        Route("/api/settings/restart", restart, methods=["POST"]),
        Route("/schedules", schedules_page),
        Route("/api/schedules/next-runs", next_runs),
        Route("/prompts", prompts_page),
        Route("/api/prompts", read_prompts),
        Route("/api/prompts", save_prompts, methods=["POST"]),
    ]
