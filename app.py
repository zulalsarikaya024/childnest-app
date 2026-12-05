"""
ChildNest — Pilot Kullanılabilirlik Çalışması Sürümü

Bu uygulama bilimsel bir araştırma (kullanılabilirlik ve ebeveyn-hekim iletişimi
pilot çalışması) için hazırlanmıştır. Tanı veya tedavi önerisi sunmaz.

Veri modeli (kimliksiz / takma adlı):
  /katilimcilar/{kod}    -> {yas_ay, kilo, guncelleme}
  /kayitlar/{push_id}    -> semptom ve ilaç kayıtları
  /incelemeler/{kod}     -> hekimin son "incelendi" bildirimi {hekim, zaman, mesaj}
  /sus/{rol}_{kimlik}    -> System Usability Scale yanıtları ve puanı
  /telemetri/{push_id}   -> anonim kullanım olayları (süre, kırmızı bayrak, inceleme...)

Z ile başlayan katılımcı kodları (Z01, Z99...) test kodudur; analize/CSV'ye girmez.

Dil: katılımcılar her zaman Türkçe görür. Linke ?dil=en eklenirse ebeveyn ve hekim
ekranları İngilizce gösterilir (makale ekran görüntüleri / hakem demosu için).
Veritabanına yazılan değerler her iki dilde de Türkçedir.
"""

import datetime as dt
import hmac
import html
import json
import re
import secrets as rastgele
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st

ASSETS = Path(__file__).parent / "assets"
DIL = "en" if str(st.query_params.get("dil", "")).lower() == "en" else "tr"

# Ebeveyn ekranı telefonda okunaklı olsun diye ortalanmış, hekim/araştırmacı geniş düzen
_rol_onizleme = st.session_state.get("rol") or {
    "hekim": "Hekim", "arastirmaci": "Araştırmacı"}.get(str(st.query_params.get("rol", "")).lower(),
                                                        "Ebeveyn")
st.set_page_config(
    page_title="ChildNest — Pilot" if DIL == "en" else "ChildNest — Pilot Çalışma",
    page_icon="🪺",
    layout="centered" if _rol_onizleme == "Ebeveyn" else "wide",
)

# ---------------------------------------------------------------------------
# SABİTLER
# ---------------------------------------------------------------------------
TZ = ZoneInfo("Europe/Istanbul")
KOD_DESENI = re.compile(r"^[A-Z]\d{2,3}$")  # A01, B12, D105 ...
TEST_ONEKI = "Z"                             # Z01, Z99 -> test kodu, analiz dışı
ATES_ESIGI = 39.0                            # bu değer ve üzeri -> kırmızı bayrak
BEBEK_ATES_ESIGI = 38.0                      # 3 aydan küçükte bu değer ve üzeri -> kırmızı bayrak
FORM_HEDEF_SN = 120                          # "2 dakikada doldurulabilir" hedefi
PIN_DENEME_SINIRI = 5                        # bu kadar hatalı girişten sonra ...
PIN_KILIT_DK = 5                             # ... bu kadar dakika giriş kilitlenir

KRITIK_SEMPTOMLAR = [
    "Nefes darlığı / hızlı nefes",
    "Bilinç değişikliği / uyandırmakta güçlük",
    "Havale (nöbet)",
    "Dudak/cilt morarması",
    "Bastırınca solmayan döküntü",
    "Ense sertliği",
    "Sıvı alamama / 8 saattir idrar yok",
]
DIGER_SEMPTOMLAR = [
    "Öksürük", "Burun akıntısı", "Boğaz ağrısı", "Kulak ağrısı", "Kusma",
    "İshal", "İştahsızlık", "Huzursuzluk", "Döküntü (solan)", "Halsizlik",
]
DOZ_BIRIMLERI = ["ml", "mg", "damla", "tablet", "ölçek"]

# Hekimin ebeveyne gösterebileceği sabit, klinik içermeyen mesajlar (serbest metin yok)
INCELEME_MESAJLARI = [
    "(mesaj yok)",
    "Kayıtlarınız için teşekkürler.",
    "Muayenede birlikte değerlendireceğiz.",
    "Kayıt tutmaya devam etmeniz faydalı olur.",
]

# System Usability Scale (Brooke, 1996). Makalede yayımlanmış geçerli Türkçe uyarlamanın
# madde metinlerini kullanın; buradaki ifadeler ona yakın bir çeviridir.
SUS_MADDELERI = [
    "Bu uygulamayı sık sık kullanmak isterim.",
    "Uygulamayı gereksiz yere karmaşık buldum.",
    "Uygulamanın kullanımı kolaydı.",
    "Bu uygulamayı kullanabilmek için teknik birinin desteğine ihtiyaç duyarım.",
    "Uygulamadaki işlevlerin iyi bir şekilde bir araya getirildiğini düşünüyorum.",
    "Uygulamada çok fazla tutarsızlık olduğunu düşünüyorum.",
    "Çoğu kişinin bu uygulamayı çok çabuk öğreneceğini düşünüyorum.",
    "Uygulamayı kullanmayı çok zahmetli buldum.",
    "Uygulamayı kullanırken kendime çok güvendim.",
    "Bu uygulamayı kullanmadan önce birçok şey öğrenmem gerekti.",
]

UYARI_METNI = (
    "Bu platform **bilimsel araştırma ve kullanılabilirlik testi** amacıyla hazırlanmıştır. "
    "**Tanı veya tedavi önerisi sunmaz;** acil durumlarda en yakın sağlık kuruluşuna "
    "başvurunuz (☎️ **112**)."
)

# ---------------------------------------------------------------------------
# İNGİLİZCE EKRAN METİNLERİ (yalnızca ?dil=en ile; anahtarlar Türkçe metnin aynısıdır)
# ---------------------------------------------------------------------------
EN = {
    UYARI_METNI: (
        "This platform was developed for **scientific research and usability testing**. "
        "**It does not provide diagnosis or treatment advice;** in an emergency, contact the "
        "nearest healthcare facility (☎️ **112**)."
    ),
    # semptomlar
    "Nefes darlığı / hızlı nefes": "Shortness of breath / rapid breathing",
    "Bilinç değişikliği / uyandırmakta güçlük": "Altered consciousness / hard to wake",
    "Havale (nöbet)": "Seizure",
    "Dudak/cilt morarması": "Bluish lips or skin",
    "Bastırınca solmayan döküntü": "Non-blanching rash",
    "Ense sertliği": "Neck stiffness",
    "Sıvı alamama / 8 saattir idrar yok": "Unable to drink / no urine for 8 h",
    "Öksürük": "Cough", "Burun akıntısı": "Runny nose", "Boğaz ağrısı": "Sore throat",
    "Kulak ağrısı": "Earache", "Kusma": "Vomiting", "İshal": "Diarrhoea",
    "İştahsızlık": "Loss of appetite", "Huzursuzluk": "Irritability",
    "Döküntü (solan)": "Rash (blanching)", "Halsizlik": "Fatigue",
    # birimler
    "damla": "drops", "ölçek": "measure",
    # hekim mesajları
    "(mesaj yok)": "(no message)",
    "Kayıtlarınız için teşekkürler.": "Thank you for your entries.",
    "Muayenede birlikte değerlendireceğiz.": "We will review this together at the visit.",
    "Kayıt tutmaya devam etmeniz faydalı olur.": "Please keep recording.",
    # SUS (Brooke, 1996 özgün maddeler)
    SUS_MADDELERI[0]: "I think that I would like to use this system frequently.",
    SUS_MADDELERI[1]: "I found the system unnecessarily complex.",
    SUS_MADDELERI[2]: "I thought the system was easy to use.",
    SUS_MADDELERI[3]: "I think that I would need the support of a technical person to be able to use this system.",
    SUS_MADDELERI[4]: "I found the various functions in this system were well integrated.",
    SUS_MADDELERI[5]: "I thought there was too much inconsistency in this system.",
    SUS_MADDELERI[6]: "I would imagine that most people would learn to use this system very quickly.",
    SUS_MADDELERI[7]: "I found the system very cumbersome to use.",
    SUS_MADDELERI[8]: "I felt very confident using the system.",
    SUS_MADDELERI[9]: "I needed to learn a lot of things before I could get going with this system.",
    # roller / genel
    "Ebeveyn": "Parent", "Hekim": "Physician", "Araştırmacı": "Researcher",
    "Rolünüzü seçin:": "Select your role:",
    "Pilot çalışma": "Pilot study",
    "Çıkış": "Sign out",
    "Giriş": "Sign in",
    "Kaydet": "Save",
    # yaş
    "{n} ay": "{n} mo",
    "{y} yaş {a} ay": "{y} y {a} mo",
    "{y} yaş": "{y} y",
    # kırmızı bayrak
    "Ateş {a} °C (≥ {e})": "Temperature {a} °C (≥ {e})",
    "3 aydan küçük bebekte ateş {a} °C (≥ {e})": "Infant under 3 months with temperature {a} °C (≥ {e})",
    "🚨 Acil Tıbbi Değerlendirme Gerekebilir": "🚨 Urgent Medical Assessment May Be Needed",
    "**Lütfen beklemeden en yakın sağlık kuruluşuna başvurun veya 112'yi arayın.** "
    "Bu platform hekiminize anlık bildirim göndermez.":
        "**Please go to the nearest healthcare facility without delay or call 112.** "
        "This platform does not notify your physician in real time.",
    "✓ Okudum, anladım": "✓ I have read and understood",
    "✓ Uyarıyı okuduğunuzu belirttiniz.": "✓ You confirmed that you read the warning.",
    # SUS anketi
    "📝 Kısa değerlendirme anketi (10 soru, ~2 dk)": "📝 Short evaluation survey (10 questions, ~2 min)",
    " — ✅ tamamlandı": " — ✅ completed",
    "Teşekkürler! Anketi {t} tarihinde tamamladınız.": "Thank you! You completed the survey on {t}.",
    "Her ifade için: 1 = Kesinlikle katılmıyorum · 5 = Kesinlikle katılıyorum":
        "For each statement: 1 = Strongly disagree · 5 = Strongly agree",
    "Anketi gönder": "Submit survey",
    "Lütfen tüm soruları yanıtlayın.": "Please answer all questions.",
    # ebeveyn girişi
    "🏠 Semptom ve İlaç Kayıt Formu": "🏠 Symptom & Medication Log",
    "Çok sayıda hatalı deneme. Lütfen {kalan} dakika sonra tekrar deneyin.":
        "Too many failed attempts. Please try again in {kalan} minutes.",
    "Katılımcı Kodu": "Participant code",
    "Örn: A01": "e.g. A01",
    "Araştırma ekibinin size verdiği kod.": "The code given to you by the research team.",
    "Kodunuzla birlikte size verilen kişisel şifre.": "The personal PIN given to you with your code.",
    "Bilgilendirilmiş onam formunu okudum ve imzaladım.": "I have read and signed the informed consent form.",
    "Kod biçimi geçersiz. Örnek: A01": "Invalid code format. Example: A01",
    "Devam etmek için onam kutusunu işaretleyin.": "Please tick the consent box to continue.",
    "Katılımcı listesi henüz tanımlanmadı. Lütfen araştırma ekibiyle iletişime geçin.":
        "The participant list has not been set up yet. Please contact the research team.",
    "Katılımcı kodu veya PIN hatalı.": "Incorrect participant code or PIN.",
    # ebeveyn paneli
    "Katılımcı": "Participant", "Çocuğun yaşı": "Child's age", "Kilo": "Weight",
    "🩺 Hekiminiz kayıtlarınızı **{t}** tarihinde inceledi. ✓":
        "🩺 Your physician reviewed your entries on **{t}**. ✓",
    "Bu tarihten sonraki kayıtlarınız henüz incelenmedi.": "Entries after this date have not been reviewed yet.",
    "👶 Çocuk Bilgisi (yaş ve kilo)": "👶 Child information (age and weight)",
    "Birim": "Unit", "Ay": "Months", "Yıl": "Years",
    "Kilo (kg)": "Weight (kg)",
    "Yaş 18 yıldan büyük olamaz.": "Age cannot be over 18 years.",
    "📋 Önceki kayıtlarım ({n})": "📋 My previous entries ({n})",
    # kayıt formu
    "📝 Yeni Kayıt": "📝 New entry",
    "Yaklaşık 1–2 dakika sürer. Yalnızca bildiğiniz alanları doldurun.":
        "Takes about 1–2 minutes. Fill in only what you know.",
    "**1. Ateş**": "**1. Temperature**",
    "Ateş (°C) — ölçmediyseniz boş bırakın": "Temperature (°C) — leave blank if not measured",
    "**2. Belirtiler**": "**2. Symptoms**",
    "⚠️ Acil belirtiler": "⚠️ Urgent symptoms",
    "Diğer belirtiler": "Other symptoms",
    "**3. Verilen ilaç** (varsa)": "**3. Medication given** (if any)",
    "İlaç verdim": "I gave medication",
    "İlaç adı": "Medication name",
    "Örn: Parasetamol şurup": "e.g. Paracetamol syrup",
    "Doz": "Dose", "Saat": "Time",
    "**4. Kısa not** (isteğe bağlı)": "**4. Short note** (optional)",
    "Lütfen isim, telefon gibi kişisel bilgi yazmayınız.":
        "Please do not write personal information such as names or phone numbers.",
    "💾 Kaydet": "💾 Save",
    "Boş kayıt gönderilemez.": "An empty entry cannot be submitted.",
    "İlaç adı ve dozu gerekli.": "Medication name and dose are required.",
    "✅ Kaydınız alındı. Hekiminiz muayene öncesinde inceleyebilecek.":
        "✅ Your entry was saved. Your physician can review it before the visit.",
    "Kayıttaki acil belirtiler nedeniyle lütfen bir sağlık kuruluşuna başvurun.":
        "Because of the urgent symptoms in this entry, please contact a healthcare facility.",
    # kayıt satırı / özet
    "Ateş {a} °C": "Temp {a} °C",
    "Belirti": "Symptoms", "İlaç": "Medication", "Not": "Note",
    "🚨 KIRMIZI BAYRAK": "🚨 RED FLAG",
    "CHILDNEST KLİNİK ÖZET — Katılımcı {kod}": "CHILDNEST CLINICAL SUMMARY — Participant {kod}",
    "Oluşturulma": "Generated", "Yaş": "Age",
    "Kayıt sayısı": "Entries", "Dönem": "Period",
    "En yüksek ateş": "Highest temperature", "ölçüm yok": "no measurement",
    "Kırmızı bayraklı kayıt": "Entries with red flag",
    "KRONOLOJİK KAYITLAR (eskiden yeniye):": "CHRONOLOGICAL ENTRIES (oldest first):",
    "Not: Ebeveyn bildirimidir; araştırma amaçlıdır, tanı/tedavi içermez.":
        "Note: Parent-reported; for research only; contains no diagnosis or treatment.",
    "🖨️ Yazdır": "🖨️ Print",
    # hekim paneli
    "👩‍⚕️ Hekim Görünüm Paneli": "👩‍⚕️ Physician Dashboard",
    "Bu panel kapalı: secrets içinde `[hekimler]` tanımlı değil.":
        "This panel is closed: `[hekimler]` is not defined in secrets.",
    "Hekim kodu": "Physician code", "Örn: H1": "e.g. H1", "Şifre": "Password",
    "Hekim kodu veya şifre hatalı.": "Incorrect physician code or password.",
    "Giriş: **{hk}** · ": "Signed in: **{hk}** · ",
    "tüm katılımcılar": "all participants",
    "{n} atanmış katılımcı": "{n} assigned participants",
    "Size atanmış katılımcıların henüz kaydı yok.": "Your assigned participants have no entries yet.",
    "  🆕 {n} yeni": "  🆕 {n} new",
    "son": "last",
    "🗂️ Klinik Özet Kartı — {kod}": "🗂️ Clinical Summary Card — {kod}",
    "Kayıt": "Entries", "Kırmızı bayrak": "Red flags",
    "🚨 Son kayıtta kırmızı bayrak: ": "🚨 Red flag in latest entry: ",
    "**Kronolojik kayıtlar (eskiden yeniye)**": "**Chronological entries (oldest first)**",
    "**✓ İnceleme bildirimi** — ebeveyn, kayıtlarının incelendiğini görür":
        "**✓ Review notice** — the parent sees that their entries were reviewed",
    "Son inceleme: {t} ({hk})": "Last review: {t} ({hk})",
    "Tüm kayıtlar incelendi.": "All entries reviewed.",
    "Ebeveyne gösterilecek kısa mesaj (isteğe bağlı)": "Short message shown to the parent (optional)",
    "✓ {n} yeni kaydı incelendi olarak işaretle": "✓ Mark {n} new entries as reviewed",
    "**📋 Özet metni** — sağ üstteki kopyala simgesiyle tek tıkla kopyalayın:":
        "**📋 Summary text** — copy with one click using the icon at the top right:",
    "⬇️ .txt indir": "⬇️ Download .txt",
}


def t(metin: str, dil: str | None = None, **degerler) -> str:
    """Ekran metni: ?dil=en ise İngilizcesi, değilse Türkçesi; {yer tutucular} doldurulur."""
    if (dil or DIL) == "en":
        metin = EN.get(metin, metin)
    return metin.format(**degerler) if degerler else metin


def simdi() -> dt.datetime:
    return dt.datetime.now(TZ)


def zaman_cevir(deger) -> pd.Timestamp:
    return pd.Timestamp(deger).tz_convert(TZ)


def test_kodu_mu(kod) -> bool:
    return str(kod or "").upper().startswith(TEST_ONEKI)


# ---------------------------------------------------------------------------
# GÖRÜNÜM: logo + telefonda okunaklı küçük düzen ayarları (renkler .streamlit/config.toml)
# ---------------------------------------------------------------------------
st.logo(str(ASSETS / "logo.svg"), icon_image=str(ASSETS / "icon.svg"), size="large")
st.html("""
<style>
  .block-container { padding-top: 2.2rem; }
  h1 { letter-spacing: -0.01em; }
  div[data-testid="stMetricValue"] { font-size: 1.5rem; }
  @media (max-width: 640px) {
    .block-container { padding-left: 1rem; padding-right: 1rem; padding-top: 1.2rem; }
    h1 { font-size: 1.55rem !important; }
    h2, h3 { font-size: 1.2rem !important; }
    div[data-testid="stMetricValue"] { font-size: 1.2rem; }
  }
</style>
""")


# ---------------------------------------------------------------------------
# VERİ DEPOSU: Firebase varsa onu, yoksa yerel JSON dosyasını kullanır
# ---------------------------------------------------------------------------
def _secret(anahtar, varsayilan=None):
    try:
        return st.secrets[anahtar]
    except Exception:
        return varsayilan


class FirebaseDepo:
    ad = "Firebase"

    def __init__(self, anahtar: dict, url: str):
        import firebase_admin
        from firebase_admin import credentials, db

        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(anahtar), {"databaseURL": url})
        self._db = db

    def ekle(self, yol, veri):
        self._db.reference(yol).push(veri)

    def yaz(self, yol, veri):
        self._db.reference(yol).set(veri)

    def oku(self, yol):
        return self._db.reference(yol).get() or {}


class YerelDepo:
    """Firebase anahtarı yoksa (yerel deneme / demo) veriyi data/ klasörüne yazar."""

    ad = "Yerel dosya (demo)"

    def __init__(self, dosya="data/childnest_yerel.json"):
        self.dosya = Path(dosya)
        self.dosya.parent.mkdir(exist_ok=True)

    def _yukle(self):
        return json.loads(self.dosya.read_text("utf-8")) if self.dosya.exists() else {}

    def _kaydet(self, veri):
        self.dosya.write_text(json.dumps(veri, ensure_ascii=False, indent=1), "utf-8")

    def _dugum(self, kok, yol, olustur=False):
        dugum = kok
        for parca in [p for p in yol.split("/") if p]:
            if parca not in dugum:
                if not olustur:
                    return None
                dugum[parca] = {}
            dugum = dugum[parca]
        return dugum

    def ekle(self, yol, veri):
        kok = self._yukle()
        self._dugum(kok, yol, olustur=True)[uuid.uuid4().hex] = veri
        self._kaydet(kok)

    def yaz(self, yol, veri):
        kok = self._yukle()
        *ust, son = [p for p in yol.split("/") if p]
        self._dugum(kok, "/".join(ust), olustur=True)[son] = veri
        self._kaydet(kok)

    def oku(self, yol):
        return self._dugum(self._yukle(), yol) or {}


class AnahtarHatasi(Exception):
    pass


def firebase_anahtari_coz(ham) -> dict:
    """Secrets'taki textkey'i sözlüğe çevirir; kopyala-yapıştırda sık görülen bozulmaları onarır.
    Hata mesajları anahtarın içeriğini ASLA göstermez, yalnızca konum/ipucu verir."""
    if hasattr(ham, "keys"):                      # [textkey] tablo olarak girilmişse
        return {k: ham[k] for k in ham.keys()}
    metin = str(ham).strip()
    if "BURAYA" in metin:
        raise AnahtarHatasi("textkey içinde hâlâ 'BURAYA-...' yer tutucusu duruyor; "
                            "JSON dosyasının içeriğini yapıştırın.")
    # Akıllı tırnaklar (“ ” ‘ ’) ve görünmez boşluklar -> düz karakter
    metin = (metin.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
             .replace(" ", " ").replace("﻿", ""))
    if not metin.startswith("{"):
        raise AnahtarHatasi("textkey '{' ile başlamalı. JSON dosyasının tamamını kopyalayın.")
    if not metin.endswith("}"):
        raise AnahtarHatasi("textkey '}' ile bitmeli. JSON eksik kopyalanmış olabilir.")
    try:
        # strict=False: \"\"\" kullanıldığında private_key içindeki gerçek satır sonlarını kabul eder
        veri = json.loads(metin, strict=False)
    except json.JSONDecodeError as e:
        raise AnahtarHatasi(f"textkey geçerli JSON değil (satır {e.lineno}, sütun {e.colno}: "
                            f"{e.msg}). Dosyayı yeniden kopyalayıp yapıştırın.") from None
    eksik = [k for k in ("type", "project_id", "private_key", "client_email") if k not in veri]
    if eksik:
        raise AnahtarHatasi(f"Anahtarda eksik alan(lar): {', '.join(eksik)}. "
                            "Firebase'den indirilen hizmet hesabı dosyasını kullanın.")
    return veri


@st.cache_resource
def depo_al():
    key = _secret("textkey")
    if key:
        url = _secret("database_url", "https://childnest-e3bab-default-rtdb.firebaseio.com/")
        return FirebaseDepo(firebase_anahtari_coz(key), url)
    return YerelDepo()


try:
    depo = depo_al()
except AnahtarHatasi as e:
    st.error(f"🔑 **Firebase anahtarı okunamadı.** {e}\n\n"
             "Düzeltmek için: Manage app → Settings → Secrets → `textkey` alanı.")
    st.stop()
except Exception as e:
    st.error(f"🔑 **Firebase bağlantısı kurulamadı** ({type(e).__name__}). "
             "Secrets'taki `textkey` ve `database_url` değerlerini kontrol edin.")
    st.stop()


# ---------------------------------------------------------------------------
# TELEMETRİ (anonim: yalnızca katılımcı/hekim kodu + oturum kimliği + olay)
# ---------------------------------------------------------------------------
if "oturum_id" not in st.session_state:
    st.session_state.oturum_id = uuid.uuid4().hex[:12]


def telemetri(olay: str, rol: str, katilimci: str | None = None, **ek):
    depo.ekle("/telemetri", {
        "oturum_id": st.session_state.oturum_id,
        "rol": rol,
        "katilimci": katilimci or "",
        "olay": olay,
        "zaman": simdi().isoformat(timespec="seconds"),
        **ek,
    })


# ---------------------------------------------------------------------------
# YARDIMCILAR
# ---------------------------------------------------------------------------
def yas_metni(yas_ay) -> str:
    if yas_ay is None:
        return "—"
    yas_ay = int(yas_ay)
    if yas_ay < 24:
        return t("{n} ay", n=yas_ay)
    yil, ay = divmod(yas_ay, 12)
    return t("{y} yaş {a} ay", y=yil, a=ay) if ay else t("{y} yaş", y=yil)


def kirmizi_bayrak_nedenleri(ates, semptomlar, yas_ay, dil: str = "tr") -> list[str]:
    """Varsayılan Türkçe (veritabanına bu yazılır); ekranda göstermek için dil=DIL verin."""
    nedenler = []
    if ates is not None and ates >= ATES_ESIGI:
        nedenler.append(t("Ateş {a} °C (≥ {e})", dil, a=f"{ates:.1f}", e=f"{ATES_ESIGI:.1f}"))
    if ates is not None and yas_ay is not None and yas_ay < 3 and ates >= BEBEK_ATES_ESIGI:
        nedenler.append(t("3 aydan küçük bebekte ateş {a} °C (≥ {e})", dil,
                          a=f"{ates:.1f}", e=f"{BEBEK_ATES_ESIGI:.1f}"))
    semptomlar = semptomlar if isinstance(semptomlar, list) else []  # NaN / eksik alan
    nedenler += [t(s, dil) for s in semptomlar if s in KRITIK_SEMPTOMLAR]
    return nedenler


def kirmizi_bayrak_kutusu(nedenler):
    st.error(
        "## " + t("🚨 Acil Tıbbi Değerlendirme Gerekebilir") + "\n"
        + "\n".join(f"- {n}" for n in nedenler) + "\n\n"
        + t("**Lütfen beklemeden en yakın sağlık kuruluşuna başvurun veya 112'yi arayın.** "
            "Bu platform hekiminize anlık bildirim göndermez.")
    )


def kayitlari_getir(katilimci=None) -> pd.DataFrame:
    veri = depo.oku("/kayitlar")
    if not veri:
        return pd.DataFrame()
    df = pd.DataFrame([{**v, "id": k} for k, v in veri.items()])
    if katilimci:
        df = df[df["katilimci"] == katilimci]
        if df.empty:
            return df
    df["zaman_dt"] = pd.to_datetime(df["zaman"], utc=True).dt.tz_convert(TZ)
    return df.sort_values("zaman_dt").reset_index(drop=True)


def sus_puani(cevaplar: list[int]) -> float:
    """Tek maddeler: (yanıt-1), çift maddeler: (5-yanıt); toplam x 2.5 -> 0-100."""
    return sum((c - 1) if i % 2 == 0 else (5 - c) for i, c in enumerate(cevaplar)) * 2.5


def sus_anketi(rol: str, kimlik: str, katilimci: str | None = None, **ek):
    yol = f"/sus/{rol}_{kimlik}"
    mevcut = depo.oku(yol)
    baslik = t("📝 Kısa değerlendirme anketi (10 soru, ~2 dk)")
    with st.expander(baslik + (t(" — ✅ tamamlandı") if mevcut else ""), expanded=False):
        if mevcut:
            st.success(t("Teşekkürler! Anketi {t} tarihinde tamamladınız.",
                         t=f"{zaman_cevir(mevcut['zaman']):%d.%m.%Y}"))
            return
        st.caption(t("Her ifade için: 1 = Kesinlikle katılmıyorum · 5 = Kesinlikle katılıyorum"))
        with st.form(f"sus_{rol}"):
            cevaplar = [
                st.radio(f"{i}. {t(madde)}", [1, 2, 3, 4, 5], index=None, horizontal=True,
                         key=f"sus_{rol}_{i}")
                for i, madde in enumerate(SUS_MADDELERI, 1)
            ]
            if st.form_submit_button(t("Anketi gönder"), type="primary"):
                if None in cevaplar:
                    st.error(t("Lütfen tüm soruları yanıtlayın."))
                else:
                    puan = sus_puani(cevaplar)
                    depo.yaz(yol, {"rol": rol, "kimlik": kimlik, "cevaplar": cevaplar,
                                   "puan": puan, "zaman": simdi().isoformat(timespec="seconds"),
                                   "dil": DIL})
                    telemetri("sus_tamamlandi", rol, katilimci, sus_puani=puan, **ek)
                    st.rerun()


# ---------------------------------------------------------------------------
# GİRİŞ EKRANI ORTAK ÖĞELER
# ---------------------------------------------------------------------------
st.warning(t(UYARI_METNI), icon="⚠️")

ROLLER = ["Ebeveyn", "Hekim", "Araştırmacı"]
_url_rol = {"ebeveyn": 0, "hekim": 1, "arastirmaci": 2}.get(
    str(st.query_params.get("rol", "")).lower(), 0)
st.sidebar.caption(t("Pilot çalışma"))
rol = st.sidebar.radio(t("Rolünüzü seçin:"), ROLLER, index=_url_rol, format_func=t, key="rol")
st.sidebar.caption(f"Veri deposu: {depo.ad}")


def oturumu_kapat():
    for k in list(st.session_state.keys()):
        if k not in ("oturum_id", "rol"):
            del st.session_state[k]
    st.rerun()


def sifre_kontrol(secret_adi: str, etiket: str) -> bool:
    """Araştırmacı paneli için basit erişim şifresi (st.secrets içinde)."""
    beklenen = _secret(secret_adi)
    if not beklenen:
        st.error(f"Bu panel kapalı: `{secret_adi}` secrets içinde tanımlı değil.")
        return False
    durum = f"giris_{secret_adi}"
    if st.session_state.get(durum):
        return True
    girilen = st.text_input(f"{etiket} erişim şifresi", type="password")
    if girilen:
        if hmac.compare_digest(girilen.encode(), str(beklenen).encode()):
            st.session_state[durum] = True
            st.rerun()
        st.error("Şifre hatalı.")
    return False


# ===========================================================================
# 🏠 EBEVEYN PANELİ
# ===========================================================================
def katilimci_pinleri() -> dict | None:
    """secrets: [pinler] A01 = "4821" ...  Tanımlı değilse None (yalnızca test kodları girebilir)."""
    try:
        return {str(k).upper(): str(v) for k, v in dict(st.secrets["pinler"]).items()}
    except Exception:
        return None


def katilimci_girisi():
    ss = st.session_state
    kilit = ss.get("pin_kilit_bitis")
    if kilit and simdi() < kilit:
        kalan = int((kilit - simdi()).total_seconds() // 60) + 1
        st.error(t("Çok sayıda hatalı deneme. Lütfen {kalan} dakika sonra tekrar deneyin.",
                   kalan=kalan))
        return

    with st.form("katilimci_giris"):
        kod = st.text_input(t("Katılımcı Kodu"), value=st.query_params.get("kod", ""),
                            placeholder=t("Örn: A01"),
                            help=t("Araştırma ekibinin size verdiği kod.")).strip().upper()
        pin = st.text_input("PIN", type="password", max_chars=8,
                            help=t("Kodunuzla birlikte size verilen kişisel şifre.")).strip()
        onam = st.checkbox(t("Bilgilendirilmiş onam formunu okudum ve imzaladım."))
        if not st.form_submit_button(t("Giriş"), type="primary"):
            return

    if not KOD_DESENI.match(kod):
        st.error(t("Kod biçimi geçersiz. Örnek: A01"))
        return
    if not onam:
        st.error(t("Devam etmek için onam kutusunu işaretleyin."))
        return

    if not test_kodu_mu(kod):  # Z.. test kodları PIN gerektirmez (analiz dışı)
        pinler = katilimci_pinleri()
        if pinler is None:
            st.error(t("Katılımcı listesi henüz tanımlanmadı. Lütfen araştırma ekibiyle iletişime geçin."))
            return
        beklenen = pinler.get(kod, "")
        if not (beklenen and hmac.compare_digest(pin.encode(), beklenen.encode())):
            ss.pin_hata = ss.get("pin_hata", 0) + 1
            telemetri("giris_basarisiz", "ebeveyn", kod, deneme=ss.pin_hata)
            if ss.pin_hata >= PIN_DENEME_SINIRI:
                ss.pin_kilit_bitis = simdi() + dt.timedelta(minutes=PIN_KILIT_DK)
                ss.pin_hata = 0
            st.error(t("Katılımcı kodu veya PIN hatalı."))
            return

    ss.pin_hata = 0
    ss.katilimci = kod
    telemetri("oturum_acildi", "ebeveyn", kod)
    st.rerun()


def ebeveyn_paneli():
    st.title(t("🏠 Semptom ve İlaç Kayıt Formu"))
    ss = st.session_state

    # --- 1) Katılımcı girişi (kimlik bilgisi yok: kod + kişisel PIN) ---
    if not ss.get("katilimci"):
        katilimci_girisi()
        return

    kod = ss.katilimci
    profil = depo.oku(f"/katilimcilar/{kod}")

    c1, c2 = st.columns([4, 1], vertical_alignment="center")
    c1.info(f"{t('Katılımcı')}: **{kod}**{' (TEST)' if test_kodu_mu(kod) else ''} · "
            f"{t('Çocuğun yaşı')}: **{yas_metni(profil.get('yas_ay'))}** · "
            f"{t('Kilo')}: **{profil.get('kilo', '—')} kg**")
    if c2.button(t("Çıkış"), width="stretch"):
        oturumu_kapat()

    # --- Hekim inceleme bildirimi (iletişimin ebeveyne dönen tarafı) ---
    gecmis = kayitlari_getir(kod)
    inceleme = depo.oku(f"/incelemeler/{kod}")
    if inceleme:
        an = zaman_cevir(inceleme["zaman"])
        mesaj = t("🩺 Hekiminiz kayıtlarınızı **{t}** tarihinde inceledi. ✓",
                  t=f"{an:%d.%m.%Y %H:%M}")
        if inceleme.get("mesaj"):
            mesaj += f"\n\n💬 “{t(inceleme['mesaj'])}”"
        st.success(mesaj)
        if not gecmis.empty and gecmis["zaman_dt"].max() > an:
            st.caption(t("Bu tarihten sonraki kayıtlarınız henüz incelenmedi."))
        gorulen = ss.setdefault("gorulen_incelemeler", set())
        if inceleme["zaman"] not in gorulen:
            gorulen.add(inceleme["zaman"])
            telemetri("inceleme_goruldu", "ebeveyn", kod, inceleme_zamani=inceleme["zaman"],
                      hekim=inceleme.get("hekim", ""))

    # --- 2) Çocuk bilgisi: yalnızca yaş (ay/yıl) ve kilo ---
    with st.expander(t("👶 Çocuk Bilgisi (yaş ve kilo)"), expanded=not profil):
        with st.form("profil"):
            a, b, c = st.columns(3)
            yas_deger = a.number_input(t("Çocuğun yaşı"), min_value=0, max_value=216, step=1,
                                       value=int(profil.get("yas_ay", 12)))
            yas_birim = b.radio(t("Birim"), ["Ay", "Yıl"], horizontal=True, format_func=t)
            kilo = c.number_input(t("Kilo (kg)"), min_value=1.0, max_value=120.0, step=0.1,
                                  value=float(profil.get("kilo", 10.0)))
            if st.form_submit_button(t("Kaydet")):
                yas_ay = yas_deger if yas_birim == "Ay" else yas_deger * 12
                if yas_ay > 216:
                    st.error(t("Yaş 18 yıldan büyük olamaz."))
                else:
                    depo.yaz(f"/katilimcilar/{kod}", {
                        "yas_ay": int(yas_ay), "kilo": round(kilo, 1),
                        "guncelleme": simdi().isoformat(timespec="seconds"),
                    })
                    st.rerun()
    if not profil:
        st.stop()

    kayit_formu(kod, profil)

    if not gecmis.empty:
        with st.expander(t("📋 Önceki kayıtlarım ({n})", n=len(gecmis))):
            for _, r in gecmis.iloc[::-1].head(10).iterrows():
                st.markdown(f"- {kayit_satiri(r)}")
        sus_anketi("ebeveyn", kod, katilimci=kod)


def _ilk_etkilesim():
    """Herhangi bir form alanına ilk dokunulduğu an (tamamlama süresinin başlangıcı)."""
    if st.session_state.get("form_ilk_etkilesim") is None:
        st.session_state.form_ilk_etkilesim = simdi()


def _formu_sifirla():
    ss = st.session_state
    ss.form_no = ss.get("form_no", -1) + 1   # yeni widget anahtarları -> boş form
    ss.form_acilis = simdi()                 # form ekrana geldiği an
    ss.form_ilk_etkilesim = None
    ss.form_bayrak_sayisi = 0                # bu form doldurulurken kaç kez tetiklendi
    ss.onceki_bayrak = False
    ss.bayrak_zamani = None
    ss.bayrak_onaylandi = False


def kayit_formu(kod, profil):
    ss = st.session_state
    if "form_no" not in ss:
        _formu_sifirla()
    n = ss.form_no

    st.subheader(t("📝 Yeni Kayıt"))
    st.caption(t("Yaklaşık 1–2 dakika sürer. Yalnızca bildiğiniz alanları doldurun."))

    with st.container(border=True):
        st.markdown(t("**1. Ateş**"))
        ates = st.number_input(t("Ateş (°C) — ölçmediyseniz boş bırakın"), min_value=34.0,
                               max_value=43.0, step=0.1, value=None, format="%.1f",
                               key=f"ates_{n}", on_change=_ilk_etkilesim)

        st.markdown(t("**2. Belirtiler**"))
        kritik = st.pills(t("⚠️ Acil belirtiler"), KRITIK_SEMPTOMLAR, selection_mode="multi",
                          format_func=t, key=f"kritik_{n}", on_change=_ilk_etkilesim)
        diger = st.pills(t("Diğer belirtiler"), DIGER_SEMPTOMLAR, selection_mode="multi",
                         format_func=t, key=f"diger_{n}", on_change=_ilk_etkilesim)
        semptomlar = list(kritik or []) + list(diger or [])

        # Kırmızı bayrak: kayıt beklenmeden, alan değiştiği anda gösterilir
        nedenler = kirmizi_bayrak_nedenleri(ates, semptomlar, profil.get("yas_ay"))
        if nedenler:
            if not ss.onceki_bayrak:  # yeni tetiklenme (kapalı -> açık geçişi)
                ss.form_bayrak_sayisi += 1
                ss.bayrak_zamani = simdi()
                ss.bayrak_onaylandi = False
                telemetri("kirmizi_bayrak_tetiklendi", "ebeveyn", kod, nedenler=nedenler)
            ss.onceki_bayrak = True
            kirmizi_bayrak_kutusu(
                kirmizi_bayrak_nedenleri(ates, semptomlar, profil.get("yas_ay"), dil=DIL))
            if ss.bayrak_onaylandi:
                st.caption(t("✓ Uyarıyı okuduğunuzu belirttiniz."))
            elif st.button(t("✓ Okudum, anladım"), key=f"bayrak_onay_{n}_{ss.form_bayrak_sayisi}"):
                ss.bayrak_onaylandi = True
                telemetri("kirmizi_bayrak_onaylandi", "ebeveyn", kod,
                          onay_suresi_sn=round((simdi() - ss.bayrak_zamani).total_seconds(), 1))
                st.rerun()
        else:
            ss.onceki_bayrak = False

        st.markdown(t("**3. Verilen ilaç** (varsa)"))
        ilac_verildi = st.toggle(t("İlaç verdim"), key=f"ilac_var_{n}", on_change=_ilk_etkilesim)
        ilac = None
        if ilac_verildi:
            a, b, c, d = st.columns([3, 1.2, 1.2, 1.5])
            ilac_ad = a.text_input(t("İlaç adı"), key=f"ilac_ad_{n}", on_change=_ilk_etkilesim,
                                   placeholder=t("Örn: Parasetamol şurup"))
            doz = b.number_input(t("Doz"), min_value=0.0, step=0.5, value=None,
                                 key=f"doz_{n}", on_change=_ilk_etkilesim)
            birim = c.selectbox(t("Birim"), DOZ_BIRIMLERI, format_func=t, key=f"birim_{n}")
            ss.setdefault(f"saat_{n}", simdi().replace(second=0, microsecond=0).time())
            saat = d.time_input(t("Saat"), key=f"saat_{n}", step=300)
            ilac = {"ad": ilac_ad.strip(), "doz": doz, "birim": birim,
                    "saat": saat.strftime("%H:%M")}

        st.markdown(t("**4. Kısa not** (isteğe bağlı)"))
        notlar = st.text_area("Not", max_chars=280, key=f"not_{n}", on_change=_ilk_etkilesim,
                              label_visibility="collapsed",
                              placeholder=t("Lütfen isim, telefon gibi kişisel bilgi yazmayınız."))

        if st.button(t("💾 Kaydet"), type="primary", width="stretch"):
            hatalar = []
            if ates is None and not semptomlar and not ilac_verildi and not notlar.strip():
                hatalar.append(t("Boş kayıt gönderilemez."))
            if ilac_verildi and (not ilac["ad"] or ilac["doz"] is None):
                hatalar.append(t("İlaç adı ve dozu gerekli."))
            for h in hatalar:
                st.error(h)
            if not hatalar:
                bitis = simdi()
                baslangic = ss.form_ilk_etkilesim or ss.form_acilis
                sure = round((bitis - baslangic).total_seconds(), 1)
                depo.ekle("/kayitlar", {
                    "katilimci": kod,
                    "zaman": bitis.isoformat(timespec="seconds"),
                    "yas_ay": profil.get("yas_ay"),
                    "kilo": profil.get("kilo"),
                    "ates": ates,
                    "semptomlar": semptomlar,
                    "ilac": ilac,
                    "notlar": notlar.strip(),
                    "kirmizi_bayrak": bool(nedenler),
                    "bayrak_nedenleri": nedenler,
                    "bayrak_onaylandi": ss.bayrak_onaylandi if nedenler else None,
                })
                telemetri(
                    "kayit_tamamlandi", "ebeveyn", kod,
                    sure_sn=sure,                                  # ilk etkileşim -> kayıt
                    sure_acilistan_sn=round((bitis - ss.form_acilis).total_seconds(), 1),
                    kirmizi_bayrak_tetiklenme=ss.form_bayrak_sayisi,
                    kayitta_kirmizi_bayrak=bool(nedenler),
                    kirmizi_bayrak_onaylandi=ss.bayrak_onaylandi if nedenler else None,
                    semptom_sayisi=len(semptomlar),
                    ilac_girildi=bool(ilac),
                    dil=DIL,
                )
                ss.son_kayit = {"sure": sure, "bayrak": nedenler}
                _formu_sifirla()
                st.rerun()

    if ss.get("son_kayit"):
        st.success(t("✅ Kaydınız alındı. Hekiminiz muayene öncesinde inceleyebilecek."))
        if ss.son_kayit["bayrak"]:
            st.error(t("Kayıttaki acil belirtiler nedeniyle lütfen bir sağlık kuruluşuna başvurun."))
        ss.son_kayit = None


# ===========================================================================
# 👩‍⚕️ HEKİM PANELİ
# ===========================================================================
def hekim_hesaplari() -> dict:
    """secrets: [hekimler.H1] sifre="..." katilimcilar=["A01","A02"]  ("*" = tümü).
    Geriye dönük uyum: yalnızca doktor_sifresi varsa H0 kodlu, herkesi gören hesap."""
    hesaplar = {}
    try:
        for hk, h in dict(st.secrets["hekimler"]).items():
            hesaplar[str(hk).upper()] = {
                "sifre": str(h["sifre"]),
                "katilimcilar": [str(x).upper() for x in (h["katilimcilar"] if "katilimcilar" in h else [])],
            }
    except Exception:
        pass
    eski = _secret("doktor_sifresi")
    if eski and "H0" not in hesaplar:
        hesaplar["H0"] = {"sifre": str(eski), "katilimcilar": ["*"]}
    return hesaplar


def hekim_girisi():
    ss = st.session_state
    if ss.get("hekim"):
        return ss.hekim
    hesaplar = hekim_hesaplari()
    if not hesaplar:
        st.error(t("Bu panel kapalı: secrets içinde `[hekimler]` tanımlı değil."))
        return None
    with st.form("hekim_giris"):
        hk = st.text_input(t("Hekim kodu"), value=st.query_params.get("hekim", ""),
                           placeholder=t("Örn: H1")).strip().upper()
        sifre = st.text_input(t("Şifre"), type="password")
        if st.form_submit_button(t("Giriş"), type="primary"):
            h = hesaplar.get(hk)
            if h and hmac.compare_digest(sifre.encode(), h["sifre"].encode()):
                ss.hekim = {"kod": hk, "katilimcilar": h["katilimcilar"]}
                telemetri("oturum_acildi", "hekim", hekim=hk)
                st.rerun()
            st.error(t("Hekim kodu veya şifre hatalı."))
    return None


def kayit_satiri(r) -> str:
    parcalar = [r["zaman_dt"].strftime("%d.%m.%Y %H:%M")]
    if pd.notna(r.get("ates")):
        parcalar.append(t("Ateş {a} °C", a=f"{r['ates']:.1f}"))
    if isinstance(r.get("semptomlar"), list) and r["semptomlar"]:
        parcalar.append(f"{t('Belirti')}: " + ", ".join(t(s) for s in r["semptomlar"]))
    ilac = r.get("ilac")
    if isinstance(ilac, dict) and ilac.get("ad"):
        doz = f"{ilac.get('doz'):g}" if isinstance(ilac.get("doz"), (int, float)) else "?"
        parcalar.append(f"{t('İlaç')}: {ilac['ad']} {doz} {t(ilac.get('birim', ''))} "
                        f"({ilac.get('saat', '')})")
    if r.get("notlar"):
        parcalar.append(f"{t('Not')}: “{r['notlar']}”")
    if r.get("kirmizi_bayrak"):
        parcalar.append(t("🚨 KIRMIZI BAYRAK"))
    return " · ".join(parcalar)


def ozet_metni(kod, profil, df) -> str:
    ates = df["ates"].dropna() if "ates" in df else pd.Series(dtype=float)
    satirlar = [
        t("CHILDNEST KLİNİK ÖZET — Katılımcı {kod}", kod=kod),
        f"{t('Oluşturulma')}: {simdi():%d.%m.%Y %H:%M}",
        f"{t('Yaş')}: {yas_metni(profil.get('yas_ay'))} | {t('Kilo')}: {profil.get('kilo', '—')} kg",
        f"{t('Kayıt sayısı')}: {len(df)} | {t('Dönem')}: {df['zaman_dt'].min():%d.%m %H:%M} – "
        f"{df['zaman_dt'].max():%d.%m %H:%M}",
        f"{t('En yüksek ateş')}: " + (f"{ates.max():.1f} °C" if not ates.empty else t("ölçüm yok")),
        f"{t('Kırmızı bayraklı kayıt')}: {int(df['kirmizi_bayrak'].sum())}",
        "",
        t("KRONOLOJİK KAYITLAR (eskiden yeniye):"),
    ]
    satirlar += [f"{i}. {kayit_satiri(r)}" for i, (_, r) in enumerate(df.iterrows(), 1)]
    satirlar += ["", t("Not: Ebeveyn bildirimidir; araştırma amaçlıdır, tanı/tedavi içermez.")]
    return "\n".join(satirlar)


def yazdir_butonu(metin: str, kod: str):
    """Özeti ayrı bir pencerede açıp yazdırma diyaloğunu başlatır (HTML-escape edilir)."""
    guvenli = json.dumps(f"<pre>{html.escape(metin)}</pre>")
    st.iframe(f"""
      <button id="b" style="padding:.5rem 1rem;border-radius:.75rem;border:1px solid #CFE0E0;
              background:#fff;color:#1F3A40;cursor:pointer;font:14px system-ui">
        {html.escape(t("🖨️ Yazdır"))}</button>
      <script>
        document.getElementById('b').onclick = () => {{
          const w = window.open('', '_blank');
          w.document.write('<title>ChildNest {html.escape(kod)}</title>' +
            '<style>body{{font-family:system-ui;font-size:12pt;white-space:pre-wrap}}</style>' + {guvenli});
          w.document.close(); w.focus(); w.print();
        }};
      </script>""", height=48)


def hekim_paneli():
    st.title(t("👩‍⚕️ Hekim Görünüm Paneli"))
    hekim = hekim_girisi()
    if not hekim:
        return
    hk = hekim["kod"]
    izinli = hekim["katilimcilar"]

    c1, c2 = st.columns([4, 1], vertical_alignment="center")
    c1.caption(t("Giriş: **{hk}** · ", hk=hk)
               + (t("tüm katılımcılar") if "*" in izinli
                  else t("{n} atanmış katılımcı", n=len(izinli))))
    if c2.button(t("Çıkış"), width="stretch"):
        oturumu_kapat()

    df_tumu = kayitlari_getir()
    if not df_tumu.empty:
        gorebilir = df_tumu["katilimci"].map(
            lambda k: "*" in izinli or k in izinli or test_kodu_mu(k))
        df_tumu = df_tumu[gorebilir]
    if df_tumu.empty:
        st.info(t("Size atanmış katılımcıların henüz kaydı yok."))
        sus_anketi("hekim", hk, hekim=hk)
        return

    incelemeler = depo.oku("/incelemeler")

    def son_inceleme(k):
        return zaman_cevir(incelemeler[k]["zaman"]) if k in incelemeler else None

    # Katılımcı listesi: incelenmemiş + kırmızı bayraklı kayıtlar üstte
    satirlar = []
    for k, g in df_tumu.groupby("katilimci"):
        si = son_inceleme(k)
        yeni = g if si is None else g[g["zaman_dt"] > si]
        satirlar.append({"kod": k, "son": g["zaman_dt"].max(), "yeni": len(yeni),
                         "yeni_bayrak": int(yeni["kirmizi_bayrak"].sum())})
    ozet = pd.DataFrame(satirlar).sort_values(["yeni_bayrak", "yeni", "son"], ascending=False)
    etiket = {
        r.kod: f"{r.kod}{'  🚨' if r.yeni_bayrak else ''}"
               f"{t('  🆕 {n} yeni', n=r.yeni) if r.yeni else '  ✓'}"
               f"  ({t('son')}: {r.son:%d.%m %H:%M})"
        for r in ozet.itertuples()
    }
    # Liste yeniden sıralansa da (örn. "incelendi" sonrası) seçili katılımcı korunur
    secenekler = list(etiket)
    onceki = st.session_state.get("hekim_secili")
    kod = st.selectbox(t("Katılımcı"), secenekler, format_func=etiket.get,
                       index=secenekler.index(onceki) if onceki in secenekler else 0)
    st.session_state.hekim_secili = kod

    df = df_tumu[df_tumu["katilimci"] == kod]
    profil = depo.oku(f"/katilimcilar/{kod}")

    gorulen = st.session_state.setdefault("gorulen_ozetler", set())
    if kod not in gorulen:
        gorulen.add(kod)
        telemetri("ozet_goruntulendi", "hekim", kod, hekim=hk, kayit_sayisi=len(df))

    # --- Klinik Özet Kartı ---
    with st.container(border=True):
        st.subheader(t("🗂️ Klinik Özet Kartı — {kod}", kod=kod))
        son = df.iloc[-1]
        m = st.columns(5)
        m[0].metric(t("Yaş"), yas_metni(profil.get("yas_ay")))
        m[1].metric(t("Kilo"), f"{profil.get('kilo', '—')} kg")
        m[2].metric(t("Kayıt"), len(df))
        m[3].metric(t("En yüksek ateş"),
                    f"{df['ates'].max():.1f} °C" if df["ates"].notna().any() else "—")
        m[4].metric(t("Kırmızı bayrak"), int(df["kirmizi_bayrak"].sum()))

        if son.get("kirmizi_bayrak"):
            son_ates = son.get("ates") if pd.notna(son.get("ates")) else None
            nedenler = kirmizi_bayrak_nedenleri(son_ates, son.get("semptomlar"),
                                                son.get("yas_ay"), dil=DIL)
            st.error(t("🚨 Son kayıtta kırmızı bayrak: ")
                     + ", ".join(nedenler or son.get("bayrak_nedenleri") or []))

        if df["ates"].notna().sum() >= 2:
            fig = px.line(df.dropna(subset=["ates"]), x="zaman_dt", y="ates", markers=True,
                          labels={"zaman_dt": "", "ates": "°C"}, height=240)
            fig.update_traces(line_color="#2F7F86", marker_color="#2F7F86")
            fig.add_hline(y=ATES_ESIGI, line_dash="dot", line_color="#C0392B")
            fig.update_layout(margin=dict(l=0, r=0, t=10, b=0),
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")

        si = son_inceleme(kod)
        st.markdown(t("**Kronolojik kayıtlar (eskiden yeniye)**"))
        for i, (_, r) in enumerate(df.iterrows(), 1):
            yeni = si is None or r["zaman_dt"] > si
            st.markdown(f"{i}. {'🆕 ' if yeni else ''}{kayit_satiri(r)}")

    # --- "İncelendi" bildirimi: ebeveyn görür, gecikme telemetriye yazılır ---
    with st.container(border=True):
        st.markdown(t("**✓ İnceleme bildirimi** — ebeveyn, kayıtlarının incelendiğini görür"))
        if si is not None:
            st.caption(t("Son inceleme: {t} ({hk})", t=f"{si:%d.%m.%Y %H:%M}",
                         hk=incelemeler[kod].get("hekim", "")))
        yeni_df = df if si is None else df[df["zaman_dt"] > si]
        if yeni_df.empty:
            st.success(t("Tüm kayıtlar incelendi."))
        else:
            mesaj = st.selectbox(t("Ebeveyne gösterilecek kısa mesaj (isteğe bağlı)"),
                                 INCELEME_MESAJLARI, format_func=t)
            if st.button(t("✓ {n} yeni kaydı incelendi olarak işaretle", n=len(yeni_df)),
                         type="primary"):
                an = simdi()
                depo.yaz(f"/incelemeler/{kod}", {
                    "hekim": hk, "zaman": an.isoformat(timespec="seconds"),
                    "mesaj": "" if mesaj == INCELEME_MESAJLARI[0] else mesaj,
                })
                for _, r in yeni_df.iterrows():
                    telemetri("kayit_incelendi", "hekim", kod, hekim=hk, kayit_id=r["id"],
                              kayit_zamani=r["zaman"],
                              gecikme_dk=round((an - r["zaman_dt"]).total_seconds() / 60, 1))
                st.rerun()

    # --- Tek tıkla kopyala / yazdır / indir ---
    metin = ozet_metni(kod, profil, df)
    st.markdown(t("**📋 Özet metni** — sağ üstteki kopyala simgesiyle tek tıkla kopyalayın:"))
    st.code(metin, language=None)
    a, b = st.columns([1, 4])
    with a:
        yazdir_butonu(metin, kod)
    b.download_button(t("⬇️ .txt indir"), metin, file_name=f"childnest_{kod}_ozet.txt")

    st.divider()
    sus_anketi("hekim", hk, hekim=hk)


# ===========================================================================
# 📊 ARAŞTIRMACI PANELİ (telemetri + CSV dışa aktarım) — yalnızca Türkçe
# ===========================================================================
def _liste_metne(df, kolonlar):
    for kol in kolonlar:
        if kol in df:
            df[kol] = df[kol].apply(lambda x: "; ".join(map(str, x)) if isinstance(x, list) else x)
    return df


def pin_uretici():
    """Rastgele PIN listesi üretir; hiçbir yere kaydetmez, yalnızca kopyalanacak metni gösterir."""
    pinler = katilimci_pinleri()
    baslik = "🔐 Katılımcı PIN'leri"
    baslik += f" — {len(pinler)} kod tanımlı" if pinler else " — henüz tanımlı değil"
    with st.expander(baslik, expanded=not pinler):
        st.caption("Aşağıdaki metni Streamlit Secrets'a yapıştırın. PIN'ler uygulamada saklanmaz; "
                   "katılımcı listenizle birlikte güvenli bir yerde tutun.")
        a, b, c = st.columns(3)
        onek = a.text_input("Kod harfi", value="A", max_chars=1).strip().upper() or "A"
        bas = b.number_input("Başlangıç no", min_value=1, max_value=999, value=1, step=1)
        adet = c.number_input("Adet", min_value=1, max_value=200, value=30, step=1)
        if st.button("PIN listesi oluştur"):
            hane = 3 if bas + adet - 1 > 99 else 2
            satirlar = ["[pinler]"] + [
                f'{onek}{i:0{hane}d} = "{rastgele.randbelow(9000) + 1000}"'
                for i in range(int(bas), int(bas + adet))
            ]
            st.code("\n".join(satirlar), language="toml")
            st.warning("Bu sayfa yenilenince liste kaybolur ve her oluşturmada PIN'ler değişir. "
                       "Hemen kopyalayın.")


def arastirmaci_paneli():
    st.title("📊 Araştırma Metrikleri")
    if not sifre_kontrol("arastirmaci_sifresi", "Araştırmacı"):
        return

    pin_uretici()

    testleri_dahil_et = st.toggle(f"Test kodlarını ({TEST_ONEKI}…) dahil et", value=False)

    tel = depo.oku("/telemetri")
    tdf = pd.DataFrame(list(tel.values())) if tel else pd.DataFrame()
    kdf = kayitlari_getir()
    sus = depo.oku("/sus")
    sdf = pd.DataFrame(list(sus.values())) if sus else pd.DataFrame()

    if not testleri_dahil_et:
        if not tdf.empty:
            tdf = tdf[~tdf["katilimci"].map(test_kodu_mu)]
        if not kdf.empty:
            kdf = kdf[~kdf["katilimci"].map(test_kodu_mu)]
        if not sdf.empty:
            sdf = sdf[~((sdf["rol"] == "ebeveyn") & sdf["kimlik"].map(test_kodu_mu))]
    if tdf.empty:
        st.info("Henüz telemetri yok.")
        return

    def olay(ad):
        return tdf[tdf["olay"] == ad]

    tam = olay("kayit_tamamlandi")
    bayrak = olay("kirmizi_bayrak_tetiklendi")
    onay = olay("kirmizi_bayrak_onaylandi")
    incelendi = olay("kayit_incelendi")

    st.markdown("#### Kullanılabilirlik")
    m = st.columns(5)
    m[0].metric("Ebeveyn katılımcı", tdf.loc[tdf["rol"] == "ebeveyn", "katilimci"].nunique())
    m[1].metric("Tamamlanan form", len(tam))
    if not tam.empty:
        m[2].metric("Medyan süre (sn)", f"{tam['sure_sn'].median():.0f}")
        m[3].metric(f"≤{FORM_HEDEF_SN} sn oranı",
                    f"%{(tam['sure_sn'] <= FORM_HEDEF_SN).mean() * 100:.0f}")

    def sus_ozet(r):
        p = sdf[sdf["rol"] == r]["puan"] if not sdf.empty else pd.Series(dtype=float)
        return f"{p.mean():.1f} (n={len(p)})" if len(p) else "—"

    m[4].metric("SUS ebeveyn (ort.)", sus_ozet("ebeveyn"))

    st.markdown("#### Güvenlik ve iletişim")
    m = st.columns(5)
    m[0].metric("Kırmızı bayrak tetiklenmesi", len(bayrak))
    m[1].metric("Uyarı onay oranı",
                f"%{len(onay) / len(bayrak) * 100:.0f}" if len(bayrak) else "—")
    m[2].metric("İncelenen kayıt oranı",
                f"%{incelendi['kayit_id'].nunique() / len(kdf) * 100:.0f}"
                if len(kdf) and not incelendi.empty else "—")
    m[3].metric("Medyan inceleme gecikmesi",
                f"{incelendi['gecikme_dk'].median() / 60:.1f} saat" if not incelendi.empty else "—")
    m[4].metric("SUS hekim (ort.)", sus_ozet("hekim"))

    if not tam.empty:
        fig = px.histogram(tam, x="sure_sn", nbins=20,
                           labels={"sure_sn": "Tamamlama süresi (sn)"}, height=260)
        fig.update_traces(marker_color="#2F7F86")
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")
        st.markdown("**Katılımcı bazında**")
        st.dataframe(tam.groupby("katilimci").agg(
            form=("sure_sn", "size"), medyan_sn=("sure_sn", "median"),
            ort_sn=("sure_sn", "mean"), bayrak_tetiklenme=("kirmizi_bayrak_tetiklenme", "sum"),
        ).round(1))

    st.markdown("**CSV dışa aktarım** (makale analizi için)")
    c1, c2, c3 = st.columns(3)
    t_csv = _liste_metne(tdf.copy(), ["nedenler"])
    c1.download_button("⬇️ telemetri.csv", t_csv.sort_values("zaman").to_csv(index=False),
                       file_name="childnest_telemetri.csv", mime="text/csv")
    if not kdf.empty:
        k = _liste_metne(kdf.drop(columns=["zaman_dt"]).reset_index(drop=True),
                         ["semptomlar", "bayrak_nedenleri"])
        if "ilac" in k:
            ilac = k.pop("ilac").apply(lambda x: x if isinstance(x, dict) else {})
            k = k.join(pd.json_normalize(ilac.tolist()).add_prefix("ilac_"))
        c2.download_button("⬇️ kayitlar.csv", k.to_csv(index=False),
                           file_name="childnest_kayitlar.csv", mime="text/csv")
    if not sdf.empty:
        s = sdf.copy()
        cev = pd.DataFrame(s.pop("cevaplar").tolist(),
                           columns=[f"m{i}" for i in range(1, 11)], index=s.index)
        c3.download_button("⬇️ sus.csv", s.join(cev).to_csv(index=False),
                           file_name="childnest_sus.csv", mime="text/csv")


# ---------------------------------------------------------------------------
if rol == "Ebeveyn":
    ebeveyn_paneli()
elif rol == "Hekim":
    hekim_paneli()
else:
    arastirmaci_paneli()
