from typing import Literal, Optional, Union
from pydantic import BaseModel

class PlannerStep(BaseModel):
    action: Literal["tap", "type", "navigate", "confirm", "assert_color"]
    target: Optional[str] = None
    text: Optional[str] = None
    expected: Optional[str] = None
    reasoning: Optional[str] = None


# --- Execution models (USED BY EXECUTOR) ---
class TapStep(BaseModel):
    action: Literal["tap"]
    target: str

class TypeStep(BaseModel):
    action: Literal["type"]
    text: str

class NavigateStep(BaseModel):
    action: Literal["navigate"]
    target: str

class ConfirmStep(BaseModel):
    action: Literal["confirm"]

class AssertColorStep(BaseModel):
    action: Literal["assert_color"]
    target: str
    expected: str


ActionStep = Union[
    TapStep,
    TypeStep,
    NavigateStep,
    ConfirmStep,
    AssertColorStep,
]
