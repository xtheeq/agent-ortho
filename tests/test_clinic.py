"""Tests for patient selection and hot context."""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import clinic
from clinic import (
    dev_room_patient,
    hot_context,
    patient_by_id,
    simulated_patient,
)

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 10, 17, 10, 0, tzinfo=IST)


def _patient(patient_id: str):
    patient = patient_by_id(patient_id)
    assert patient is not None
    return patient


def test_patient_by_id() -> None:
    assert _patient("P002")["name"] == "லக்ஷ்மி"
    assert patient_by_id("P999") is None


def test_hot_context_is_the_patient_record_as_json() -> None:
    patient = _patient("P002")
    card = hot_context(patient, NOW)
    # The chart is stamped, then the record is injected whole and unmodified.
    assert card.startswith("CHART (verified) — as of 2026-10-17T10:00")
    assert json.loads(card.split("\n", 1)[1]) == patient


def test_hot_context_carries_conditions_and_allergies() -> None:
    card = hot_context(_patient("P004"), NOW)
    assert "anticoagulant" in card
    assert "sulfa" in card
    assert "hives" in card


def test_hot_context_carries_the_recovery_plan_and_appointment() -> None:
    card = hot_context(_patient("P002"), NOW)
    assert "total_knee_replacement" in card
    assert "as tolerated, walking with a walker" in card
    assert "2026-10-28" in card  # suture removal
    assert "2026-10-24" in card  # next appointment date
    assert "11:30" in card


def test_hot_context_carries_salutation_and_consent() -> None:
    card = hot_context(_patient("P002"), NOW)
    assert "அம்மா" in card
    assert '"given": true' in card
    assert "2026-10-16" in card


def test_hot_context_carries_caregiver_and_tickets() -> None:
    caregiver = hot_context(_patient("P005"), NOW)
    assert "கவிதா" in caregiver
    assert "daughter" in caregiver
    ticket = hot_context(_patient("P008"), NOW)
    assert "ticket-1042" in ticket
    assert "P2" in ticket


def test_hot_context_is_bounded() -> None:
    # A latency and privacy control: the context must stay small.
    assert len(hot_context(_patient("P005"), NOW).split()) < 200


def test_fixture_matches_the_schema() -> None:
    patient_keys = {
        "id",
        "name",
        "salutation",
        "dob",
        "language",
        "consent",
        "conditions",
        "allergies",
        "surgery",
        "next_appointment",
        "last_visit",
        "open_tickets",
        "last_call_outcome",
        "caregiver",
    }
    surgery_keys = {
        "procedure",
        "side",
        "date",
        "surgeon",
        "discharge_date",
        "weight_bearing",
        "immobiliser",
        "suture_removal",
        "physio",
    }
    assert clinic._PATIENTS
    for patient in clinic._PATIENTS:
        assert set(patient) == patient_keys
        if patient["surgery"] is not None:
            assert set(patient["surgery"]) == surgery_keys


def test_dev_room_patient() -> None:
    assert dev_room_patient("dev-P001") == "P001"
    assert dev_room_patient("call-abc") is None
    assert dev_room_patient("dev-") is None


def test_simulated_patient_from_userdata() -> None:
    assert simulated_patient({"patient_id": "P002"}) == "P002"
    assert simulated_patient({"patient_id": "P999", "expected_state": {}}) == "P999"
    assert simulated_patient(None) is None
    assert simulated_patient({}) is None
    assert simulated_patient({"other": "value"}) is None
    assert simulated_patient({"patient_id": ""}) is None
    assert simulated_patient({"patient_id": 42}) is None
