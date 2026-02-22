"""
agent.py – Executor agent: carries out one task at a time by clicking grid cells.

Uses the fast model (Gemini Flash) in a screenshot→click loop.
"""

import base64
import io
import os
import time

import config
import gemini
import screen
import game_actions
from prompts import executor as ex_prompts


DEBUG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug_screenshots")


def _ensure_debug_dir():
    os.makedirs(DEBUG_DIR, exist_ok=True)


def _save_debug(cycle, raw_png, action, cell_map):
    """Annotate the screenshot with grid overlay and the clicked cell."""
    try:
        from PIL import Image, ImageDraw
        img = Image.open(io.BytesIO(raw_png))

        # Draw grid overlay first
        img, _ = screen.add_grid_overlay(img)
        draw = ImageDraw.Draw(img)

        # Mark the clicked cell with a red crosshair
        if action:
            cell = action.get("cell", "")
            if cell and cell in cell_map:
                cx, cy = cell_map[cell]
                r = 20
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline="red", width=3)
                draw.line([cx - r, cy, cx + r, cy], fill="red", width=2)
                draw.line([cx, cy - r, cx, cy + r], fill="red", width=2)
                label = "{} [{}]".format(action.get("description", ""), cell)
                draw.text((cx + r + 4, cy - 8), label, fill="red")

        path = os.path.join(DEBUG_DIR, "exec_{:04d}.png".format(cycle))
        img.save(path)
    except Exception:
        pass


def _ask_executor(api_key, gridded_png, task_description):
    """Send screenshot + task to the executor model. Returns parsed dict or None."""
    b64_img = base64.b64encode(gridded_png).decode("utf-8")

    parts = [
        {"inline_data": {"mime_type": "image/png", "data": b64_img}},
        {"text": (
            "YOUR TASK: {}\n\n"
            "Look at the screenshot with grid overlay. "
            "Click the appropriate grid cell to carry out this task. "
            "{}"
        ).format(task_description, ex_prompts.RESPONSE_FORMAT_HINT)},
    ]

    return gemini.call(
        api_key, config.EXECUTOR_MODEL,
        ex_prompts.SYSTEM_PROMPT, parts,
        temperature=0.2, timeout=60,
    )


def execute_task(api_key, window, task):
    """Execute a single task via screenshot→click loop.

    Args:
        api_key: Gemini API key.
        window:  pygetwindow window object.
        task:    dict with "description" and optional "grid_hint".

    Returns:
        True if task completed, False if failed/skipped.
    """
    _ensure_debug_dir()

    desc = task.get("description", "Unknown task")
    hint = task.get("grid_hint", "")
    base_desc = "{} (Hint: {})".format(desc, hint) if hint else desc

    print("    ▶ Task: {}".format(desc))

    recent_clicks = []  # Track recent cell clicks for loop detection
    MAX_SAME_CLICKS = 3

    for cycle in range(1, config.MAX_EXECUTOR_CYCLES + 1):
        # Build description with stuck-loop hint if needed
        full_desc = base_desc
        if len(recent_clicks) >= 2 and recent_clicks[-1] == recent_clicks[-2]:
            full_desc += (
                " NOTE: You already clicked {} twice with no effect. "
                "Try a DIFFERENT cell or approach.".format(recent_clicks[-1])
            )

        # Capture
        time.sleep(config.SCREENSHOT_DELAY)
        gridded_png, raw_png, bbox, cell_map = screen.capture_with_grid(window)

        # Ask executor
        result = _ask_executor(api_key, gridded_png, full_desc)
        if result is None:
            print("      (no valid response, retrying)")
            continue

        obs = result.get("observation", "")
        print("      👁 {}".format(obs))

        # Check completion
        if result.get("task_done", False):
            print("      ✅ Task done")
            return True
        if result.get("task_failed", False):
            print("      ❌ Task failed, skipping")
            return False

        # Execute action
        action = result.get("action")
        if action is None or action.get("type") == "none":
            print("      (no action)")
            continue

        action_type = action.get("type", "click")
        cell = action.get("cell", "")
        action_desc = action.get("description", "")

        _save_debug(cycle, raw_png, action, cell_map)

        if action_type in ("click", "right_click"):
            if cell not in cell_map:
                print("      ⚠ Unknown cell '{}'".format(cell))
                continue

            # Stuck-loop detection
            if action_type == "click":
                recent_clicks.append(cell)
                if (len(recent_clicks) >= MAX_SAME_CLICKS and
                        all(c == cell for c in recent_clicks[-MAX_SAME_CLICKS:])):
                    print("      ⚠ Stuck: clicked {} {}x with no progress, skipping task".format(
                        cell, MAX_SAME_CLICKS))
                    return False

            # Sub-cell precision: fine_x/fine_y shift click within the cell
            cx, cy = cell_map[cell]  # cell center
            fine_x = action.get("fine_x", 0.5)
            fine_y = action.get("fine_y", 0.5)
            if fine_x != 0.5 or fine_y != 0.5:
                img_w = bbox["width"]
                img_h = bbox["height"]
                cell_w = img_w / config.GRID_COLS
                cell_h = img_h / config.GRID_ROWS
                cx = int(cx - cell_w / 2 + cell_w * fine_x)
                cy = int(cy - cell_h / 2 + cell_h * fine_y)

            print("      🖱 {} {} → ({}, {}): {}".format(
                action_type, cell, cx, cy, action_desc))
            if action_type == "click":
                game_actions.click_at(bbox, cx, cy)
            else:
                game_actions.right_click_at(bbox, cx, cy)
        elif action_type == "wait":
            secs = action.get("seconds", 1.0)
            print("      ⏳ wait {}s".format(secs))
            game_actions.wait(secs)
        elif action_type == "press":
            key = action.get("key", "")
            print("      ⌨ press '{}'".format(key))
            game_actions.press_key(key)

        time.sleep(config.ACTION_SETTLE_DELAY)

    print("      ⚠ Max cycles reached, moving on")
    return False


def execute_end_turn(window):
    """Click the End Turn button."""
    _, _, bbox, _ = screen.capture_with_grid(window)
    print("    ⏭ Clicking End Turn...")
    game_actions.end_turn(bbox)
    game_actions.wait(2.5)
