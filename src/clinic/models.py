"""Domain models for a post-op follow-up call."""

from __future__ import annotations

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
    """Per-call session state."""

    clinic: ClinicConfig
    ani: str | None
    now: datetime
    repo: PatientRepository
    candidate_ids: list[str] = field(default_factory=list)

    @property
    def identified(self) -> bool:
        """True when the caller's number maps to exactly one chart."""
        return len(self.candidate_ids) == 1

    @property
    def chart(self) -> Chart | None:
        """The caller's chart, when the phone number identifies exactly one.

        Caller ID is the only factor. When a number maps to more than one chart
        we do not guess: no chart is loaded and the caller is routed to staff,
        rather than risk showing the wrong patient's record.
        """
        if not self.identified:
            return None
        return self.repo.get_chart(self.candidate_ids[0])
