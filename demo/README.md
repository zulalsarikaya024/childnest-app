# Synthetic demo data and reproducible analysis

**Everything in this folder is synthetic.** No real participant took part; all
values come from a seeded random generator.

| File | What it is |
|---|---|
| `sentetik_veri.py` | Generates a synthetic study (default: 30 parents, 8 physicians, 8 weeks) with the same structure as the app's database. Participant codes start with `S`. |
| `analiz.py` | Computes the study's outcome measures from any ChildNest JSON: a Firebase export, the local demo file, or synthetic data. |
| `ornek_veri.json` | Example output of `sentetik_veri.py` (seed 2026). |
| `ornek_rapor.md`, `ornek_rapor.csv` | Example output of `analiz.py` on `ornek_veri.json`. |

## Reproduce the example report

```bash
python demo/sentetik_veri.py --out demo/ornek_veri.json --seed 2026
python demo/analiz.py demo/ornek_veri.json --out demo/ornek_rapor.md
```

## Use it on a real study

After data collection, export the database from the Firebase console
(Realtime Database → ⋮ → Export JSON) and run:

```bash
python demo/analiz.py childnest-export.json --out rapor.md
```

Test codes (`Z…`) are excluded automatically, as in the researcher panel.

## Explore the app with synthetic data

```bash
mkdir -p data && cp demo/ornek_veri.json data/childnest_yerel.json
streamlit run app.py
```

Without a Firebase key the app runs in local mode and reads this file. To see
the physician panel, add physicians `H1`…`H8` to `.streamlit/secrets.toml`
(parents `S01`, `S09`, `S17`, `S25` belong to `H1`; participant `i` belongs to
`H{(i-1) % 8 + 1}`).

---

**Türkçe özet:** Bu klasördeki veriler tamamen uydurmadır, gerçek bir kişiye
ait değildir. `sentetik_veri.py` uygulamanın veri yapısıyla aynı biçimde sahte
bir çalışma üretir. `analiz.py` ise bu veriden, ya da gerçek bir Firebase
dışa aktarımından, makale tablolarını (SUS, form süresi, kırmızı bayrak onayı,
hekim yanıt süresi) tek komutla üretir.
