from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginIn(BaseModel):
    email: str
    password: str


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    email: str = Field(min_length=5, max_length=320)
    password: str = Field(min_length=12, max_length=1024)
    role: str = "Analyst"


class SystemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    purpose: str = Field(min_length=1, max_length=5000)
    owner: str = Field(min_length=1, max_length=160)
    business_unit: str = ""
    model_provider: str = ""
    data_categories: str = ""
    deployment_type: str = ""
    user_population: str = ""
    criticality: str = "Medium"


class SystemComponentIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    component_type: str
    description: str = Field(default="", max_length=5000)
    version_label: str = Field(default="", max_length=160)
    provider: str = Field(default="", max_length=200)
    reason: str = Field(min_length=1, max_length=2000)


class EvidenceRecordIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    source_type: str
    source_reference: str = Field(min_length=1, max_length=3000)
    component_id: int | None = None
    question_id: str | None = None
    valid_until: str | None = None
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("valid_until")
    @classmethod
    def valid_expiry_date(cls, value: str | None) -> str | None:
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("Expiry date must use YYYY-MM-DD") from exc
        return value


class EvidenceReviewIn(BaseModel):
    status: str
    review_note: str = Field(min_length=1, max_length=3000)


class AnswerIn(BaseModel):
    answer: str
    notes: str = Field(default="", max_length=5000)
    evidence_reference: str = Field(default="", max_length=1000)
    evidence_status: str = "Not provided"
    na_reason: str = Field(default="", max_length=1000)
    evidence_ids: list[int] = Field(default_factory=list, max_length=20)


class AnswersIn(BaseModel):
    answers: dict[str, AnswerIn]
    impact: int | None = Field(default=None, ge=1, le=5)
    likelihood: int | None = Field(default=None, ge=1, le=5)


class MitigationIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    finding_id: str
    owner: str = ""
    due_date: str = ""
    status: str = "Planned"
    effectiveness: int = Field(default=0, ge=0, le=80)
    justification: str = ""
    evidence_reference: str = ""

    @field_validator("due_date")
    @classmethod
    def valid_due_date(cls, value: str) -> str:
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("Due date must use YYYY-MM-DD") from exc
        return value


class MitigationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=240)
    owner: str | None = None
    due_date: str | None = None
    status: str | None = None
    effectiveness: int | None = Field(default=None, ge=0, le=80)
    justification: str | None = None
    evidence_reference: str | None = None

    @field_validator("due_date")
    @classmethod
    def valid_due_date(cls, value: str | None) -> str | None:
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValueError("Due date must use YYYY-MM-DD") from exc
        return value
