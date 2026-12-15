"""Strict validation base and shared scalar types. Imports nothing else from the package."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Positive = Annotated[float, Field(gt=0)]
Nonnegative = Annotated[float, Field(ge=0)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Direction = Annotated[float, Field(ge=-1, le=1)]
Key = Annotated[str, Field(pattern=r'^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True,
                              str_strip_whitespace=True, str_min_length=1)
