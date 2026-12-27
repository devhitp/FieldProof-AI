from __future__ import annotations

import logging
from typing import Any

from .models import (
    AuthorityBoundary,
    CheckState,
    EscalationItem,
    EvidenceState,
    ExtractedFieldDef,
    ExtractedValue,
    RuleResult,
    RuleStatus,
    Severity,
    StepResult,
    TaskPack,
    ValidationReport,
)
from .provenance import build_escalation_item, check_field_provenance
from .rules import RuleEngineError, evaluate_rule, get_handler

logger = logging.getLogger(__name__)


class ValidationEngine:
    """Deterministic validation engine driven by a task pack.

    Responsibilities:
      * Iterate steps and rules from the task pack.
      * Dispatch each rule through the allowlisted rule registry.
      * Check evidence provenance for material extracted fields.
      * Handle authority-boundary escalations (never auto-approve safety/subscription decisions).
      * Build a structured ValidationReport.
    """

    def __init__(self, task_pack: TaskPack) -> None:
        self.task_pack = task_pack
        self._boundaries_by_id = {b.boundary_id: b for b in task_pack.authority_boundaries}

    def validate(
        self,
        field_values: dict[str, ExtractedValue],
        evidence_states: dict[str, EvidenceState],
    ) -> ValidationReport:
        """Run the full deterministic validation and return a structured report."""
        step_results: list[StepResult] = []
        escalations: list[EscalationItem] = []
        rule_statuses: list[RuleStatus] = []

        for step in self.task_pack.steps:
            step_result, step_escalations, step_statuses = self._validate_step(
                step, field_values, evidence_states
            )
            step_results.append(step_result)
            escalations.extend(step_escalations)
            rule_statuses.extend(step_statuses)

        overall = self._overall_status(rule_statuses, bool(escalations))
        summary = self._summary(rule_statuses)

        return ValidationReport(
            task_id=self.task_pack.task_id,
            task_name=self.task_pack.name,
            version=self.task_pack.version,
            overall_status=overall,
            summary=summary,
            steps=step_results,
            escalations=escalations,
        )

    def _validate_step(
        self,
        step: Any,
        field_values: dict[str, ExtractedValue],
        evidence_states: dict[str, EvidenceState],
    ) -> tuple[StepResult, list[EscalationItem], list[RuleStatus]]:
        results: list[RuleResult] = []
        escalations: list[EscalationItem] = []
        statuses: list[RuleStatus] = []

        for rule in step.validation_rules:
            result = evaluate_rule(rule, field_values, evidence_states)
            results.append(result)
            statuses.append(result.status)

            # Authority-boundary escalation: a threshold rule with escalate=True
            # creates a structured review item whenever its condition cannot be
            # confirmed false — matched, missing, or uncomparable. The engine
            # never generates a safety pass or subsidy approval.
            if rule.rule_type == "threshold" and rule.parameters.get("escalate"):
                if not (
                    result.details.get("escalation_triggered")
                    or result.state in (CheckState.missing, CheckState.unresolved)
                ):
                    continue
                boundary_id = rule.parameters.get("boundary_id")
                boundary = self._boundaries_by_id.get(boundary_id) if boundary_id else None
                if boundary is None:
                    logger.warning(
                        "Step %s rule %s escalates to unknown boundary %s",
                        step.step_id,
                        rule.rule_id,
                        boundary_id,
                    )
                    continue

                field_id = rule.parameters.get("field_id")
                extracted = field_values.get(field_id) if field_id else None
                escalation = build_escalation_item(
                    boundary=boundary,
                    step_id=step.step_id,
                    rule_id=rule.rule_id,
                    field_id=field_id,
                    field_value=extracted.value if extracted else None,
                    extracted=extracted,
                )
                escalations.append(escalation)
                result.details["escalation"] = True

        # Evidence provenance: flag material extracted values lacking evidence.
        # Optional (required=false) fields with a value still need provenance —
        # they are not exempt from the evidence requirement.
        for field in step.extracted_fields:
            extracted = field_values.get(field.field_id)
            if extracted is None or extracted.value is None:
                continue  # missing value is handled by required_field rule
            has_prov, message, _ = check_field_provenance(field, extracted, evidence_states)
            if not has_prov:
                results.append(
                    RuleResult(
                        rule_id=f"provenance_{step.step_id}_{field.field_id}",
                        rule_type="required_evidence",
                        severity=Severity.high,
                        status=RuleStatus.fail,
                        state=CheckState.missing,
                        message=message or f"Field '{field.field_id}' lacks supporting evidence.",
                        details={"field_id": field.field_id, "evidence_id": extracted.evidence_id},
                    )
                )
                statuses.append(RuleStatus.fail)

        step_result = StepResult(
            step_id=step.step_id,
            title=step.title,
            results=results,
            escalations=[e for e in escalations if e.trigger_step_id == step.step_id],
        )
        return step_result, escalations, statuses

    @staticmethod
    def _overall_status(statuses: list[RuleStatus], has_escalations: bool = False) -> RuleStatus:
        if not statuses:
            return RuleStatus.fail if has_escalations else RuleStatus.pass_
        if RuleStatus.error in statuses:
            return RuleStatus.error
        if RuleStatus.fail in statuses:
            return RuleStatus.fail
        return RuleStatus.fail if has_escalations else RuleStatus.pass_

    @staticmethod
    def _summary(statuses: list[RuleStatus]) -> dict[str, int]:
        return {
            "pass": sum(1 for s in statuses if s == RuleStatus.pass_),
            "fail": sum(1 for s in statuses if s == RuleStatus.fail),
            "error": sum(1 for s in statuses if s == RuleStatus.error),
        }


__all__ = ["ValidationEngine"]
