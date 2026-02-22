#!/usr/bin/env python3
"""
main.py – CLI entry point for the Polytopia AI agent.

Usage:
    python main.py --api-key YOUR_GEMINI_KEY
    # or
    set GEMINI_API_KEY=YOUR_KEY
    python main.py
"""

import argparse
import sys

import config


def main():
    parser = argparse.ArgumentParser(
        description="Polytopia AI Agent — multi-agent strategy system"
    )
    parser.add_argument(
        "--api-key", default=None,
        help="Gemini API key (or set GEMINI_API_KEY env var)",
    )
    parser.add_argument(
        "--strategist-model", default=None,
        help="Model for strategy (default: {})".format(config.STRATEGIST_MODEL),
    )
    parser.add_argument(
        "--executor-model", default=None,
        help="Model for execution (default: {})".format(config.EXECUTOR_MODEL),
    )
    parser.add_argument(
        "--window-title", default=None,
        help="Game window title substring",
    )
    parser.add_argument(
        "--reset", action="store_true",
        help="Clear saved state (start fresh strategy)",
    )
    args = parser.parse_args()

    # Override config
    if args.api_key:
        config.GEMINI_API_KEY = args.api_key
    if args.strategist_model:
        config.STRATEGIST_MODEL = args.strategist_model
    if args.executor_model:
        config.EXECUTOR_MODEL = args.executor_model
    if args.window_title:
        config.GAME_WINDOW_TITLE = args.window_title

    if not config.GEMINI_API_KEY:
        print("Error: Provide a Gemini API key via --api-key or GEMINI_API_KEY env var.")
        sys.exit(1)

    if args.reset:
        import state
        state.reset()
        print("✓ State cleared.")

    print("Make sure Polytopia is running and visible.")
    print("Starting in 3 seconds... (Ctrl+C to cancel)\n")

    import time
    time.sleep(3)

    import orchestrator
    orchestrator.run()


if __name__ == "__main__":
    main()
