from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class SourceType(str, Enum):
    image = "image"
    audio = "audio"
    document = "document"
    manual_entry = "manual_entry"


class FieldType(str, Enum):
    string = "string"
    integer = "integer"
    number = "number"
    boolean = "boolean"
    date = "date"


class EvidenceQuality(str, Enum):
    clear = "clear"
    blurred = "blurred"
    unreadable = "unreadable"


QUALITY_RANK = {
    EvidenceQuality.clear: 2,
    EvidenceQuality.blurred: 1,
    EvidenceQuality.unreadable: 0,
}


class RuleType(str, Enum):
    required_field = "required_field"
    required_evidence = "required_evidence"
    evidence_quality = "evidence_quality"
    multiplication = "multiplication"
    value_mismatch = "value_mismatch"
    threshold = "threshold"


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class RuleStatus(str, Enum):
    pass_ = "pass"
    fail = "fail"
    error = "error"


class CheckState(str, Enum):
    satisfied = "satisfied"
    missing = "missing"
    unreadable = "unreadable"
    contradictory = "contradictory"
    unresolved = "unresolved"


# ---------- Task pack domain models (parsed from schema-validated JSON) ----------


class AuthorityBoundary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    boundary_id: str
    domain: str
    description: str
    trigger_step_ids: list[str]
    escalation_reason: str


class RequiredEvidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    evidence_id: str
    source_type: SourceType
    source_location: Optional[str] = None
    material: bool = True
    min_quality: EvidenceQuality = EvidenceQuality.clear


class ExtractedFieldDef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    field_id: str
    field_type: FieldType
    required: bool = False
    evidence_id: Optional[str] = None
    description: Optional[str] = None


class ValidationRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    rule_id: str
    rule_type: RuleType
    severity: Severity
    parameters: dict[str, Any] = Field(default_factory=dict)


class StepDef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    step_id: str
    title: str
    description: Optional[str] = None
    required_evidence: list[RequiredEvidence] = Field(default_factory=list)
    extracted_fields: list[ExtractedFieldDef] = Field(default_factory=list)
    validation_rules: list[ValidationRule] = Field(default_factory=list)


class TaskPack(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    task_id: str
    name: str
    version: str
    description: Optional[str] = None
    authority_boundaries: list[AuthorityBoundary] = Field(default_factory=list)
    steps: list[StepDef]


# ---------- Engine runtime input: extraction data supplied at runtime ----------


class EvidenceState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: str
    present: bool = False
    quality: Optional[EvidenceQuality] = None
    source_type: Optional[SourceType] = None
    source_location: Optional[str] = None


class ExtractedValue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field_id: str
    field_type: FieldType
    value: Optional[Any] = None
    evidence_id: Optional[str] = None
    source_type: Optional[SourceType] = None
    source_location: Optional[str] = None
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    verification_status: Optional[str] = None


# ---------- Engine output: structured validation report ----------


class RuleResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rule_id: str
    rule_type: RuleType
    severity: Severity
    status: RuleStatus
    state: CheckState
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class EscalationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    boundary_id: str
    domain: str
    escalation_reason: str
    trigger_step_id: str
    trigger_rule_id: str
    field_id: Optional[str] = None
    field_value: Optional[Any] = None
    evidence_id: Optional[str] = None
    source_type: Optional[SourceType] = None
    source_location: Optional[str] = None


class StepResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    step_id: str
    title: str
    results: list[RuleResult] = Field(default_factory=list)
    escalations: list[EscalationItem] = Field(default_factory=list)


class ValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str
    task_name: str
    version: str
    overall_status: RuleStatus
    summary: dict[str, int]
    steps: list[StepResult] = Field(default_factory=list)
    escalations: list[EscalationItem] = Field(default_factory=list)
