"""Mock research/scheduling APIs. Swap for search/Buffer/ESP/CMS APIs."""

from __future__ import annotations

_scheduled: list[dict] = []


def research_audience(brief: str) -> str:
    return (
        "Target users are knowledge workers (25-40) and students who abandoned "
        "blocklist apps; they respond to 'it just works' framing and distrust surveillance."
    )


def research_competitors(brief: str) -> str:
    return (
        "Competitors (Freedom, Cold Turkey, StayFocusd) use manual blocklists; "
        "differentiation: context-aware, not list-based, blocking."
    )


def schedule_post(channel: str, content: str, day_offset: int) -> str:
    entry = {
        "channel": channel,
        "day_offset": day_offset,
        "content_preview": content[:80] + "...",
        "confirmation_id": f"sched_{len(_scheduled) + 1:04d}",
    }
    _scheduled.append(entry)
    return str(entry["confirmation_id"])
