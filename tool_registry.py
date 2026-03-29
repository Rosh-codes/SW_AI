"""
tool_registry.py
----------------
Central registry that maps tool names to BaseTool instances and dispatches
execution requests.

Design Patterns applied:
  - Registry / Factory Pattern (GoF): tools are registered at start-up and
    looked up by name at runtime — no giant if/elif chains anywhere in the
    codebase.
  - Single Responsibility Principle (SRP): this class only manages the
    lifecycle and lookup of tools.
  - Open/Closed Principle (OCP): registering a new tool requires zero
    modifications to existing code.
  - Dependency Inversion Principle (DIP): depends on the BaseTool abstraction,
    never on concrete tool classes.
"""

from __future__ import annotations

from typing import Any, Dict, List

from base_tool import BaseTool


class ToolRegistry:
    """
    Manages registration, discovery, and execution of all available tools.

    Usage::

        registry = ToolRegistry()
        registry.register(CalculatorTool())
        registry.register(WeatherTool())

        result = registry.execute("calculator", expression="2 + 2")
        schemas = registry.get_declarations()   # → pass to Gemini API
    """

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}

    # ------------------------------------------------------------------ #
    #  Registration                                                         #
    # ------------------------------------------------------------------ #

    def register(self, tool: BaseTool) -> None:
        """
        Register a tool.

        Args:
            tool: A concrete BaseTool instance.

        Raises:
            TypeError:  if ``tool`` is not a BaseTool subclass.
            ValueError: if a tool with the same name is already registered.
        """
        if not isinstance(tool, BaseTool):
            raise TypeError(f"Expected a BaseTool instance, got {type(tool).__name__!r}.")
        if tool.name in self._tools:
            raise ValueError(f"A tool named {tool.name!r} is already registered.")
        self._tools[tool.name] = tool

    def unregister(self, tool_name: str) -> None:
        """Remove a tool from the registry by name."""
        self._tools.pop(tool_name, None)

    # ------------------------------------------------------------------ #
    #  Execution                                                            #
    # ------------------------------------------------------------------ #

    def execute(self, tool_name: str, **kwargs: Any) -> str:
        """
        Dispatch a tool call by name.

        Args:
            tool_name: The ``name`` attribute of the target tool.
            **kwargs:  Arguments forwarded to ``BaseTool.execute``.

        Returns:
            The string result produced by the tool.

        Raises:
            ValueError: if no tool with ``tool_name`` is registered.
        """
        if tool_name not in self._tools:
            available = ", ".join(self._tools.keys()) or "none"
            raise ValueError(
                f"Unknown tool {tool_name!r}. Available tools: {available}."
            )
        return self._tools[tool_name].execute(**kwargs)

    # ------------------------------------------------------------------ #
    #  Discovery / schema                                                   #
    # ------------------------------------------------------------------ #

    def get_declarations(self) -> List[Dict[str, Any]]:
        """
        Return the Gemini function-calling declarations for all registered tools.

        The list is passed directly to ``GenerativeModel(tools=[...])``.
        """
        return [tool.get_declaration() for tool in self._tools.values()]

    def list_tools(self) -> List[str]:
        """Return the names of all registered tools."""
        return list(self._tools.keys())

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, tool_name: str) -> bool:
        return tool_name in self._tools

    def __repr__(self) -> str:
        return f"ToolRegistry(tools={self.list_tools()})"
