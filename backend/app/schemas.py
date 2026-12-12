"""Pydantic models matching the shared contract exactly."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Channel = Literal["web", "ussd"]
Level = Literal["low", "moderate", "high", "urgent"]
Status = Literal["new", "reviewed", "referred"]
Binary = Literal[0, 1]


class Answers(BaseModel):
    """The 13 model input fields, all required, with contract ranges."""

    model_config = ConfigDict(extra="forbid")

    age: int = Field(..., ge=18, le=49)
    chronic_pain_level: float = Field(..., ge=0, le=10)
    irregular_periods: Binary
    infertility: Binary
    hormone_abnormality: Binary
    disabling_period_pain: Binary
    pelvic_pain_between_periods: Binary
    heavy_bleeding: Binary
    pain_during_sex: Binary
    pain_passing_urine_or_stool: Binary
    bloating_or_nausea: Binary
    family_history: Binary
    days_missed_per_month: int = Field(..., ge=0, le=31)


class RedFlags(BaseModel):
    """Checked by rules, never by the model."""

    model_config = ConfigDict(extra="forbid")

    sudden_severe_pain: bool = False
    missed_period_with_pain: bool = False
    fever_with_pelvic_pain: bool = False
    heavy_bleeding_with_dizziness: bool = False


class AssessmentRequest(BaseModel):
    channel: Channel
    answers: Answers
    red_flags: RedFlags = Field(default_factory=RedFlags)


class TopFactor(BaseModel):
    feature: str
    label: str
    impact: float


class AssessmentResult(BaseModel):
    ref_code: str
    channel: Channel
    created_at: datetime
    urgent: bool
    urgent_reasons: list[str]
    level: Level
    probability: Optional[float]
    top_factors: list[TopFactor]
    advice: str
    clinician_suggestions: list[str]
    answers: dict
    red_flags: dict
    status: Status

    model_config = ConfigDict(from_attributes=True)


class StatusUpdate(BaseModel):
    status: Status


class DeleteRequest(BaseModel):
    """Body of DELETE /api/assessments/{ref}."""

    confirm_ref_code: str = Field(..., max_length=20)
    pin: Optional[str] = Field(None, max_length=8)
