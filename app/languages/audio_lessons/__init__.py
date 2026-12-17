"""Shared metadata for authored audio lessons and their exports."""

from pydantic import BaseModel, ConfigDict, Field

MAX_EXTRA_RESPONSE_SECONDS = 30


class Curriculum(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sequence: int = Field(gt=0)
    level: str = Field(min_length=1, max_length=40)
    topic: str = Field(min_length=1, max_length=80)
    goal: str = Field(min_length=1, max_length=240)
