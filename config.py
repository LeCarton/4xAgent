"""
config.py – Global configuration for the Polytopia AI agent.
"""

import os

# ── Gemini API ────────────────────────────────────────────────────────────────
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

# Two-tier model setup
STRATEGIST_MODEL = "gemini-3-pro-preview"   # Grand strategy + turn planning
EXECUTOR_MODEL = "gemini-flash-latest"                  # Grid-cell clicking

# ── Game Window ───────────────────────────────────────────────────────────────
GAME_WINDOW_TITLE = "Polytopia"

# ── Grid Overlay ──────────────────────────────────────────────────────────────
GRID_COLS = 32   # Columns A–AF (spreadsheet-style labels)
GRID_ROWS = 18   # Rows 1–18

# ── Timing (seconds) ─────────────────────────────────────────────────────────
CLICK_DELAY = 0.2
ACTION_SETTLE_DELAY = 1.5
SCREENSHOT_DELAY = 1.0

# ── Strategy ──────────────────────────────────────────────────────────────────
GRAND_STRATEGY_INTERVAL = 5    # Re-evaluate grand strategy every N turns
MAX_TASKS_PER_TURN = 15        # Safety cap on tasks from specialists
MAX_EXECUTOR_CYCLES = 8        # Max screenshot→click cycles per task

# ── Specialists ───────────────────────────────────────────────────────────────
SPECIALIST_MODEL = "gemini-flash-latest"  # Fast model for domain specialists

# ── RAG ───────────────────────────────────────────────────────────────────────
EMBEDDING_MODEL = "gemini-embedding-001"
RAG_TOP_K = 3                             # Chunks retrieved per priority
RAG_CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "state", "rag_cache.json")
SPECS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "specs")
