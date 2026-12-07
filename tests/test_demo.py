"""Tests for the synthetic data generator and the reproducible analysis."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "demo"))

import analiz  # noqa: E402
import sentetik_veri  # noqa: E402
from conftest import researcher_login  # noqa: E402


def test_generator_is_reproducible():
    assert sentetik_veri.uret(seed=1) == sentetik_veri.uret(seed=1)
    assert sentetik_veri.uret(seed=1) != sentetik_veri.uret(seed=2)


def test_generator_uses_synthetic_codes_only():
    veri = sentetik_veri.uret(ebeveyn=12, hekim=3)
    assert veri["_bilgi"]["sentetik"] is True
    assert len(veri["katilimcilar"]) == 12
    assert all(k.startswith("S") for k in veri["katilimcilar"])


def test_generated_red_flags_follow_the_rules():
    veri = sentetik_veri.uret()
    for r in veri["kayitlar"].values():
        beklenen = sentetik_veri.kirmizi_bayrak_nedenleri(r["ates"], r["semptomlar"], r["yas_ay"])
        assert r["bayrak_nedenleri"] == beklenen
        assert r["kirmizi_bayrak"] is bool(beklenen)


def test_sus_scoring():
    assert sentetik_veri.sus_puani([5, 1] * 5) == 100.0
    assert sentetik_veri.sus_puani([1, 5] * 5) == 0.0
    assert sentetik_veri.sus_puani([3] * 10) == 50.0


def tiny_dataset(path):
    veri = {
        "kayitlar": {
            "k1": {"katilimci": "A01", "kirmizi_bayrak": True},
            "k2": {"katilimci": "A01", "kirmizi_bayrak": False},
            "k3": {"katilimci": "Z99", "kirmizi_bayrak": True},   # test code
        },
        "sus": {
            "ebeveyn_A01": {"rol": "ebeveyn", "kimlik": "A01", "puan": 80.0},
            "ebeveyn_Z99": {"rol": "ebeveyn", "kimlik": "Z99", "puan": 10.0},
        },
        "telemetri": {
            "e1": {"olay": "kayit_tamamlandi", "katilimci": "A01", "sure_sn": 60.0},
            "e2": {"olay": "kayit_tamamlandi", "katilimci": "A01", "sure_sn": 180.0},
            "e3": {"olay": "kayit_tamamlandi", "katilimci": "Z99", "sure_sn": 5.0},
            "e4": {"olay": "kirmizi_bayrak_tetiklendi", "katilimci": "A01"},
            "e5": {"olay": "kirmizi_bayrak_onaylandi", "katilimci": "A01", "onay_suresi_sn": 4.0},
            "e6": {"olay": "kayit_incelendi", "katilimci": "A01", "hekim": "H1",
                   "kayit_id": "k1", "zaman": "t1", "gecikme_dk": 120.0},
        },
    }
    path.write_text(json.dumps(veri), "utf-8")
    return path


def test_analysis_on_known_data(tmp_path):
    rows = {m: v for _, m, v in analiz.analiz(analiz.yukle(tiny_dataset(tmp_path / "d.json")))}
    assert rows["Records"] == "2"                      # Z99 excluded
    assert rows["Form completion time, s, median (IQR)"].startswith("120.0")
    assert rows["Forms completed within 120 s"] == "1/2 (50%)"
    assert rows["SUS, parents, mean ± SD (n)"].startswith("80.0")
    assert rows["Records with a red flag"] == "1/2 (50%)"
    assert rows["Warnings acknowledged"] == "1/1 (100%)"
    assert rows["Records reviewed by a physician"] == "1/2 (50%)"
    assert rows["Review latency, h, median (IQR)"].startswith("2.0")


def test_analysis_writes_report_and_csv(tmp_path):
    veri = tmp_path / "v.json"
    sentetik_veri.main(["--out", str(veri), "--ebeveyn", "5", "--hekim", "2"])
    analiz.main([str(veri), "--out", str(tmp_path / "r.md")])
    assert "## Usability" in (tmp_path / "r.md").read_text("utf-8")
    assert (tmp_path / "r.csv").exists()


def test_app_researcher_panel_agrees_with_analysis(isolated_store):
    veri = sentetik_veri.uret(ebeveyn=10, hekim=3)
    isolated_store.parent.mkdir()
    isolated_store.write_text(json.dumps(veri, ensure_ascii=False), "utf-8")
    tamamlanan = sum(e["olay"] == "kayit_tamamlandi" for e in veri["telemetri"].values())

    at = researcher_login()
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Tamamlanan form"] == str(tamamlanan)
    assert metrics["Ebeveyn katılımcı"] == "10"
