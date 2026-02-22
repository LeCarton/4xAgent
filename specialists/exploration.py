"""
specialists/exploration.py – Exploration Specialist agent.

Handles: scouting fog of war, finding villages, map awareness.
"""

from specialists.base import run_specialist
from prompts import specialist_exploration


def run(api_key, screenshot_png, augmented_priorities, turn_history, turn_num):
    """Run the Exploration Specialist. Returns result dict or None."""
    return run_specialist(
        api_key=api_key,
        system_prompt=specialist_exploration.SYSTEM_PROMPT,
        screenshot_png=screenshot_png,
        augmented_priorities=augmented_priorities,
        turn_history=turn_history,
        turn_num=turn_num,
        domain="exploration",
    )
