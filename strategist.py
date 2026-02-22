"""
strategist.py – Grand Strategist agent.

Uses the strong model (Gemini Pro) to set long-term direction.
Produces structured priorities with domain tags for the specialist layer.
"""

import base64
import json

import config
import gemini
from prompts import grand_strategist as gs_prompts


def run_grand_strategy(api_key, screenshot_png, previous_strategy, turn_history):
    """Run the Grand Strategist to set long-term direction and priorities.

    Args:
        api_key:           Gemini API key.
        screenshot_png:    PNG bytes of current game state.
        previous_strategy: dict or None.
        turn_history:      list of turn summary dicts.

    Returns:
        Grand strategy dict with structured priorities, or None on failure.
    """
    print("  🧠 Grand Strategist thinking...")

    b64_img = base64.b64encode(screenshot_png).decode("utf-8")
    parts = [
        {"inline_data": {"mime_type": "image/png", "data": b64_img}},
    ]

    context = "Current game screenshot is shown above.\n\n"

    if previous_strategy:
        context += "## Previous Grand Strategy\n"
        context += json.dumps(previous_strategy, indent=2) + "\n\n"
        context += "Evaluate whether this strategy is still valid or needs adjustment.\n\n"
    else:
        context += "This is the FIRST strategy session. No previous strategy exists.\n\n"

    if turn_history:
        context += "## Recent Turn History\n"
        for entry in turn_history[-5:]:
            context += "- Turn {}: {}\n".format(entry["turn"], entry["summary"])
        context += "\n"

    context += gs_prompts.RESPONSE_FORMAT_HINT
    parts.append({"text": context})

    return gemini.call(
        api_key, config.STRATEGIST_MODEL,
        gs_prompts.SYSTEM_PROMPT, parts,
        temperature=0.5, timeout=120,
    )
