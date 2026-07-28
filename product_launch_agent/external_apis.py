"""
Mock external APIs for research and content scheduling. Swap for real
integrations:
  - research_audience/research_competitors -> web search API / market research tools
  - schedule_post -> Buffer/Hootsuite API, ESP (Mailchimp/Sendgrid) API, CMS API
"""

def research_audience(brief: str) -> str:
    return ("Target users are knowledge workers (25-40) and students who have tried and "
            "abandoned blocklist apps before because static lists don't adapt to context-"
            "switching work. They respond well to 'it just works' framing and are skeptical "
            "of anything that feels like surveillance.")


def research_competitors(brief: str) -> str:
    return ("Existing competitors (Freedom, Cold Turkey, StayFocusd) rely on manual "
            "blocklists and are frequently criticized for being easy to disable mid-task "
            "and not understanding when a 'distracting' site is actually being used for work "
            "(e.g. YouTube for a tutorial). Differentiation opportunity: context-aware, "
            "not just list-based, blocking.")


_scheduled = []


def schedule_post(channel: str, content: str, day_offset: int):
    entry = {"channel": channel, "day_offset": day_offset, "content_preview": content[:80] + "...",
              "confirmation_id": f"sched_{len(_scheduled) + 1:04d}"}
    _scheduled.append(entry)
    return entry["confirmation_id"]
