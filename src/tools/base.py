from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel


@dataclass
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    fn: Callable[[BaseModel], str]
