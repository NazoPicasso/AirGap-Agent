import ast
import operator as op

from pydantic import BaseModel, ConfigDict, Field

from airgap.tools.base import ToolSpec

_BIN = {
    ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul,
    ast.Div: op.truediv, ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: op.pow,
}
_UN = {ast.UAdd: op.pos, ast.USub: op.neg}


def _eval(node: ast.AST):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 1e9):
            raise ValueError("exponent or base too large")
        return _BIN[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UN:
        return _UN[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


def safe_eval(expr: str) -> str:
    result = _eval(ast.parse(expr.strip(), mode="eval").body)
    if isinstance(result, float):
        return format(result, ".10g")
    return str(result)


class CalcArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expression: str = Field(min_length=1, max_length=200)


calculator = ToolSpec(
    name="calculator",
    description='Evaluate arithmetic. args: {"expression": "(125 * 8) + 37"}',
    args_model=CalcArgs,
    fn=lambda a: safe_eval(a.expression),
)
