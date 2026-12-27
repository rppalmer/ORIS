"""LangGraph development entry point for the Web Research specialist."""

from pathlib import Path

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from oris.chat import LazyMCPSpecialist, create_oris_graph
from oris.community_research import create_community_research_graph
from oris.config import load_settings
from oris.knowledge import KnowledgeRepository
from oris.local_knowledge import create_local_knowledge_graph
from oris.model import create_chat_model
from oris.net_razor import (
    load_community_research_tools,
    load_podcast_catch_up_tools,
    load_podcast_feeds_tool,
    load_podcast_transcription_tool,
)
from oris.net_syphon import NetSyphonWebSearch
from oris.podcast_catch_up import (
    create_podcast_catch_up_graph,
    create_podcast_catch_up_preparation_graph,
)
from oris.prompts import use_edited_prompts
from oris.read_state import ProcessedItemStore
from oris.threat_intel import create_threat_intel_graph
from oris.threat_reports import ThreatReportStore
from oris.threatsyft import (
    THREAT_INTEL_TOOL_NAMES,
    WEB_TOOL_NAMES,
    load_threat_intel_tools,
)
from oris.web_research import create_web_research_graph

settings = load_settings()
# Every ORIS service builds its graphs here, so this is where edits take effect.
use_edited_prompts(settings.prompts)
if settings.local_tracing_enabled:
    from phoenix.otel import register

    register(
        endpoint=str(settings.phoenix_collector_endpoint),
        project_name="oris",
        batch=True,
        auto_instrument=True,
        verbose=False,
    )

search = NetSyphonWebSearch(settings.net_syphon_executable)
model = create_chat_model(settings)

web_research_graph = create_web_research_graph(search, model)
knowledge_repository = KnowledgeRepository(settings.knowledge_database_path)
read_state_store = ProcessedItemStore(settings.read_state_database_path)
threat_report_store = ThreatReportStore(
    settings.threat_report_directory,
    settings.threat_report_retention_days,
)
local_knowledge_graph = create_local_knowledge_graph(knowledge_repository, model)


async def build_community_research_graph() -> CompiledStateGraph:
    """Load the approved MCP tool and compile Community Research."""
    python_executable = settings.net_razor_executable
    if python_executable is None:
        raise ValueError(
            "Net-Razor is turned off, or has no Python path, in Settings, "
            "so Community Research cannot run"
        )
    tools = await load_community_research_tools(python_executable)
    return create_community_research_graph(tools[0], model, read_state_store)


def _net_razor_executable() -> Path:
    """The configured Net-Razor interpreter, or a clear reason it is unusable."""
    python_executable = settings.net_razor_executable
    if python_executable is None:
        raise ValueError("Net-Razor is turned off, or has no Python path, in Settings")
    return python_executable


async def build_podcast_catch_up_preparation() -> CompiledStateGraph:
    """Build the scheduled podcast graph, which alone holds transcription.

    Transcription arrives from a second MCP client carrying a much longer
    deadline. It is loaded here and nowhere else: the interactive builder below
    never asks for it, so no chat turn can start work that blocks for minutes.
    """
    python_executable = _net_razor_executable()
    discovery_tool, transcript_tool = await load_podcast_catch_up_tools(
        python_executable
    )
    transcription_tool = await load_podcast_transcription_tool(python_executable)
    preparation_graph = create_podcast_catch_up_preparation_graph(
        discovery_tool,
        transcript_tool,
        read_state_store,
        model,
        transcription_tool=transcription_tool,
        report_store=threat_report_store,
    )
    return preparation_graph


async def build_podcast_catch_up_graph() -> CompiledStateGraph:
    """Compile Podcast Catch-up for chat, where only a named show transcribes."""
    python_executable = _net_razor_executable()
    discovery_tool, transcript_tool = await load_podcast_catch_up_tools(
        python_executable
    )
    transcription_tool = await load_podcast_transcription_tool(python_executable)
    feeds_tool = await load_podcast_feeds_tool(python_executable)
    return create_podcast_catch_up_graph(
        discovery_tool,
        transcript_tool,
        read_state_store,
        model,
        transcription_tool=transcription_tool,
        feeds_tool=feeds_tool,
        report_store=threat_report_store,
    )


async def _threatsyft_tools(names: tuple[str, ...]) -> tuple[BaseTool, ...]:
    """Load the named ThreatSyft tools, or say why they cannot be loaded."""
    python_executable = settings.threatsyft_executable
    project_root = settings.threatsyft_root
    if python_executable is None or project_root is None:
        raise ValueError(
            "ThreatSyft is turned off, or has no Python path or project folder, "
            "in Settings, so Threat Intel cannot run"
        )
    return await load_threat_intel_tools(python_executable, project_root, names)


async def build_threat_intel_graph() -> CompiledStateGraph:
    """Load the approved ThreatSyft tools and compile Threat Intel."""
    tools = await _threatsyft_tools(THREAT_INTEL_TOOL_NAMES)
    return create_threat_intel_graph(*tools, model, report_store=threat_report_store)


async def load_threatsyft_by_name() -> dict[str, BaseTool]:
    """The ThreatSyft tools the web site uses, to pick from by name."""
    return {tool.name: tool for tool in await _threatsyft_tools(WEB_TOOL_NAMES)}


async def load_research_tool() -> BaseTool:
    """Net-Razor's research tool, which the web site's Search page uses."""
    tools = await load_community_research_tools(_net_razor_executable())
    return tools[0]


async def load_podcast_shows_tool() -> BaseTool:
    """Net-Razor's feed list, which names the shows the web chat offers."""
    return await load_podcast_feeds_tool(_net_razor_executable())


async def build_oris_graph(
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Compile ORIS with all currently approved specialists.

    Net-Razor-backed specialists are resolved lazily, so ORIS starts and serves
    direct chat, Web Research, and Local Knowledge without Net-Razor present.
    """
    return create_oris_graph(
        web_research_graph,
        local_knowledge_graph,
        LazyMCPSpecialist(build_community_research_graph),
        model,
        checkpointer=checkpointer,
        max_history_tokens=settings.local_llm_max_history_tokens,
        threat_intel_graph=LazyMCPSpecialist(build_threat_intel_graph),
        podcast_catch_up_graph=LazyMCPSpecialist(build_podcast_catch_up_graph),
    )


async def make_oris_graph(_config: RunnableConfig) -> CompiledStateGraph:
    """Official LangGraph runtime factory for the complete parent graph."""
    return await build_oris_graph()


async def make_community_research_graph(
    _config: RunnableConfig,
) -> CompiledStateGraph:
    """Official LangGraph runtime factory for direct specialist access."""
    return await build_community_research_graph()
