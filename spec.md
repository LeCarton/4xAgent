# Polytopia AI Agent — Functional Specification

## 1. Overview

The **Polytopia AI Agent** is a Python application that autonomously plays
*The Battle of Polytopia*, a turn-based 4X strategy game. It uses **Google Gemini**
vision-language models to observe the game screen, reason about strategy, and
translate decisions into mouse clicks and keyboard inputs — no game API or
memory reading is involved.

The system is designed as a **RAG-augmented multi-specialist architecture**
where strategic priorities are enriched with game rules via Retrieval-Augmented
Generation (RAG), then dispatched to four domain specialists that run in parallel.

---

## 2. Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        Orchestrator                              │
│                      (orchestrator.py)                           │
│                                                                  │
│  ┌────────────────┐                                              │
│  │   Strategist   │  gemini-3-pro — every N turns                │
│  │ (5-turn vision)│  Input: screenshot + history                 │
│  │ → priorities[] │  Output: domain-tagged priorities             │
│  └───────┬────────┘                                              │
│          │                                                       │
│          ▼                                                       │
│  ┌────────────────┐                                              │
│  │ RAG Augmentor  │  For each priority (in parallel):            │
│  │   (rag.py)     │  embed → retrieve top-K rule chunks          │
│  │                │  from specs/ corpus                          │
│  └───────┬────────┘                                              │
│          │ augmented_priorities[]                                 │
│          ▼                                                       │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │           Parallel Specialists (gemini-flash)             │    │
│  │  ┌──────┐  ┌────────┐  ┌──────────┐  ┌─────────────┐    │    │
│  │  │ Tech │  │Economy │  │ Military │  │ Exploration │    │    │
│  │  └──┬───┘  └───┬────┘  └────┬─────┘  └──────┬──────┘    │    │
│  │     │          │            │               │            │    │
│  │     └──────────┴────────────┴───────────────┘            │    │
│  │              merged task list                             │    │
│  └──────────────────────────┬───────────────────────────────┘    │
│                             │                                    │
│                             ▼                                    │
│  ┌────────────────┐                                              │
│  │    Executor    │  gemini-flash — per task (screenshot→click)   │
│  │   (agent.py)   │                                              │
│  └────────────────┘                                              │
└──────────────────────────────────────────────────────────────────┘
```

### 2.1 Three-Tier Model Strategy

| Role              | Model              | Purpose                                     |
|-------------------|---------------------|---------------------------------------------|
| **Strategist**    | `gemini-3-pro-preview` | Deep reasoning for long-term strategy        |
| **Specialists**   | `gemini-flash-latest`  | Domain-specific turn planning (4 in parallel)|
| **Executor**      | `gemini-flash-latest`  | Fast grid-cell clicking                      |

---

## 3. RAG System (`rag.py`)

### 3.1 Corpus

The RAG corpus consists of 6 game rule documents in `specs/`:

| File              | Content                                      | ~Size |
|-------------------|----------------------------------------------|-------|
| `spec_combat.md`  | Damage formula, defence bonuses, healing      | 5.6KB |
| `spec_map.md`     | Map generation, sizes, terrain spawn rates    | 12.5KB|
| `spec_movement.md`| Movement rules, terrain, ZoC, roads, skills   | 7.5KB |
| `spec_star.md`    | Star economy, income sources, one-time bonuses| 1.5KB |
| `spec_tech.md`    | Technology tree, tiers, costs, tribe variants  | 5.0KB |
| `spec_units.md`   | Unit stats, skills, tribe-specific units       | 3.8KB |

### 3.2 Chunking

Documents are split by markdown headings (`#` and `##`). Each chunk retains:
- The section heading as a title
- Source filename as metadata
- Chunks shorter than 20 characters are discarded

### 3.3 Embedding

- **Model:** `text-embedding-004` (768-dim vectors)
- **API:** Gemini Embedding REST API (`embedContent` endpoint)
- **Caching:** Embeddings are cached to `state/rag_cache.json` to avoid
  re-embedding on restart

### 3.4 Retrieval

For each strategic priority:
1. Embed the priority text
2. Compute cosine similarity against all chunk embeddings
3. Return top-K chunks (default K=3)
4. Attach matched rules to the priority

Retrieval across priorities runs in parallel via `ThreadPoolExecutor`.

---

## 4. Agent Layer Details

### 4.1 Grand Strategist

**File:** `strategist.py` → `run_grand_strategy()`  
**Prompt:** `prompts/grand_strategist.py`  
**Frequency:** Every N turns (default: 5), and always on turn 1  

**Input:**
- Raw screenshot (no grid overlay)
- Previous grand strategy (if any)
- Last 5 turn summaries

**Output (JSON):**
```json
{
  "vision": "One-sentence strategic direction",
  "priorities": [
    {
      "text": "Expand east toward uncovered villages",
      "domain": "exploration",
      "urgency": "high"
    },
    {
      "text": "Research Riding for Riders",
      "domain": "tech",
      "urgency": "medium"
    }
  ],
  "military_posture": "defensive | balanced | aggressive",
  "economy_vs_military": "70/30",
  "risk_assessment": "...",
  "worst_case_plan": "..."
}
```

Each priority is tagged with a **domain** (military, economy, tech, exploration)
and **urgency** level, allowing specialists to filter and prioritize.

---

### 4.2 Specialists

Four domain specialists run **in parallel** each turn:

| Specialist   | File                        | Prompt                              | Focus                                    |
|-------------|-----------------------------|------------------------------------|------------------------------------------|
| **Tech**     | `specialists/tech.py`       | `prompts/specialist_tech.py`       | Research decisions, tech path             |
| **Economy**  | `specialists/economy.py`    | `prompts/specialist_economy.py`    | Harvest, build, upgrade, star management  |
| **Military** | `specialists/military.py`   | `prompts/specialist_military.py`   | Train units, attack, defend               |
| **Exploration** | `specialists/exploration.py` | `prompts/specialist_exploration.py` | Scout fog, find villages                 |

**Input (each specialist receives):**
- Screenshot with grid overlay
- All augmented priorities (with RAG-retrieved rules)
- Last 3 turn summaries
- Current turn number

**Output (JSON per specialist):**
```json
{
  "domain": "tech",
  "analysis": "What I see relevant to my domain",
  "tasks": [
    {
      "id": 1,
      "type": "research",
      "description": "Research Riding (5 stars)",
      "reason": "Aligns with priority: scout expansion",
      "grid_hint": "Tech tree button at top of screen",
      "star_cost": 5
    }
  ]
}
```

**Task merge order:** Tech → Economy → Military → Exploration. This ensures
research happens before spending stars on other things.

---

### 4.3 Executor Agent

**File:** `agent.py` → `execute_task()`  
**Prompt:** `prompts/executor.py`  
**Frequency:** Per task, looping up to `MAX_EXECUTOR_CYCLES` (default: 8)  

Unchanged from the original design. The executor receives a single task and
uses a screenshot→click loop to carry it out. See the full execution loop
description below.

**Execution loop:**
```
for each cycle (up to MAX_EXECUTOR_CYCLES):
    1. Capture screenshot with grid overlay
    2. Send screenshot + task description to Gemini Flash
    3. Parse JSON response
    4. If task_done → return success
    5. If task_failed → return failure
    6. Execute the action (click/right_click/press/wait)
    7. Wait for animation settle delay
    8. Repeat with fresh screenshot
```

---

## 5. Vision System

### 5.1 Screen Capture (`screen.py`)

Uses **mss** for screenshot capture, **pygetwindow** for window detection.
On Windows, can force the game out of fullscreen using Win32 API.

### 5.2 Grid Overlay System

A 32×18 grid (576 cells) is drawn over the screenshot in yellow. Each cell
is labeled (e.g. `A1`, `B3`) and mapped to its center pixel coordinates.
The LLM references cells by label; the system translates to pixel clicks.

---

## 6. Input System

### 6.1 Coordinate Translation (`game_actions.py`)

Screenshot-relative coordinates → absolute screen coordinates via window offset.

### 6.2 Mouse & Keyboard (`input.py`)

Built on **pyautogui** with fail-safe enabled, manual timing control.

---

## 7. State Management (`state.py`)

| File                  | Contents                          | Retention     |
|-----------------------|-----------------------------------|---------------|
| `turn_counter.json`   | Current turn number               | Persistent    |
| `grand_strategy.json` | Latest grand strategy output      | Overwritten   |
| `turn_plan.json`      | Latest turn plan output           | Overwritten   |
| `turn_history.json`   | Summary of each completed turn    | Last 20 turns |
| `rag_cache.json`      | Cached chunk embeddings           | Persistent    |

---

## 8. Orchestrator Turn Flow (`orchestrator.py`)

```
WHILE game is running:
│
├── 1. GRAND STRATEGY  (every N turns or if missing)
│   └── Capture raw screenshot → Strategist → priorities[]
│
├── 2. RAG AUGMENTATION  (in parallel across priorities)
│   └── For each priority: embed → retrieve top-K rules → attach
│
├── 3. PARALLEL SPECIALISTS (4 threads)
│   └── Tech, Economy, Military, Exploration → each produces tasks[]
│
├── 4. MERGE TASKS
│   └── Concatenate: Tech → Economy → Military → Exploration
│
├── 5. EXECUTE TASKS
│   └── For each task: Executor loop (screenshot→click→repeat)
│
├── 6. END TURN
│   └── Click the End Turn button
│
├── 7. SAVE STATE
│   └── Append turn summary, increment turn counter
│
└── 8. WAIT
    └── 4-second delay for opponent turns
```

---

## 9. API Communication

- **LLM Endpoint:** `generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`
- **Embedding Endpoint:** `generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent`
- **Authentication:** API key as query parameter
- **No SDK** — all calls use `urllib.request`
- **Temperature:** 0.5 (strategist), 0.3 (specialists), 0.2 (executor)
- **Timeout:** 120s (strategist), 90s (specialists), 60s (executor)

---

## 10. Configuration (`config.py`)

| Parameter                  | Default                   | Description                          |
|----------------------------|---------------------------|--------------------------------------|
| `GEMINI_API_KEY`           | `$GEMINI_API_KEY` env var | API authentication                   |
| `STRATEGIST_MODEL`         | `gemini-3-pro-preview`    | Model for grand strategist           |
| `SPECIALIST_MODEL`         | `gemini-flash-latest`     | Model for domain specialists         |
| `EXECUTOR_MODEL`           | `gemini-flash-latest`     | Model for executor agent             |
| `EMBEDDING_MODEL`          | `text-embedding-004`      | Model for RAG embeddings             |
| `GAME_WINDOW_TITLE`        | `Battle of Polytopia`     | Window title substring               |
| `GRID_COLS` / `GRID_ROWS`  | `32` / `18`               | Grid overlay resolution              |
| `GRAND_STRATEGY_INTERVAL`  | `5`                       | Re-evaluate every N turns            |
| `MAX_TASKS_PER_TURN`       | `15`                      | Safety cap on total tasks            |
| `MAX_EXECUTOR_CYCLES`      | `8`                       | Max loops per task                   |
| `RAG_TOP_K`                | `3`                       | Rule chunks per priority             |
| `RAG_CACHE_FILE`           | `state/rag_cache.json`    | Embedding cache path                 |

---

## 11. File Structure

```
Polytopia-bot/
├── main.py                          # CLI entry point
├── orchestrator.py                  # Turn loop: strategy → RAG → specialists → execute
├── strategist.py                    # Grand Strategist (Gemini Pro)
├── rag.py                           # RAG: chunk, embed, retrieve, augment
├── agent.py                         # Executor agent (screenshot→click loop)
├── screen.py                        # Screen capture + grid overlay
├── game_actions.py                  # High-level game actions
├── input.py                         # Mouse/keyboard via pyautogui
├── config.py                        # Global configuration
├── state.py                         # JSON-based state persistence
├── test_rag.py                      # RAG pipeline validation script
├── specialists/
│   ├── __init__.py
│   ├── base.py                      # Shared specialist runner
│   ├── military.py                  # Military Specialist
│   ├── economy.py                   # Economy Specialist
│   ├── tech.py                      # Tech Specialist
│   └── exploration.py               # Exploration Specialist
├── prompts/
│   ├── __init__.py
│   ├── grand_strategist.py          # Strategist system prompt
│   ├── specialist_military.py       # Military prompt
│   ├── specialist_economy.py        # Economy prompt
│   ├── specialist_tech.py           # Tech prompt
│   ├── specialist_exploration.py    # Exploration prompt
│   └── executor.py                  # Executor prompt
├── specs/                           # Game rule corpus (RAG source)
│   ├── spec_combat.md
│   ├── spec_map.md
│   ├── spec_movement.md
│   ├── spec_star.md
│   ├── spec_tech.md
│   └── spec_units.md
├── state/                           # Persisted state + RAG cache
├── debug_screenshots/               # Annotated executor screenshots
└── requirements.txt                 # Dependencies
```

---

## 12. Dependencies

| Package        | Version   | Purpose                             |
|----------------|-----------|-------------------------------------|
| `mss`          | ≥ 9.0.0   | Cross-platform screen capture       |
| `pyautogui`    | ≥ 0.9.54  | Mouse and keyboard automation       |
| `Pillow`       | ≥ 10.0.0  | Image manipulation and grid overlay |
| `pygetwindow`  | ≥ 0.0.9   | Window detection and manipulation   |

No Gemini SDK or vector database required — embeddings use the REST API,
similarity is computed with pure Python cosine distance.

---

## 13. Limitations & Known Constraints

- **Windows-only:** `force_windowed()` uses Win32 API calls
- **No persistent world model:** Each LLM call receives only the current
  screenshot plus JSON context; there is no spatial memory
- **Grid resolution trade-off:** 32×18 = 576 cells; small elements may
  fall between grid lines
- **RAG corpus is static:** Game rules are manually maintained in `specs/`
- **No star budget coordination:** Specialists may independently propose
  tasks exceeding the available star budget; the merge is a simple
  concatenation without budget reconciliation
- **End Turn fallback:** Hardcoded position (90% right, 92% down)
