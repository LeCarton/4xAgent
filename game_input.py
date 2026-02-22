"""
game_input.py – Mouse and keyboard automation for interacting with Polytopia.
"""

import time

import pyautogui

import config

# Disable pyautogui's built-in pause (we control timing ourselves).
pyautogui.PAUSE = 0.0
# Keep the fail-safe (move mouse to top-left corner to abort).
pyautogui.FAILSAFE = True


def click(x, y, delay=None):
    """Left-click at absolute screen coordinates (x, y)."""
    pyautogui.click(x, y)
    time.sleep(delay if delay is not None else config.CLICK_DELAY)


def right_click(x, y, delay=None):
    """Right-click at absolute screen coordinates (x, y)."""
    pyautogui.rightClick(x, y)
    time.sleep(delay if delay is not None else config.CLICK_DELAY)


def double_click(x, y, delay=None):
    """Double-click at absolute screen coordinates (x, y)."""
    pyautogui.doubleClick(x, y)
    time.sleep(delay if delay is not None else config.CLICK_DELAY)


def drag(x1, y1, x2, y2, duration=0.3):
    """Click-and-drag from (x1, y1) to (x2, y2). Useful for scrolling the map."""
    pyautogui.moveTo(x1, y1)
    time.sleep(0.05)
    pyautogui.mouseDown()
    pyautogui.moveTo(x2, y2, duration=duration)
    pyautogui.mouseUp()
    time.sleep(config.CLICK_DELAY)


def press(key):
    """Press a keyboard key (e.g. 'escape', 'space', 'enter')."""
    pyautogui.press(key)
    time.sleep(config.CLICK_DELAY)


def move_to(x, y):
    """Move the mouse cursor without clicking."""
    pyautogui.moveTo(x, y)
