# ChildNest — Pilot Kullanılabilirlik Çalışması

[![tests](https://github.com/zulalsarikaya024/childnest-app/actions/workflows/tests.yml/badge.svg)](https://github.com/zulalsarikaya024/childnest-app/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24908410.svg)](https://doi.org/10.5281/zenodo.24908410)

**English summary.** ChildNest is a research platform for small usability and
communication studies in remote paediatric symptom reporting. Parents record
their child's fever, symptoms and medication and see an immediate red-flag
warning for danger signs; physicians review the reports and mark them as
reviewed; researchers get usability, safety and communication metrics and CSV
exports. It stores no directly identifying data and gives no medical advice.
Add `?dil=en` to the app link for an English interface.

- **Install and run:** `pip install -r requirements.txt` then `streamlit run app.py`
  (without a Firebase key it runs in local demo mode; see *Kurulum* below).
- **Tests:** `pip install -r requirements-dev.txt` then `pytest`.
- **Synthetic demo data and reproducible analysis:** see [demo/](demo/README.md).
- **Contributing and support:** see [CONTRIBUTING.md](CONTRIBUTING.md).
- **Changes:** see [CHANGELOG.md](CHANGELOG.md).
- **Preprint:** [10.5281/zenodo.25329619](https://doi.org/10.5281/zenodo.25329619) (not peer reviewed; synthetic data only).
- **Citation:** see [CITATION.cff](CITATION.cff); software DOI [10.5281/zenodo.24908410](https://doi.org/10.5281/zenodo.24908410).
- **License:** [MIT](LICENSE).

---

Uzaktan pediatrik semptom ve ilaç kaydı için **araştırma prototipi**.
Ebeveyn-hekim iletişimini ve kullanılabilirliği değerlendiren pilot çalışma (25–30 ebeveyn, 5–10 hekim) için hazırlanmıştır.

> ⚠️ Bu platform bilimsel araştırma ve kullanılabilirlik testi amacıyla hazırlanmıştır. Tanı veya tedavi önerisi sunmaz; acil durumlarda en yakın sağlık kuruluşuna başvurunuz.

## Paneller

| Rol | Erişim | İçerik |
|---|---|---|
| Ebeveyn | Katılımcı kodu (örn. `A01`) + kişisel PIN + onam onayı | Yaş (ay/yıl), kilo; semptom ve ilaç kayıt formu; kırmızı bayrak uyarısı + "Okudum, anladım"; hekimin "incelendi" bildirimi; SUS anketi |
| Hekim | Hekim kodu (`H1`) + kendi şifresi | Yalnızca **kendisine atanmış** katılımcılar; Klinik Özet Kartı, 🆕 incelenmemiş kayıtlar, "incelendi olarak işaretle", kopyala / yazdır / .txt; SUS anketi |
| Araştırmacı | `arastirmaci_sifresi` | Kullanılabilirlik, güvenlik ve iletişim metrikleri; 3 CSV dışa aktarım |

Ad-soyad, TC kimlik no, doğum tarihi, telefon **toplanmaz**. Hekimin ebeveyne gönderebileceği mesajlar sabit ve klinik içermeyen 3 seçenekle sınırlıdır (serbest metin yok).

**Katılımcı PIN'leri:** Her ebeveyn kodunun yanında 4 haneli kişisel bir PIN ile giriş yapar. PIN'ler yalnızca Secrets'taki `[pinler]` tablosunda durur. Bu tabloda olmayan kodlarla giriş yapılamaz. 5 hatalı denemeden sonra giriş, o tarayıcı oturumu için 5 dakika kilitlenir. Hatalı denemeler telemetriye `giris_basarisiz` olarak yazılır. PIN listesi Araştırmacı panelindeki "🔐 Katılımcı PIN'leri" bölümünden üretilebilir.

**Test kodları:** `Z` ile başlayan kodlar (`Z01`, `Z99`) deneme içindir. PIN gerektirmezler, her hekim bunları görür, ancak araştırmacı panelindeki metriklere ve CSV dosyalarına **dahil edilmez** (isteğe bağlı açılabilir).

## Kişisel linkler

Katılımcılara ve hekimlere doğrudan doğru ekranı açan link verin:

- Ebeveyn: `https://<uygulama-adresi>/?rol=ebeveyn&kod=A01`
- Hekim: `https://<uygulama-adresi>/?rol=hekim&hekim=H1`

**İngilizce ekran (yalnızca makale görselleri / hakem demosu için):** Herhangi bir linke `&dil=en` ekleyin. Örnek: `?rol=hekim&hekim=H1&dil=en`. Ebeveyn ve hekim ekranları İngilizce görünür. Araştırmacı paneli Türkçe kalır. Veritabanına yazılan değerler her iki dilde de Türkçedir, bu yüzden veri karışmaz. Katılımcılara `dil=en` içermeyen linkler verin. Telemetri kayıtlarında `dil` alanı bulunur.

**Görünüm:** Renkler `.streamlit/config.toml`, logo `assets/` klasöründe. Pilot başladıktan sonra arayüzü değiştirmeyin; ilk ve son katılımcılar aynı arayüzü görmeli.

Linkler şifre içermez. Hekim şifresini, ebeveyn PIN'ini yine kendisi girer. PIN'i linke **eklemeyin**.

## Kırmızı bayrak kuralları (`app.py` başındaki sabitler)

- Ateş ≥ 39.0 °C
- 3 aydan küçük bebekte ateş ≥ 38.0 °C
- Acil belirtilerden herhangi biri: nefes darlığı, bilinç değişikliği, havale, morarma, solmayan döküntü, ense sertliği, sıvı alamama/idrar yok

Uyarı, kayıt beklenmeden alan değiştiği anda gösterilir.

## Telemetri tanımları (makale için)

`/telemetri` altında olay bazlı, anonim kayıtlar tutulur. Her kayıtta yalnızca katılımcı/hekim kodu ve rastgele bir oturum kimliği bulunur.

| Olay | Rol | Alanlar |
|---|---|---|
| `oturum_acildi` | ebeveyn / hekim | `hekim` |
| `giris_basarisiz` | ebeveyn | `deneme`: o oturumdaki hatalı PIN denemesi sırası |
| `kirmizi_bayrak_tetiklendi` | ebeveyn | `nedenler`. Uyarının kapalıdan açığa her geçişi bir tetiklenme sayılır |
| `kirmizi_bayrak_onaylandi` | ebeveyn | `onay_suresi_sn`: uyarının çıkmasından "Okudum, anladım"a kadar geçen süre |
| `kayit_tamamlandi` | ebeveyn | `sure_sn`: ilk alana dokunma → Kaydet. `sure_acilistan_sn`: form açılışı → Kaydet. Ayrıca `kirmizi_bayrak_tetiklenme`, `kayitta_kirmizi_bayrak`, `kirmizi_bayrak_onaylandi`, `semptom_sayisi`, `ilac_girildi` |
| `ozet_goruntulendi` | hekim | `hekim`, `kayit_sayisi`. Hekimin bir katılımcı özetini oturumda ilk açışı |
| `kayit_incelendi` | hekim | `hekim`, `kayit_id`, `kayit_zamani`, `gecikme_dk`: kaydın girilmesinden "incelendi"ye kadar geçen süre. Her kayıt için bir satır |
| `inceleme_goruldu` | ebeveyn | `inceleme_zamani`, `hekim`. Ebeveynin bildirimi bir oturumda ilk görüşü |
| `sus_tamamlandi` | ebeveyn / hekim | `sus_puani` (0–100) |

**SUS (System Usability Scale):** 10 madde, 1–5 Likert. Puan = Σ(tek maddeler: yanıt−1; çift maddeler: 5−yanıt) × 2,5. Uygulamadaki madde metinleri geçerli Türkçe uyarlamaya yakın bir çeviridir. Makalede atıf yaptığınız uyarlamanın metniyle karşılaştırıp gerekirse `SUS_MADDELERI` listesini güncelleyin.

Araştırmacı panelinden `childnest_telemetri.csv`, `childnest_kayitlar.csv` ve `childnest_sus.csv` dosyaları indirilebilir.

## Kurulum

```bash
pip install -r requirements.txt
streamlit run app.py
```

`.streamlit/secrets.toml` (Streamlit Cloud'da: App settings → Secrets):

```toml
arastirmaci_sifresi = "..."

database_url = "https://<proje>-default-rtdb.<bölge>.firebasedatabase.app/"
textkey = '''{ ...Firebase servis hesabı JSON... }'''   # yoksa veri yerel data/ klasörüne yazılır

[hekimler.H1]
sifre = "..."
katilimcilar = ["A01", "A02", "A03"]

[hekimler.H2]
sifre = "..."
katilimcilar = ["B01", "B02"]
# katilimcilar = ["*"]  -> tüm katılımcıları görür

[pinler]
A01 = "4821"
A02 = "1937"
# ... Araştırmacı panelindeki PIN üreticisiyle oluşturun
```

`textkey` tanımlı değilse uygulama **yerel demo modunda** çalışır (`data/childnest_yerel.json`). Streamlit Cloud'da bu dosya kalıcı değildir; pilot çalışmada mutlaka Firebase kullanın.

## Firebase güvenlik notu

Uygulama sunucu tarafında Admin SDK kullanır; tarayıcının veritabanına doğrudan erişmesi gerekmez. Realtime Database'i **kilitli modda** açın veya kuralları şöyle ayarlayın:

```json
{ "rules": { ".read": false, ".write": false } }
```

## Testler

Testler uygulamanın tamamını yerel demo modunda (Firebase olmadan) çalıştırır:

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest
```

Her değişiklikte GitHub Actions üzerinde otomatik çalışır.

## Lisans ve atıf

MIT lisansı ([LICENSE](LICENSE)). Bu yazılımı kullanırsanız lütfen [CITATION.cff](CITATION.cff) dosyasındaki bilgilerle atıf yapın.
