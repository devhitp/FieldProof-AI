from __future__ import annotations

from typing import Any

from .models import (
    AuthorityBoundary,
    CheckState,
    EscalationItem,
    EvidenceState,
    ExtractedValue,
    RuleResult,
)


def check_field_provenance(
    field: Any,
    extracted: ExtractedValue | None,
    evidence_states: dict[str, EvidenceState],
) -> tuple[bool, str | None, EscalationItem | None]:
    """Verify that a material extracted value has supporting evidence.

    Returns (has_provenance, message, escalation_item_or_None). Provenance is
    checked for every material extracted value — required or optional — that
    carries a value. The evidence id must come from the extracted value itself;
    it is never inferred from the task pack definition.

    Source type/location consistency: when both the extracted value and its
    evidence state record a source_type (or source_location) and they disagree,
    provenance is considered inconsistent.
    """
    if extracted is None or extracted.value is None:
        return True, None, None  # nothing to prove

    evidence_id = extracted.evidence_id
    if not evidence_id:
        return (
            False,
            f"Field '{extracted.field_id}' has a value but no supporting evidence id.",
            None,
        )

    state = evidence_states.get(evidence_id)
    if state is None or not state.present:
        return (
            False,
            f"Field '{extracted.field_id}' value {extracted.value!r} references "
            f"evidence '{evidence_id}' which is not present.",
            None,
        )

    if (
        extracted.source_type is not None
        and state.source_type is not None
        and extracted.source_type != state.source_type
    ):
        return (
            False,
            f"Field '{extracted.field_id}' source type {extracted.source_type.value} "
            f"does not match evidence '{evidence_id}' source type "
            f"{state.source_type.value}.",
            None,
        )

    if (
        extracted.source_location is not None
        and state.source_location is not None
        and extracted.source_location != state.source_location
    ):
        return (
            False,
            f"Field '{extracted.field_id}' source location "
            f"{extracted.source_location!r} does not match evidence '{evidence_id}' "
            f"source location {state.source_location!r}.",
            None,
        )

    return True, None, None


def build_escalation_item(
    boundary: AuthorityBoundary,
    step_id: str,
    rule_id: str,
    field_id: str | None,
    field_value: Any | None,
    extracted: ExtractedValue | None,
) -> EscalationItem:
    """Create a structured escalation review item preserving triggering evidence."""
    return EscalationItem(
        boundary_id=boundary.boundary_id,
        domain=boundary.domain,
        escalation_reason=boundary.escalation_reason,
        trigger_step_id=step_id,
        trigger_rule_id=rule_id,
        field_id=field_id,
        field_value=field_value,
        evidence_id=extracted.evidence_id if extracted else None,
        source_type=extracted.source_type if extracted else None,
        source_location=extracted.source_location if extracted else None,
    )


