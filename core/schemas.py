from pydantic import BaseModel
from typing import Optional


class LLMResponse(BaseModel):
    answer: str
    sources: list[str]
    needs_human: bool
    reason: Optional[str] = None