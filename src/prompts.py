"""Model-facing prompt text, kept out of the session wiring.

The speech-style system prompt lives in ``instructions.md`` so it can be
edited and reviewed as prose rather than as a Python string literal. The
caller-context and opening blocks are built here, next to it, so every piece
of text the model sees has one home.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from clinic import Patient, hot_context

# Read once at import, next to this module. Deploys run from the source tree
# (uv installs the project editable and the Dockerfile copies ``src/``), so the
# sibling file is always present.
SYSTEM_INSTRUCTIONS = (Path(__file__).with_name("instructions.md")).read_text(
    encoding="utf-8"
)


def chart_block(patient: Patient | None, *, ambiguous: bool, now: datetime) -> str:
    """Inject the caller's chart, or the no-record guidance.

    Caller ID resolved the chart before the agent spoke; there is no
    verification step. The model must never contradict this block.
    """
    if patient is not None:
        return (
            "## CALLER ON FILE (authoritative)\n"
            f"{hot_context(patient, now)}\n"
            "- You already know this patient. Do NOT ask them to confirm who they "
            "are, and do not ask for a date of birth.\n"
            "- You may state the next appointment, the recovery plan, and the "
            "suture-removal date from the chart. You cannot book, move, or cancel "
            "an appointment.\n"
            "- Use only what is in the chart above; never invent details."
        )
    reason = (
        "This number matches more than one record, so no record was loaded."
        if ambiguous
        else "This number is not on file."
    )
    return (
        "## CALLER NOT ON FILE (authoritative)\n"
        f"- {reason} You have no record for this caller.\n"
        "- Do not ask for name or date of birth, and do not claim to look "
        "anything up.\n"
        "- Do not ask clinical-history questions (when the surgery was, how "
        "severe the pain is, what medicine they take). You cannot assess them, "
        "so a history interview only delays the help they need.\n"
        "- You can still listen and respond with care, but point anything "
        "clinical to the clinic or the doctor.\n"
        "- If they mention a postoperative symptom (pain, swelling, stiffness, "
        "discharge), the SAME first reply that acknowledges it must already tell "
        "them to contact the clinic or the doctor. Say it outright, like "
        '"உடனே clinic-க்கு call பண்ணுங்க", not just that they should not ignore '
        "it. Do not ask another question first, even if they say it is getting "
        "better.\n"
        "- Never call a symptom reassuring or normal. Do not say good, good "
        "sign, normal, fine, or சகஜம் about pain, swelling, or stiffness for a "
        "caller with no chart.\n"
        "- Do not promise that staff will call back. Tell the caller how to reach "
        "clinic staff directly, then close warmly.\n"
        "- If they describe an emergency (chest pain, breathlessness, heavy "
        "bleeding, fainting), tell them to call 108 right away."
    )


def assistant_instructions(
    patient: Patient | None, *, ambiguous: bool, now: datetime
) -> str:
    """The full system prompt: style rules plus this caller's context."""
    return (
        f"{SYSTEM_INSTRUCTIONS}\n\n{chart_block(patient, ambiguous=ambiguous, now=now)}"
    )


def greeting_instructions(*, has_chart: bool) -> str:
    """The opening turn: warm greeting, one question, no identity check."""
    if has_chart:
        return (
            "Caller-ஐ warm-ah greet பண்ணு. Clinic-ல இருந்து பேசுறேன்னு "
            "சொல்லு. அவங்க record உனக்கு தெரியும் — identity confirm பண்ண "
            "கேட்காதே. எப்படி இருக்காங்கன்னு அன்பா கேளு. ஒரு question "
            "மட்டும், short-ah."
        )
    return (
        "Caller-ஐ warm-ah greet பண்ணு. Clinic-ல இருந்து பேசுறேன்னு "
        "சொல்லு. Clinical விஷயம் எதுவும் கேட்காதே, chart பத்தி எதுவும் "
        "சொல்லாதே, staff call back பண்ணுவாங்கன்னு சொல்லாதே. Clinic-ஐ "
        "எப்படி contact பண்றதுன்னு சொல்லு. Short-ah, warm-ah."
    )
