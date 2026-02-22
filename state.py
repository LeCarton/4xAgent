"""
state.py – Persist strategy state across turns.

Stores grand strategy, turn plans, and turn history as JSON files
in a `state/` directory next to the script.
"""

import json
import os

STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")


def _ensure():
    os.makedirs(STATE_DIR, exist_ok=True)


def _path(name):
    return os.path.join(STATE_DIR, name)


# ── Turn counter ──────────────────────────────────────────────────────────────

def get_turn():
    _ensure()
    p = _path("turn_counter.json")
    if os.path.exists(p):
        with open(p, "r") as f:
            return json.load(f).get("turn", 1)
    return 1


def set_turn(n):
    _ensure()
    with open(_path("turn_counter.json"), "w") as f:
        json.dump({"turn": n}, f)


def increment_turn():
    t = get_turn() + 1
    set_turn(t)
    return t


# ── Grand strategy ────────────────────────────────────────────────────────────

def get_grand_strategy():
    _ensure()
    p = _path("grand_strategy.json")
    if os.path.exists(p):
        with open(p, "r") as f:
            return json.load(f)
    return None


def save_grand_strategy(strategy):
    _ensure()
    with open(_path("grand_strategy.json"), "w") as f:
        json.dump(strategy, f, indent=2)




# ── Turn history (compact summaries) ──────────────────────────────────────────

def get_turn_history():
    _ensure()
    p = _path("turn_history.json")
    if os.path.exists(p):
        with open(p, "r") as f:
            return json.load(f)
    return []


def append_turn_summary(turn_num, summary_text):
    """Append a one-line summary for this turn. Keep last 20 turns."""
    history = get_turn_history()
    history.append({"turn": turn_num, "summary": summary_text})
    history = history[-20:]  # keep compact
    with open(_path("turn_history.json"), "w") as f:
        json.dump(history, f, indent=2)


# ── Reset ─────────────────────────────────────────────────────────────────────

def reset():
    """Clear all persisted state (for starting a new game)."""
    _ensure()
    for name in os.listdir(STATE_DIR):
        fp = os.path.join(STATE_DIR, name)
        if os.path.isfile(fp):
            os.remove(fp)
