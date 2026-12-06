from conftest import (button, fill_record, new_app, parent_login, parent_with_profile,
                      stored)


def test_app_starts_with_research_disclaimer():
    at = new_app()
    assert "tanı veya tedavi" in at.warning[0].value.lower()


def test_correct_pin_logs_in(isolated_store):
    at = parent_login("A01")
    assert at.session_state["katilimci"] == "A01"
    events = [e["olay"] for e in stored(isolated_store)["telemetri"].values()]
    assert "oturum_acildi" in events


def test_wrong_pin_is_rejected_and_logged(isolated_store):
    at = parent_login("A01", pin="9999")
    assert "katilimci" not in at.session_state
    assert any("PIN hatalı" in e.value for e in at.error)
    events = [e["olay"] for e in stored(isolated_store)["telemetri"].values()]
    assert events == ["giris_basarisiz"]


def test_code_not_in_pin_list_is_rejected():
    at = parent_login("A05", pin="1111")
    assert "katilimci" not in at.session_state


def test_invalid_code_format_is_rejected():
    at = parent_login("hello", pin="1111")
    assert any("biçimi geçersiz" in e.value for e in at.error)


def test_consent_is_required():
    at = parent_login("A01", consent=False)
    assert "katilimci" not in at.session_state


def test_test_codes_need_no_pin():
    at = parent_login("Z42", pin="")
    assert at.session_state["katilimci"] == "Z42"


def test_lockout_after_five_failed_attempts():
    at = new_app()
    for _ in range(5):
        at = parent_login("A01", pin="0000", at=at)
    at.run()  # next page load
    assert any("dakika sonra" in e.value for e in at.error)
    assert len(at.text_input) == 0  # login form is hidden while locked


def test_profile_stores_only_age_and_weight(isolated_store):
    parent_with_profile("A01", age_months=30, weight=13.4)
    profile = stored(isolated_store)["katilimcilar"]["A01"]
    assert set(profile) == {"yas_ay", "kilo", "guncelleme"}
    assert profile["yas_ay"] == 30 and profile["kilo"] == 13.4


def test_record_is_saved_with_completion_time(isolated_store):
    at = parent_with_profile("A01")
    fill_record(at, fever=37.2)
    data = stored(isolated_store)
    (record,) = data["kayitlar"].values()
    assert record["katilimci"] == "A01"
    assert record["ates"] == 37.2
    assert record["kirmizi_bayrak"] is False
    done = [e for e in data["telemetri"].values() if e["olay"] == "kayit_tamamlandi"]
    assert len(done) == 1 and done[0]["sure_sn"] >= 0
    assert any("💾" in b.label for b in at.button)  # a fresh, empty form is shown


def test_parent_sees_physician_review(isolated_store):
    from conftest import physician_login

    fill_record(parent_with_profile("A01"), fever=37.5)
    doc = physician_login()  # A01 is H1's only real participant with a record
    doc.selectbox[1].set_value("Muayenede birlikte değerlendireceğiz.")
    button(doc, "incelendi").click().run()

    at = parent_login("A01")
    assert any("inceledi" in s.value for s in at.success)
    assert any("Muayenede" in s.value for s in at.success)
