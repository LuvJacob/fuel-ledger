"""Save / load full session (constants + daily entries) as JSON."""

from __future__ import annotations

import json
from typing import Any, List, Tuple

from models import dict_to_constants, dict_to_daily_entry

SESSION_FORMAT_VERSION = 1
SESSION_FILE_KEY = "fuel_ledger_session"


def serialize_session(constants: dict[str, Any], entries: List[dict[str, Any]]) -> bytes:
    """UTF-8 JSON bytes for download."""
    payload = {
        SESSION_FILE_KEY: SESSION_FORMAT_VERSION,
        "constants": _normalize_constants_for_json(constants),
        "entries": entries,
    }
    return json.dumps(payload, indent=2).encode("utf-8")


def _normalize_constants_for_json(c: dict[str, Any]) -> dict[str, Any]:
    out = dict(c)
    sd = out.get("start_date")
    if hasattr(sd, "isoformat"):
        out["start_date"] = sd.isoformat()
    return out


def deserialize_session(data: bytes) -> Tuple[dict[str, Any], List[dict[str, Any]]]:
    """Parse uploaded JSON; validate structure and field types."""
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError("File is not valid JSON.") from e

    if not isinstance(obj, dict):
        raise ValueError("Invalid session file structure.")

    ver = obj.get(SESSION_FILE_KEY)
    if ver is not None and ver != SESSION_FORMAT_VERSION:
        raise ValueError(f"Unsupported session version: {ver!r}.")

    constants = obj.get("constants")
    entries = obj.get("entries")
    if not isinstance(constants, dict):
        raise ValueError("Missing or invalid 'constants' object.")
    if not isinstance(entries, list):
        raise ValueError("Missing or invalid 'entries' list.")

    dict_to_constants(constants)
    for i, row in enumerate(entries):
        if not isinstance(row, dict):
            raise ValueError(f"Invalid entry at index {i}.")
        dict_to_daily_entry(row)

    return constants, entries
