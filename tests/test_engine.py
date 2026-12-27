from __future__ import annotations

import math
from pathlib import Path

import pytest

from app.engine.models import (
    CheckState,
    EvidenceQuality,
    EvidenceState,
    ExtractedValue,
    FieldType,
    RuleStatus,
    Severity,
    SourceType,
)
from app.engine.rules import RULE_REGISTRY, RuleEngineError, evaluate_rule, get_handler
from app.engine.taskpack import TaskPackError, load_reference_pack, load_task_pack
from app.engine import ValidationEngine

ROOT = Path(__file__).resolve().parents[1]


# ----------------------------- helpers -----------------------------


def field(field_id, field_type, value, evidence_id=None, source_type=None, source_location=None, confidence=None):
    return ExtractedValue(
        field_id=field_id,
        field_type=field_type,
        value=value,
        evidence_id=evidence_id,
        source_type=source_type,
        source_location=source_location,
        confidence=confidence,
    )


def evidence(evidence_id, present=True, quality=None, source_type=None, source_location=None):
    return EvidenceState(
        evidence_id=evidence_id,
        present=present,
        quality=quality,
        source_type=source_type,
        source_location=source_location,
    )


def make_engine():
    pack = load_reference_pack()
    return ValidationEngine(pack)


# ----------------------------- Test 3: complete valid installation data -----------------------------


def test_complete_valid_installation_passes():
    """Test 3: Complete valid installation data passes all checks."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
        # Safety/subscription flags explicitly False: not escalated (only True
        # triggers an escalation), and the required-evidence docs are present.
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, False, "elec_cert_document", SourceType.document),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, False, "struct_cert_document", SourceType.document),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, False, "subsidy_application_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear, source_type=SourceType.image),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    assert report.overall_status == RuleStatus.pass_
    assert report.summary["fail"] == 0
    assert report.summary["error"] == 0
    assert report.escalations == []


# ----------------------------- Test 4: six 580 W modules, declared 3.48 kWp -----------------------------


def test_six_580w_modules_declared_3_48_kwp_passes():
    """Test 4: Six 580 W modules with declared capacity 3.48 kWp matches (6*580*0.001 = 3.48)."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, False, "elec_cert_document", SourceType.document),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, False, "struct_cert_document", SourceType.document),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, False, "subsidy_application_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    multiplication_results = [
        r for step in report.steps for r in step.results if r.rule_type == "multiplication"
    ]
    assert multiplication_results
    assert multiplication_results[0].status == RuleStatus.pass_
    assert multiplication_results[0].state == CheckState.satisfied
    assert math.isclose(multiplication_results[0].details["computed"], 3.48, rel_tol=1e-9)
    assert report.overall_status == RuleStatus.pass_


# ----------------------------- Test 5: six 580 W modules, declared 4 kWp -----------------------------


def test_six_580w_modules_declared_4_kwp_fails():
    """Test 5: Six 580 W modules with declared capacity 4 kWp contradicts (6*580*0.001 = 3.48 != 4)."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 4.0),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, False),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, False),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, False),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    multiplication_results = [
        r for step in report.steps for r in step.results if r.rule_type == "multiplication"
    ]
    assert multiplication_results
    assert multiplication_results[0].status == RuleStatus.fail
    assert multiplication_results[0].state == CheckState.contradictory
    assert math.isclose(multiplication_results[0].details["computed"], 3.48, rel_tol=1e-9)
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 6: missing required fields -----------------------------


def test_missing_required_fields():
    """Test 6: Missing required fields are flagged."""
    engine = make_engine()
    fv = {
        # module_count deliberately missing
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    req_results = [
        r for step in report.steps for r in step.results if r.rule_type == "required_field"
    ]
    assert any(r.state == CheckState.missing for r in req_results)
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 7: missing evidence -----------------------------


def test_missing_evidence():
    """Test 7: Missing required evidence is flagged."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        # module_photo evidence deliberately missing
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    ev_results = [
        r for step in report.steps for r in step.results if r.rule_type == "required_evidence"
    ]
    assert any(r.state == CheckState.missing for r in ev_results)
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 8: blurred/unreadable evidence -----------------------------


def test_blurred_unreadable_evidence_flagged():
    """Test 8: Blurred/unreadable evidence below required quality fails quality check."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.blurred, source_type=SourceType.image),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.unreadable, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    quality_results = [
        r for step in report.steps for r in step.results if r.rule_type == "evidence_quality"
    ]
    assert quality_results
    assert any(r.state == CheckState.unreadable for r in quality_results)
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 9: missing provenance -----------------------------


def test_missing_provenance_flagged():
    """Test 9: Material value without supporting evidence is flagged."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),  # no evidence_id
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    prov_results = [
        r for step in report.steps for r in step.results if r.rule_id.startswith("provenance_")
    ]
    assert prov_results, "Expected a provenance failure for module_count"
    assert prov_results[0].state == CheckState.missing
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 10: invalid numeric values -----------------------------


def test_invalid_numeric_values_rejected():
    """Test 10: NaN, infinity, and non-numeric values do not silently pass."""
    engine = make_engine()

    # NaN value
    fv = {
        "module_count": field("module_count", FieldType.integer, math.nan),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    assert report.overall_status == RuleStatus.fail

    # Infinity value
    fv2 = {
        "module_count": field("module_count", FieldType.integer, math.inf),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    report2 = engine.validate(fv2, es)
    assert report2.overall_status == RuleStatus.fail

    # String where number expected
    fv3 = {
        "module_count": field("module_count", FieldType.integer, "six"),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    report3 = engine.validate(fv3, es)
    assert report3.overall_status == RuleStatus.fail


# ----------------------------- Test 11: zero and negative module counts -----------------------------


def test_zero_and_negative_module_counts_rejected():
    """Test 11: Zero and negative module counts are not silently treated as valid."""
    engine = make_engine()

    for count in (0, -1, -6):
        fv = {
            "module_count": field("module_count", FieldType.integer, count),
            "module_wattage": field("module_wattage", FieldType.integer, 580),
            "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        }
        es = {
            "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
            "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        }
        report = engine.validate(fv, es)
        mult_results = [
            r for step in report.steps for r in step.results if r.rule_type == "multiplication"
        ]
        assert mult_results, f"count={count}: expected multiplication result"
        assert mult_results[0].status == RuleStatus.fail
        assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 12: floating-point tolerance -----------------------------


def test_floating_point_tolerance_within_passes():
    """Test 12: Values within floating-point tolerance pass."""
    engine = make_engine()
    # 6 * 580 * 0.001 = 3.48; declared 3.4800001 within tolerance 0.01
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.4800001, "invoice_document", SourceType.document),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, False, "elec_cert_document", SourceType.document),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, False, "struct_cert_document", SourceType.document),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, False, "subsidy_application_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    mult_results = [
        r for step in report.steps for r in step.results if r.rule_type == "multiplication"
    ]
    assert mult_results[0].status == RuleStatus.pass_
    assert report.overall_status == RuleStatus.pass_


def test_floating_point_tolerance_outside_fails():
    """Test 12b: Values outside tolerance fail."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.50, "invoice_document", SourceType.document),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, False, "elec_cert_document", SourceType.document),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, False, "struct_cert_document", SourceType.document),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, False, "subsidy_application_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    mult_results = [
        r for step in report.steps for r in step.results if r.rule_type == "multiplication"
    ]
    assert mult_results[0].status == RuleStatus.fail
    assert mult_results[0].state == CheckState.contradictory
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 13: unsupported rule types -----------------------------


def test_unsupported_rule_type_rejected():
    """Test 13: Unsupported rule types raise RuleEngineError (no arbitrary execution)."""
    from app.engine.models import ValidationRule, RuleType

    # The enum only admits allowlisted values; the registry covers all of them.
    assert set(RuleType) == set(RULE_REGISTRY.keys())
    for rule_type in RuleType:
        assert callable(get_handler(rule_type))

    # get_handler rejects anything not registered, using a raw string lookup.
    unknown = "arbitrary_code_exec"
    assert unknown not in {rt.value for rt in RULE_REGISTRY.keys()}
    # Simulate the registry miss path directly (enum cannot represent unknowns).
    handler = RULE_REGISTRY.get(unknown)  # type: ignore[arg-type]
    assert handler is None
    with pytest.raises(RuleEngineError, match="Unsupported rule type"):
        get_handler(unknown)  # type: ignore[arg-type]


def test_registry_is_allowlist_only():
    """The rule registry contains only the six allowlisted deterministic rule types."""
    expected = {
        "required_field",
        "required_evidence",
        "evidence_quality",
        "multiplication",
        "value_mismatch",
        "threshold",
    }
    assert {rt.value for rt in RULE_REGISTRY.keys()} == expected
    # Confirm no eval/exec-style dynamic execution surface exists in the registry.
    for handler in RULE_REGISTRY.values():
        assert callable(handler)


# ----------------------------- Test 14: professional safety escalation -----------------------------


def test_electrical_safety_escalation():
    """Test 14: Electrical safety certification triggers escalation, never auto-approval."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, True, "elec_cert_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    assert report.escalations, "Expected an escalation for electrical safety"
    esc = report.escalations[0]
    assert esc.domain == "electrical_safety"
    assert esc.boundary_id == "elec_safety_cert"
    assert esc.field_id == "elec_safety_pass"
    assert esc.field_value is True
    assert esc.evidence_id == "elec_cert_document"
    # Engine must NOT generate a safety pass: overall should reflect the escalation.
    assert report.overall_status == RuleStatus.fail
    assert any(e.trigger_step_id == "electrical_safety_step" for e in report.escalations)


def test_structural_safety_escalation():
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, True, "struct_cert_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    assert report.escalations
    esc = next(e for e in report.escalations if e.boundary_id == "struct_safety_cert")
    assert esc.domain == "structural_safety"
    assert esc.boundary_id == "struct_safety_cert"
    assert report.overall_status == RuleStatus.fail


def test_subsidy_eligibility_escalation():
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, True, "subsidy_application_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    assert report.escalations
    esc = next(e for e in report.escalations if e.boundary_id == "subsidy_eligibility")
    assert esc.domain == "subsidy_eligibility"
    assert esc.boundary_id == "subsidy_eligibility"
    assert report.overall_status == RuleStatus.fail


# ----------------------------- Test 15: report generation -----------------------------


def test_report_generation_structure():
    """Test 15: Validation report is structurally complete and deterministic."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear, source_type=SourceType.image),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)

    assert report.task_id == "solar_rooftop_inspection_v1"
    assert report.task_name
    assert report.version == "1.0.0"
    assert isinstance(report.overall_status, RuleStatus)
    assert set(report.summary.keys()) == {"pass", "fail", "error"}
    assert len(report.steps) == 5
    for step_result in report.steps:
        assert step_result.step_id
        assert step_result.title
        assert isinstance(step_result.results, list)
        assert isinstance(step_result.escalations, list)
        for result in step_result.results:
            assert result.rule_id
            assert result.rule_type
            assert result.severity
            assert result.status
            assert result.state
            assert result.message
            assert isinstance(result.details, dict)

    # Determinism: same inputs produce identical report.
    report2 = engine.validate(fv, es)
    assert report2.model_dump() == report.model_dump()


def test_engine_rejects_malformed_task_pack_at_load():
    """Loading a structurally invalid pack raises TaskPackError, never silently passes."""
    with pytest.raises(TaskPackError):
        load_task_pack(
            ROOT / "tests" / "nonexistent_pack.json",
            schema_path=ROOT / "app" / "taskpacks" / "schema.json",
        )


# ----------------------------- Regression: P1 safety escalations -----------------------------


def test_missing_electrical_safety_flag_escalates():
    """P1: Missing safety flag (missing) triggers escalation, never auto-approval."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        # elec_safety_pass deliberately absent
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence(
            "elec_cert_document", quality=EvidenceQuality.clear,
            source_type=SourceType.document,
        ),
    }
    report = engine.validate(fv, es)
    esc = next(
        e for e in report.escalations if e.boundary_id == "elec_safety_cert"
    )
    assert esc.domain == "electrical_safety"
    assert esc.field_id == "elec_safety_pass"
    assert esc.field_value is None
    assert report.overall_status == RuleStatus.fail


def test_missing_structural_safety_flag_escalates():
    """P1: Missing structural safety flag triggers escalation."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    esc = next(
        e for e in report.escalations if e.boundary_id == "struct_safety_cert"
    )
    assert esc.domain == "structural_safety"
    assert report.overall_status == RuleStatus.fail


def test_missing_subsidy_eligibility_flag_escalates():
    """P1: Missing subsidy flag triggers escalation."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
    }
    report = engine.validate(fv, es)
    esc = next(
        e for e in report.escalations if e.boundary_id == "subsidy_eligibility"
    )
    assert esc.domain == "subsidy_eligibility"
    assert report.overall_status == RuleStatus.fail


def test_unresolved_safety_flag_escalates():
    """P1: Unresolvable safety flag value (wrong type) triggers escalation."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        # Not a boolean: cannot be confirmed as False, so escalate.
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, "yes", "elec_cert_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence(
            "elec_cert_document", quality=EvidenceQuality.clear,
            source_type=SourceType.document,
        ),
    }
    report = engine.validate(fv, es)
    esc = next(
        e for e in report.escalations if e.boundary_id == "elec_safety_cert"
    )
    assert esc.domain == "electrical_safety"
    assert report.overall_status == RuleStatus.fail


def test_no_false_positive_safety_approval_when_flag_false():
    """P1: Flag explicitly False is not escalated and no safety pass generated."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, False, "elec_cert_document", SourceType.document),
        "struct_safety_pass": field("struct_safety_pass", FieldType.boolean, False, "struct_cert_document", SourceType.document),
        "subsidy_eligible": field("subsidy_eligible", FieldType.boolean, False, "subsidy_application_document", SourceType.document),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear, source_type=SourceType.image),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "elec_cert_document": evidence(
            "elec_cert_document", quality=EvidenceQuality.clear,
            source_type=SourceType.document,
        ),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    elec_escs = [e for e in report.escalations if e.boundary_id == "elec_safety_cert"]
    assert elec_escs == []
    # No escalation means overall can pass (all other checks satisfied).
    assert report.overall_status == RuleStatus.pass_


def test_no_duplicate_escalations_for_matched_rule():
    """P1: One escalation item per triggering rule/step, not duplicated."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, True),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        "elec_cert_document": evidence(
            "elec_cert_document", quality=EvidenceQuality.clear,
            source_type=SourceType.document,
        ),
    }
    report = engine.validate(fv, es)
    elec_escs = [e for e in report.escalations if e.boundary_id == "elec_safety_cert"]
    assert len(elec_escs) == 1


# ----------------------------- Regression: P2 provenance on optional fields -----------------------------


def test_optional_field_without_evidence_flagged():
    """P2: Optional material field with a value but no evidence is flagged."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6),
        "module_wattage": field("module_wattage", FieldType.integer, 580),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48),
        # elec_safety_pass is optional (required=false) but carries a value.
        "elec_safety_pass": field("elec_safety_pass", FieldType.boolean, True),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear),
        # elec_cert_document evidence deliberately absent.
    }
    report = engine.validate(fv, es)
    prov = [r for step in report.steps for r in step.results if r.rule_id.startswith("provenance_")]
    assert any("elec_safety_pass" in r.message for r in prov)
    assert report.overall_status == RuleStatus.fail


def test_optional_field_with_evidence_passes():
    """P2: Optional material field with valid evidence passes provenance."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
        "elec_safety_pass": field(
            "elec_safety_pass", FieldType.boolean, True,
            "elec_cert_document", SourceType.document,
        ),
    }
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear, source_type=SourceType.image),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    prov = [r for step in report.steps for r in step.results if r.rule_id.startswith("provenance_")]
    assert not any("elec_safety_pass" in r.message for r in prov)


# ----------------------------- Regression: P3 source type/location consistency -----------------------------


def test_source_type_mismatch_flagged():
    """P3: Extracted value source type disagreeing with evidence source type fails provenance."""
    engine = make_engine()
    fv = {
        "module_count": field("module_count", FieldType.integer, 6, "module_photo", SourceType.image),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
    }
    # Evidence recorded as document but extraction claims image -> mismatch.
    es = {
        "module_photo": evidence("module_photo", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    prov = [r for step in report.steps for r in step.results if r.rule_id.startswith("provenance_")]
    assert prov, "Expected provenance failure for source type mismatch"
    assert report.overall_status == RuleStatus.fail


def test_source_location_mismatch_flagged():
    """P3: Extracted value source location disagreeing with evidence source location fails provenance."""
    engine = make_engine()
    fv = {
        "module_count": field(
            "module_count", FieldType.integer, 6, "module_photo", SourceType.image,
            source_location="wrong crop",
        ),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
    }
    es = {
        "module_photo": evidence(
            "module_photo", quality=EvidenceQuality.clear, source_type=SourceType.image,
            source_location="full rooftop array crop",
        ),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    prov = [r for step in report.steps for r in step.results if r.rule_id.startswith("provenance_")]
    assert prov, "Expected provenance failure for source location mismatch"
    assert report.overall_status == RuleStatus.fail


def test_source_type_and_location_match_passes():
    """P3: Matching source type/location passes provenance."""
    engine = make_engine()
    fv = {
        "module_count": field(
            "module_count", FieldType.integer, 6, "module_photo", SourceType.image,
            source_location="full rooftop array crop",
        ),
        "module_wattage": field("module_wattage", FieldType.integer, 580, "module_photo", SourceType.image),
        "declared_capacity_kwp": field("declared_capacity_kwp", FieldType.number, 3.48, "invoice_document", SourceType.document),
    }
    es = {
        "module_photo": evidence(
            "module_photo", quality=EvidenceQuality.clear, source_type=SourceType.image,
            source_location="full rooftop array crop",
        ),
        "invoice_document": evidence("invoice_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "elec_cert_document": evidence("elec_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "struct_cert_document": evidence("struct_cert_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
        "subsidy_application_document": evidence("subsidy_application_document", quality=EvidenceQuality.clear, source_type=SourceType.document),
    }
    report = engine.validate(fv, es)
    prov = [r for step in report.steps for r in step.results if r.rule_id.startswith("provenance_")]
    assert not prov, "Expected no provenance failure when source type/location match"


# ----------------------------- Regression: P4 dead code removed -----------------------------


def test_escalation_status_removed():
    """P4: Dead code escalation_status() is removed from provenance module."""
    import app.engine.provenance as prov_mod
    assert not hasattr(prov_mod, "escalation_status")
