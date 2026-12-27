from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import jsonschema

from .models import TaskPack

logger = logging.getLogger(__name__)


class TaskPackError(Exception):
    """Raised when a task pack is missing, malformed, or fails schema validation."""


def load_schema(schema_path: str | Path) -> dict[str, Any]:
    """Load the JSON schema used to validate task packs."""
    with open(schema_path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_task_pack(
    task_pack_data: dict[str, Any],
    schema: dict[str, Any],
) -> None:
    """Validate raw task-pack JSON against the schema.

    Raises TaskPackError with a structured message for any invalid pack,
    so malformed or unsupported configurations are rejected safely.
    """
    try:
        jsonschema.validate(instance=task_pack_data, schema=schema)
    except jsonschema.ValidationError as exc:
        path = " -> ".join(str(p) for p in list(exc.path)) or "<root>"
        raise TaskPackError(
            f"Task pack failed schema validation at '{path}': {exc.message}"
        ) from exc


def load_task_pack(
    path: str | Path,
    schema: dict[str, Any] | None = None,
    schema_path: str | Path | None = None,
) -> TaskPack:
    """Load and validate a task pack file, returning a parsed TaskPack model.

    The pack is validated against the JSON schema first, then parsed into
    strongly-typed pydantic models so the engine never sees raw malformed data.
    """
    path = Path(path)
    if not path.exists():
        raise TaskPackError(f"Task pack not found: {path}")

    if schema is None and schema_path is None:
        schema_path = path.parent / "schema.json"
    if schema is None:
        schema = load_schema(schema_path)

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise TaskPackError(f"Task pack is not valid JSON: {path}: {exc}") from exc

    validate_task_pack(data, schema)

    try:
        return TaskPack.model_validate(data["task_pack"])
    except Exception as exc:  # pydantic validation errors
        raise TaskPackError(f"Task pack failed type validation: {path}: {exc}") from exc


def get_schema_path() -> Path:
    """Return the bundled schema path for this package."""
    return Path(__file__).resolve().parent.parent / "taskpacks" / "schema.json"


def load_reference_pack(
    pack_path: str | Path | None = None,
) -> TaskPack:
    """Load the bundled solar reference task pack (default path)."""
    if pack_path is None:
        pack_path = Path(__file__).resolve().parent.parent / "taskpacks" / "solar_reference.json"
    return load_task_pack(pack_path, schema_path=get_schema_path())
