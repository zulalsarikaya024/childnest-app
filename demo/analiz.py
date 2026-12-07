"""Reproducible analysis of a ChildNest study dataset.

Input: a JSON file with the ChildNest database structure. This can be
  * a Firebase Realtime Database export (Firebase console -> ... -> Export JSON),
  * the app's local demo file (data/childnest_yerel.json), or
  * synthetic data from demo/sentetik_veri.py.

Output: a Markdown report with the study's outcome measures (usability, safety
and communication) and a CSV with the same numbers in long format.

Test codes starting with "Z" are excluded, exactly as in the researcher panel.

Usage:
    python demo/analiz.py demo/ornek_veri.json --out demo/ornek_rapor.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

FORM_HEDEF_SN = 120   # "can be completed within 2 minutes" target, as in app.py
SUS_ORTALAMA = 68     # commonly used SUS benchmark (Lewis, 2018)


def test_kodu_mu(kod) -> bool:
    return str(kod or "").upper().startswith("Z")


def yukle(yol: str | Path) -> dict[str, pd.DataFrame]:
    veri = json.loads(Path(yol).read_text("utf-8"))

    def tablo(dugum, anahtar="id"):
        d = veri.get(dugum) or {}
        return pd.DataFrame([{**v, anahtar: k} for k, v in d.items()])

    tel, kay, sus = tablo("telemetri"), tablo("kayitlar"), tablo("sus")
    if not tel.empty:
        tel = tel[~tel["katilimci"].map(test_kodu_mu)]
    if not kay.empty:
        kay = kay[~kay["katilimci"].map(test_kodu_mu)]
    if not sus.empty:
        sus = sus[~((sus["rol"] == "ebeveyn") & sus["kimlik"].map(test_kodu_mu))]
    return {"telemetri": tel, "kayitlar": kay, "sus": sus}


def _iqr(s: pd.Series) -> str:
    return f"{s.median():.1f} ({s.quantile(.25):.1f}–{s.quantile(.75):.1f})"


def _oran(pay, payda) -> str:
    return f"{pay}/{payda} ({pay / payda * 100:.0f}%)" if payda else "—"


def analiz(t: dict[str, pd.DataFrame]) -> list[tuple[str, str, str]]:
    """Returns (section, measure, value) rows."""
    tel, kay, sus = t["telemetri"], t["kayitlar"], t["sus"]

    def olay(ad):
        return tel[tel["olay"] == ad] if not tel.empty else tel

    tam, tet = olay("kayit_tamamlandi"), olay("kirmizi_bayrak_tetiklendi")
    onay, inc = olay("kirmizi_bayrak_onaylandi"), olay("kayit_incelendi")
    gor = olay("inceleme_goruldu")
    hekimler = sorted({h for h in tel.get("hekim", pd.Series(dtype=str)).dropna() if h})
    r = []

    s = "Participants"
    r.append((s, "Parents with ≥1 record", str(kay["katilimci"].nunique() if len(kay) else 0)))
    r.append((s, "Physicians active", str(len(hekimler))))
    r.append((s, "Records", str(len(kay))))
    if len(kay):
        per = kay.groupby("katilimci").size()
        r.append((s, "Records per parent, median (IQR)", _iqr(per.astype(float))))

    s = "Usability"
    if len(tam):
        r.append((s, "Form completion time, s, median (IQR)", _iqr(tam["sure_sn"])))
        r.append((s, f"Forms completed within {FORM_HEDEF_SN} s",
                  _oran(int((tam["sure_sn"] <= FORM_HEDEF_SN).sum()), len(tam))))
    for rol, ad in (("ebeveyn", "parents"), ("hekim", "physicians")):
        p = sus[sus["rol"] == rol]["puan"] if len(sus) else pd.Series(dtype=float)
        if len(p):
            r.append((s, f"SUS, {ad}, mean ± SD (n)", f"{p.mean():.1f} ± {p.std():.1f} ({len(p)})"))
            r.append((s, f"SUS ≥ {SUS_ORTALAMA}, {ad}",
                      _oran(int((p >= SUS_ORTALAMA).sum()), len(p))))

    s = "Safety"
    bayrakli = int(kay["kirmizi_bayrak"].sum()) if len(kay) else 0
    r.append((s, "Records with a red flag", _oran(bayrakli, len(kay))))
    r.append((s, "Red-flag warnings shown", str(len(tet))))
    r.append((s, "Warnings acknowledged", _oran(len(onay), len(tet))))
    if len(onay):
        r.append((s, "Time to acknowledge, s, median (IQR)", _iqr(onay["onay_suresi_sn"])))

    s = "Communication"
    incelenen = inc["kayit_id"].nunique() if len(inc) else 0
    r.append((s, "Records reviewed by a physician", _oran(incelenen, len(kay))))
    if len(inc):
        r.append((s, "Review latency, h, median (IQR)", _iqr(inc["gecikme_dk"] / 60)))
    oturumlar = inc.drop_duplicates(["katilimci", "zaman"]) if len(inc) else inc
    goruldu = gor.drop_duplicates(["katilimci", "inceleme_zamani"]) if len(gor) else gor
    r.append((s, "Review notifications seen by parent", _oran(len(goruldu), len(oturumlar))))
    return r


def rapor(satirlar, kaynak: str) -> str:
    md = ["# ChildNest study report", "",
          f"Source: `{kaynak}`. Test codes (Z…) excluded.", ""]
    bolum = None
    for b, olcu, deger in satirlar:
        if b != bolum:
            md += ["", f"## {b}", "", "| Measure | Value |", "|---|---|"]
            bolum = b
        md.append(f"| {olcu} | {deger} |")
    return "\n".join(md) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("veri", help="ChildNest JSON (Firebase export or local file)")
    p.add_argument("--out", default="rapor.md", help="Markdown report path")
    a = p.parse_args(argv)
    satirlar = analiz(yukle(a.veri))
    out = Path(a.out)
    out.write_text(rapor(satirlar, Path(a.veri).name), "utf-8")
    pd.DataFrame(satirlar, columns=["section", "measure", "value"]).to_csv(
        out.with_suffix(".csv"), index=False)
    print(out.read_text("utf-8"))


if __name__ == "__main__":
    main()
