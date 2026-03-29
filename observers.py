"""
observers.py
------------
Observer Pattern implementation for monitoring agent state changes.

Design Patterns applied:
  - Observer Pattern (GoF): decouples event emission (Agent) from event
    handling (loggers, statistics trackers, UI updates, …).
  - Open/Closed Principle (OCP): new observer behaviour is added by creating a
    new Observer subclass, not by modifying the Agent or Observable.
  - Single Responsibility Principle (SRP): each observer has exactly one
    concern (logging vs. statistics tracking).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum, auto
from typing import Any, Dict, List


# ─────────────────────────────────────────────────────────────────────────────
#  Event catalogue
# ─────────────────────────────────────────────────────────────────────────────

class EventType(Enum):
    """All events that the agent can emit."""
    USER_INPUT     = auto()
    TOOL_CALL      = auto()
    TOOL_RESULT    = auto()
    TOOL_ERROR     = auto()
    FINAL_RESPONSE = auto()
    SESSION_RESET  = auto()


# ─────────────────────────────────────────────────────────────────────────────
#  Abstract observer
# ─────────────────────────────────────────────────────────────────────────────

class Observer(ABC):
    """
    Abstract base for all observers.

    Implement ``update`` to react to agent events without coupling your logic
    to the Agent class.
    """

    @abstractmethod
    def update(self, event_type: EventType, data: Dict[str, Any]) -> None:
        """
        Called whenever the observed subject emits an event.

        Args:
            event_type: The kind of event that occurred.
            data:       A dictionary with event-specific context.
        """


# ─────────────────────────────────────────────────────────────────────────────
#  Observable mixin
# ─────────────────────────────────────────────────────────────────────────────

class Observable:
    """
    Mixin that grants any class the ability to emit events to registered
    observers.  Agent inherits from this.
    """

    def __init__(self) -> None:
        self._observers: List[Observer] = []

    def add_observer(self, observer: Observer) -> None:
        """Register an observer to receive future events."""
        if observer not in self._observers:
            self._observers.append(observer)

    def remove_observer(self, observer: Observer) -> None:
        """Unregister an observer."""
        self._observers.remove(observer)

    def notify_observers(self, event_type: EventType, data: Dict[str, Any]) -> None:
        """Broadcast an event to all registered observers."""
        for observer in self._observers:
            try:
                observer.update(event_type, data)
            except Exception:
                # Observer errors must never crash the main agent loop.
                pass


# ─────────────────────────────────────────────────────────────────────────────
#  Concrete observers
# ─────────────────────────────────────────────────────────────────────────────

class LoggingObserver(Observer):
    """
    Logs every agent event with a timestamp.

    When ``verbose=True`` events are also printed to stdout so developers can
    watch the agent's reasoning in real time.
    """

    def __init__(self, verbose: bool = False) -> None:
        self._verbose = verbose
        self._log: List[Dict[str, Any]] = []

    def update(self, event_type: EventType, data: Dict[str, Any]) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        entry = {"timestamp": timestamp, "event": event_type.name, "data": data}
        self._log.append(entry)

        if self._verbose:
            label = event_type.name.replace("_", " ").title()
            match event_type:
                case EventType.TOOL_CALL:
                    print(f"\n  [{timestamp}] TOOL CALL  → {data.get('tool')} {data.get('args', {})}")
                case EventType.TOOL_RESULT:
                    preview = str(data.get("result", ""))[:80]
                    print(f"  [{timestamp}] TOOL RESULT ← {preview}{'…' if len(str(data.get('result', ''))) > 80 else ''}")
                case EventType.TOOL_ERROR:
                    print(f"  [{timestamp}] TOOL ERROR  ✗ {data.get('error')}")
                case _:
                    pass  # USER_INPUT and FINAL_RESPONSE are displayed by main.py

    def get_logs(self) -> List[Dict[str, Any]]:
        """Return a copy of all recorded log entries."""
        return list(self._log)

    def clear(self) -> None:
        self._log.clear()


class ToolUsageTracker(Observer):
    """
    Tracks how many times each tool was invoked and how many calls failed.

    Provides a human-readable statistics report.
    """

    def __init__(self) -> None:
        self._calls:  Dict[str, int] = {}
        self._errors: Dict[str, int] = {}

    def update(self, event_type: EventType, data: Dict[str, Any]) -> None:
        if event_type == EventType.TOOL_CALL:
            tool = data.get("tool", "unknown")
            self._calls[tool] = self._calls.get(tool, 0) + 1

        elif event_type == EventType.TOOL_ERROR:
            tool = data.get("tool", "unknown")
            self._errors[tool] = self._errors.get(tool, 0) + 1

        elif event_type == EventType.SESSION_RESET:
            self._calls.clear()
            self._errors.clear()

    def get_stats(self) -> str:
        """Return a formatted string of tool usage statistics."""
        if not self._calls:
            return "No tools have been used in this session."

        total = sum(self._calls.values())
        lines = [
            "─" * 36,
            f"  Tool Usage  ({total} total call{'s' if total != 1 else ''})",
            "─" * 36,
        ]
        for tool, count in sorted(self._calls.items(), key=lambda x: -x[1]):
            errs = self._errors.get(tool, 0)
            bar  = "█" * count
            lines.append(f"  {tool:<20} {bar}  {count} ({errs} err)")
        lines.append("─" * 36)
        return "\n".join(lines)
