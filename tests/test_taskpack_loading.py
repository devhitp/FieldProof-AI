from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.engine.taskpack import (
    TaskPackError,
    load_reference_pack,
    load_task_pack,
    validate_task_pack,
)
from app.engine.models import TaskPack

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "app" / "taskpacks" / "schema.json"
REFERENCE_PATH = ROOT / "app" / "taskpacks" / "solar_reference.json"


def load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def test_valid_solar_task_pack_loads_and_validates():
    """Test 1: Valid solar task pack loads against schema and parses into model."""
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    data = load_json(REFERENCE_PATH)
    validate_task_pack(data, schema)

    pack = load_task_pack(REFERENCE_PATH, schema=schema)
    assert isinstance(pack, TaskPack)
    assert pack.task_id == "solar_rooftop_inspection_v1"
    assert pack.name.startswith("PM Surya Ghar")
    assert pack.version == "1.0.0"
    assert len(pack.steps) == 5
    assert len(pack.authority_boundaries) == 3

    step = pack.steps[0]
    assert step.step_id == "module_count_step"
    assert any(f.field_id == "module_count" for f in step.extracted_fields)
    assert any(r.rule_type.value == "multiplication" for r in step.validation_rules)


def test_load_reference_pack_convenience():
    pack = load_reference_pack()
    assert pack.task_id == "solar_rooftop_inspection_v1"


def test_invalid_task_pack_rejected():
    """Test 2: Invalid task pack is rejected safely."""
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    # Missing required top-level field.
    bad = {"task_pack": {"task_id": "x", "name": "x", "version": "1", "steps": []}}
    # steps items missing required title -> invalid.
    bad_pack = {
        "task_pack": {
            "task_id": "x",
            "name": "x",
            "version": "1",
            "steps": [{"step_id": "s1"}],
        }
    }
    with pytest.raises(TaskPackError, match="failed schema validation"):
        validate_task_pack(bad_pack, schema)

    # Unsupported rule type must be rejected by schema enum.
    unsupported_rule = {
        "task_pack": {
            "task_id": "x",
            "name": "x",
            "version": "1",
            "steps": [
                {
                    "step_id": "s1",
                    "title": "Step",
                    "validation_rules": [
                        {
                            "rule_id": "r1",
                            "rule_type": "arbitrary_code_exec",  # not in enum
                            "severity": "high",
                            "parameters": {},
                        }
                    ],
                }
            ],
        }
    }
    with pytest.raises(TaskPackError, match="failed schema validation"):
        validate_task_pack(unsupported_rule, schema)

    # Malformed JSON file.
    malformed = ROOT / "tests" / "malformed.json"
    malformed.write_text("{ not valid json", encoding="utf-8")
    try:
        with pytest.raises(TaskPackError, match="not valid JSON"):
            load_task_pack(malformed, schema=schema)
    finally:
        malformed.unlink(missing_ok=True)

    # Missing file.
    with pytest.raises(TaskPackError, match="not found"):
        load_task_pack(ROOT / "tests" / "does_not_exist.json", schema=schema)
