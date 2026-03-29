"""
tools/calculator_tool.py
------------------------
Safe arithmetic expression evaluator.

Uses Python's ``ast`` module to parse and evaluate mathematical expressions
without calling ``eval()`` directly, preventing code-injection attacks.
"""

from __future__ import annotations

import ast
import math
import operator
from typing import Any, Dict

from base_tool import BaseTool

# ─────────────────────────────────────────────────────────────────────────────
#  Safe AST evaluator
# ─────────────────────────────────────────────────────────────────────────────

_BINARY_OPS: Dict[type, Any] = {
    ast.Add:  operator.add,
    ast.Sub:  operator.sub,
    ast.Mult: operator.mul,
    ast.Div:  operator.truediv,
    ast.Pow:  operator.pow,
    ast.Mod:  operator.mod,
    ast.FloorDiv: operator.floordiv,
}

_UNARY_OPS: Dict[type, Any] = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_NAMES: Dict[str, Any] = {
    "pi":    math.pi,
    "e":     math.e,
    "sqrt":  math.sqrt,
    "abs":   abs,
    "round": round,
    "log":   math.log,
    "log10": math.log10,
    "sin":   math.sin,
    "cos":   math.cos,
    "tan":   math.tan,
    "ceil":  math.ceil,
    "floor": math.floor,
}


def _safe_eval(node: ast.AST) -> float:
    """Recursively evaluate an AST node using only permitted operations."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)

    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _BINARY_OPS:
            raise ValueError(f"Operator '{op_type.__name__}' is not allowed.")
        left  = _safe_eval(node.left)
        right = _safe_eval(node.right)
        if op_type == ast.Div and right == 0:
            raise ZeroDivisionError("Division by zero.")
        return _BINARY_OPS[op_type](left, right)

    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _UNARY_OPS:
            raise ValueError(f"Unary operator '{op_type.__name__}' is not allowed.")
        return _UNARY_OPS[op_type](_safe_eval(node.operand))

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise ValueError("Only built-in math functions are allowed.")
        func_name = node.func.id
        if func_name not in _SAFE_NAMES:
            raise ValueError(f"Function '{func_name}' is not allowed.")
        args = [_safe_eval(a) for a in node.args]
        return _SAFE_NAMES[func_name](*args)

    if isinstance(node, ast.Name):
        if node.id in _SAFE_NAMES:
            return _SAFE_NAMES[node.id]
        raise ValueError(f"Name '{node.id}' is not allowed.")

    raise ValueError(f"Unsupported expression element: {type(node).__name__}.")


# ─────────────────────────────────────────────────────────────────────────────
#  Tool class
# ─────────────────────────────────────────────────────────────────────────────

class CalculatorTool(BaseTool):
    """
    Evaluates mathematical expressions safely.

    Supports: +, -, *, /, //, %, **, and common math functions
    (sqrt, log, sin, cos, tan, ceil, floor, abs, round).
    Constants: pi, e.
    """

    @property
    def name(self) -> str:
        return "calculator"

    @property
    def description(self) -> str:
        return (
            "Evaluates a mathematical expression and returns the numeric result. "
            "Supports arithmetic operators (+, -, *, /, //, %, **) and common "
            "math functions: sqrt, log, log10, sin, cos, tan, ceil, floor, abs, round. "
            "Constants: pi, e. Example: 'sqrt(144) + pi'."
        )

    def execute(self, expression: str) -> str:
        """
        Args:
            expression: A mathematical expression string, e.g. '2 ** 10 + sqrt(9)'.

        Returns:
            The numeric result as a formatted string.
        """
        try:
            tree = ast.parse(expression.strip(), mode="eval")
            result = _safe_eval(tree.body)
            # Return integer representation when the result is a whole number
            if result == int(result):
                return str(int(result))
            return f"{result:.6g}"
        except ZeroDivisionError:
            return "Error: division by zero."
        except SyntaxError:
            return f"Error: '{expression}' is not a valid mathematical expression."
        except ValueError as exc:
            return f"Error: {exc}"
        except Exception as exc:  # noqa: BLE001
            return f"Error evaluating expression: {exc}"

    def get_declaration(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": (
                            "A mathematical expression to evaluate, "
                            "e.g. '2 ** 10', 'sqrt(144) / 2', '100 * 1.08 ** 5'."
                        ),
                    }
                },
                "required": ["expression"],
            },
        }
