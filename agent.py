"""
agent.py
--------
Core agent that orchestrates the ReAct (Reason → Act → Observe) loop using
the Google Gemini API (google-genai SDK).

Design Patterns applied:
  - Single Responsibility Principle (SRP): the Agent only manages the LLM
    interaction and orchestration loop.
  - Dependency Inversion Principle (DIP): depends on MemoryManager and
    ToolRegistry abstractions injected at construction time.
  - Observer Pattern (GoF): inherits Observable so monitors can subscribe
    without changing this class.
  - Open/Closed Principle (OCP): adding new tools never requires touching this file.
"""

from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types

from memory_manager import MemoryManager
from observers import EventType, Observable
from tool_registry import ToolRegistry

# Maps JSON schema type strings (from get_declaration) to genai Type enum values
_SCHEMA_TYPE_MAP: Dict[str, types.Type] = {
    "string":  types.Type.STRING,
    "number":  types.Type.NUMBER,
    "integer": types.Type.INTEGER,
    "boolean": types.Type.BOOLEAN,
    "array":   types.Type.ARRAY,
    "object":  types.Type.OBJECT,
}


class Agent(Observable):
    """
    Personal AI assistant powered by Gemini.

    Follows the ReAct pattern:
      1. Reason  – send the conversation to Gemini and let it decide.
      2. Act     – if Gemini requests a tool call, execute it via the registry.
      3. Observe – feed the tool result back to Gemini.
      4. Repeat until Gemini produces a final text answer.
    """

    SYSTEM_PROMPT: str = (
        "You are a helpful, conversational personal assistant. "
        "You have access to a set of tools to look up real-time information. "
        "Use a tool whenever the user asks for something you cannot answer "
        "from memory alone (e.g. current weather, calculations, translations). "
        "Always explain what you are doing in plain language before using a tool, "
        "and summarise the result naturally after receiving it."
    )

    MAX_ITERATIONS: int = 10

    def __init__(
        self,
        api_key: str,
        tool_registry: ToolRegistry,
        memory_manager: MemoryManager,
        model_name: str = "gemini-2.5-flash",
        verbose: bool = False,
    ) -> None:
        super().__init__()
        self._client         = genai.Client(api_key=api_key)
        self._registry       = tool_registry
        self._memory         = memory_manager
        self._model_name     = model_name
        self._verbose        = verbose
        self._chat_config    = self._build_config()
        self._chat           = self._start_chat()

    # ------------------------------------------------------------------ #
    #  Public API                                                           #
    # ------------------------------------------------------------------ #

    def process_message(self, user_input: str) -> str:
        """Accept a user message, run the ReAct loop, return the final reply."""
        self._memory.add_user_turn(user_input)
        self.notify_observers(EventType.USER_INPUT, {"message": user_input})

        try:
            return self._react_loop(user_input)
        except Exception as exc:  # noqa: BLE001
            msg = f"An unexpected error occurred: {exc}"
            self._memory.add_assistant_turn(msg)
            return msg

    def reset_session(self) -> None:
        """Clear conversation history and restart the Gemini chat session."""
        self._memory.clear()
        self._chat = self._start_chat()
        self.notify_observers(EventType.SESSION_RESET, {})

    # ------------------------------------------------------------------ #
    #  ReAct loop                                                           #
    # ------------------------------------------------------------------ #

    def _react_loop(self, user_input: str) -> str:
        """Execute Reason → Act → Observe until Gemini returns a text answer."""
        response = self._send_with_retry(user_input)

        for _ in range(self.MAX_ITERATIONS):
            function_calls = self._extract_function_calls(response)

            if not function_calls:
                final_text = self._extract_text(response)
                self._memory.add_assistant_turn(final_text)
                self.notify_observers(EventType.FINAL_RESPONSE, {"response": final_text})
                return final_text

            # Act: execute all requested tools
            response_parts = self._execute_function_calls(function_calls)

            # Observe: send results back for next reasoning step
            response = self._send_with_retry(response_parts)

        fallback = "Maximum reasoning steps reached. Please try rephrasing your question."
        self._memory.add_assistant_turn(fallback)
        return fallback

    def _send_with_retry(self, message: Any, max_retries: int = 3) -> Any:
        """Send a message to Gemini, auto-retrying on 429 rate-limit errors."""
        for attempt in range(max_retries):
            try:
                return self._chat.send_message(message)
            except Exception as exc:
                error_str = str(exc)
                if "429" not in error_str or attempt == max_retries - 1:
                    raise
                # Parse suggested retry delay from error message
                match = re.search(r"retry in (\d+(?:\.\d+)?)s", error_str)
                wait = int(float(match.group(1))) + 2 if match else 30
                print(f"\n  [Rate limited — waiting {wait}s before retry…]")
                time.sleep(wait)

    # ------------------------------------------------------------------ #
    #  Tool execution                                                       #
    # ------------------------------------------------------------------ #

    def _execute_function_calls(self, function_calls: List[Any]) -> List[types.Part]:
        """Run all requested tools and package results as FunctionResponse parts."""
        response_parts: List[types.Part] = []

        for fc in function_calls:
            tool_name: str            = fc.name
            tool_args: Dict[str, Any] = dict(fc.args)

            self.notify_observers(EventType.TOOL_CALL, {"tool": tool_name, "args": tool_args})

            tool_result = self._safe_execute(tool_name, tool_args)

            if tool_result.startswith("Error"):
                self.notify_observers(EventType.TOOL_ERROR, {"tool": tool_name, "error": tool_result})
            else:
                self.notify_observers(EventType.TOOL_RESULT, {"tool": tool_name, "result": tool_result})

            self._memory.add_tool_call(tool_name, tool_args, tool_result)

            response_parts.append(
                types.Part.from_function_response(
                    name=tool_name,
                    response={"result": tool_result},
                )
            )

        return response_parts

    def _safe_execute(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """Execute a tool, converting any exception into an error string."""
        try:
            return self._registry.execute(tool_name, **tool_args)
        except ValueError as exc:
            return f"Error – tool not found or invalid args: {exc}"
        except TypeError as exc:
            return f"Error – wrong argument types for '{tool_name}': {exc}"
        except Exception as exc:  # noqa: BLE001
            return f"Error – '{tool_name}' raised an unexpected exception: {exc}"

    # ------------------------------------------------------------------ #
    #  Response parsing helpers                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_function_calls(response: Any) -> List[Any]:
        """Return all FunctionCall objects from a Gemini response."""
        calls: List[Any] = []
        try:
            for part in response.candidates[0].content.parts:
                if part.function_call and part.function_call.name:
                    calls.append(part.function_call)
        except Exception:  # noqa: BLE001
            pass
        return calls

    @staticmethod
    def _extract_text(response: Any) -> str:
        """Return the text content of a Gemini response."""
        try:
            for part in response.candidates[0].content.parts:
                if part.text:
                    return part.text
        except Exception:  # noqa: BLE001
            pass
        return getattr(response, "text", "No response generated.")

    # ------------------------------------------------------------------ #
    #  Gemini config / chat construction                                    #
    # ------------------------------------------------------------------ #

    def _build_config(self) -> types.GenerateContentConfig:
        """Build the GenerateContentConfig with tools and system instruction."""
        declarations = self._registry.get_declarations()
        tools: Optional[List[types.Tool]] = None

        if declarations:
            func_declarations = [self._dict_to_function_declaration(d) for d in declarations]
            tools = [types.Tool(function_declarations=func_declarations)]

        return types.GenerateContentConfig(
            system_instruction=self.SYSTEM_PROMPT,
            tools=tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

    def _start_chat(self) -> Any:
        """Start (or restart) a Gemini chat session."""
        return self._client.chats.create(
            model=self._model_name,
            config=self._chat_config,
        )

    @staticmethod
    def _dict_to_function_declaration(decl: Dict[str, Any]) -> types.FunctionDeclaration:
        """Convert a BaseTool dict declaration to a types.FunctionDeclaration."""
        params_dict = decl.get("parameters", {})
        properties  = params_dict.get("properties", {})
        required    = params_dict.get("required", [])

        schema_properties = {
            prop_name: types.Schema(
                type=_SCHEMA_TYPE_MAP.get(prop_info.get("type", "string"), types.Type.STRING),
                description=prop_info.get("description", ""),
            )
            for prop_name, prop_info in properties.items()
        }

        parameters = types.Schema(
            type=types.Type.OBJECT,
            properties=schema_properties,
            required=required,
        ) if schema_properties else None

        return types.FunctionDeclaration(
            name=decl["name"],
            description=decl.get("description", ""),
            parameters=parameters,
        )
