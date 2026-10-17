"""Tests for patient lookup and hot context."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import clinic
from clinic import (
    dev_room_name,
    dev_room_patient,
    find_patients,
    hot_context,
    phone_for_patient,
    simulated_caller,
)

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 10, 17, 10, 0, tzinfo=IST)


def test_phone_lookup_normalises_format() -> None:
    assert [p["id"] for p in find_patients("+91 98400 00003")] == ["P003"]
    assert [p["id"] for p in find_patients("9840000003")] == ["P003"]


def test_shared_number_returns_all_candidates() -> None:
    assert {p["id"] for p in find_patients("+919840000001")} == {"P001", "P007"}


def test_unknown_or_missing_number_has_no_candidates() -> None:
    assert find_patients("+919999999999") == []
    assert find_patients(None) == []


def test_phone_for_patient() -> None:
    assert phone_for_patient("P002") == "+919840000002"
    assert phone_for_patient("P999") is None


@pytest.mark.parametrize(
    ("patient_id", "day"),
    [("P002", 3), ("P001", 7), ("P003", 14)],
)
def test_post_op_day_is_computed(patient_id: str, day: int) -> None:
    phone = phone_for_patient(patient_id)
    assert phone is not None
    patient = find_patients(phone)[0]
    assert f"post-op day {day}" in hot_context(patient, NOW)


def test_hot_context_includes_conditions_and_allergies() -> None:
    card = hot_context(find_patients("+919840000004")[0], NOW)
    assert "blood thinners" in card  # anticoagulant condition
    assert "sulfa (hives)" in card


def test_hot_context_includes_the_recovery_plan_and_appointment() -> None:
    card = hot_context(find_patients("+919840000002")[0], NOW)
    assert "Surgery: total knee replacement, left side" in card
    assert "Recovery plan:" in card
    assert "weight-bearing:" in card
    assert "sutures out 2026-10-28" in card
    assert "Next appointment: 2026-10-24 11:30" in card


def test_hot_context_includes_salutation_and_consent() -> None:
    card = hot_context(find_patients("+919840000002")[0], NOW)
    assert "அம்மா" in card
    assert "consent given 2026-10-16" in card


def test_hot_context_includes_caregiver_and_tickets() -> None:
    caregiver = hot_context(find_patients("+919840000005")[0], NOW)
    assert "Caregiver: கவிதா (daughter)" in caregiver
    ticket = hot_context(find_patients("+919840000008")[0], NOW)
    assert "ticket-1042 (P2)" in ticket


def test_hot_context_is_bounded() -> None:
    # A latency and privacy control: the card must stay small.
    assert len(hot_context(find_patients("+919840000005")[0], NOW).split()) < 200


def test_fixture_matches_the_schema() -> None:
    patient_keys = {
        "id",
        "name",
        "salutation",
        "phone",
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


def test_dev_room_name_roundtrip() -> None:
    assert dev_room_patient(dev_room_name("P001")) == "P001"
    assert dev_room_patient("call-abc") is None
    assert dev_room_patient("dev-") is None


def test_simulated_caller_from_userdata() -> None:
    assert simulated_caller({"caller_number": "+919840000002"}) == "+919840000002"
    assert simulated_caller({"caller_number": "+91", "expected_state": {}}) == "+91"
    assert simulated_caller(None) is None
    assert simulated_caller({}) is None
    assert simulated_caller({"other": "value"}) is None
    assert simulated_caller({"caller_number": ""}) is None
    assert simulated_caller({"caller_number": 42}) is None
