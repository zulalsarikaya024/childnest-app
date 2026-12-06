import pytest

from conftest import fill_record, parent_with_profile, stored


def flag_shown(at):
    return any("Acil Tıbbi Değerlendirme" in e.value for e in at.error)


@pytest.mark.parametrize("fever, age_months, expected", [
    (37.0, 24, False),
    (38.9, 24, False),
    (39.0, 24, True),   # threshold is inclusive
    (40.1, 24, True),
    (38.0, 2, True),    # infants under 3 months: lower threshold
    (37.9, 2, False),
    (38.5, 3, False),   # 3 months and older: normal threshold
])
def test_fever_thresholds(fever, age_months, expected):
    at = parent_with_profile("A01", age_months=age_months)
    fill_record(at, fever=fever, save=False)
    assert flag_shown(at) is expected


def test_critical_symptom_triggers_flag_without_fever():
    at = parent_with_profile("A01")
    fill_record(at, critical=["Havale (nöbet)"], save=False)
    assert flag_shown(at)


def test_flag_and_acknowledgement_are_recorded(isolated_store):
    at = parent_with_profile("A01")
    fill_record(at, fever=39.5, acknowledge=True)
    data = stored(isolated_store)
    (record,) = data["kayitlar"].values()
    assert record["kirmizi_bayrak"] is True
    assert any("39.5" in reason for reason in record["bayrak_nedenleri"])
    events = [e["olay"] for e in data["telemetri"].values()]
    assert "kirmizi_bayrak_tetiklendi" in events
    assert "kirmizi_bayrak_onaylandi" in events


def test_english_interface_still_stores_turkish_values(isolated_store):
    at = parent_with_profile("A01", query={"dil": "en"})
    assert "Symptom" in at.title[0].value
    fill_record(at, fever=39.8, acknowledge=True)
    (record,) = stored(isolated_store)["kayitlar"].values()
    assert record["bayrak_nedenleri"][0].startswith("Ateş")
