"""Assemble the hot context card injected once caller ID resolves a chart.

Kept short on purpose: it is both a latency control and a privacy control
(minimise the PHI that reaches the model). Nothing here is spoken verbatim.
"""

from __future__ import annotations

from datetime import datetime

from clinic.models import Chart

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

_MODIFIERS = {
    "diabetes": "diabetes: slower healing and higher infection risk — take "
    "redness, discharge, or fever seriously",
    "anticoagulant": "on blood thinners: more bruising and bleeding expected — "
    "heavy bleeding is a red flag",
}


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


def assemble_hot_context(chart: Chart, *, now: datetime) -> str:
    """Return a compact, timestamped chart card for the model."""
    patient = chart.patient
    lines = [f"CHART (verified) — as of {now.isoformat(timespec='minutes')}"]
    lines.append(
        f"Patient: {patient.full_name} ({patient.id}), DOB "
        f"{patient.date_of_birth.isoformat()}, language {patient.language}"
    )
    if chart.surgery is not None:
        surgery = chart.surgery
        day = (now.date() - surgery.surgery_date).days
        lines.append(
            f"Surgery: {surgery.display} on {surgery.surgery_date.isoformat()} "
            f"(post-op day {day})"
        )
        lines.append(f"Surgeon: {surgery.surgeon}")
        lines.append(f"Expected around day {day}: {_expected(surgery.procedure, day)}")
    if patient.flags:
        lines.append(
            "Modifiers: "
            + "; ".join(_MODIFIERS.get(flag, flag) for flag in patient.flags)
        )
    if patient.allergies:
        lines.append("Allergies: " + ", ".join(patient.allergies))
    if chart.last_visit is not None:
        lines.append(f"Last visit: {chart.last_visit.isoformat()}")
    lines.append(
        "Open tickets: "
        + (", ".join(chart.open_tickets) if chart.open_tickets else "none")
    )
    if chart.last_call_outcome:
        lines.append(f"Last call outcome: {chart.last_call_outcome}")
    return "\n".join(lines)
