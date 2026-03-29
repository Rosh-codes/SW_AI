# Personal AI Assistant – SE Assignment

An adaptive AI agent built with the Google Gemini API. The agent maintains conversation history, reasons about user requests, and autonomously decides when to call external tools using the ReAct pattern.

---

## Features

- Natural language conversation with contextual memory
- Autonomous tool selection (the agent decides when to use a tool)
- 5 integrated tools: Calculator, Weather, Date/Time, Translation, Wikipedia
- Clean architecture following SOLID principles and GoF design patterns

---

## Architecture

The system is split into focused, single-responsibility components:

```
main.py               ← CLI entry point, wires everything together
agent.py              ← ReAct loop (Reason → Act → Observe)
base_tool.py          ← Abstract tool interface (Strategy Pattern)
tool_registry.py      ← Tool registration and dispatch (Registry/Factory Pattern)
memory_manager.py     ← Conversation history storage
observers.py          ← Event monitoring (Observer Pattern)
tools/
  calculator_tool.py  ← Safe math expression evaluator
  weather_tool.py     ← Current weather via wttr.in
  datetime_tool.py    ← Date and time with timezone support
  translation_tool.py ← Text translation via MyMemory API  [Custom Tool 1]
  wikipedia_tool.py   ← Wikipedia article summaries         [Custom Tool 2]
```

### Design Patterns Used

| Pattern | Where |
|---|---|
| Strategy | Each `BaseTool` subclass is a swappable strategy |
| Registry / Factory | `ToolRegistry` maps names to tool instances at runtime |
| Observer | `LoggingObserver` and `ToolUsageTracker` monitor agent events |
| ReAct | Agent loop: Reason → Act → Observe until final answer |

### SOLID Principles

- **SRP** – each class has exactly one responsibility
- **OCP** – adding a new tool requires only a new file and one `register()` call
- **LSP** – all tools are safely substitutable for `BaseTool`
- **ISP** – `BaseTool` exposes only what tools need
- **DIP** – `Agent` depends on `ToolRegistry` and `MemoryManager` abstractions, injected at construction

---

## Setup

**Requirements:** Python 3.10+

```bash
pip install google-genai requests python-dotenv
```

Create a `.env` file (copy from `.env.example`):

```bash
cp .env.example .env
```

Add your Gemini API key to `.env`:

```
GEMINI_API_KEY=your_key_here
```

Get a free key at [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey).

---

## Running

```bash
python main.py
```

Optional flags:

```bash
python main.py --verbose          # shows tool calls in real time
python main.py --model gemini-2.5-flash  # specify model
```

---

## Example Prompts

| Tool | Example |
|---|---|
| Calculator | `what is sqrt(144) + 2 ** 8` |
| Weather | `what is the weather in Riga` |
| Date/Time | `what time is it in Tokyo` |
| Translation | `translate "good morning" to Japanese` |
| Wikipedia | `tell me about the Eiffel Tower` |

---

## Session Commands

| Command | Action |
|---|---|
| `reset` | Clear conversation history |
| `history` | Show conversation so far |
| `stats` | Display tool usage statistics |
| `help` | List all commands |
| `quit` | Exit |

---

## Tools

### Built-in Tools

**Calculator** – evaluates mathematical expressions safely using Python's `ast` module (no `eval`). Supports arithmetic, exponentiation, and functions like `sqrt`, `sin`, `log`.

**Weather** – fetches current conditions (temperature, humidity, wind) for any city using the free [wttr.in](https://wttr.in) API. No API key required.

**DateTime** – returns the current date and time in any IANA timezone (e.g. `America/New_York`, `Asia/Tokyo`).

### Custom Tools

**Translation** *(Custom Tool 1)* – translates text between any two languages using the free [MyMemory API](https://mymemory.translated.net). Accepts ISO 639-1 language codes (`en`, `fr`, `de`, `ja`, etc.) with auto-detection support.

**Wikipedia** *(Custom Tool 2)* – retrieves the introduction section of any Wikipedia article. Uses the Wikipedia REST API and OpenSearch to handle free-text queries like `"who is Nikola Tesla"`.

---

## Adding a New Tool

1. Create `tools/my_tool.py` inheriting from `BaseTool`
2. Implement `name`, `description`, `execute()`, and `get_declaration()`
3. Register it in `main.py`:

```python
registry.register(MyTool())
```

No other files need to change — this is the Open/Closed Principle in action.

---

## Notes

- The free Gemini API tier allows ~5 requests per minute. The agent retries automatically on rate limit errors.
- The `.env` file is gitignored — never commit your API key.
