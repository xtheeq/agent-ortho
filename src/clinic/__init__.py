"""Clinic domain: caller identification and context assembly.

The repository interface is the only boundary between this project and real
patient data. Today it is backed by synthetic fixtures; in production it is
backed by the HIS. Everything around it — SIP caller ID, verification, and
the way clinical context reaches the model — is production code.
"""

from clinic.dates import parse_spoken_date
from clinic.dev import dev_patient_id, dev_room_name
from clinic.hot_context import assemble_hot_context
from clinic.models import (
    CallContext,
    Chart,
    ClinicConfig,
    Patient,
    PatientRepository,
    Surgery,
)
from clinic.repository import SyntheticPatientRepository

__all__ = [
    "CallContext",
    "Chart",
    "ClinicConfig",
    "Patient",
    "PatientRepository",
    "Surgery",
    "SyntheticPatientRepository",
    "assemble_hot_context",
    "dev_patient_id",
    "dev_room_name",
    "parse_spoken_date",
]
