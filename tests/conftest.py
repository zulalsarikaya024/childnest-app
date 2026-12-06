"""Shared helpers for the ChildNest test suite.

Every test runs the real app (app.py) with Streamlit's AppTest in *local demo
mode*: no Firebase key is configured, so data is written to
data/childnest_yerel.json inside a temporary directory. All codes, PINs and
passwords below are test values only.
"""

import json
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")

PINS = {"A01": "1111", "A02": "3333", "B01": "2222"}
SECRETS = {
    "arastirmaci_sifresi": "test-researcher",
    "hekimler": {
        "H1": {"sifre": "test-h1", "katilimcilar": ["A01", "A02"]},
        "H2": {"sifre": "test-h2", "katilimcilar": ["B01"]},
    },
    "pinler": PINS,
}


@pytest.fixture(autouse=True)
def isolated_store(tmp_path, monkeypatch):
    """Each test gets an empty local data store."""
    monkeypatch.chdir(tmp_path)
    st.cache_resource.clear()  # the app caches its data store
    return tmp_path / "data" / "childnest_yerel.json"


def stored(path: Path) -> dict:
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def new_app(query=None):
    at = AppTest.from_file(APP, default_timeout=60)
    at.secrets.update(SECRETS)
    for key, value in (query or {}).items():
        at.query_params[key] = value
    return ok(at.run())


def button(at, text):
    return next(b for b in at.button if text in b.label)


def parent_login(code, pin=None, at=None, consent=True, query=None):
    at = at or new_app(query)
    at.text_input[0].input(code)
    at.text_input[1].input(PINS.get(code, "") if pin is None else pin)
    if consent:
        at.checkbox[0].check()
    at.button[0].click().run()
    return ok(at)


def parent_with_profile(code, age_months=24, weight=12.0, query=None):
    at = parent_login(code, query=query)
    if "form_no" not in at.session_state:
        at.number_input[0].set_value(age_months)
        at.number_input[1].set_value(weight)
        at.button[1].click().run()
        ok(at)
    return at


def fill_record(at, fever=None, critical=None, acknowledge=False, save=True):
    n = at.session_state["form_no"]
    if fever is not None:
        at.number_input(key=f"ates_{n}").set_value(fever).run()
    if critical:
        at.pills(key=f"kritik_{n}").set_value(critical).run()
    if acknowledge:
        button(at, "✓").click().run()
    if save:
        button(at, "💾").click().run()
    return ok(at)


def physician_login(code="H1", password="test-h1", query=None):
    at = new_app({"rol": "hekim", **(query or {})})
    at.text_input[0].input(code)
    at.text_input[1].input(password)
    at.button[0].click().run()
    return ok(at)


def researcher_login():
    at = new_app({"rol": "arastirmaci"})
    at.text_input[0].input(SECRETS["arastirmaci_sifresi"]).run()
    return ok(at)
