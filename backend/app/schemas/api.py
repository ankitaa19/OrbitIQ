from pydantic import BaseModel, ConfigDict, Field, field_validator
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
    strategy: Literal["basic", "role", "grounded", "citation", "uncertainty", "few_shot", "structured"] = "uncertainty"
    mode: Literal["beginner", "standard", "technical"] = "standard"


ReviewRating = int | Literal["na"] | None


class HumanReviewSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: str = Field(min_length=1, max_length=80)
    reviewer_id: str = Field(min_length=1, max_length=80)
    scores: dict[Literal["factual_correctness", "relevance", "completeness", "evidence_grounding", "citation_accuracy", "clarity", "appropriate_uncertainty", "abstention_appropriateness"], ReviewRating] = Field(default_factory=dict)
    unsupported_claims: str = Field(default="", max_length=5000)
    comments: str = Field(default="", max_length=5000)
    expected_abstention: bool = False

    @field_validator("scores")
    @classmethod
    def validate_ratings(cls, value):
        if any(rating is not None and rating != "na" and (not isinstance(rating, int) or isinstance(rating, bool) or not 1 <= rating <= 5) for rating in value.values()):
            raise ValueError("Human review ratings must be integers from 1 to 5 or 'na'.")
        return value


class NegativeCandidateReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: str = Field(min_length=1, max_length=160)
    is_irrelevant: bool | None = None
    comments: str = Field(default="", max_length=2000)


class TrainingDatasetReviewSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: str = Field(min_length=1, max_length=200)
    reviewer_id: str = Field(min_length=1, max_length=80)
    scientifically_accurate: bool | None = None
    positive_answers_question: bool | None = None
    positive_sufficient_evidence: bool | None = None
    question_ambiguous: bool | None = None
    decision: Literal["approve", "correct", "reject"]
    negative_reviews: list[NegativeCandidateReview] = Field(default_factory=list, max_length=20)
    corrected_question: str = Field(default="", max_length=2000)
    corrected_positive_passage: str = Field(default="", max_length=12000)
    comments: str = Field(default="", max_length=5000)

    @field_validator("negative_reviews")
    @classmethod
    def negative_reviews_are_unique(cls, value):
        ids = [row.chunk_id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("Negative candidate IDs must be unique.")
        return value


class HeldoutRelevanceReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: str = Field(min_length=1, max_length=160)
    relevant: bool | None = None
    comments: str = Field(default="", max_length=2000)


class HeldoutEvaluationReviewSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: str = Field(min_length=1, max_length=200)
    reviewer_id: str = Field(min_length=1, max_length=80)
    question_clear: bool | None = None
    expected_behavior_correct: bool | None = None
    decision: Literal["approve", "correct", "reject"]
    relevance_reviews: list[HeldoutRelevanceReview] = Field(default_factory=list, max_length=20)
    corrected_question: str = Field(default="", max_length=2000)
    comments: str = Field(default="", max_length=5000)


class DatasetReviewImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["json", "csv"]
    content: str = Field(min_length=1, max_length=5_000_000)
