import tomllib

from conftest import (button, fill_record, parent_with_profile, physician_login,
                      researcher_login, stored)


def seed_records():
    fill_record(parent_with_profile("A01"), fever=39.5, acknowledge=True)
    fill_record(parent_with_profile("B01"), fever=37.0)
    fill_record(parent_with_profile("Z99"), fever=40.0, acknowledge=True)


def select_participant(at, code):
    option = next(o for o in at.selectbox[0].options if o.split()[0] == code)
    at.selectbox[0].set_value(option).run()
    return at


def test_wrong_physician_password_is_rejected():
    at = physician_login(password="wrong")
    assert not at.selectbox


def test_physician_sees_only_assigned_and_test_participants():
    seed_records()
    at = physician_login("H1", "test-h1")
    visible = {option.split()[0] for option in at.selectbox[0].options}
    assert "A01" in visible and "Z99" in visible
    assert "B01" not in visible


def test_summary_card_contains_the_record():
    seed_records()
    at = select_participant(physician_login("H1", "test-h1"), "A01")
    summary = at.code[0].value
    assert "A01" in summary and "39.5" in summary


def test_review_is_stored_with_latency(isolated_store):
    seed_records()
    at = select_participant(physician_login("H1", "test-h1"), "A01")
    button(at, "incelendi").click().run()
    data = stored(isolated_store)
    assert data["incelemeler"]["A01"]["hekim"] == "H1"
    reviewed = [e for e in data["telemetri"].values() if e["olay"] == "kayit_incelendi"]
    assert reviewed and reviewed[0]["gecikme_dk"] >= 0


def test_physician_sus_score(isolated_store):
    at = physician_login("H1", "test-h1")
    # best possible answers: 5 on odd items, 1 on even items -> 100
    for i in range(1, 11):
        at.radio(key=f"sus_hekim_{i}").set_value(5 if i % 2 else 1)
    button(at, "Anketi gönder").click().run()
    (answer,) = stored(isolated_store)["sus"].values()
    assert answer["puan"] == 100.0
    assert answer["cevaplar"] == [5, 1] * 5


def test_researcher_metrics_exclude_test_codes():
    seed_records()
    at = researcher_login()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Tamamlanan form"] == "2"   # A01 + B01, not Z99


def test_wrong_researcher_password_is_rejected():
    from conftest import new_app

    at = new_app({"rol": "arastirmaci"})
    at.text_input[0].input("wrong").run()
    assert any("hatalı" in e.value for e in at.error)
    assert not at.metric


def test_pin_generator_produces_valid_toml():
    at = researcher_login()
    button(at, "PIN listesi").click().run()
    pins = tomllib.loads(at.code[0].value)["pinler"]
    assert len(pins) >= 1
    assert all(len(p) == 4 and p.isdigit() for p in pins.values())
