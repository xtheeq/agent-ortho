"""Tests for the extracted prompt content and builders."""

from datetime import datetime
from zoneinfo import ZoneInfo

from clinic import patient_by_id
from prompts import (
    SYSTEM_INSTRUCTIONS,
    assistant_instructions,
    greeting_instructions,
)

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 10, 17, 10, 0, tzinfo=IST)


def _patient(patient_id: str):
    patient = patient_by_id(patient_id)
    assert patient is not None
    return patient


def test_system_instructions_are_loaded_from_markdown() -> None:
    # Real newlines, not a Python literal with escaped ones.
    assert SYSTEM_INSTRUCTIONS.startswith("## SPEECH STYLE")
    assert "NEVER reply in pure English" in SYSTEM_INSTRUCTIONS
    assert "\\n" not in SYSTEM_INSTRUCTIONS


def test_assistant_instructions_append_the_chart() -> None:
    text = assistant_instructions(_patient("P002"), now=NOW)
    assert text.startswith(SYSTEM_INSTRUCTIONS)
    assert "## CALLER ON FILE (authoritative)" in text
    assert "லக்ஷ்மி" in text  # P002's name, injected from the chart
    assert "total_knee_replacement" in text


def test_assistant_instructions_without_a_chart() -> None:
    text = assistant_instructions(None, now=NOW)
    assert "## CALLER NOT ON FILE (authoritative)" in text
    assert "This caller is not on file." in text


def test_greetings_differ_by_caller_state() -> None:
    on_file = greeting_instructions(has_chart=True)
    off_file = greeting_instructions(has_chart=False)
    assert on_file != off_file
    assert "identity confirm" in on_file
    assert "call back" in off_file
