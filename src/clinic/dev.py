"""Development helpers for exercising the phone flow without a phone.

Production always resolves the caller from the SIP participant's
``sip.phoneNumber``. For web/console testing there is no SIP participant, so a
person can be selected in the frontend instead. The selection travels in the
room name, and downstream code is identical.
"""

from __future__ import annotations

import re

DEV_ROOM_PREFIX = "dev-"
_DEV_ROOM = re.compile(rf"^{DEV_ROOM_PREFIX}(?P<patient_id>[A-Za-z0-9_-]+)$")


def dev_patient_id(room_name: str) -> str | None:
    """Return the patient id from a ``dev-<patient_id>`` room name, else None."""
    match = _DEV_ROOM.match(room_name)
    return match.group("patient_id") if match else None


def dev_room_name(patient_id: str) -> str:
    """Build the room name a frontend uses to select a caller."""
    return f"{DEV_ROOM_PREFIX}{patient_id}"
