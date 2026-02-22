"""
specialists/military.py – Military Specialist agent.

Handles: training units, positioning troops, attacking enemies, defending cities.
"""

from specialists.base import run_specialist
from prompts import specialist_military


def run(api_key, screenshot_png, augmented_priorities, turn_history, turn_num):
    """Run the Military Specialist. Returns result dict or None."""
    return run_specialist(
        api_key=api_key,
        system_prompt=specialist_military.SYSTEM_PROMPT,
        screenshot_png=screenshot_png,
        augmented_priorities=augmented_priorities,
        turn_history=turn_history,
        turn_num=turn_num,
        domain="military",
    )
