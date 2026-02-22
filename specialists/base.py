"""
specialists/base.py – Shared specialist runner.

All four domain specialists use this to call Gemini with their prompt,
augmented priorities (with RAG-retrieved rules), and a gridded screenshot.
Retries up to MAX_RETRIES times on JSON parse failure.
"""

import base64
import time

import config
import gemini

MAX_RETRIES = 2


def run_specialist(api_key, system_prompt, screenshot_png,
                   augmented_priorities, turn_history, turn_num, domain):
    """Call Gemini with a specialist prompt and return a task list.

    Retries on JSON parse failure up to MAX_RETRIES times.

    Returns:
        dict with "domain", "analysis", and "tasks" list, or None on failure.
    """
    b64_img = base64.b64encode(screenshot_png).decode("utf-8")
    parts = [
        {"inline_data": {"mime_type": "image/png", "data": b64_img}},
    ]

    # Build context: priorities + rules + history
    lines = ["Turn {} — screenshot with grid overlay shown above.\n".format(turn_num)]
    lines.append("## Strategic Priorities (with relevant game rules)\n")

    for i, p in enumerate(augmented_priorities):
        lines.append("### Priority {} [{}] [{}]".format(
            i + 1, p.get("domain", "general"), p.get("urgency", "medium")))
        lines.append(p.get("text", ""))
        lines.append("")

        for rule in p.get("relevant_rules", []):
            lines.append("- [{}] {}".format(
                rule.get("source", "?"), rule.get("rule", "")))
        lines.append("")

    if turn_history:
        lines.append("## Recent Turn History")
        for entry in turn_history[-3:]:
            lines.append("- Turn {}: {}".format(entry["turn"], entry["summary"]))
        lines.append("")

    lines.append(
        "Respond with ONLY valid JSON. No markdown fences. "
        "The tasks list must be ordered by execution priority. "
        "Only include tasks for your domain ({}).".format(domain)
    )

    parts.append({"text": "\n".join(lines)})

    # Retry loop
    for attempt in range(1 + MAX_RETRIES):
        result = gemini.call(
            api_key, config.SPECIALIST_MODEL,
            system_prompt, parts,
            temperature=0.3, timeout=90,
        )
        if result is not None:
            result["domain"] = domain
            return result

        if attempt < MAX_RETRIES:
            print("    ⟳ {} specialist retry {}/{}".format(
                domain, attempt + 1, MAX_RETRIES))
            time.sleep(1)

    print("    ⚠ {} specialist failed after {} retries".format(
        domain, MAX_RETRIES))
    return None
