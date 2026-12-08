from pydantic import BaseModel, Field
from typing import Literal

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    mode: Literal["beginner", "standard", "technical"] = "standard"
    history: list[dict[str, str]] = Field(default_factory=list, max_length=20)
    top_k: int = Field(default=5, ge=1, le=10)

class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    method: Literal["dense", "tfidf", "both", "hybrid"] = "both"

class PromptRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    strategy: Literal["basic", "role", "grounded", "citation", "uncertainty"] = "uncertainty"
    mode: Literal["beginner", "standard", "technical"] = "standard"
