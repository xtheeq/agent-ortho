"""Patient lookup and hot-context for post-op follow-up calls.

``data/patients.json`` is a fixture in the shape the hospital system returns,
so swapping in the real feed means replacing ``_load``; the rest is unchanged.
The records are read as-is: the ``TypedDict``s are the schema, there is no
row-to-object mapping and no field parsing.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import TypedDict

DATA_PATH = Path(__file__).parent / "data" / "patients.json"

# Illustrative post-op expectations for the demo. Replace with the clinic's
# approved trajectory content before clinical use.
_TRAJECTORY = {
    "total_knee_replacement": (
        "first days: swelling and stiffness expected, pain controlled by the "
        "prescribed medication",
        "about a week: swelling and stiffness usually easing; pain should be "
        "improving, not worsening",
        "around two weeks: walking with support is typical; pain should be "
        "clearly less than week one",
        "beyond two weeks: steady improvement expected; new or worsening pain "
        "is not routine",
    ),
    "knee_arthroscopy": (
        "first days: mild swelling and stiffness expected",
        "about a week: discomfort should be settling; the knee should be loosening up",
        "around two weeks: near-normal walking expected; pain should be minor",
        "beyond two weeks: recovery should be largely complete",
    ),
    "acl_reconstruction": (
        "first days: swelling and restricted movement expected, with bracing",
        "about a week: swelling reducing; physio usually starts and some pain "
        "with exercise is normal",
        "around two weeks: movement improving with physio; pain on activity is "
        "expected to be less",
        "beyond two weeks: steady progress with physio expected",
    ),
    "meniscus_repair": (
        "first days: swelling and stiffness expected",
        "about a week: discomfort should be settling and weight-bearing improving",
        "around two weeks: walking more comfortably expected",
        "beyond two weeks: recovery should be well advanced",
    ),
}

# What each risk factor changes about the advice. Only conditions present on a
# patient are rendered.
_CONDITION_NOTES = {
    "diabetes": "slower healing and higher infection risk — take redness, "
    "discharge, or fever seriously",
    "anticoagulant": "on blood thinners — more bruising and bleeding expected; "
    "heavy bleeding is a red flag",
    "hypertension": "blood pressure — dizziness or fainting needs attention",
    "ischaemic_heart_disease": "heart disease — chest pain or breathlessness is "
    "an emergency",
    "chronic_kidney_disease": "kidney disease — medicines need the doctor's review",
    "previous_dvt": "previous clot — calf pain or swelling needs urgent review",
    "obesity": "higher load on the joint — slower rehab is expected",
    "smoker": "smoking slows healing — wound problems need earlier review",
    "rheumatoid_arthritis": "RA — flares and medicine interactions need the doctor",
}


class Consent(TypedDict):
    given: bool
    at: str


class Allergy(TypedDict):
    substance: str
    reaction: str


class Surgery(TypedDict):
    procedure: str
    side: str
    date: str
    surgeon: str
    discharge_date: str
    weight_bearing: str
    immobiliser: str
    suture_removal: str
    physio: str


class Appointment(TypedDict):
    date: str
    time: str
    clinician: str
    place: str


class Visit(TypedDict):
    date: str
    note: str


class CallOutcome(TypedDict):
    date: str
    summary: str


class Ticket(TypedDict):
    id: str
    priority: str
    summary: str


class Caregiver(TypedDict):
    name: str
    relationship: str
    phone: str


class Patient(TypedDict):
    id: str
    name: str
    salutation: str
    phone: str
    dob: str
    language: str
    consent: Consent
    conditions: list[str]
    allergies: list[Allergy]
    surgery: Surgery | None
    next_appointment: Appointment | None
    last_visit: Visit | None
    open_tickets: list[Ticket]
    last_call_outcome: CallOutcome | None
    caregiver: Caregiver | None


def _norm_phone(phone: str) -> str:
    """E.164 digits with a leading ``+``; a bare 10-digit Indian number is local."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    if not digits:
        return ""
    if len(digits) == 10:
        digits = f"91{digits}"
    return f"+{digits}"


def _load() -> list[Patient]:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return data["patients"]


_PATIENTS = _load()
_BY_PHONE: dict[str, list[Patient]] = {}
for _patient in _PATIENTS:
    _BY_PHONE.setdefault(_norm_phone(_patient["phone"]), []).append(_patient)
_BY_ID = {patient["id"]: patient for patient in _PATIENTS}


def find_patients(phone: str | None) -> list[Patient]:
    """Every patient whose phone matches. Empty = unknown; two or more = a
    shared number, in which case the caller must not guess."""
    return _BY_PHONE.get(_norm_phone(phone), []) if phone else []


def phone_for_patient(patient_id: str) -> str | None:
    patient = _BY_ID.get(patient_id)
    return patient["phone"] if patient else None


def _age(dob: date, now: datetime) -> int:
    years = now.year - dob.year
    if (now.month, now.day) < (dob.month, dob.day):
        years -= 1
    return years


def _surgery_display(surgery: Surgery) -> str:
    procedure = surgery["procedure"].replace("_", " ")
    if surgery["side"] in ("", "n/a"):
        return procedure
    return f"{procedure}, {surgery['side']} side"


def _recovery_plan(surgery: Surgery) -> str:
    parts = []
    if surgery["discharge_date"]:
        parts.append(f"discharged {surgery['discharge_date']}")
    if surgery["weight_bearing"]:
        parts.append(f"weight-bearing: {surgery['weight_bearing']}")
    if surgery["immobiliser"] not in ("", "none"):
        parts.append(surgery["immobiliser"])
    if surgery["suture_removal"]:
        parts.append(f"sutures out {surgery['suture_removal']}")
    if surgery["physio"]:
        parts.append(f"physio {surgery['physio']}")
    return "; ".join(parts)


def _expected(procedure: str, day: int) -> str:
    milestones = _TRAJECTORY.get(procedure)
    if milestones is None:
        return "the clinic's usual recovery course for this procedure"
    if day <= 3:
        return milestones[0]
    if day <= 7:
        return milestones[1]
    if day <= 14:
        return milestones[2]
    return milestones[3]


def hot_context(patient: Patient, now: datetime) -> str:
    """A compact, timestamped chart card. Kept short as a latency and privacy
    control (minimise the PHI that reaches the model); never spoken verbatim."""
    dob = date.fromisoformat(patient["dob"])
    consent = patient["consent"]
    consent_note = (
        f"consent given {consent['at']}"
        if consent["given"]
        else "CONSENT NOT RECORDED — do not discuss clinical details"
    )
    lines = [
        f"CHART (verified) — as of {now.isoformat(timespec='minutes')}",
        f"Patient: {patient['name']} ({patient['id']}), {_age(dob, now)}, "
        f"{patient['salutation']}, {patient['language']} · {consent_note}",
    ]

    surgery = patient["surgery"]
    if surgery is not None:
        day = (now.date() - date.fromisoformat(surgery["date"])).days
        lines.append(
            f"Surgery: {_surgery_display(surgery)} on {surgery['date']} "
            f"(post-op day {day}), {surgery['surgeon']}"
        )
        if plan := _recovery_plan(surgery):
            lines.append(f"Recovery plan: {plan}")
        lines.append(
            f"Expected around day {day}: {_expected(surgery['procedure'], day)}"
        )

    if patient["conditions"]:
        lines.append(
            "Conditions: "
            + "; ".join(_CONDITION_NOTES.get(c, c) for c in patient["conditions"])
        )
    if patient["allergies"]:
        lines.append(
            "Allergies: "
            + "; ".join(
                f"{a['substance']} ({a['reaction']})" for a in patient["allergies"]
            )
        )
    if (appointment := patient["next_appointment"]) is not None:
        lines.append(
            f"Next appointment: {appointment['date']} {appointment['time']}, "
            f"{appointment['clinician']}, {appointment['place']}"
        )
    if (visit := patient["last_visit"]) is not None:
        lines.append(f"Last visit {visit['date']}: {visit['note']}")

    tickets = patient["open_tickets"]
    lines.append(
        "Open tickets: "
        + (
            "; ".join(f"{t['id']} ({t['priority']}) — {t['summary']}" for t in tickets)
            if tickets
            else "none"
        )
    )
    if (call := patient["last_call_outcome"]) is not None:
        lines.append(f"Last call {call['date']}: {call['summary']}")
    if (caregiver := patient["caregiver"]) is not None:
        lines.append(
            f"Caregiver: {caregiver['name']} ({caregiver['relationship']}), "
            f"{caregiver['phone']}"
        )
    return "\n".join(lines)


# --- dev / simulation affordances (absent in production) ---------------------

_DEV_ROOM = re.compile(r"^dev-(?P<patient_id>[A-Za-z0-9_-]+)$")


def dev_room_patient(room_name: str) -> str | None:
    """Patient id from a frontend ``dev-<patient_id>`` room name, else None."""
    match = _DEV_ROOM.match(room_name)
    return match.group("patient_id") if match else None


def dev_room_name(patient_id: str) -> str:
    """The room name a frontend uses to select a caller."""
    return f"dev-{patient_id}"


def simulated_caller(userdata: dict | None) -> str | None:
    """Caller number a simulation scenario passes in its ``userdata``."""
    if not userdata:
        return None
    value = userdata.get("caller_number")
    return value if isinstance(value, str) and value else None
