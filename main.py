"""
main.py
-------
Command-Line Interface entry point for the Personal AI Assistant.

Wires together all architectural components and starts the interactive REPL.

Usage:
    export GEMINI_API_KEY="your_key_here"
    python main.py [--verbose] [--model MODEL_NAME]

Special commands (type while chatting):
    quit / exit  – end the session
    reset        – clear conversation history
    history      – display the conversation so far
    stats        – show tool usage statistics
    help         – list available commands
"""

from __future__ import annotations

import argparse
import os
import sys

from dotenv import load_dotenv
load_dotenv()  # loads GEMINI_API_KEY from .env if present

from agent import Agent
from memory_manager import MemoryManager
from observers import LoggingObserver, ToolUsageTracker
from tool_registry import ToolRegistry
from tools.calculator_tool import CalculatorTool
from tools.datetime_tool import DateTimeTool
from tools.translation_tool import TranslationTool
from tools.weather_tool import WeatherTool
from tools.wikipedia_tool import WikipediaTool

# ─────────────────────────────────────────────────────────────────────────────
#  CLI commands
# ─────────────────────────────────────────────────────────────────────────────

_COMMANDS = {
    "quit":    "End the session.",
    "exit":    "End the session.",
    "reset":   "Clear conversation history and start a new session.",
    "history": "Show the conversation history so far.",
    "stats":   "Display tool usage statistics.",
    "help":    "List available commands.",
}

_BANNER = r"""
  ╔══════════════════════════════════════════════════════╗
  ║          Personal AI Assistant  (Gemini)             ║
  ║  Powered by Google Gemini  •  Built with SOLID       ║
  ╚══════════════════════════════════════════════════════╝
  Tools: calculator  •  weather  •  datetime
         translate   •  wikipedia
  Type  help  for a list of commands.
"""


# ─────────────────────────────────────────────────────────────────────────────
#  Application factory
# ─────────────────────────────────────────────────────────────────────────────

def build_agent(api_key: str, model_name: str, verbose: bool) -> tuple[Agent, ToolUsageTracker]:
    """
    Construct and wire all components following Dependency Injection.

    Returns:
        (agent, tracker) where tracker is useful for the 'stats' command.
    """
    # 1. Memory
    memory = MemoryManager(max_turns=200)

    # 2. Tool registry — register all tools here; no other file needs changing
    registry = ToolRegistry()
    registry.register(CalculatorTool())
    registry.register(WeatherTool())
    registry.register(DateTimeTool())
    registry.register(TranslationTool())     # custom tool 1
    registry.register(WikipediaTool())       # custom tool 2

    # 3. Agent
    agent = Agent(
        api_key=api_key,
        tool_registry=registry,
        memory_manager=memory,
        model_name=model_name,
        verbose=verbose,
    )

    # 4. Observers (Observer Pattern — decoupled from Agent logic)
    logger  = LoggingObserver(verbose=verbose)
    tracker = ToolUsageTracker()
    agent.add_observer(logger)
    agent.add_observer(tracker)

    return agent, tracker


# ─────────────────────────────────────────────────────────────────────────────
#  REPL
# ─────────────────────────────────────────────────────────────────────────────

def run_repl(agent: Agent, tracker: ToolUsageTracker) -> None:
    """Start the interactive read-eval-print loop."""
    print(_BANNER)

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        cmd = user_input.lower()

        # ── Built-in commands ─────────────────────────────────────────────
        if cmd in ("quit", "exit"):
            print("Goodbye!")
            break

        if cmd == "reset":
            agent.reset_session()
            print("  Session reset. Conversation history cleared.\n")
            continue

        if cmd == "history":
            print("\n" + agent._memory.get_conversation_summary() + "\n")
            continue

        if cmd == "stats":
            print("\n" + tracker.get_stats() + "\n")
            continue

        if cmd == "help":
            print("\n  Available commands:")
            for name, desc in _COMMANDS.items():
                print(f"    {name:<10} – {desc}")
            print()
            continue

        # ── Normal message ────────────────────────────────────────────────
        print()  # blank line before response
        response = agent.process_message(user_input)
        print(f"Assistant: {response}\n")


# ─────────────────────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Personal AI Assistant powered by Google Gemini."
    )
    parser.add_argument(
        "--model",
        default="gemini-2.5-flash-preview-04-17",
        help="Gemini model identifier (default: gemini-1.5-flash).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print intermediate tool calls and results in real time.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(
            "Error: GEMINI_API_KEY environment variable is not set.\n"
            "  Linux / macOS:  export GEMINI_API_KEY='your_key'\n"
            "  Windows CMD:    set GEMINI_API_KEY=your_key\n"
            "  Windows PS:     $env:GEMINI_API_KEY='your_key'\n"
            "Get a free key at: https://aistudio.google.com/app/apikey",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        agent, tracker = build_agent(
            api_key=api_key,
            model_name=args.model,
            verbose=args.verbose,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Error initialising agent: {exc}", file=sys.stderr)
        sys.exit(1)

    run_repl(agent, tracker)


if __name__ == "__main__":
    main()
