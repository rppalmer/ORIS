"""ORIS's system prompts: the shipped defaults, and the user's edits (ADR 005)."""

from collections.abc import Mapping
from datetime import date
from functools import cache
from importlib.resources import files

PROMPTS = {
    "routing": ("Routing", "Picks which specialist answers a chat message.", True),
    "direct_chat": ("Direct chat", "Answers a chat message itself.", False),
    "conversation_title": ("Conversation title", "Names a new conversation.", False),
    "search_planning": (
        "Search planning",
        "Turns a Web Research request into search terms.",
        True,
    ),
    "source_selection": (
        "Source selection",
        "Picks which search results Web Research reads.",
        True,
    ),
    "web_research": ("Web Research", "Writes the Web Research answer.", False),
    "community_research": (
        "Community Research",
        "Writes the Community Research answer.",
        False,
    ),
    "local_knowledge_planning": (
        "Local Knowledge planning",
        "Turns a /recall question into an archive search.",
        True,
    ),
    "local_knowledge": ("Local Knowledge", "Writes the /recall answer.", False),
    "threat_intel_planning": (
        "Threat Intel planning",
        "Picks which ThreatSyft lookups a /threat request needs.",
        True,
    ),
    "threat_intel": ("Threat Intel", "Writes the Threat Intel answer.", False),
    "podcast_episode_summary": (
        "Podcast summary",
        "Summarises one part of an episode transcript.",
        False,
    ),
    "podcast_episode_merge": (
        "Podcast merge",
        "Joins an episode's part summaries into one.",
        False,
    ),
}
"""Each prompt's name, its label on the Prompts page, what it is for, and
whether the code acts on a decision it makes, so an edit can misroute work."""

_edited: dict[str, str] = {}


@cache
def shipped_prompt(name: str) -> str:
    """The prompt as shipped in `<name>_system.txt`, rejecting an empty file."""
    filename = f"{name}_system.txt"
    prompt = files(__package__).joinpath(filename).read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError(f"System prompt is empty: {filename}")
    return prompt


def use_edited_prompts(edited: Mapping[str, str]) -> None:
    """Install the user's edits, once, when a service starts."""
    _edited.clear()
    _edited.update(edited)


def system_prompt(name: str) -> str:
    """The prompt to use now: the user's edit if there is one, else the shipped one."""
    return _edited.get(name) or shipped_prompt(name)


def current_date_line(today: date | None = None) -> str:
    """State the calendar date in the wording the prompts refer back to.

    Separate from `with_current_date` because the search planner supplies the
    date in its human turn and its prompt is written against that placement.
    Both callers get the date from here so the wording has one definition.
    """
    resolved = today if today is not None else date.today()
    return f"Current date: {resolved.isoformat()}"


def with_current_date(system_prompt: str, today: date | None = None) -> str:
    """Append today's date to a system prompt, resolved at the moment of use.

    A model has no clock. Unsaid, its most recent idea of "now" is its training
    cutoff, so a specialist asked to weigh whether evidence is current has
    nothing to weigh it against, and direct chat answers as of a date months in
    the past. Observed: a Web Research answer placed a page of unknown vintage
    beside genuine current reporting with no basis to rank them.

    Resolved per call rather than folded into the packaged prompt at import,
    because the scheduler and a terminal session are long-running processes
    that outlive the day they started on.
    """
    return f"{system_prompt}\n{current_date_line(today)}"
