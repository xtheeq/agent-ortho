"""Domain models for a post-op follow-up call."""

from __future__ import annotations

import difflib
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ClinicConfig:
    """Static call configuration, delivered as agent dispatch metadata."""

    clinic_id: str = "ortho-chennai"
    clinic_name: str = "Ortho Clinic, Chennai"
    language: str = "ta-IN"
    line: str = "inbound"
    # Used only when there is no SIP participant (web/console testing), so the
    # same downstream code path runs without a phone.
    dev_ani: str | None = None

    @classmethod
    def from_metadata(cls, raw: str | None) -> ClinicConfig:
        """Parse ``roomConfig.agents[].metadata`` (JSON) into a config."""
        if not raw:
            return cls()
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return cls()
        if not isinstance(data, dict):
            return cls()

        def text(key: str, default: str) -> str:
            value = data.get(key)
            return value if isinstance(value, str) and value else default

        dev_ani = data.get("dev_ani")
        return cls(
            clinic_id=text("clinic_id", "ortho-chennai"),
            clinic_name=text("clinic_name", "Ortho Clinic, Chennai"),
            language=text("language", "ta-IN"),
            line=text("line", "inbound"),
            dev_ani=dev_ani if isinstance(dev_ani, str) and dev_ani else None,
        )


@dataclass(frozen=True, slots=True)
class Surgery:
    procedure: str
    side: str
    surgery_date: date
    surgeon: str

    @property
    def display(self) -> str:
        procedure = self.procedure.replace("_", " ")
        if self.side in ("", "n/a"):
            return procedure
        return f"{procedure}, {self.side} side"


@dataclass(frozen=True, slots=True)
class Patient:
    id: str
    full_name: str
    phone: str
    date_of_birth: date
    language: str = "ta-IN"
    allergies: tuple[str, ...] = ()
    flags: tuple[str, ...] = ()
    # Latin-script spellings of full_name, for callers and ASR that do not use
    # Tamil script. Production would use a transliteration service or a
    # clinic-managed alias table instead.
    name_aliases: tuple[str, ...] = ()

    def matches(self, full_name: str, date_of_birth: date) -> bool:
        """Two-factor match: date of birth exactly, name tolerantly.

        The name is compared against the chart name and every alias, exactly
        first and then fuzzily, because a caller may give it in either script
        and ASR is inconsistent.
        """
        if self.date_of_birth != date_of_birth:
            return False
        candidate = _norm_name(full_name)
        if not candidate:
            return False
        for known in (self.full_name, *self.name_aliases):
            normalized = _norm_name(known)
            if normalized == candidate:
                return True
            ratio = difflib.SequenceMatcher(None, normalized, candidate).ratio()
            if ratio >= _NAME_MATCH_RATIO:
                return True
        return False


@dataclass(frozen=True, slots=True)
class Chart:
    patient: Patient
    surgery: Surgery | None = None
    last_visit: date | None = None
    open_tickets: tuple[str, ...] = ()
    last_call_outcome: str | None = None


class PatientRepository(Protocol):
    """The single boundary to patient data (synthetic now, HIS later)."""

    def find_patient_ids_by_phone(self, phone: str) -> list[str]:
        """Return the ids of every chart whose phone matches, best first."""
        ...

    def get_chart(self, patient_id: str) -> Chart | None:
        """Return the full chart for an id, or ``None`` if it is unknown."""
        ...


@dataclass(slots=True)
class CallContext:
    """Per-call session state. Holds no clinical data until verification."""

    clinic: ClinicConfig
    ani: str | None
    now: datetime
    repo: PatientRepository
    candidate_ids: list[str] = field(default_factory=list)
    verified_patient_id: str | None = None
    verification_failed: bool = False

    @property
    def identified(self) -> bool:
        """True when the caller's number is known to the clinic."""
        return bool(self.candidate_ids)

    def verify(self, full_name: str, date_of_birth: date) -> Chart | None:
        """Check two factors against the candidates matched by caller ID."""
        self.verification_failed = False
        for patient_id in self.candidate_ids:
            chart = self.repo.get_chart(patient_id)
            if chart is not None and chart.patient.matches(full_name, date_of_birth):
                self.verified_patient_id = patient_id
                return chart
        self.verification_failed = True
        return None


def _norm_name(name: str) -> str:
    return " ".join(name.casefold().split())


_NAME_MATCH_RATIO = 0.82
