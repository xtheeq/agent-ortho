from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).parent / "data" / "patients.json"

Patient = dict[str, Any]


def _load() -> list[Patient]:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return data["patients"]


_PATIENTS = _load()
_BY_ID = {patient["id"]: patient for patient in _PATIENTS}


def patient_by_id(patient_id: str) -> Patient | None:
    return _BY_ID.get(patient_id)


def hot_context(patient: Patient, now: datetime) -> str:
    return (
        f"CHART (verified) — as of {now.isoformat(timespec='minutes')}\n"
        + json.dumps(patient, ensure_ascii=False, indent=2)
    )


_DEV_ROOM = re.compile(r"^dev-(?P<patient_id>[A-Za-z0-9_-]+)$")


def dev_room_patient(room_name: str) -> str | None:
    match = _DEV_ROOM.match(room_name)
    return match.group("patient_id") if match else None


def simulated_patient(userdata: dict | None) -> str | None:
    if not userdata:
        return None
    value = userdata.get("patient_id")
    return value if isinstance(value, str) and value else None
