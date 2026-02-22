"""
game_actions.py – Translates high-level Gemini decisions into sequences of
mouse clicks on the game window.

Every function here takes pixel coordinates *relative to the game window
screenshot* and converts them to absolute screen coordinates before clicking.
"""

import time

import game_input as inp
import config


def _to_abs(bbox, rx, ry):
    """Convert screenshot-relative coords (rx, ry) to absolute screen coords."""
    return bbox["left"] + rx, bbox["top"] + ry


def click_at(bbox, rx, ry):
    """Click at a point in the game window (screenshot-relative coords)."""
    ax, ay = _to_abs(bbox, rx, ry)
    inp.click(ax, ay)


def right_click_at(bbox, rx, ry):
    """Right-click at a point in the game window."""
    ax, ay = _to_abs(bbox, rx, ry)
    inp.right_click(ax, ay)


def double_click_at(bbox, rx, ry):
    """Double-click at a point in the game window."""
    ax, ay = _to_abs(bbox, rx, ry)
    inp.double_click(ax, ay)


def drag_map(bbox, rx1, ry1, rx2, ry2):
    """Drag the map from one point to another (screenshot-relative coords)."""
    ax1, ay1 = _to_abs(bbox, rx1, ry1)
    ax2, ay2 = _to_abs(bbox, rx2, ry2)
    inp.drag(ax1, ay1, ax2, ay2)


def end_turn(bbox):
    """
    Click the 'End Turn' button.
    It is typically in the bottom-right area of the screen.
    Gemini should provide the exact coordinates; this is a fallback that
    clicks the bottom-right corner area.
    """
    # Fallback: ~90% right, ~92% down in the window
    rx = int(bbox["width"] * 0.90)
    ry = int(bbox["height"] * 0.92)
    click_at(bbox, rx, ry)


def wait(seconds=None):
    """Pause to let animations finish."""
    time.sleep(seconds if seconds is not None else config.ACTION_SETTLE_DELAY)


def press_key(key):
    """Press a keyboard key."""
    inp.press(key)
