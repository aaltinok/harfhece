# -*- coding: utf-8 -*-
"""
harfhece.py — TÜBİTAK 2204-A
Türkçenin harf ve hece yapısının klasik şifrelerin kırılmasına etkisi

Çalıştırma:  streamlit run harfhece.py
Veri:        veri/tdk_sozluk.json  (yoksa kenar çubuğundan yüklenebilir)
"""
from __future__ import annotations

import json
import math
import platform
import random
from collections import Counter
from importlib import metadata
from pathlib import Path

import pandas as pd
import streamlit as st

import cekirdek as ck
import gorsel as gr

BASE = Path(__file__).resolve().parent
SOZLUK_YOLU = BASE / "veri" / "tdk_sozluk.json"

st.set_page_config(page_title="Türkçenin Yapısı ve Şifre Analizi", page_icon="🔠", layout="wide")
st.markdown(
    """
<style>
.block-container {padding-top: 2.2rem; max-width: 1280px;}
.soru {border-left: 5px solid #0072B2; padding: .9rem 1.2rem; margin: .4rem 0 1.1rem;
       background: rgba(0,114,178,.08); border-radius: 0 10px 10px 0; font-size: 1.12rem; line-height: 1.55;}
.not {border-left: 4px solid #E69F00; padding: .55rem 1rem; margin: .5rem 0 1rem;
      background: rgba(230,159,0,.10); border-radius: 0 8px 8px 0; font-size: .95rem;}
.mono {font-family: ui-monospace, Menlo, Consolas, monospace; word-break: break-word;}
</style>
""",
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ yardımcılar
def _surum():
    try:
        return tuple(int(x) for x in st.__version__.split(".")[:2])
    except Exception:  # noqa: BLE001
        return (0, 0)


YENI_STREAMLIT = _surum() >= (1, 50)


def goster(fig, anahtar=None):
    if YENI_STREAMLIT:
        st.plotly_chart(fig, width="stretch", key=anahtar)
    else:
        st.plotly_chart(fig, use_container_width=True, key=anahtar)


def tablo(df, **kw):
    if YENI_STREAMLIT:
        st.dataframe(df, hide_index=True, width="stretch", **kw)
    else:
        st.dataframe(df, hide_index=True, use_container_width=True, **kw)


def not_kutusu(metin: str):
    st.markdown(f"<div class='not'>{metin}</div>", unsafe_allow_html=True)


def norm(metin: str) -> str:
    return " ".join(ck.kelimelere_ayir(metin)[0])


def yuzde(x: float) -> str:
    return f"%{100 * x:.1f}"


ORNEK_KISA = "bilgisayar ve teknoloji günlük hayatımızın vazgeçilmez bir parçası haline gelmiştir"
ORNEK_UZUN = " ".join(ck.kelimelere_ayir(ck.ORNEK_METIN)[0][:55])

st.session_state.setdefault("istisna", {})
st.session_state.setdefault("deney", {})


@st.cache_resource(show_spinner="Veri hazırlanıyor…")
def model_getir(yol: str, mtime: float, sozluk_bayt, metin_bayt):
    return ck.model_olustur(yol, sozluk_bayt, metin_bayt)


# ------------------------------------------------------------------ kenar çubuğu
with st.sidebar:
    st.header("Veri")
    js = st.file_uploader("TDK sözlüğü (JSON, isteğe bağlı)", type=["json", "jsonl"])
    tx = st.file_uploader("Doğal metin (.txt, isteğe bağlı)", type=["txt"])
    sozluk_bayt = js.getvalue() if js else None
    metin_bayt = tx.getvalue() if tx else None
    mtime = SOZLUK_YOLU.stat().st_mtime if SOZLUK_YOLU.exists() else 0.0

m = model_getir(str(SOZLUK_YOLU), mtime, sozluk_bayt, metin_bayt)

with st.sidebar:
    st.caption(f"**Sözlük:** {m.kaynak}")
    st.caption(f"**Doğal metin:** {m.dogal_kaynak}")
    for u in m.uyarilar:
        st.warning(u)
    st.divider()
    st.subheader("Deney metni")
    _sec = st.radio(
        "Şifrelenecek metinler nereden alınsın?",
        ["Sözlükten ayrılmış sınama kelimeleri", "Doğal metin"],
        help="Model her zaman sözlüğün %80'lik eğitim bölümüyle kurulur. Sınama kelimeleri "
             "eğitimde hiç görülmemiş %20'lik bölümdür; böylece model kendi verisini 'ezberleyerek' "
             "başarı kazanamaz. Doğal metin, gerçek cümle yapısına en yakın seçenektir.",
    )
    KAYNAK = "dogal" if _sec == "Doğal metin" else "sinama"
    if m.bolunmus:
        st.caption(f"Eğitim: {len(m.egitim):,} kelime · Sınama: {len(m.sinama):,} kelime (tohum {m.tohum})")
    else:
        st.caption("Veri küçük: eğitim ve sınama aynı kelimeler (yalnızca demo).")

# ------------------------------------------------------------------ başlık
st.title("Türkçenin Harf ve Hece Yapısı, Klasik Şifrelerin Kırılmasını Nasıl Etkiler?")
sek = st.tabs(["Giriş", "Harf Analizi", "Harf Dizileri", "Hece Analizi", "Bilgi ve Entropi",
               "Şifre Laboratuvarı", "Deneyler", "Bulgular", "Yöntem ve Doğrulama"])


# ================================================================== 0. GİRİŞ
with sek[0]:
    st.markdown(
        "<div class='soru'><b>Araştırma sorusu.</b> Türkçenin harf ve hece düzeyindeki istatistiksel "
        "yapısı, klasik şifrelerin kırılma başarısını ve kırmak için gereken metin uzunluğunu nasıl "
        "etkiler?</div>",
        unsafe_allow_html=True,
    )
    e = m.entropiler
    c = st.columns(5)
    c[0].metric("Kelime", f"{len(m.tum):,}")
    c[1].metric("Farklı hece", f"{len(m.hece_sayac):,}")
    c[2].metric("Ortalama hece/kelime", f"{m.ortalama_hece:.2f}")
    c[3].metric("Harf entropisi H₀", f"{e['H0']:.2f} bit")
    c[4].metric("Fazlalık (H₀'a göre)", yuzde(ck.fazlalik(e["H0"])))

    st.subheader("Hipotezler")
    st.markdown(
        """
| | Hipotez | Nerede sınanır |
|---|---|---|
| **H1** | Sezar şifresinde doğru kaydırmanın bulunma oranı metin uzunluğuyla artar; harf ikilisi ve hece bilgisi kısa metinlerde tek harf frekansından daha başarılıdır. | Deneyler → Sezar |
| **H2** | Homofonik şifrede sembol sayısı arttıkça sembol dağılımı düzleşir (entropi artar, çakışma indeksi düşer). | Deneyler → Homofonik |
| **H3** | Hece düzeyinde kodlama, tekrar eden sembol oranını düşürür; frekans analizi için gereken metin uzunluğunu artırır. | Deneyler → Hece kodlaması |
| **H4** | Bağlam bilgisi arttıkça Türkçenin harf başına belirsizliği azalır; bu, yerine koyma şifrelerinin kırılması için gereken metni kısaltır. | Bilgi ve Entropi, Deneyler → Yerine koyma |
"""
    )
    st.subheader("Yöntem akışı")
    a, b, c2, d = st.columns(4)
    a.markdown("**1. Ölç**  \nSözlükten harf, konum, ikili/üçlü ve hece istatistikleri.")
    b.markdown("**2. Modelle**  \nİstatistiklerden n-gram ve hece olasılık modelleri (yalnızca eğitim bölümünden).")
    c2.markdown("**3. Şifrele ve kır**  \nSezar, Vigenère, yerine koyma, homofonik, hece kodlaması.")
    d.markdown("**4. Raporla**  \nMonte Carlo ile başarı–uzunluk eğrileri, güven aralıkları, teorik sınırla karşılaştırma.")
    not_kutusu("Bu uygulamadaki her sayı, kenar çubuğundaki veriden o anda hesaplanır. Sözlük dosyası yoksa "
               "yerleşik örnek metin kullanılır ve sonuçlar yalnızca demo niteliğindedir.")


# ================================================================== 1. HARF ANALİZİ
with sek[1]:
    st.subheader("Harf sıklığı")
    kaynaklar = {"TDK sözlüğü (başlık sözcükleri)": m.harf_yuzde}
    if m.dogal_yuzde:
        kaynaklar["Doğal metin"] = m.dogal_yuzde
    secim = st.radio("Veri", list(kaynaklar), horizontal=True, key="harf_veri")
    diger = [k for k in kaynaklar if k != secim]
    goster(gr.harf_siklik(kaynaklar[secim], kaynaklar[diger[0]] if diger else None,
                          f"Harf sıklığı (%) — {secim}"), "harf1")
    if diger:
        st.caption(f"Turuncu elmaslar: {diger[0]}.")

    if m.dogal_yuzde:
        st.subheader("Sözlük ile doğal metin neden farklıdır?")
        goster(gr.sozluk_metin_farki(m.harf_yuzde, m.dogal_yuzde), "harf2")
        not_kutusu("Sözlük <b>başlık sözcüklerinden</b> oluşur: fiiller <i>-mak/-mek</i> ile listelenir (k, m, a, e "
                   "şişer) ve çoğul/hâl ekleri yoktur. Doğal metinde ise ekler sık geçer. İki dağılımın "
                   "farkı, sözlükten öğrenilen bir modelin gerçek metne ne kadar uyacağını da gösterir.")

    st.subheader("Harfin kelime içindeki konumu")
    goster(gr.konum(m.konum), "konum")

    st.subheader("Klavye ısı haritası: Q ve F düzeni")
    ozet = ck.klavye_ozeti(kaynaklar[secim])
    k1, k2 = st.columns(2)
    with k1:
        goster(gr.klavye(kaynaklar[secim], "Q"), "kq")
    with k2:
        goster(gr.klavye(kaynaklar[secim], "F"), "kf")
    q_ana, f_ana = ozet["Q"]["ana"], ozet["F"]["ana"]
    mm = st.columns(3)
    mm[0].metric("Q klavye ana sıra payı", f"%{q_ana:.1f}")
    mm[1].metric("F klavye ana sıra payı", f"%{f_ana:.1f}", f"{f_ana - q_ana:+.1f} puan")
    mm[2].caption("Pay, yukarıda seçili veri kaynağının harf sıklıklarından hesaplanır; "
                  "F klavye Türkçe harf sıklığına göre tasarlanmıştır.")
    goster(gr.klavye_satir_payi(ozet), "ksatir")


# ================================================================== 2. HARF DİZİLERİ
with sek[2]:
    st.subheader("Harf ikilileri ve üçlüleri")
    st.caption("Sayımlar kelime içindedir; kelime sınırları geçilmez.")
    goster(gr.bigram_isi(m.bigram), "bigram")
    x1, x2 = st.columns(2)
    with x1:
        goster(gr.en_sik(m.bigram, 20, "En sık 20 harf ikilisi"), "b20")
    with x2:
        goster(gr.en_sik(m.trigram, 20, "En sık 20 harf üçlüsü", gr.TURKUAZ), "t20")
    st.metric("Çakışma indeksi (IC) — Türkçe", f"{m.ic_ref:.4f}",
              help="İki rastgele harfin aynı olma olasılığı. Rastgele 29 harfte 1/29 ≈ 0,0345; "
                   "tek alfabeli şifreler IC'yi korur, çok alfabeli şifreler düşürür.")


# ================================================================== 3. HECE ANALİZİ
with sek[3]:
    st.subheader("Hece yapısı")
    dis = m.kural_disi
    h = st.columns(4)
    h[0].metric("Kelime başına hece", f"{m.ortalama_hece:.2f}")
    h[1].metric("Farklı hece", f"{len(m.hece_sayac):,}")
    h[2].metric("6 kalıp dışı hece içeren kelime", f"{len(dis):,}")
    h[3].metric("Oranı", yuzde(len(dis) / len(m.tum)) if m.tum else "—")
    r1, r2 = st.columns(2)
    with r1:
        goster(gr.kalip_cubuk(m.kalip_sayac), "kalip")
    with r2:
        goster(gr.hece_adedi(m.hece_adedi_sayac), "adedi")
    r3, r4 = st.columns(2)
    with r3:
        goster(gr.zipf(m.hece_sayac), "zipf")
    with r4:
        goster(gr.kapsama(m.hece_sayac), "kapsama")
    en, mat = ck.hece_gecis(m.heceler, 15)
    goster(gr.hece_gecis(en, mat), "gecis")
    ilk = pd.DataFrame([(hc, n, ck.kalip(hc)) for hc, n in m.hece_sayac.most_common(20)],
                       columns=["Hece", "Adet", "Kalıp"])
    with st.expander("En sık 20 hece"):
        tablo(ilk)

    st.subheader("Heceleme aracı")
    kelime = st.text_input("Kelime", "kristal", key="hecele_kelime")
    ist = st.session_state["istisna"]
    k_n = ck.temizle(kelime)
    if k_n:
        heceler = ck.hecele(k_n, ist)
        st.markdown(gr.heceleme_html(heceler), unsafe_allow_html=True)
        st.caption("Renk, hece kalıbını gösterir (V ünlü, C ünsüz). Gri: 6 Türkçe kalıbın dışı.")
        if k_n in ist:
            st.info("Bu kelime için kullanıcı istisnası uygulanıyor.")
        nedenler = ck.uyumsuzluk_nedenleri(k_n)
        st.write("**Türkçe kalıbına uymayan yönler:** " + (", ".join(nedenler) if nedenler else "yok"))
        if k_n in m.koken:
            st.write(f"**TDK köken kaydı:** {m.koken[k_n]}")
    with st.expander("Kullanıcı istisnası ekle (yalnızca bu araçta ve doğruluk testinde kullanılır)"):
        with st.form("istisna_form", clear_on_submit=True):
            ik = st.text_input("Kelime")
            ih = st.text_input("Heceler (tire ile)", placeholder="örn. kris-tal")
            if st.form_submit_button("Ekle"):
                parca = [p for p in ih.lower().split("-") if p]
                if ck.temizle(ik) and "".join(parca) == ck.temizle(ik):
                    st.session_state["istisna"][ck.temizle(ik)] = parca
                    st.rerun()
                else:
                    st.error("Hecelerin birleşimi kelimeye eşit olmalı.")
        if ist:
            tablo(pd.DataFrame([(k, "-".join(v)) for k, v in ist.items()], columns=["Kelime", "Heceleme"]))
            if st.button("İstisnaları temizle"):
                st.session_state["istisna"] = {}
                st.rerun()

    st.subheader("Kalıp dışı heceli kelimeler")
    st.caption("Otomatik tespit: kalıp dışı hece içeren kelimeler ve nedenleri. Köken, TDK kaydında varsa gösterilir.")
    satirlar = [(k, "-".join(ck.kural_hecele(k)), "; ".join(n), m.koken.get(k, "")) for k, n in dis[:300]]
    if satirlar:
        tablo(pd.DataFrame(satirlar, columns=["Kelime", "Heceleme", "Nedenler", "TDK köken kaydı"]))
    else:
        st.write("Bu veride kalıp dışı hece bulunamadı.")

    st.subheader("Heceleme doğruluğu (altın veri)")
    dg = ck.heceleme_dogrulugu(istisna=ist)
    d1, d2 = st.columns([1, 2])
    d1.metric("Doğruluk", yuzde(dg["genel"]), f"{dg['dogru']}/{dg['toplam']} kelime")
    with d2:
        tablo(pd.DataFrame([(k, f"{a}/{b}", yuzde(a / b)) for k, (a, b) in dg["kategori"].items()],
                           columns=["Kategori", "Doğru/Toplam", "Oran"]))
    if dg["hatalar"]:
        tablo(pd.DataFrame(dg["hatalar"]))
    not_kutusu("Altın veri, elle hazırlanmış küçük bir listedir. Raporda kullanmadan önce bir Türkçe öğretmenine "
               "doğrulatın ve genişletin (öz Türkçe, bileşik, alıntı ve özel isim türlerinden 300–500 kelime).")
    with st.expander("Altın veri listesi"):
        tablo(pd.DataFrame([(k, "-".join(hs), kat) for k, hs, kat in ck.altin_veri()],
                           columns=["Kelime", "Doğru heceleme", "Kategori"]))


# ================================================================== 4. BİLGİ VE ENTROPİ
with sek[4]:
    st.subheader("Bağlam arttıkça belirsizlik azalır")
    e = m.entropiler
    goster(gr.entropi_basamak(e), "ent1")
    u0, u1, u2 = (ck.benzersizlik_mesafesi(e[k]) for k in ("H0", "H1", "H2"))
    tablo(pd.DataFrame({
        "Model": ["H₀ (tek harf)", "H₁ (önceki 1 harf)", "H₂ (önceki 2 harf)"],
        "Entropi (bit/harf)": [round(e["H0"], 3), round(e["H1"], 3), round(e["H2"], 3)],
        "Fazlalık": [yuzde(ck.fazlalik(e[k])) for k in ("H0", "H1", "H2")],
        "Benzersizlik mesafesi (harf)": [f"≈ {u:,.0f}" if u else "—" for u in (u0, u1, u2)],
    }))
    st.caption("Benzersizlik mesafesi U = log₂(29!) / (log₂29 − H): tek alfabeli yerine koyma için, anahtarın "
               "kuramsal olarak tek kalması için gereken en az şifreli harf sayısı (Shannon, 1949). "
               "Deneylerdeki başarı eğrisini bu kuramsal değerle karşılaştırın. Üçlü (H₂) tahmini az veride "
               "olduğundan düşük çıkar; veri büyüdükçe güvenilir hâle gelir.")
    c = st.columns(2)
    c[0].metric("Hece entropisi", f"{e['hece']:.2f} bit/hece")
    c[1].metric("Hece başına harf (ort.)", f"{m.hece_ort_uzunluk:.2f}")
    st.subheader("Şifreleme yöntemi entropiyi nasıl değiştirir?")
    goster(gr.entropi_sifre(ck.sifre_entropi_karsilastirma(m, kaynak=KAYNAK)), "ent2")
    not_kutusu("Sezar ve yerine koyma harfleri yalnızca yer değiştirir; sembol başına entropi değişmez, bu yüzden "
               "frekans analizi çalışır. Homofonik şifre sembol sayısını artırarak entropiyi yükseltir. "
               "Entropi tek başına güvenlik göstergesi değildir: anahtar uzunluğu ve metin uzunluğu da belirler.")


# ================================================================== 5. ŞİFRE LABORATUVARI
with sek[5]:
    mod = st.radio("Araç", ["Sezar", "Vigenère", "Yerine koyma", "Homofonik", "Metin tanılama"],
                   horizontal=True, key="lab_mod")

    # ---------------- Sezar
    if mod == "Sezar":
        yapistir = st.checkbox("Doğrudan şifreli metin yapıştıracağım", key="sz_yap")
        gercek = None
        if yapistir:
            sifreli = ck.tr_kucult(st.text_area("Şifreli metin", "", key="sz_sif"))
        else:
            duz = norm(st.text_area("Düz metin", ORNEK_KISA, key="sz_duz"))
            gercek = st.slider("Kaydırma (anahtar)", 1, 28, 7, key="sz_k")
            sifreli = ck.sezar_sifrele(duz, gercek)
            st.markdown(f"**Şifreli metin** ({sum(c in ck.IDX for c in sifreli)} harf)")
            st.markdown(f"<div class='mono'>{sifreli}</div>", unsafe_allow_html=True)
        if sum(c in ck.IDX for c in sifreli) >= 3:
            yontem = st.selectbox("Puanlama yöntemi", list(ck.YONTEM_ADLARI), index=5,
                                  format_func=lambda y: ck.YONTEM_ADLARI[y], key="sz_y")
            if yontem == "sozluk" and KAYNAK != "dogal":
                st.caption("Sözlük isabeti, eğitim sözlüğündeki kelimeleri sayar.")
            k_hat, puan = m.sezar_kir(sifreli, yontem)
            goster(gr.sezar_puan(puan, gercek), "sz_puan")
            st.markdown(f"**Tahmin edilen kaydırma:** {k_hat} → `{ck.sezar_coz(sifreli, k_hat)}`")
            if gercek is not None:
                (st.success if k_hat == gercek else st.error)(
                    "Anahtar doğru bulundu." if k_hat == gercek else f"Yanlış: doğru anahtar {gercek}.")
            tum = []
            for y in ck.YONTEM_ADLARI:
                kk, _ = m.sezar_kir(sifreli, y)
                tum.append((ck.YONTEM_ADLARI[y], kk, "✓" if gercek == kk else ("" if gercek is None else "✗")))
            tablo(pd.DataFrame(tum, columns=["Yöntem", "Tahmin", "Doğru mu?"]))
            not_kutusu("Metni kısaltarak yöntemlerin nerede bozulduğunu görebilirsiniz. Sistematik ölçüm "
                       "<b>Deneyler</b> sekmesindedir.")

    # ---------------- Vigenère
    elif mod == "Vigenère":
        duz = norm(st.text_area("Düz metin", ORNEK_UZUN, key="vg_duz", height=140))
        anahtar = ck.temizle(st.text_input("Anahtar kelime", "kalem", key="vg_k")) or "a"
        sifreli = ck.vigenere_sifrele(duz, anahtar)
        st.markdown("**Şifreli metin**")
        st.markdown(f"<div class='mono'>{sifreli}</div>", unsafe_allow_html=True)
        if sum(c in ck.IDX for c in sifreli) >= 20:
            tahmin, L, profil = m.vigenere_kir(sifreli, maks=max(12, len(anahtar) + 4))
            goster(gr.vigenere_ic(profil, m.egitim_ic, 1 / ck.N, L), "vg_ic")
            c = st.columns(3)
            c[0].metric("Tahmin: anahtar uzunluğu", L)
            c[1].metric("Tahmin: anahtar", tahmin)
            c[2].metric("Doğru anahtar", anahtar)
            (st.success if tahmin == anahtar else st.warning)(
                "Anahtar tam olarak bulundu." if tahmin == anahtar
                else "Anahtar tam bulunamadı; metin kısa olabilir. Uzatıp tekrar deneyin.")
            st.markdown(f"**Çözüm:** `{ck.vigenere_coz(sifreli, tahmin)}`")
        else:
            st.info("En az 20 harf gerekir.")

    # ---------------- Yerine koyma
    elif mod == "Yerine koyma":
        duz = norm(st.text_area("Düz metin", ORNEK_UZUN, key="yk_duz", height=140))
        c = st.columns(3)
        tohum = c[0].number_input("Anahtar tohumu", 0, 10**6, 7, key="yk_t")
        yeniden = c[1].slider("Yeniden başlatma", 1, 6, 3, key="yk_r")
        n_harf = sum(ch in ck.IDX for ch in duz)
        c[2].metric("Harf sayısı", n_harf)
        if n_harf < 150:
            st.warning("150 harften kısa metinlerde tek alfabeli yerine koyma çoğu zaman doğru çözülemez; "
                       "bu beklenen bir sonuçtur (bkz. benzersizlik mesafesi).")
        e_anahtar = ck.rastgele_anahtar(random.Random(int(tohum)))
        sifreli = ck.yerine_sifrele(duz, e_anahtar)
        st.markdown("**Şifreli metin**")
        st.markdown(f"<div class='mono'>{sifreli}</div>", unsafe_allow_html=True)
        sc = ck.harf_sayac(sifreli.replace(" ", ""))
        sc_y = sorted((100 * v / max(1, sum(sc.values())) for v in sc.values()), reverse=True)
        ref_y = sorted(m.egitim_yuzde.values(), reverse=True)
        goster(gr.sira_frekans(sc_y, ref_y), "yk_sira")
        if st.button("Şifreyi kır", type="primary", key="yk_kir") and n_harf >= 10:
            with st.spinner("Tepe tırmanma çalışıyor…"):
                r = m.yerine_kir(sifreli, yeniden=yeniden, tohum=int(tohum))
            st.session_state["yerine_sonuc"] = (duz, sifreli, r)
        sonuc = st.session_state.get("yerine_sonuc")
        if sonuc and sonuc[1] == sifreli:
            duz_s, _, r = sonuc
            dog = ck.harf_dogrulugu(duz_s, r["cozum"])
            c = st.columns(2)
            c[0].metric("Doğru çözülen harf", yuzde(dog))
            c[1].metric("Puan (log-olasılık)", f"{r['skor']:.1f}")
            st.markdown("**Çözüm** (yeşil: doğru, kırmızı: yanlış harf)")
            st.markdown(gr.renkli_cozum_html(r["cozum"], duz_s), unsafe_allow_html=True)
            goster(gr.yakinsama(r["gecmis"]), "yk_yak")
            ters = ck.anahtar_tersi(e_anahtar)
            kullanilan = sorted({ch for ch in sifreli if ch in ck.IDX})
            tablo(pd.DataFrame([(ch, ck.ALFABE[r["anahtar"][ck.IDX[ch]]], ck.ALFABE[ters[ck.IDX[ch]]],
                                 "✓" if r["anahtar"][ck.IDX[ch]] == ters[ck.IDX[ch]] else "✗")
                                for ch in kullanilan],
                               columns=["Şifreli harf", "Tahmin", "Doğrusu", ""]))

    # ---------------- Homofonik
    elif mod == "Homofonik":
        duz = norm(st.text_area("Düz metin", ORNEK_UZUN, key="hm_duz", height=140))
        c = st.columns(2)
        n_s = c[0].slider("Sembol sayısı", ck.N, 120, 60, key="hm_n")
        tohum = c[1].number_input("Tohum", 0, 10**6, 3, key="hm_t")
        tab = ck.homofonik_tablo(m.egitim_yuzde, n_s)
        kel = ck.homofonik_sifrele(duz, tab, int(tohum))
        gen = 2 if n_s <= 100 else 3
        st.markdown("**Şifreli metin** (sayılar sembollerdir; boşluk kelime sınırıdır)")
        st.markdown(f"<div class='mono'>{ck.sembol_metni(kel, gen)}</div>", unsafe_allow_html=True)
        tok = [s for w in kel for s in w]
        o = ck.sembol_ozeti(tok)
        duz_i = [ck.IDX[ch] for ch in duz if ch in ck.IDX]
        c = st.columns(4)
        c[0].metric("Farklı sembol", o["farkli"])
        c[1].metric("Entropi", f"{o['entropi']:.2f} bit", f"{o['entropi'] - ck.entropi(Counter(duz_i)):+.2f} (düz metne göre)")
        c[2].metric("IC", f"{o['ic']:.4f}", f"düz metin {ck.ic_idx(duz_i):.4f}", delta_color="off")
        c[3].metric("En sık sembol payı", yuzde(o["en_sik_pay"]))
        r1, r2 = st.columns(2)
        with r1:
            goster(gr.homofonik_dagilim(tab), "hm_dag")
        with r2:
            goster(gr.sembol_frekans(tok), "hm_frek")
        dogru = ck.homofonik_coz(kel, tab) == duz
        (st.success if dogru else st.error)("Anahtarla çözüm düz metni birebir geri verdi." if dogru
                                            else "Çözüm düz metinle eşleşmedi.")
        not_kutusu("Aynı harf her geçişte farklı bir sembolle yazılır; sık harflere daha çok sembol ayrılır. "
                   "Sembol frekansları düzleşir ve basit frekans eşleştirmesi işe yaramaz. Bu bir <i>çözücü</i> "
                   "değil, düzleşmenin ölçümüdür; çözmek için sembol sayısı 29'u aştığından yeni bir yöntem gerekir.")

    # ---------------- Tanılama
    else:
        rng = random.Random(11)
        orn = norm(m.pencere(220, "dogal" if m.dogal else "sinama", rng))
        sec = st.selectbox("Örnek yükle", ["Kendi metnim", "Düz Türkçe", "Sezar (k=5)", "Yerine koyma",
                                          "Vigenère (anahtar: gizli)", "Homofonik (60 sembol)"], key="tn_sec")
        if sec == "Düz Türkçe":
            metin0 = orn
        elif sec == "Sezar (k=5)":
            metin0 = ck.sezar_sifrele(orn, 5)
        elif sec == "Yerine koyma":
            metin0 = ck.yerine_sifrele(orn, ck.rastgele_anahtar(rng))
        elif sec.startswith("Vigenère"):
            metin0 = ck.vigenere_sifrele(orn, "gizli")
        elif sec.startswith("Homofonik"):
            metin0 = ck.sembol_metni(ck.homofonik_sifrele(orn, ck.homofonik_tablo(m.egitim_yuzde, 60), 1))
        else:
            metin0 = ""
        metin = st.text_area("Metin", metin0, key=f"tn_{sec}", height=130)
        if metin.strip():
            t = m.sifre_turu_tani(metin)
            st.success(f"**Tahmin:** {t['tahmin']}")
            if t.get("aciklama"):
                st.write(t["aciklama"])
            c = st.columns(4)
            c[0].metric("Harf sayısı", t["harf"])
            c[1].metric("IC", f"{t['ic']:.4f}", f"Türkçe {t['ic_ref']:.4f}", delta_color="off")
            c[2].metric("Farklı sembol", t["farkli_sembol"])
            c[3].metric("Entropi", f"{t['entropi']:.2f} bit")
            not_kutusu("Tanılama sezgiseldir: çakışma indeksi, sembol sayısı ve harf ikilisi uyumuna bakar. "
                       "Kısa metinlerde ve alışılmadık şifrelerde yanılabilir.")


# ================================================================== 6. DENEYLER
def _kaydet(ad, veri, **meta):
    st.session_state["deney"][ad] = {"veri": veri, "kaynak": KAYNAK, **meta}


def _ilerleme():
    cubuk = st.progress(0.0)
    return cubuk, (lambda o: cubuk.progress(float(o)))


with sek[6]:
    st.markdown("Her deney, rastgele seçilmiş metinlerle tekrarlanır (Monte Carlo). Gölgeli bantlar **%95 güven "
                "aralığıdır**. Tohumlar sabittir; aynı veriyle sonuçlar yeniden üretilir.")
    if KAYNAK == "sinama":
        not_kutusu("Sınama kaynağında <b>sözlük isabeti</b> yöntemi otomatik olarak dışarıda bırakılır: sınama "
                   "kelimeleri tanım gereği eğitim sözlüğünde yoktur. Bu yöntem için kenar çubuğundan "
                   "<i>Doğal metin</i> seçin.")

    # ---- D1 Sezar
    st.subheader("1 · Sezar: doğru kaydırmayı bulma oranı ve metin uzunluğu (H1)")
    c = st.columns(3)
    uz = c[0].multiselect("Metin uzunlukları (harf)", [5, 8, 10, 15, 20, 30, 40, 60, 80, 120],
                          [5, 10, 20, 40, 80], key="d1_uz")
    tk = c[1].slider("Tekrar (her uzunluk için)", 20, 300, 100, 20, key="d1_t")
    yn = c[2].multiselect("Yöntemler", list(ck.YONTEM_ADLARI), list(ck.YONTEM_ADLARI),
                          format_func=lambda y: ck.YONTEM_ADLARI[y], key="d1_y")
    if st.button("Sezar deneyini çalıştır", key="d1_b") and uz and yn:
        cubuk, cb = _ilerleme()
        _kaydet("sezar", ck.deney_sezar(m, sorted(uz), tk, yn, KAYNAK, ilerleme=cb), tekrar=tk)
        cubuk.empty()
    d1 = st.session_state["deney"].get("sezar")
    if d1:
        goster(gr.basari_egrisi(d1["veri"], "Sezar: doğru anahtar bulunma oranı"), "d1_g")
        satir = []
        for y, v in d1["veri"].items():
            ilk = next((d["uzunluk"] for d in v if d["oran"] >= 0.9), None)
            satir.append((ck.YONTEM_ADLARI[y], *[yuzde(d["oran"]) for d in v],
                          f"{ilk} harf" if ilk else "ulaşılamadı"))
        kolon = ["Yöntem"] + [f"{d['uzunluk']} harf" for d in next(iter(d1["veri"].values()))] + ["%90'a ulaştığı en kısa uzunluk"]
        tablo(pd.DataFrame(satir, columns=kolon))

    # ---- D2 Yerine koyma
    st.subheader("2 · Yerine koyma: çözülen harf oranı ve metin uzunluğu (H4)")
    c = st.columns(3)
    uz2 = c[0].multiselect("Metin uzunlukları (harf)", [60, 100, 150, 200, 300, 500], [100, 200, 300],
                           key="d2_uz")
    tk2 = c[1].slider("Tekrar", 2, 10, 4, key="d2_t")
    yb = c[2].slider("Yeniden başlatma", 1, 4, 2, key="d2_r")
    st.caption("Bu deney en yavaş olandır; veri büyüklüğüne göre birkaç dakika sürebilir.")
    if st.button("Yerine koyma deneyini çalıştır", key="d2_b") and uz2:
        cubuk, cb = _ilerleme()
        _kaydet("yerine", ck.deney_yerine(m, sorted(uz2), tk2, yb, KAYNAK, ilerleme=cb), tekrar=tk2)
        cubuk.empty()
    d2 = st.session_state["deney"].get("yerine")
    if d2:
        goster(gr.yerine_basari(d2["veri"]), "d2_g")
        e = m.entropiler
        u = ck.benzersizlik_mesafesi(e["H0"])
        st.caption(f"Karşılaştırma için kuramsal benzersizlik mesafesi (H₀ modeli): ≈ {u:,.0f} harf. "
                   "Bağlamlı modeller (H₁, H₂) bu değeri düşürür.")

    # ---- D3 Vigenère
    st.subheader("3 · Vigenère: anahtarın tam bulunma oranı")
    c = st.columns(3)
    al = c[0].multiselect("Anahtar uzunlukları", [3, 5, 8], [3, 5, 8], key="d3_a")
    uz3 = c[1].multiselect("Metin uzunlukları (harf)", [50, 100, 200, 400, 800], [100, 200, 400, 800], key="d3_u")
    tk3 = c[2].slider("Tekrar", 10, 60, 20, 10, key="d3_t")
    if st.button("Vigenère deneyini çalıştır", key="d3_b") and al and uz3:
        cubuk, cb = _ilerleme()
        _kaydet("vigenere", ck.deney_vigenere(m, sorted(al), sorted(uz3), tk3, KAYNAK, ilerleme=cb), tekrar=tk3)
        cubuk.empty()
    d3 = st.session_state["deney"].get("vigenere")
    if d3:
        sr = {f"anahtar {a}": v for a, v in d3["veri"].items()}
        renk = dict(zip(sr, [gr.MAVI, gr.TURUNCU, gr.MOR, gr.YESIL]))
        goster(gr.basari_egrisi(sr, "Vigenère: anahtarın tamamının doğru bulunma oranı", adlar={k: k for k in sr},
                                renkler=renk), "d3_g")

    # ---- D4 Homofonik
    st.subheader("4 · Homofonik şifre: sembol sayısı ve dağılımın düzleşmesi (H2)")
    c = st.columns(2)
    ns = c[0].multiselect("Sembol sayıları", [35, 45, 60, 80, 100, 120], [35, 60, 100, 120], key="d4_n")
    ul = c[1].slider("Metin uzunluğu (harf)", 500, 5000, 1500, 500, key="d4_u")
    if st.button("Homofonik deneyini çalıştır", key="d4_b") and ns:
        _kaydet("homofonik", ck.deney_homofonik(m, sorted(ns), ul, KAYNAK), uzunluk=ul)
    d4 = st.session_state["deney"].get("homofonik")
    if d4:
        x1, x2 = st.columns(2)
        with x1:
            goster(gr.homofonik_entropi(d4["veri"]), "d4_e")
        with x2:
            goster(gr.homofonik_ic(d4["veri"]), "d4_i")

    # ---- D5 Hece kodu
    st.subheader("5 · Hece düzeyinde kodlama: tekrar eden sembol oranı (H3)")
    uz5 = st.multiselect("Metin uzunlukları (harf)", [100, 300, 1000, 3000, 10000],
                         [100, 300, 1000, 3000, 10000], key="d5_u")
    if st.button("Hece kodlaması deneyini çalıştır", key="d5_b") and uz5:
        _kaydet("hece_kodu", ck.deney_hece_kodu(m, sorted(uz5), KAYNAK))
    d5 = st.session_state["deney"].get("hece_kodu")
    if d5:
        x1, x2 = st.columns(2)
        with x1:
            goster(gr.hece_kodu_tekil(d5["veri"]), "d5_t")
        with x2:
            goster(gr.hece_kodu_farkli(d5["veri"]), "d5_f")
        not_kutusu("Bir sembol yalnızca bir kez görülmüşse frekansı hakkında bilgi çıkarılamaz. Hece düzeyinde "
                   "tekil oran uzun metinlerde bile yüksek kalıyorsa, frekans analizi için çok daha fazla metin gerekir.")

    st.divider()
    if st.button("Tüm deneyleri hızlı çalıştır (kısa parametrelerle)", key="hepsi"):
        cubuk, cb = _ilerleme()
        _kaydet("sezar", ck.deney_sezar(m, [5, 10, 20, 40, 80], 60, None, KAYNAK, ilerleme=lambda o: cb(o * 0.4)), tekrar=60)
        _kaydet("yerine", ck.deney_yerine(m, [100, 200, 300], 3, 2, KAYNAK, ilerleme=lambda o: cb(0.4 + o * 0.3)), tekrar=3)
        _kaydet("vigenere", ck.deney_vigenere(m, [3, 5], [100, 200, 400], 12, KAYNAK, ilerleme=lambda o: cb(0.7 + o * 0.2)), tekrar=12)
        _kaydet("homofonik", ck.deney_homofonik(m, [35, 60, 100], 1500, KAYNAK), uzunluk=1500)
        _kaydet("hece_kodu", ck.deney_hece_kodu(m, [100, 300, 1000, 3000], KAYNAK))
        cubuk.empty()
        st.rerun()


# ================================================================== 7. BULGULAR
def _ilk_esik(veri, hedef=0.9, anahtar="oran"):
    return next((d["uzunluk"] for d in veri if d[anahtar] >= hedef), None)


with sek[7]:
    st.subheader("Bulgular")
    e, dy = m.entropiler, st.session_state["deney"]
    st.markdown(f"**Veri:** {m.kaynak}. **Model bölünmesi:** eğitim {len(m.egitim):,} / sınama {len(m.sinama):,} kelime.")
    st.markdown(
        f"- Türkçe harf entropisi **{e['H0']:.2f} bit**; önceki 1 harf bilinince **{e['H1']:.2f}**, 2 harf "
        f"bilinince **{e['H2']:.2f}** bit/harf (üst sınır {math.log2(ck.N):.2f}). "
        f"Fazlalık H₀'a göre {yuzde(ck.fazlalik(e['H0']))}, H₁'e göre {yuzde(ck.fazlalik(e['H1']))}.\n"
        f"- Ortalama kelime {m.ortalama_hece:.2f} heceden oluşur; {len(m.hece_sayac):,} farklı hece vardır ve "
        f"kelimelerin {yuzde(len(m.kural_disi) / len(m.tum)) if m.tum else '—'} kadarı 6 kalıp dışı hece içerir."
    )
    if not dy:
        st.info("Deney bulguları için önce **Deneyler** sekmesinde deneyleri çalıştırın.")
    if "sezar" in dy:
        v = dy["sezar"]["veri"]
        ilk_uz = min(d["uzunluk"] for d in next(iter(v.values())))
        en_iyi = max(v, key=lambda y: v[y][0]["oran"])
        satir = ", ".join(f"{ck.YONTEM_ADLARI[y]}: {_ilk_esik(vv) or 'ulaşılamadı'}" for y, vv in v.items())
        st.markdown(f"- **Sezar (H1).** {ilk_uz} harflik en kısa metinde en başarılı yöntem "
                    f"**{ck.YONTEM_ADLARI[en_iyi]}** ({yuzde(v[en_iyi][0]['oran'])}). %90 başarıya ulaşılan en kısa "
                    f"uzunluk (harf): {satir}.")
    if "yerine" in dy:
        v = dy["yerine"]["veri"]
        esik = _ilk_esik(v, 0.9, "ortalama")
        st.markdown("- **Yerine koyma (H4).** Ortalama çözülen harf oranı " +
                    ", ".join(f"{d['uzunluk']} harfte {yuzde(d['ortalama'])}" for d in v) +
                    f". %90'a {'ulaşılan en kısa uzunluk ' + str(esik) + ' harf' if esik else 'ulaşılamadı'}.")
    if "vigenere" in dy:
        v = dy["vigenere"]["veri"]
        st.markdown("- **Vigenère.** Anahtar tam bulunma oranı %90'a ulaştığı en kısa uzunluk: " +
                    ", ".join(f"anahtar {a}: {_ilk_esik(vv) or 'ulaşılamadı'}" for a, vv in v.items()) + " harf.")
    if "homofonik" in dy:
        v = dy["homofonik"]["veri"]
        st.markdown(f"- **Homofonik (H2).** Sembol başına entropi düz metinde {v[0]['entropi']:.2f} bit iken "
                    f"{v[-1]['sembol_sayisi']} sembolde {v[-1]['entropi']:.2f} bit; çakışma indeksi "
                    f"{v[0]['ic']:.4f} → {v[-1]['ic']:.4f}.")
    if "hece_kodu" in dy:
        v = dy["hece_kodu"]["veri"]
        son = v[-1]
        st.markdown(f"- **Hece kodlaması (H3).** {son['uzunluk']} harflik metinde tekrar etmeyen sembol oranı harf "
                    f"düzeyinde {yuzde(son['harf_tekil'])}, hece düzeyinde {yuzde(son['hece_tekil'])}.")
    if dy:
        st.download_button("Deney sonuçlarını indir (JSON)", json.dumps(dy, ensure_ascii=False, indent=1),
                           "deney_sonuclari.json", "application/json")
    st.subheader("Sınırlılıklar")
    st.markdown(
        """
- Sözlük başlık sözcükleri doğal metin değildir; bu yüzden model doğal metinde daha zayıf kalabilir.
- Deneylerde şifreli metnin **kelime boşlukları korunur**; boşluksuz şifrelerde çözme daha zordur.
- Sınama kelimelerinden alınan "metin" rastgele kelime dizisidir, anlamlı cümle değildir; doğal metin seçeneği bu yüzden vardır.
- Yerine koyma çözücüsü tepe tırmanmadır: yerel tepelere takılabilir, bu yüzden yeniden başlatma kullanılır.
- Heceleme kuralı fonetiktir; bileşik sözcüklerin biçimbirimsel sınırlarını dikkate almaz (TDK yazım kılavuzundaki satır sonu kuralıyla aynıdır).
- Altın veri küçüktür ve öğretmenle doğrulanmalıdır.
- Üçlü (H₂) entropi tahmini az veride olduğundan olduğundan düşük çıkar.
"""
    )
    st.subheader("Sonuç taslağı")
    st.caption("Aşağıdaki iskeleti deney sayılarınızla ve kendi cümlelerinizle doldurun.")
    st.markdown(
        """
1. Türkçenin harf dağılımı eşit değildir ve bağlam bilgisi belirsizliği azaltır (Bilgi ve Entropi).
2. Bu yapı, şifreli metin uzadıkça kırılma başarısının arttığı bir eşik doğurur (Deneyler 1–3).
3. Homofonik şifre ve hece düzeyinde kodlama frekans bilgisini gizler, ama gereken metin uzunluğunu da değiştirir (Deneyler 4–5).
4. Hece bilgisi harf ikilisine ek katkı sağlıyorsa bu katkı kısa metinlerde görülür (Deney 1, "Bigram + hece").
"""
    )


# ================================================================== 8. YÖNTEM
with sek[8]:
    st.subheader("Veri ve ön işleme")
    b = getattr(m, "bilgi", {}) or {}
    tablo(pd.DataFrame([
        ("Kaynak", m.kaynak),
        ("Ham madde sayısı", f"{b.get('ham_madde', '—')}"),
        ("Çok kelimeli madde (kelimelere bölünür)", f"{b.get('cok_kelimeli', '—')}"),
        ("Alfabe dışı harf içeren, atılan kelime", f"{b.get('atilan', '—')}"),
        ("Benzersiz kelime (≥2 harf)", f"{len(m.tum):,}"),
        ("Eğitim / sınama", f"{len(m.egitim):,} / {len(m.sinama):,}"),
        ("Küçültme", "Türkçeye uygun (I→ı, İ→i); â, î, û → a, i, u"),
    ], columns=["Öğe", "Değer"]))
    st.subheader("Puanlama yöntemleri (Sezar)")
    tablo(pd.DataFrame([
        ("Tek harf frekansı", "Σ log P(harf)"),
        ("Ki-kare", "Σ (gözlenen − beklenen)² / beklenen; düşük iyi"),
        ("Harf ikilisi (bigram)", "Σ log P(harf | önceki harf), kelime sınırı simgeli, Dirichlet yumuşatmalı"),
        ("Hece modeli", "Hece başına ortalama log-olasılık (az hece üreten adaya haksız avantaj vermemek için ortalama alınır)"),
        ("Sözlük isabeti", "Eğitim sözlüğünde bulunan kelime sayısı (yalnızca doğal metin kaynağında)"),
        ("Bigram + hece", "Bigram ve hece puanlarının toplamı"),
    ], columns=["Yöntem", "Tanım"]))
    st.markdown("**Yerine koyma çözücüsü:** kelime sınırı simgeli trigram log-olasılığı (Dirichlet yumuşatmalı), "
                "frekans sırasıyla başlangıç, ardından çift değiştirme tepe tırmanması ve rastgele yeniden başlatma "
                "(Jakobsen, 1995 yaklaşımı). **Vigenère:** çakışma indeksiyle anahtar uzunluğu, sütun başına ki-kare.")
    st.subheader("Heceleme kuralı")
    st.markdown("İki ünlü arasında 0 veya 1 ünsüz varsa ünsüz sonraki heceye gider (a-ra-ba). İki veya daha çok "
                "ünsüz varsa **sonuncusu** sonraki heceye, öncekiler önceki heceye gider (kit-ap değil, "
                "**türk-çe**, **ens-ti-tü**). Ünlüsüz kısaltmalar harf adlarıyla okunur. Kural motoru "
                "kullanıcı istisnasıyla desteklenebilir.")
    st.subheader("Tekrarlanabilirlik")
    def _s(p):
        try:
            return metadata.version(p)
        except Exception:  # noqa: BLE001
            return "?"
    tablo(pd.DataFrame([("Python", platform.python_version()), ("streamlit", _s("streamlit")),
                        ("plotly", _s("plotly")), ("pandas", _s("pandas")),
                        ("Rastgele tohum (bölünme)", str(m.tohum))], columns=["Bileşen", "Sürüm"]))
    st.subheader("Kaynakça")
    st.markdown(
        """
- Shannon, C. E. (1948). A Mathematical Theory of Communication. *Bell System Technical Journal*, 27.
- Shannon, C. E. (1949). Communication Theory of Secrecy Systems. *Bell System Technical Journal*, 28.
- Friedman, W. F. (1922). *The Index of Coincidence and Its Applications in Cryptography.*
- Kahn, D. (1967). *The Codebreakers.*
- Jakobsen, T. (1995). A fast method for cryptanalysis of substitution ciphers. *Cryptologia*, 19(3).
- Türk Dil Kurumu. *Güncel Türkçe Sözlük* ve *Yazım Kılavuzu*.
"""
    )
    not_kutusu("Veri kaynağını (depo adresi ve lisans) ve sözlüğün indirildiği tarihi raporunuzda belirtin. "
               "Sözlük TDK'ya aittir; yalnızca istatistik çıkarmak için kullanılmalı, ham liste yeniden dağıtılmamalıdır.")
