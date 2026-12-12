"""Pydantic models matching the shared contract exactly."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


# Plain-language strength of a factor, for patients (they never see the numbers).
# impact is a SHAP log-odds contribution: >= 0.5 multiplies the odds by about 1.65 or more.
STRONG_IMPACT = 0.5
Strength = Literal["a_lot", "somewhat"]


def strength_for(impact: float) -> str:
    return "a_lot" if impact >= STRONG_IMPACT else "somewhat"


class TopFactor(BaseModel):
    feature: str
    label: str
    impact: float  # log-odds, shown to clinicians only
    strength: Strength = "somewhat"  # derived from impact, so old rows get it too

    @model_validator(mode="after")
    def _derive_strength(self) -> "TopFactor":
        self.strength = strength_for(self.impact)
        return self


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
