from __future__ import annotations

import logging
import math
from typing import Any, Callable

from .models import (
    CheckState,
    EvidenceQuality,
    EvidenceState,
    ExtractedValue,
    ExtractedFieldDef,
    FieldType,
    QUALITY_RANK,
    RuleResult,
    RuleStatus,
    RuleType,
    Severity,
    ValidationRule,
)

logger = logging.getLogger(__name__)


class RuleEngineError(Exception):
    """Raised for unsupported rule types or invalid rule configuration."""


# A rule handler receives (rule, field_values, evidence_states) and returns
# (status, state, message, details). No arbitrary code from task packs is ever
# executed — only this allowlisted registry.
RuleHandler = Callable[
    [ValidationRule, dict[str, ExtractedValue], dict[str, EvidenceState]],
    tuple[RuleStatus, CheckState, str, dict[str, Any]],
]


def _is_numeric(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, (int, float))


def _is_finite_number(value: Any) -> bool:
    if not _is_numeric(value):
        return False
    return math.isfinite(float(value))


def _coerce_number(value: Any) -> float | None:
    if not _is_finite_number(value):
        return None
    return float(value)


def handle_required_field(
    rule: ValidationRule,
    field_values: dict[str, ExtractedValue],
    _evidence_states: dict[str, EvidenceState],
) -> tuple[RuleStatus, CheckState, str, dict[str, Any]]:
    field_id = rule.parameters.get("field_id")
    if not field_id:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (required_field) missing parameter 'field_id'"
        )
    extracted = field_values.get(field_id)
    if extracted is None or extracted.value is None:
        return (
            RuleStatus.fail,
            CheckState.missing,
            f"Required field '{field_id}' is missing.",
            {"field_id": field_id},
        )
    if not _is_valid_typed_value(extracted.field_type, extracted.value):
        return (
            RuleStatus.fail,
            CheckState.unresolved,
            f"Required field '{field_id}' has an invalid value ({extracted.value!r}).",
            {"field_id": field_id, "value": extracted.value},
        )
    return (
        RuleStatus.pass_,
        CheckState.satisfied,
        f"Required field '{field_id}' is present and valid.",
        {"field_id": field_id, "value": extracted.value},
    )


def handle_required_evidence(
    rule: ValidationRule,
    _field_values: dict[str, ExtractedValue],
    evidence_states: dict[str, EvidenceState],
) -> tuple[RuleStatus, CheckState, str, dict[str, Any]]:
    evidence_id = rule.parameters.get("evidence_id")
    if not evidence_id:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (required_evidence) missing parameter 'evidence_id'"
        )
    state = evidence_states.get(evidence_id)
    if state is None or not state.present:
        return (
            RuleStatus.fail,
            CheckState.missing,
            f"Required evidence '{evidence_id}' is missing.",
            {"evidence_id": evidence_id},
        )
    return (
        RuleStatus.pass_,
        CheckState.satisfied,
        f"Required evidence '{evidence_id}' is present.",
        {"evidence_id": evidence_id},
    )


def handle_evidence_quality(
    rule: ValidationRule,
    _field_values: dict[str, ExtractedValue],
    evidence_states: dict[str, EvidenceState],
) -> tuple[RuleStatus, CheckState, str, dict[str, Any]]:
    evidence_id = rule.parameters.get("evidence_id")
    min_quality = rule.parameters.get("min_quality")
    if not evidence_id or min_quality is None:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (evidence_quality) requires 'evidence_id' and 'min_quality'"
        )
    state = evidence_states.get(evidence_id)
    if state is None or not state.present:
        return (
            RuleStatus.fail,
            CheckState.missing,
            f"Evidence '{evidence_id}' is missing; cannot assess quality.",
            {"evidence_id": evidence_id},
        )
    if state.quality is None:
        return (
            RuleStatus.fail,
            CheckState.unreadable,
            f"Evidence '{evidence_id}' quality is unrecorded.",
            {"evidence_id": evidence_id},
        )
    if QUALITY_RANK[state.quality] < QUALITY_RANK[EvidenceQuality(min_quality)]:
        return (
            RuleStatus.fail,
            CheckState.unreadable,
            f"Evidence '{evidence_id}' quality '{state.quality.value}' is below "
            f"required '{min_quality}'.",
            {
                "evidence_id": evidence_id,
                "quality": state.quality.value,
                "min_quality": min_quality,
            },
        )
    return (
        RuleStatus.pass_,
        CheckState.satisfied,
        f"Evidence '{evidence_id}' quality '{state.quality.value}' meets requirement.",
        {"evidence_id": evidence_id, "quality": state.quality.value},
    )


def handle_multiplication(
    rule: ValidationRule,
    field_values: dict[str, ExtractedValue],
    _evidence_states: dict[str, EvidenceState],
) -> tuple[RuleStatus, CheckState, str, dict[str, Any]]:
    params = rule.parameters
    field_id = params.get("field_id")
    multiplier_field_id = params.get("multiplier_field_id")
    compare_field_id = params.get("compare_field_id")
    unit_factor = params.get("unit_factor", 1)
    tolerance = params.get("tolerance", 0.0)

    if not field_id or not multiplier_field_id or not compare_field_id:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (multiplication) requires 'field_id', "
            "'multiplier_field_id', and 'compare_field_id'"
        )
    if not _is_finite_number(unit_factor):
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (multiplication) has invalid unit_factor: {unit_factor!r}"
        )
    if not _is_finite_number(tolerance):
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (multiplication) has invalid tolerance: {tolerance!r}"
        )

    extracted = field_values.get(field_id)
    multiplier = field_values.get(multiplier_field_id)
    compare = field_values.get(compare_field_id)

    missing = [
        name
        for name, val in (
            (field_id, extracted),
            (multiplier_field_id, multiplier),
            (compare_field_id, compare),
        )
        if val is None or val.value is None
    ]
    if missing:
        return (
            RuleStatus.fail,
            CheckState.missing,
            f"Multiplication check missing values for: {', '.join(missing)}.",
            {"missing_fields": missing},
        )

    for name in (field_id, multiplier_field_id, compare_field_id):
        val = field_values[name].value
        if not _is_valid_typed_value(
            field_values[name].field_type, val
        ) or not _is_numeric(val):
            return (
                RuleStatus.fail,
                CheckState.unresolved,
                f"Multiplication check field '{name}' has a non-numeric or invalid value: {val!r}.",
                {"field_id": name, "value": val},
            )

    count = _coerce_number(extracted.value)
    wattage = _coerce_number(multiplier.value)
    declared = _coerce_number(compare.value)

    if count is None or wattage is None or declared is None:
        return (
            RuleStatus.fail,
            CheckState.unresolved,
            "Multiplication check encountered non-finite numeric values.",
            {"field_id": field_id, "value": extracted.value},
        )

    if count < 0:
        return (
            RuleStatus.fail,
            CheckState.unresolved,
            f"Module count '{field_id}' cannot be negative: {count}.",
            {"field_id": field_id, "value": count},
        )

    computed = count * wattage * float(unit_factor)
    difference = abs(computed - declared)
    within_tolerance = difference <= float(tolerance)

    details = {
        "field_id": field_id,
        "multiplier_field_id": multiplier_field_id,
        "compare_field_id": compare_field_id,
        "computed": computed,
        "declared": declared,
        "unit_factor": float(unit_factor),
        "tolerance": float(tolerance),
        "difference": difference,
    }

    if within_tolerance:
        return (
            RuleStatus.pass_,
            CheckState.satisfied,
            f"Computed capacity {computed} matches declared {declared} "
            f"(within tolerance {tolerance}).",
            details,
        )
    return (
        RuleStatus.fail,
        CheckState.contradictory,
        f"Computed capacity {computed} does not match declared {declared} "
        f"(difference {difference} > tolerance {tolerance}).",
        details,
    )


def handle_value_mismatch(
    rule: ValidationRule,
    field_values: dict[str, ExtractedValue],
    _evidence_states: dict[str, EvidenceState],
) -> tuple[RuleStatus, CheckState, str, dict[str, Any]]:
    params = rule.parameters
    field_id = params.get("field_id")
    expected = params.get("expected_value")
    operator = params.get("operator", "eq")

    if field_id is None:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (value_mismatch) missing parameter 'field_id'"
        )
    if expected is None:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (value_mismatch) missing parameter 'expected_value'"
        )

    extracted = field_values.get(field_id)
    if extracted is None or extracted.value is None:
        return (
            RuleStatus.fail,
            CheckState.missing,
            f"Field '{field_id}' is missing for value mismatch check.",
            {"field_id": field_id},
        )

    actual = extracted.value
    if operator == "eq":
        matched = actual == expected
    elif operator == "ne":
        matched = actual != expected
    else:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (value_mismatch) unsupported operator: {operator!r}"
        )

    details = {"field_id": field_id, "actual": actual, "expected": expected, "operator": operator}
    if matched:
        return (
            RuleStatus.pass_,
            CheckState.satisfied,
            f"Field '{field_id}' matches expected value.",
            details,
        )
    return (
        RuleStatus.fail,
        CheckState.contradictory,
        f"Field '{field_id}' value {actual!r} does not match expected {expected!r}.",
        details,
    )


def handle_threshold(
    rule: ValidationRule,
    field_values: dict[str, ExtractedValue],
    _evidence_states: dict[str, EvidenceState],
) -> tuple[RuleStatus, CheckState, str, dict[str, Any]]:
    params = rule.parameters
    field_id = params.get("field_id")
    operator = params.get("operator")
    value = params.get("value")
    escalate = bool(params.get("escalate", False))
    boundary_id = params.get("boundary_id")

    if field_id is None:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (threshold) missing parameter 'field_id'"
        )
    if operator not in ("eq", "ne", "gt", "gte", "lt", "lte"):
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (threshold) unsupported operator: {operator!r}"
        )
    if value is None:
        raise RuleEngineError(
            f"Rule '{rule.rule_id}' (threshold) missing parameter 'value'"
        )

    extracted = field_values.get(field_id)
    if extracted is None or extracted.value is None:
        details = {
            "field_id": field_id,
            "actual": None,
            "operator": operator,
            "value": value,
            "escalate": escalate,
            "boundary_id": boundary_id,
        }
        if escalate:
            details["escalation_triggered"] = True
            return (
                RuleStatus.fail,
                CheckState.missing,
                f"Field '{field_id}' is missing for threshold check; escalation "
                f"triggered for boundary {boundary_id}; requires professional review.",
                details,
            )
        return (
            RuleStatus.fail,
            CheckState.missing,
            f"Field '{field_id}' is missing for threshold check.",
            details,
        )

    actual = extracted.value
    valid_value = _is_valid_typed_value(extracted.field_type, actual)
    matched, computable = _compare(actual, operator, value)
    # A value that does not even type-check is unresolvable: we cannot
    # confirm the condition is false, so escalation-only rules must escalate.
    if not valid_value:
        computable = False

    details = {
        "field_id": field_id,
        "actual": actual,
        "operator": operator,
        "value": value,
        "escalate": escalate,
        "boundary_id": boundary_id,
    }

    if escalate:
        # Safety boundary: the engine never auto-approves. A matched condition is
        # escalated for professional review, and so is any value we cannot
        # confirm as false (missing or uncomparable). Only a confirmed-false
        # comparison passes without review.
        if matched or not computable:
            details["escalation_triggered"] = True
            return (
                RuleStatus.fail,
                CheckState.unresolved,
                f"Threshold rule '{rule.rule_id}' requires review for boundary "
                f"{boundary_id}; condition could not be confirmed false.",
                details,
            )
        return (
            RuleStatus.pass_,
            CheckState.satisfied,
            f"Escalation condition not met for field '{field_id}'; no review triggered.",
            details,
        )

    # Non-escalation threshold rules: a confirmed-true comparison passes;
    # anything else (not matched or uncomparable) fails.
    if matched:
        return (
            RuleStatus.pass_,
            CheckState.satisfied,
            f"Threshold check passed for field '{field_id}'.",
            details,
        )
    state = CheckState.unresolved if not computable else CheckState.unresolved
    return (
        RuleStatus.fail,
        state,
        f"Threshold check failed for field '{field_id}': {actual!r} {operator} {value!r} "
        f"could not be confirmed true.",
        details,
    )


def _compare(actual: Any, operator: str, value: Any) -> tuple[bool, bool]:
    """Return (matched, computable). computable is False when values cannot be compared."""
    if operator == "eq":
        return actual == value, True
    if operator == "ne":
        return actual != value, True
    if _is_numeric(actual) and _is_numeric(value):
        a, b = float(actual), float(value)
        if operator == "gt":
            return a > b, True
        if operator == "gte":
            return a >= b, True
        if operator == "lt":
            return a < b, True
        if operator == "lte":
            return a <= b, True
    return False, False


def _is_valid_typed_value(field_type: FieldType, value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return False
    if field_type == FieldType.string:
        return isinstance(value, str)
    if field_type == FieldType.integer:
        return isinstance(value, int) and not isinstance(value, bool)
    if field_type == FieldType.number:
        return _is_finite_number(value)
    if field_type == FieldType.boolean:
        return isinstance(value, bool)
    if field_type == FieldType.date:
        return isinstance(value, str)
    return False


# Allowlisted rule registry — the only rules the engine will ever run.
RULE_REGISTRY: dict[RuleType, RuleHandler] = {
    RuleType.required_field: handle_required_field,
    RuleType.required_evidence: handle_required_evidence,
    RuleType.evidence_quality: handle_evidence_quality,
    RuleType.multiplication: handle_multiplication,
    RuleType.value_mismatch: handle_value_mismatch,
    RuleType.threshold: handle_threshold,
}


def get_handler(rule_type: RuleType) -> RuleHandler:
    """Return the registered handler for a rule type, or raise if unsupported.

    The registry is an explicit allowlist — rule types supplied by a task pack
    are never executed as arbitrary code.
    """
    handler = RULE_REGISTRY.get(rule_type)
    if handler is None:
        name = rule_type.value if hasattr(rule_type, "value") else rule_type
        raise RuleEngineError(f"Unsupported rule type: {name}")
    return handler


def evaluate_rule(
    rule: ValidationRule,
    field_values: dict[str, ExtractedValue],
    evidence_states: dict[str, EvidenceState],
) -> RuleResult:
    """Evaluate one rule and return a structured RuleResult.

    Never executes arbitrary expressions from a task pack — dispatch is through
    the allowlisted RULE_REGISTRY only.
    """
    handler = get_handler(rule.rule_type)
    try:
        status, state, message, details = handler(rule, field_values, evidence_states)
    except RuleEngineError:
        raise
    except Exception as exc:  # defensive: engine must not crash on bad runtime data
        logger.exception("Rule handler %s raised unexpectedly", rule.rule_id)
        return RuleResult(
            rule_id=rule.rule_id,
            rule_type=rule.rule_type,
            severity=rule.severity,
            status=RuleStatus.error,
            state=CheckState.unresolved,
            message=f"Rule '{rule.rule_id}' evaluation error: {exc}",
            details={"error": str(exc)},
        )
    return RuleResult(
        rule_id=rule.rule_id,
        rule_type=rule.rule_type,
        severity=rule.severity,
        status=status,
        state=state,
        message=message,
        details=details,
    )
