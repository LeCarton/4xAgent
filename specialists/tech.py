"""
specialists/tech.py – Tech Specialist agent.

Handles: researching technologies, planning tech paths for this turn.
"""

from specialists.base import run_specialist
from prompts import specialist_tech


def run(api_key, screenshot_png, augmented_priorities, turn_history, turn_num):
    """Run the Tech Specialist. Returns result dict or None."""
    return run_specialist(
        api_key=api_key,
        system_prompt=specialist_tech.SYSTEM_PROMPT,
        screenshot_png=screenshot_png,
        augmented_priorities=augmented_priorities,
        turn_history=turn_history,
        turn_num=turn_num,
        domain="tech",
    )
