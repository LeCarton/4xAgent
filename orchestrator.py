"""
orchestrator.py – Coordinates the multi-agent system with RAG-augmented specialists.

Turn flow:
  1. (every N turns) Grand Strategist sets long-term direction + priorities
  2. RAG augments each priority with relevant game rules (in parallel)
  3. Four specialists run in parallel: Tech, Economy, Military, Exploration
  4. Tasks are merged (Tech → Economy → Military → Exploration)
  5. Executor carries out each task via grid-cell clicks
  6. End turn, save summary, increment counter
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import config
import screen
import state
import strategist
import agent
import rag
from specialists import military, economy, tech, exploration


# Merge order: Tech first (research before spending), then Economy, Military, Exploration
SPECIALIST_ORDER = [
    ("tech", tech),
    ("economy", economy),
    ("military", military),
    ("exploration", exploration),
]


def _run_specialists_parallel(api_key, gridded_png, augmented_priorities,
                              turn_history, turn_num):
    """Run all four specialists in parallel and merge their task lists.

    Returns:
        Merged list of task dicts in the order: Tech → Economy → Military → Exploration.
    """
    results = {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {}
        for domain_name, specialist_module in SPECIALIST_ORDER:
            future = pool.submit(
                specialist_module.run,
                api_key, gridded_png, augmented_priorities,
                turn_history, turn_num,
            )
            futures[future] = domain_name

        for future in as_completed(futures):
            domain_name = futures[future]
            try:
                result = future.result()
                results[domain_name] = result
            except Exception as exc:
                print("    ⚠ {} specialist exception: {}".format(domain_name, exc))
                results[domain_name] = None

    # Merge tasks in fixed order
    merged_tasks = []
    task_counter = 1
    for domain_name, _ in SPECIALIST_ORDER:
        result = results.get(domain_name)
        if result and result.get("tasks"):
            analysis = result.get("analysis", "")
            if analysis:
                print("    📋 {} → {}".format(domain_name.capitalize(), analysis))
            for t in result["tasks"]:
                t["id"] = task_counter
                t["domain"] = domain_name
                merged_tasks.append(t)
                task_counter += 1
        else:
            print("    ⊘  {} → no tasks".format(domain_name.capitalize()))

    return merged_tasks


# Pattern to extract source cell from task descriptions like "Move warrior at T10"
_CELL_PATTERN = re.compile(
    r"(?:at|from|unit|warrior|rider|archer|swordsman|catapult|knight|defender)"
    r"\s+([A-Z]{1,2}\d{1,2})",
    re.IGNORECASE,
)


def _extract_source_cell(task):
    """Try to extract the source grid cell from a task's description or grid_hint."""
    hint = task.get("grid_hint", "")
    if hint:
        return hint.upper()
    desc = task.get("description", "")
    match = _CELL_PATTERN.search(desc)
    return match.group(1).upper() if match else None


def _deconflict_tasks(tasks):
    """Remove tasks that target a unit/cell already claimed by a higher-priority task.

    Since tasks are merged in priority order (Tech→Economy→Military→Exploration),
    earlier tasks always win.
    """
    claimed = set()
    deduped = []
    for task in tasks:
        source = _extract_source_cell(task)
        if source and source in claimed:
            print("    ⚠ Conflict: dropping '{}' — {} already claimed".format(
                task.get("description", "?"), source))
            continue
        if source:
            claimed.add(source)
        deduped.append(task)

    dropped = len(tasks) - len(deduped)
    if dropped:
        print("    ✓ Deconfliction: removed {} duplicate task(s)".format(dropped))
    return deduped


def run(api_key=None):
    """Main orchestrator loop — runs one turn at a time, indefinitely."""
    api_key = api_key or config.GEMINI_API_KEY
    if not api_key:
        print("Error: Set GEMINI_API_KEY env var or pass --api-key")
        return

    print("=" * 60)
    print("  Polytopia AI Agent — RAG-Augmented Multi-Specialist System")
    print("  Strategist : {}".format(config.STRATEGIST_MODEL))
    print("  Specialists: {}".format(config.SPECIALIST_MODEL))
    print("  Executor   : {}".format(config.EXECUTOR_MODEL))
    print("  Grid       : {}x{}".format(config.GRID_COLS, config.GRID_ROWS))
    print("  Grand strategy every {} turns".format(config.GRAND_STRATEGY_INTERVAL))
    print("=" * 60)

    # Build RAG index at startup
    print("\n📚 Building RAG index from specs/...")
    rag_index = rag.build_index(api_key, config.SPECS_DIR)

    # Find game window
    window = screen.find_game_window()
    if window is None:
        print("\n⚠ Could not find window matching '{}'. "
              "Capturing full screen.".format(config.GAME_WINDOW_TITLE))
    else:
        print("\n✓ Found game window: '{}' ({}x{})".format(
            window.title, window.width, window.height
        ))
        print("  Forcing windowed mode...")
        window = screen.force_windowed(window)

    print("\n🎮 Starting. Press Ctrl+C to stop.\n")

    try:
        while True:
            turn = state.get_turn()
            print("═══ TURN {} ═══".format(turn))
            print("")

            # ── Step 1: Grand Strategy (every N turns) ────────────────────
            grand = state.get_grand_strategy()
            if turn == 1 or turn % config.GRAND_STRATEGY_INTERVAL == 1 or grand is None:
                print("── Grand Strategy (turn {}) ──".format(turn))
                time.sleep(config.SCREENSHOT_DELAY)
                raw_png = screen.capture_png_bytes(window)[0]

                grand = strategist.run_grand_strategy(
                    api_key, raw_png,
                    state.get_grand_strategy(),
                    state.get_turn_history(),
                )
                if grand:
                    state.save_grand_strategy(grand)
                    print("  📋 Vision: {}".format(grand.get("vision", "?")))
                    priorities = grand.get("priorities", [])
                    for i, p in enumerate(priorities):
                        print("     {}. [{}][{}] {}".format(
                            i + 1,
                            p.get("domain", "?"),
                            p.get("urgency", "?"),
                            p.get("text", "?"),
                        ))
                    print("  ⚔ Military: {}".format(grand.get("military_posture", "?")))
                    print("  💰 Economy/Military: {}".format(
                        grand.get("economy_vs_military", "?")))
                    print("")
                else:
                    print("  ⚠ Grand strategy failed, using previous\n")
                    grand = state.get_grand_strategy() or {}

            # ── Step 2: RAG Augmentation ──────────────────────────────────
            priorities = grand.get("priorities", [])
            if priorities:
                print("── RAG Augmentation ──")
                augmented_priorities = rag.augment_priorities(
                    api_key, priorities, rag_index
                )
                for i, p in enumerate(augmented_priorities):
                    rules = p.get("relevant_rules", [])
                    if rules:
                        sources = [r.get("section", "?") for r in rules]
                        print("  📚 Priority {} → {} rules: {}".format(
                            i + 1, len(rules), ", ".join(sources)))
                    else:
                        print("  📚 Priority {} → no rules matched".format(i + 1))
                print("")
            else:
                augmented_priorities = []

            # ── Step 3: Parallel Specialists ──────────────────────────────
            print("── Specialists (parallel) ──")
            time.sleep(config.SCREENSHOT_DELAY)
            gridded_png, _, _, _ = screen.capture_with_grid(window)

            tasks = _run_specialists_parallel(
                api_key, gridded_png, augmented_priorities,
                state.get_turn_history(), turn,
            )

            # Deconflict tasks targeting the same unit/cell
            tasks = _deconflict_tasks(tasks)

            # Renumber after deconfliction
            for i, t in enumerate(tasks):
                t["id"] = i + 1

            print("\n  📝 {} tasks after deconfliction:".format(len(tasks)))
            for t in tasks:
                print("     {}. [{}][{}] {}".format(
                    t.get("id", "?"),
                    t.get("domain", "?"),
                    t.get("type", "?"),
                    t.get("description", "?"),
                ))
            print("")

            if not tasks:
                print("  ⚠ No tasks from any specialist, ending turn\n")
                agent.execute_end_turn(window)
                state.append_turn_summary(turn, "No tasks, skipped")
                state.increment_turn()
                time.sleep(3)
                continue

            # ── Step 4: Execute tasks ─────────────────────────────────────
            print("── Executing ──")
            completed = 0
            failed = 0

            for task in tasks[:config.MAX_TASKS_PER_TURN]:
                task_id = task.get("id", "?")
                task_domain = task.get("domain", "?")
                task_type = task.get("type", "?")
                print("\n  [Task {}/{}] ({}/{}) {}".format(
                    task_id, len(tasks), task_domain, task_type,
                    task.get("description", ""),
                ))

                success = agent.execute_task(api_key, window, task)
                if success:
                    completed += 1
                else:
                    failed += 1

            print("\n── Turn {} complete: {} done, {} failed ──".format(
                turn, completed, failed
            ))

            # ── Step 5: End turn ──────────────────────────────────────────
            agent.execute_end_turn(window)

            # ── Step 6: Save summary ──────────────────────────────────────
            domain_summary = ", ".join(
                "{}:{}".format(d, sum(1 for t in tasks if t.get("domain") == d))
                for d, _ in SPECIALIST_ORDER
                if any(t.get("domain") == d for t in tasks)
            )
            summary = "Completed {}/{} tasks ({}). {}".format(
                completed, len(tasks), domain_summary,
                grand.get("vision", ""),
            )
            state.append_turn_summary(turn, summary)
            state.increment_turn()

            # Wait for opponent turns
            print("  ⏳ Waiting for opponent turns...\n")
            time.sleep(4)

    except KeyboardInterrupt:
        print("\n\n🛑 Agent stopped at turn {}.".format(state.get_turn()))
        print("State saved in: state/")
        print("Debug screenshots in: debug_screenshots/")
