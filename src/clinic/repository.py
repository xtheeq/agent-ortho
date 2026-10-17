"""Fixture-backed patient repository.

The only synthetic component in the stack. It implements ``PatientRepository``
exactly as an HIS-backed implementation would, so replacing it is a one-line
change with no effect on the agent, the verification gate, or the context
injection path.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from clinic.models import Chart, Patient, Surgery

DATA_PATH = Path(__file__).parent / "data" / "patients.csv"


def _split(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(";") if part.strip())


def _parse_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _norm_phone(phone: str) -> str:
    """Normalise a phone number to E.164 digits with a leading ``+``.

    A bare 10-digit Indian number is treated as local (+91).
    """
    digits = "".join(ch for ch in phone if ch.isdigit())
    if not digits:
        return ""
    if len(digits) == 10:
        digits = f"91{digits}"
    return f"+{digits}"


def _chart_from_row(row: dict[str, str]) -> Chart:
    surgery = None
    if row.get("procedure"):
        surgery = Surgery(
            procedure=row["procedure"],
            side=row.get("side", ""),
            surgery_date=date.fromisoformat(row["surgery_date"]),
            surgeon=row.get("surgeon", ""),
        )
    patient = Patient(
        id=row["patient_id"],
        full_name=row["full_name"],
        phone=row["phone"],
        date_of_birth=date.fromisoformat(row["date_of_birth"]),
        language=row.get("language") or "ta-IN",
        allergies=_split(row.get("allergies")),
        flags=_split(row.get("flags")),
        name_aliases=_split(row.get("name_latin")),
    )
    return Chart(
        patient=patient,
        surgery=surgery,
        last_visit=_parse_date(row.get("last_visit")),
        open_tickets=_split(row.get("open_tickets")),
        last_call_outcome=row.get("last_call_outcome") or None,
    )


class SyntheticPatientRepository:
    def __init__(self, charts: Iterable[Chart]) -> None:
        self._by_id: dict[str, Chart] = {}
        self._by_phone: dict[str, list[str]] = {}
        for chart in charts:
            self._by_id[chart.patient.id] = chart
            self._by_phone.setdefault(_norm_phone(chart.patient.phone), []).append(
                chart.patient.id
            )

    @classmethod
    def from_csv(cls, path: Path = DATA_PATH) -> SyntheticPatientRepository:
        with path.open(newline="", encoding="utf-8") as handle:
            return cls(_chart_from_row(row) for row in csv.DictReader(handle))

    def find_patient_ids_by_phone(self, phone: str) -> list[str]:
        return list(self._by_phone.get(_norm_phone(phone), []))

    def get_chart(self, patient_id: str) -> Chart | None:
        return self._by_id.get(patient_id)
