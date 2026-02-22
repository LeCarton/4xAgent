# 🎮 Polytopia AI Agent

An autonomous AI agent that plays **The Battle of Polytopia** using Google Gemini
vision-language models. It watches the screen, thinks strategically, and clicks
the game — no modding or game API needed.

## How It Works

The agent uses a **RAG-augmented multi-specialist architecture**:

```
┌──────────────────────┐
│   Grand Strategist   │  ← gemini-3-pro  — sets long-term direction every 5 turns
│   produces domain-   │     Output: priorities tagged by domain & urgency
│   tagged priorities   │
└─────────┬────────────┘
          ▼
┌──────────────────────┐
│   RAG Augmentor      │  ← embeds priorities, retrieves relevant game rules
│   (text-embedding-   │     from specs/ corpus (~36KB of game documentation)
│    004 + cosine sim)  │     in parallel across priorities
└─────────┬────────────┘
          ▼
┌──────────────────────┐
│  4 Specialists       │  ← gemini-flash (in parallel)
│  Tech │ Economy      │     Each domain expert interprets priorities
│  Military │ Explore  │     and produces actionable task lists
└─────────┬────────────┘
          ▼
┌──────────────────────┐
│   Executor Agent     │  ← gemini-flash  — clicks grid cells to carry out tasks
│   screenshot→click   │
│   screenshot→done ✓  │
└──────────────────────┘
```

The agent captures a screenshot of the game window, overlays a labeled grid
(`A1`, `B3`, `K7`, …), and sends it to Gemini. The model responds with grid
cell references that the agent translates into precise mouse clicks.

## Quick Start

### Prerequisites

- Python 3.10+
- Windows (screen capture and window management use Win32 APIs)
- The Battle of Polytopia running in a visible window
- A [Gemini API key](https://ai.google.dev/)

### Installation

```bash
pip install -r requirements.txt
```

### Usage

```bash
# Via environment variable
set GEMINI_API_KEY=your_key_here
python main.py

# Or pass directly
python main.py --api-key YOUR_GEMINI_KEY
```

The agent will build the RAG index from `specs/`, find the game window,
and start playing. Press **Ctrl+C** to stop at any time.

### Testing the RAG Pipeline

Validate the RAG system without needing the game:

```bash
set GEMINI_API_KEY=your_key_here
python test_rag.py
```

### CLI Options

| Flag                 | Description                                     |
|----------------------|-------------------------------------------------|
| `--api-key KEY`      | Gemini API key (or set `GEMINI_API_KEY` env var) |
| `--strategist-model` | Override model for strategy (default: `gemini-3-pro-preview`) |
| `--executor-model`   | Override model for execution (default: `gemini-flash-latest`) |
| `--window-title`     | Game window title substring to match             |
| `--reset`            | Clear saved state and start fresh                |

## Project Structure

```
Polytopia-bot/
├── main.py                          # CLI entry point
├── orchestrator.py                  # Turn loop coordinator
├── strategist.py                    # Grand Strategist (Gemini Pro)
├── rag.py                           # RAG: chunk, embed, retrieve, augment
├── agent.py                         # Executor (screenshot→click loop)
├── screen.py                        # Screen capture + grid overlay
├── game_actions.py                  # High-level game actions
├── input.py                         # Mouse/keyboard automation
├── config.py                        # Configuration constants
├── state.py                         # State persistence
├── test_rag.py                      # RAG pipeline tests
├── specialists/                     # Domain specialist agents
│   ├── base.py                      #   Shared runner
│   ├── tech.py                      #   Technology research
│   ├── economy.py                   #   Economy & city management
│   ├── military.py                  #   Combat & defense
│   └── exploration.py               #   Scouting & fog of war
├── prompts/                         # LLM system prompts
├── specs/                           # Game rule corpus for RAG
└── state/                           # Persisted state + RAG cache
```

## Configuration

Key parameters in `config.py`:

| Parameter                 | Default            | Description                        |
|---------------------------|--------------------|------------------------------------|
| `STRATEGIST_MODEL`        | `gemini-3-pro-preview` | Strong model for strategy      |
| `SPECIALIST_MODEL`        | `gemini-flash-latest`  | Fast model for specialists     |
| `EXECUTOR_MODEL`          | `gemini-flash-latest`  | Fast model for clicking        |
| `EMBEDDING_MODEL`         | `text-embedding-004`   | Embedding model for RAG        |
| `GRID_COLS × GRID_ROWS`   | `32 × 18`         | Grid overlay resolution            |
| `GRAND_STRATEGY_INTERVAL` | `5`                | Re-evaluate strategy every N turns |
| `RAG_TOP_K`               | `3`                | Rule chunks per priority           |
| `MAX_TASKS_PER_TURN`      | `15`               | Safety cap on tasks                |
| `MAX_EXECUTOR_CYCLES`     | `8`                | Max loops per task                 |

## Dependencies

| Package       | Purpose                              |
|---------------|--------------------------------------|
| `mss`         | Cross-platform screen capture        |
| `pyautogui`   | Mouse and keyboard automation        |
| `Pillow`      | Image manipulation and grid overlay  |
| `pygetwindow` | Game window detection                |

> No Gemini SDK or vector database needed — API calls use Python's `urllib`,
> embeddings use cosine similarity in pure Python.

## Documentation

See [spec.md](spec.md) for the full functional specification, including
the RAG system design, specialist prompts, state management, and architecture
diagrams.
