"""
base_tool.py
------------
Defines the abstract BaseTool interface used by all tools.

Design Patterns applied:
  - Strategy Pattern: each concrete tool is an interchangeable strategy.
  - Interface Segregation Principle (ISP): the interface is minimal and focused.
  - Open/Closed Principle (OCP): new tools are added by subclassing, not by
    modifying any existing code.
  - Dependency Inversion Principle (DIP): high-level modules (Agent,
    ToolRegistry) depend on this abstraction, never on concrete classes.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseTool(ABC):
    """
    Abstract base class that every tool must implement.

    Concrete subclasses must provide:
      - ``name``            – a unique string identifier used by the LLM.
      - ``description``     – a human-readable description surfaced to the LLM.
      - ``execute(**kwargs)`` – the actual tool logic.
      - ``get_declaration()`` – a Gemini-compatible function-calling JSON schema.
    """

    # ------------------------------------------------------------------ #
    #  Abstract properties                                                  #
    # ------------------------------------------------------------------ #

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for this tool (used as function name by the LLM)."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Short description of what the tool does (shown to the LLM)."""

    # ------------------------------------------------------------------ #
    #  Abstract methods                                                     #
    # ------------------------------------------------------------------ #

    @abstractmethod
    def execute(self, **kwargs: Any) -> str:
        """
        Run the tool with the keyword arguments provided by the LLM.

        Must always return a plain string so that the agent can embed the
        result directly into the conversation history.

        Raises:
            ValueError: if required arguments are missing or invalid.
        """

    @abstractmethod
    def get_declaration(self) -> Dict[str, Any]:
        """
        Return a Gemini function-calling declaration dictionary.

        Expected schema::

            {
                "name": "<tool_name>",
                "description": "<what the tool does>",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "<param>": {
                            "type": "string",   # or number / integer / boolean
                            "description": "..."
                        },
                        ...
                    },
                    "required": ["<param>", ...]
                }
            }
        """

    # ------------------------------------------------------------------ #
    #  Concrete helpers shared by all tools                                 #
    # ------------------------------------------------------------------ #

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(name={self.name!r})"
