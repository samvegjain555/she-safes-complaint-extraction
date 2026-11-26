"""API request and response contract for complaint extraction."""
from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Region(str, Enum):
    HEAD = "HEAD"
    NECK = "NECK"
    CHEST = "CHEST"
    ABDOMEN = "ABDOMEN"
    UPPER_BACK = "UPPER_BACK"
    LOWER_BACK = "LOWER_BACK"
    LEFT_ARM = "LEFT_ARM"
    RIGHT_ARM = "RIGHT_ARM"
    LEFT_LEG = "LEFT_LEG"
    RIGHT_LEG = "RIGHT_LEG"
    PELVIS = "PELVIS"
    GENERALIZED = "GENERALIZED"
    OTHER = "OTHER"


class Laterality(str, Enum):
    LEFT = "LEFT"
    RIGHT = "RIGHT"
    BILATERAL = "BILATERAL"
    MIDLINE = "MIDLINE"
    UNSPECIFIED = "UNSPECIFIED"


class Severity(str, Enum):
    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"


class DurationUnit(str, Enum):
    MINUTES = "MINUTES"
    HOURS = "HOURS"
    DAYS = "DAYS"
    WEEKS = "WEEKS"
    MONTHS = "MONTHS"


class ExtractRequest(StrictModel):
    complaint_date: date
    description: str = Field(min_length=1, max_length=5000)

    @model_validator(mode="after")
    def description_must_not_be_blank(self):
        if not self.description.strip():
            raise ValueError("description must not be blank")
        return self


class BodyPart(StrictModel):
    region: Region
    laterality: Laterality
    raw_span: str = Field(min_length=1)


class Symptom(StrictModel):
    symptom_name: str = Field(min_length=1)
    raw_span: str = Field(min_length=1)
    severity: Severity
    duration_value: int | None = Field(default=None, ge=0)
    duration_unit: DurationUnit | None = None
    confidence: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def duration_fields_must_match(self):
        if (self.duration_value is None) != (self.duration_unit is None):
            raise ValueError("duration_value and duration_unit must both be set or both be null")
        return self


class Metadata(StrictModel):
    model_version: str
    inference_time_ms: float = Field(ge=0)
    truncated: bool


class ExtractResponse(StrictModel):
    affected_body_parts: list[BodyPart]
    symptoms: list[Symptom]
    negated_symptoms: list[str]
    metadata: Metadata


class HealthResponse(StrictModel):
    status: str
    model_ready: bool
