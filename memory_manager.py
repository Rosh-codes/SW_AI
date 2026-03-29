"""
memory_manager.py
-----------------
Manages conversation history for the agent session.

Design Patterns applied:
  - Single Responsibility Principle (SRP): this module's only job is storing
    and querying the conversation history.  It knows nothing about the LLM,
    tools, or I/O.
  - Liskov Substitution Principle (LSP): the Turn dataclass is immutable and
    safe to use wherever a mapping of role/content is expected.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


# ─────────────────────────────────────────────────────────────────────────────
#  Data model
# ─────────────────────────────────────────────────────────────────────────────

class TurnType(Enum):
    USER        = "user"
    ASSISTANT   = "assistant"
    TOOL_CALL   = "tool_call"
    TOOL_RESULT = "tool_result"


@dataclass(frozen=True)
class Turn:
    """
    Immutable record of a single conversational turn.

    Attributes:
        type:      Classification of the turn (user / assistant / tool).
        content:   Human-readable content of the turn.
        timestamp: Wall-clock time the turn was recorded.
        metadata:  Optional extra context (tool name, args, error, …).
    """
    type:      TurnType
    content:   str
    timestamp: datetime           = field(default_factory=datetime.now)
    metadata:  Dict[str, Any]     = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────────────────
#  Manager
# ─────────────────────────────────────────────────────────────────────────────

class MemoryManager:
    """
    Stores and retrieves conversational turns within a single agent session.

    The manager deliberately does *not* know about Gemini-specific types;
    that translation is handled in Agent.  This keeps the memory layer
    framework-agnostic and easily testable.

    Args:
        max_turns: Maximum number of turns retained.  Older turns are
                   silently dropped when the limit is exceeded.
    """

    def __init__(self, max_turns: int = 100) -> None:
        self._turns:     List[Turn] = []
        self._max_turns: int        = max_turns

    # ------------------------------------------------------------------ #
    #  Write                                                                #
    # ------------------------------------------------------------------ #

    def add_user_turn(self, content: str) -> None:
        """Record a message from the user."""
        self._append(TurnType.USER, content)

    def add_assistant_turn(self, content: str) -> None:
        """Record a final text response from the assistant."""
        self._append(TurnType.ASSISTANT, content)

    def add_tool_call(
        self,
        tool_name: str,
        args: Dict[str, Any],
        result: str,
    ) -> None:
        """
        Record that a tool was called and what it returned.

        Args:
            tool_name: The tool's unique identifier.
            args:      The arguments the LLM passed to the tool.
            result:    The string the tool returned (or an error message).
        """
        summary = f"[Tool] {tool_name}({args}) → {result[:120]}{'…' if len(result) > 120 else ''}"
        self._append(
            TurnType.TOOL_CALL,
            summary,
            metadata={"tool": tool_name, "args": args, "result": result},
        )

    # ------------------------------------------------------------------ #
    #  Read                                                                 #
    # ------------------------------------------------------------------ #

    def get_turns(
        self,
        turn_type: Optional[TurnType] = None,
    ) -> List[Turn]:
        """
        Return turns, optionally filtered by type.

        Args:
            turn_type: If provided, only turns of this type are returned.
        """
        if turn_type is not None:
            return [t for t in self._turns if t.type == turn_type]
        return list(self._turns)

    def get_conversation_summary(self) -> str:
        """
        Return a plain-text summary of the conversation (user + assistant only).
        Useful for debugging and the ``history`` command in main.py.
        """
        lines: List[str] = []
        for turn in self._turns:
            if turn.type == TurnType.USER:
                lines.append(f"You:       {turn.content}")
            elif turn.type == TurnType.ASSISTANT:
                lines.append(f"Assistant: {turn.content}")
            elif turn.type == TurnType.TOOL_CALL:
                lines.append(f"           {turn.content}")
        return "\n".join(lines) if lines else "(empty conversation)"

    def turn_count(self) -> int:
        """Total number of turns stored."""
        return len(self._turns)

    # ------------------------------------------------------------------ #
    #  Session management                                                   #
    # ------------------------------------------------------------------ #

    def clear(self) -> None:
        """Erase all stored turns (start a new session)."""
        self._turns.clear()

    # ------------------------------------------------------------------ #
    #  Internal helpers                                                     #
    # ------------------------------------------------------------------ #

    def _append(
        self,
        turn_type: TurnType,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        turn = Turn(type=turn_type, content=content, metadata=metadata or {})
        self._turns.append(turn)
        if len(self._turns) > self._max_turns:
            # Drop oldest turns while preserving balance
            self._turns = self._turns[-self._max_turns :]
