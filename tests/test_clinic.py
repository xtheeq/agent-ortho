"""Tests for caller identification, verification, and hot context."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from clinic import (
    CallContext,
    ClinicConfig,
    SyntheticPatientRepository,
    assemble_hot_context,
    dev_patient_id,
    dev_room_name,
    parse_spoken_date,
)

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 10, 17, 10, 0, tzinfo=IST)


@pytest.fixture
def repo() -> SyntheticPatientRepository:
    return SyntheticPatientRepository.from_csv()


def _call(repo: SyntheticPatientRepository, ani: str) -> CallContext:
    return CallContext(
        clinic=ClinicConfig(),
        ani=ani,
        now=NOW,
        repo=repo,
        candidate_ids=repo.find_patient_ids_by_phone(ani),
    )


def test_phone_lookup_normalises_format(repo: SyntheticPatientRepository) -> None:
    assert repo.find_patient_ids_by_phone("+91 98400 00003") == ["P003"]
    assert repo.find_patient_ids_by_phone("9840000003") == ["P003"]


def test_shared_number_returns_all_candidates(
    repo: SyntheticPatientRepository,
) -> None:
    assert set(repo.find_patient_ids_by_phone("+919840000001")) == {"P001", "P007"}


def test_unknown_number_has_no_candidates(
    repo: SyntheticPatientRepository,
) -> None:
    assert repo.find_patient_ids_by_phone("+919999999999") == []


def test_verify_by_date_of_birth(repo: SyntheticPatientRepository) -> None:
    call = _call(repo, "+919840000002")
    chart = call.verify(date(1965, 7, 22))
    assert chart is not None
    assert chart.patient.id == "P002"
    assert call.verified_patient_id == "P002"
    assert call.verification_failed is False


def test_verify_wrong_date_of_birth_fails(
    repo: SyntheticPatientRepository,
) -> None:
    call = _call(repo, "+919840000002")
    assert call.verify(date(1965, 7, 23)) is None
    assert call.verification_failed is True
    assert call.verified_patient_id is None


def test_verify_rejects_a_third_person_on_a_shared_number(
    repo: SyntheticPatientRepository,
) -> None:
    # P001 and P007 share this number; a date matching neither still fails.
    call = _call(repo, "+919840000001")
    assert call.verify(date(1970, 1, 1)) is None
    assert call.verification_failed is True


def test_shared_number_is_disambiguated_by_date_of_birth(
    repo: SyntheticPatientRepository,
) -> None:
    call = _call(repo, "+919840000001")
    chart = call.verify(date(1962, 12, 1))
    assert chart is not None
    assert chart.patient.id == "P007"


def test_no_phi_before_verification(repo: SyntheticPatientRepository) -> None:
    call = _call(repo, "+919840000002")
    assert call.verified_patient_id is None


@pytest.mark.parametrize(
    ("patient_id", "day"),
    [("P002", 3), ("P001", 7), ("P003", 14)],
)
def test_post_op_day_is_computed(
    repo: SyntheticPatientRepository, patient_id: str, day: int
) -> None:
    card = assemble_hot_context(repo.get_chart(patient_id), now=NOW)
    assert f"post-op day {day}" in card


def test_hot_context_includes_modifiers_and_allergies(
    repo: SyntheticPatientRepository,
) -> None:
    card = assemble_hot_context(repo.get_chart("P004"), now=NOW)
    assert "blood thinners" in card  # anticoagulant modifier
    assert "sulfa" in card


def test_hot_context_is_bounded(repo: SyntheticPatientRepository) -> None:
    card = assemble_hot_context(repo.get_chart("P005"), now=NOW)
    assert len(card.split()) < 200


def test_clinic_config_parses_dispatch_metadata() -> None:
    config = ClinicConfig.from_metadata(
        '{"clinic_id": "ortho-2", "line": "inbound", "dev_ani": "+919840000001"}'
    )
    assert config.clinic_id == "ortho-2"
    assert config.dev_ani == "+919840000001"


def test_clinic_config_tolerates_missing_or_bad_metadata() -> None:
    assert ClinicConfig.from_metadata(None).clinic_id == "ortho-chennai"
    assert ClinicConfig.from_metadata("not json").clinic_id == "ortho-chennai"


def test_dev_room_name_roundtrip() -> None:
    assert dev_patient_id(dev_room_name("P001")) == "P001"
    assert dev_patient_id("call-abc") is None
    assert dev_patient_id("dev-") is None


def test_selected_person_resolves_to_their_candidates(
    repo: SyntheticPatientRepository,
) -> None:
    # A person selected in the frontend resolves to their chart's phone, which
    # then goes through the same phone-to-candidates lookup as a real call.
    patient_id = dev_patient_id(dev_room_name("P007"))
    assert patient_id is not None
    chart = repo.get_chart(patient_id)
    assert chart is not None
    assert set(repo.find_patient_ids_by_phone(chart.patient.phone)) == {"P001", "P007"}


@pytest.mark.parametrize(
    "spoken",
    [
        "1958-03-12",
        "1958-3-12",
        "12-03-1958",
        "12/3/1958",
        "12 3 1958",
        "12 March 1958",
        "12 மார்ச் 1958",
        "March 12, 1958",
        "12-3-58",
        "12th March 1958",
    ],
)
def test_parse_spoken_date_accepts_common_forms(spoken: str) -> None:
    assert parse_spoken_date(spoken, today=date(2026, 10, 17)) == date(1958, 3, 12)


def test_parse_spoken_date_is_day_first_when_ambiguous() -> None:
    # 1/12/1962 is read as 1 December 1962 (Indian order), not 12 January.
    assert parse_spoken_date("1/12/1962", today=date(2026, 10, 17)) == date(1962, 12, 1)
    assert parse_spoken_date("3/12/1962", today=date(2026, 10, 17)) == date(1962, 12, 3)


def test_parse_spoken_date_rejects_nonsense() -> None:
    for bad in ("", "next Tuesday", "31-02-1958", "1858-01-01"):
        with pytest.raises(ValueError):
            parse_spoken_date(bad, today=date(2026, 10, 17))
