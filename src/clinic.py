"""Patient lookup and hot-context for post-op follow-up calls.

``data/patients.json`` is a fixture in the shape the hospital system returns,
so swapping in the real feed means replacing ``_load``; the rest is unchanged.
The records are read as-is and handed to the model whole: no row-to-object
mapping, no field parsing, and no derived clinical data.

For this MVP the caller is selected by patient id — the dev frontend or a
simulation — so there is no caller-ID lookup.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).parent / "data" / "patients.json"

# A patient record, passed through whole. The JSON is the schema; this name
# only labels the dict at the boundary.
Patient = dict[str, Any]


def _load() -> list[Patient]:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return data["patients"]


_PATIENTS = _load()
_BY_ID = {patient["id"]: patient for patient in _PATIENTS}


def patient_by_id(patient_id: str) -> Patient | None:
    """A patient chosen by id, as the dev frontend or a simulation does."""
    return _BY_ID.get(patient_id)


def hot_context(patient: Patient, now: datetime) -> str:
    """The patient's record as the HIS returns it, handed to the model whole.
    Nothing is derived or summarised here. Never spoken verbatim."""
    return (
        f"CHART (verified) — as of {now.isoformat(timespec='minutes')}\n"
        + json.dumps(patient, ensure_ascii=False, indent=2)
    )


# --- dev / simulation affordances (absent in production) ---------------------

_DEV_ROOM = re.compile(r"^dev-(?P<patient_id>[A-Za-z0-9_-]+)$")


def dev_room_patient(room_name: str) -> str | None:
    """Patient id from a frontend ``dev-<patient_id>`` room name, else None."""
    match = _DEV_ROOM.match(room_name)
    return match.group("patient_id") if match else None


def simulated_patient(userdata: dict | None) -> str | None:
    """Patient id a simulation scenario passes in its ``userdata``."""
    if not userdata:
        return None
    value = userdata.get("patient_id")
    return value if isinstance(value, str) and value else None
