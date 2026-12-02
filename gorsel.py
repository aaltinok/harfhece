# -*- coding: utf-8 -*-
"""
gorsel.py — Tüm grafikler tek yerde, tek görsel dilde.

Tasarım ilkeleri
  * Renk anlam taşır: mavi = ölçülen/Türkçe, turuncu = vurgu/dikkat, yeşil = doğru, kırmızı = hata.
  * Palet renk körlüğüne dayanıklıdır (Okabe–Ito temelli).
  * Arka plan saydamdır: açık ve koyu Streamlit temasında okunur.
  * Gerekli yerde güven aralığı, referans çizgisi ve doğrudan etiket vardır; süs yoktur.
"""
from __future__ import annotations

import html
import math

import plotly.graph_objects as go

import cekirdek as ck

FONT = "Source Sans Pro, Segoe UI, Helvetica, Arial, sans-serif"
MAVI, TURKUAZ, TURUNCU = "#0072B2", "#0E9AA7", "#E69F00"
YESIL, KIRMIZI, MOR, GRI = "#009E73", "#D55E00", "#8E5EA2", "#6B7280"
IZGARA = "rgba(128,128,128,0.18)"

YONTEM_RENK = {
    "tek_harf": "#9CA3AF", "ki_kare": "#56B4E9", "bigram": MAVI,
    "hece": MOR, "sozluk": TURUNCU, "bigram_hece": YESIL,
}
KALIP_RENK = {"V": "#56B4E9", "CV": "#0072B2", "VC": "#CC79A7", "CVC": "#009E73",
              "VCC": "#E69F00", "CVCC": "#D55E00", "Dışı": "#6B7280"}

KLAVYE = {
    "Q": ["qwertyuıopğü", "asdfghjklşi", "zxcvbnmöç"],
    "F": ["fgğıodrnhpqw", "uiaeütkmlyş", "jövcçzsb"],
}
_SATIR_KAYMA = [0.0, 0.3, 0.75]


def _duzen(fig, baslik=None, yuk=420, x=None, y=None, efsane=True, sol=55):
    fig.update_layout(
        title=dict(text=baslik, x=0, xanchor="left", font=dict(size=16)) if baslik else None,
        height=yuk, margin=dict(l=sol, r=20, t=56 if baslik else 16, b=48),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13), hoverlabel=dict(font_size=13),
        showlegend=efsane, legend=dict(orientation="h", y=-0.2, x=0),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor="rgba(128,128,128,0.4)",
                     **({"title": x} if x else {}))
    fig.update_yaxes(gridcolor=IZGARA, zeroline=False, **({"title": y} if y else {}))
    return fig


# ---------------------------------------------------------------- harf
def harf_siklik(yuzde: dict, referans: dict | None = None, baslik="Harf sıklığı (%)"):
    sirali = sorted(yuzde, key=lambda h: -yuzde[h])
    fig = go.Figure(go.Bar(
        x=sirali, y=[yuzde[h] for h in sirali], marker_color=MAVI, name="Ölçülen",
        text=[f"{yuzde[h]:.1f}" for h in sirali], textposition="outside", cliponaxis=False,
        hovertemplate="%{x}: %{y:.2f}%<extra></extra>"))
    if referans:
        fig.add_trace(go.Scatter(x=sirali, y=[referans.get(h, 0) for h in sirali], mode="markers",
                                 marker=dict(symbol="diamond", size=9, color=TURUNCU), name="Karşılaştırma"))
    return _duzen(fig, baslik, 400, "Harf (sıklığa göre sıralı)", "%", efsane=bool(referans))


def sozluk_metin_farki(y_sozluk: dict, y_metin: dict, baslik="Doğal metin − sözlük (yüzde puanı)"):
    fark = {h: y_metin[h] - y_sozluk[h] for h in ck.ALFABE}
    sirali = sorted(fark, key=lambda h: fark[h])
    fig = go.Figure(go.Bar(
        y=sirali, x=[fark[h] for h in sirali], orientation="h",
        marker_color=[TURUNCU if fark[h] > 0 else MAVI for h in sirali],
        hovertemplate="%{y}: %{x:+.2f} puan<extra></extra>"))
    fig.add_vline(x=0, line_color=GRI)
    return _duzen(fig, baslik, 620, "Metinde daha sık (sağ) / sözlükte daha sık (sol)", None, efsane=False, sol=40)


def konum(konum_d: dict, baslik="Harfin kelime içindeki konumu (%)"):
    toplam = {h: sum(v) for h, v in konum_d.items()}
    sirali = sorted(ck.ALFABE, key=lambda h: toplam[h])
    fig = go.Figure()
    for i, (ad, renk) in enumerate((("Başta", TURUNCU), ("Ortada", MAVI), ("Sonda", TURKUAZ))):
        fig.add_trace(go.Bar(
            y=sirali, x=[100 * konum_d[h][i] / toplam[h] if toplam[h] else 0 for h in sirali],
            orientation="h", name=ad, marker_color=renk,
            customdata=[konum_d[h][i] for h in sirali],
            hovertemplate="%{y} · " + ad + ": %{x:.1f}% (%{customdata:,} kez)<extra></extra>"))
    fig.update_layout(barmode="stack")
    return _duzen(fig, baslik, 720, "%", None, sol=40)


def klavye(yuzde: dict, duzen: str, baslik=None):
    xs, ys, renk, metin, yazi, hov = [], [], [], [], [], []
    en = max(yuzde.values()) or 1
    for r, satir in enumerate(KLAVYE[duzen]):
        for c, h in enumerate(satir):
            v = yuzde.get(h)
            xs.append(c + _SATIR_KAYMA[r]); ys.append(-r)
            if v is None:
                renk.append(0); metin.append(f"<span>{h.upper()}</span>"); yazi.append(GRI)
                hov.append(f"{h.upper()}: Türkçe alfabede yok")
            else:
                renk.append(v)
                metin.append(f"<b>{h.upper()}</b><br>{v:.1f}")
                yazi.append("white" if v > 0.5 * en else "#111827")
                hov.append(f"{h.upper()}: %{v:.2f}")
    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers+text", text=metin, textfont=dict(color=yazi, size=12),
        hovertext=hov, hoverinfo="text",
        marker=dict(symbol="square", size=46, color=renk, cmin=0, cmax=en,
                    colorscale=[[0, "#F1F5F9"], [0.35, "#9ECAE9"], [1, "#0B4F8A"]],
                    line=dict(width=1, color="#94A3B8"),
                    colorbar=dict(title="%", thickness=10, len=0.8))))
    fig.add_shape(type="rect", x0=_SATIR_KAYMA[1] - 0.6, x1=_SATIR_KAYMA[1] + len(KLAVYE[duzen][1]) - 0.4,
                  y0=-1.55, y1=-0.45, line=dict(color=TURUNCU, width=2, dash="dot"))
    fig.update_xaxes(visible=False, range=[-0.8, 13.2])
    fig.update_yaxes(visible=False, range=[-2.7, 0.7], scaleanchor="x", scaleratio=1)
    return _duzen(fig, baslik or f"{duzen} klavye — harf payı (turuncu çerçeve: ana sıra)", 330, efsane=False, sol=10)


def klavye_satir_payi(ozet: dict):
    fig = go.Figure()
    for ad, renk in (("Q", GRI), ("F", MAVI)):
        v = [ozet[ad][s] for s in ("üst", "ana", "alt")]
        fig.add_trace(go.Bar(x=["Üst sıra", "Ana sıra", "Alt sıra"], y=v, name=f"{ad} klavye",
                             marker_color=renk, text=[f"{x:.1f}" for x in v], textposition="outside"))
    fig.update_layout(barmode="group")
    return _duzen(fig, "Harflerin klavye satırlarına dağılımı (%)", 340, None, "%")


# ---------------------------------------------------------------- dizi / hece
def bigram_isi(bigram: dict, baslik="P(sonraki harf | önceki harf)"):
    sat = {h: 0 for h in ck.ALFABE}
    for g, c in bigram.items():
        sat[g[0]] += c
    z = [[(bigram.get(a + b, 0) / sat[a] * 100) if sat[a] else 0 for b in ck.ALFABE] for a in ck.ALFABE]
    fig = go.Figure(go.Heatmap(
        z=z, x=list(ck.ALFABE), y=list(ck.ALFABE), colorscale="Blues",
        colorbar=dict(title="%", thickness=10),
        hovertemplate="%{y} → %{x}: %{z:.1f}%<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title="Önceki harf", showgrid=False)
    fig.update_xaxes(title="Sonraki harf", side="top")
    return _duzen(fig, baslik, 560, efsane=False, sol=55)


def en_sik(sayac, adet=20, baslik="En sık diziler", renk=MAVI):
    en = sayac.most_common(adet)[::-1]
    t = sum(sayac.values()) or 1
    fig = go.Figure(go.Bar(y=[k for k, _ in en], x=[100 * v / t for _, v in en], orientation="h",
                           marker_color=renk, text=[f"{v:,}" for _, v in en], textposition="outside",
                           cliponaxis=False, hovertemplate="%{y}: %{x:.2f}%<extra></extra>"))
    return _duzen(fig, baslik, 24 * adet + 110, "Toplam içindeki pay (%)", None, efsane=False, sol=50)


def kalip_cubuk(kalip_sayac, baslik="Hece kalıpları"):
    t = sum(kalip_sayac.values()) or 1
    gecerli = [k for k in ck.KALIPLAR if k in kalip_sayac]
    dis = sorted((k for k in kalip_sayac if k not in ck.KALIPLAR), key=lambda k: -kalip_sayac[k])
    sira = gecerli + dis[:6]
    fig = go.Figure(go.Bar(
        x=sira, y=[100 * kalip_sayac[k] / t for k in sira],
        marker_color=[KALIP_RENK.get(k, KALIP_RENK["Dışı"]) for k in sira],
        text=[f"{100 * kalip_sayac[k] / t:.1f}" for k in sira], textposition="outside", cliponaxis=False,
        hovertemplate="%{x}: %{y:.2f}%<extra></extra>"))
    return _duzen(fig, baslik + " — renkli: 6 geçerli kalıp, gri: kalıp dışı", 380, "V=ünlü, C=ünsüz", "% (hece oluşumu)", efsane=False)


def hece_adedi(sayac, baslik="Kelime başına hece sayısı"):
    ks = sorted(sayac)
    t = sum(sayac.values()) or 1
    fig = go.Figure(go.Bar(x=[str(k) for k in ks], y=[100 * sayac[k] / t for k in ks], marker_color=TURKUAZ,
                           text=[f"{100 * sayac[k] / t:.1f}" for k in ks], textposition="outside",
                           cliponaxis=False))
    return _duzen(fig, baslik, 340, "Hece sayısı", "% (kelime)", efsane=False)


def zipf(sayac, baslik="Hece sıklığı — sıra/frekans (log-log)"):
    f = sorted(sayac.values(), reverse=True)
    fig = go.Figure(go.Scatter(x=list(range(1, len(f) + 1)), y=f, mode="lines", line=dict(color=MAVI, width=2),
                               hovertemplate="sıra %{x}: %{y:,} kez<extra></extra>"))
    fig.update_xaxes(type="log"); fig.update_yaxes(type="log")
    return _duzen(fig, baslik, 360, "Hece sırası", "Sıklık", efsane=False)


def kapsama(sayac, baslik="En sık k hece, tüm hece oluşumlarının yüzde kaçını kapsar?"):
    f = sorted(sayac.values(), reverse=True)
    t, acc, kap = sum(f) or 1, 0, []
    for v in f:
        acc += v
        kap.append(100 * acc / t)
    fig = go.Figure(go.Scatter(x=list(range(1, len(f) + 1)), y=kap, mode="lines",
                               line=dict(color=TURUNCU, width=2), fill="tozeroy",
                               fillcolor="rgba(230,159,0,0.12)",
                               hovertemplate="ilk %{x} hece: %{y:.1f}%<extra></extra>"))
    for yuzde in (50, 80, 90):
        k = next((i + 1 for i, v in enumerate(kap) if v >= yuzde), None)
        if k:
            fig.add_annotation(x=k, y=yuzde, text=f"%{yuzde}: {k} hece", showarrow=True, ax=40, ay=20,
                               font=dict(size=12))
    fig.update_xaxes(type="log")
    return _duzen(fig, baslik, 360, "En sık k hece (log)", "Kümülatif kapsama (%)", efsane=False)


def hece_gecis(etiketler, matris, baslik="En sık hecelerin ardışık geçişleri"):
    fig = go.Figure(go.Heatmap(z=matris, x=etiketler, y=etiketler, colorscale="Blues",
                               colorbar=dict(title="adet", thickness=10),
                               hovertemplate="%{y} → %{x}: %{z:,}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title="Önceki hece")
    fig.update_xaxes(title="Sonraki hece", side="top")
    return _duzen(fig, baslik, 520, efsane=False)


def heceleme_html(heceler: list) -> str:
    """Her heceyi kalıbına göre renklendirilmiş kutu olarak gösterir (HTML)."""
    kutular = []
    for h in heceler:
        k = ck.kalip(h)
        renk = KALIP_RENK.get(k, KALIP_RENK["Dışı"])
        kutular.append(
            f"<span style='display:inline-block;margin:4px 6px 4px 0;padding:6px 12px 4px;"
            f"border-bottom:4px solid {renk};background:{renk}22;border-radius:6px;text-align:center;"
            f"font-size:1.7rem;line-height:1.2'>{html.escape(h)}"
            f"<br><span style='font-size:0.72rem;opacity:.75'>{k}</span></span>")
    return "<div>" + "".join(kutular) + "</div>"


# ---------------------------------------------------------------- entropi
def entropi_basamak(ent: dict, baslik="Bağlam arttıkça harf başına belirsizlik azalır"):
    ad = ["H₀  (tek harf)", "H₁  (önceki 1 harf)", "H₂  (önceki 2 harf)"]
    v = [ent["H0"], ent["H1"], ent["H2"]]
    fig = go.Figure(go.Bar(x=ad, y=v, marker_color=[MAVI, TURKUAZ, YESIL],
                           text=[f"{x:.2f} bit" for x in v], textposition="outside", cliponaxis=False))
    fig.add_hline(y=math.log2(ck.N), line_dash="dash", line_color=KIRMIZI,
                  annotation_text=f"Üst sınır log₂29 = {math.log2(ck.N):.2f} bit", annotation_position="top right")
    fig.update_yaxes(range=[0, math.log2(ck.N) * 1.18])
    return _duzen(fig, baslik, 380, None, "bit / harf", efsane=False)


def entropi_sifre(satirlar, baslik="Şifreleme yöntemine göre sembol başına entropi"):
    satirlar = satirlar[::-1]
    renk = {"Düz metin": MAVI, "Rastgele harf dizisi": KIRMIZI}
    fig = go.Figure(go.Bar(y=[a for a, _ in satirlar], x=[v for _, v in satirlar], orientation="h",
                           marker_color=[renk.get(a, TURKUAZ) for a, _ in satirlar],
                           text=[f"{v:.2f}" for _, v in satirlar], textposition="outside", cliponaxis=False))
    fig.update_xaxes(range=[0, 7.2])
    return _duzen(fig, baslik, 340, "bit / sembol", None, efsane=False, sol=150)


# ---------------------------------------------------------------- şifre
def sira_frekans(sifreli: list, referans: list, baslik="Sıralı frekans eğrisi: şifreli metin ve Türkçe"):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(range(1, len(referans) + 1)), y=referans, mode="lines+markers",
                             name="Türkçe (referans)", line=dict(color=MAVI, width=2)))
    fig.add_trace(go.Scatter(x=list(range(1, len(sifreli) + 1)), y=sifreli, mode="lines+markers",
                             name="Şifreli metin", line=dict(color=TURUNCU, width=2, dash="dot")))
    return _duzen(fig, baslik, 360, "Sembolün frekans sırası", "%")


def sezar_puan(puanlar: list, gercek: int | None, baslik="Her kaydırma adayının puanı"):
    en = max(puanlar)
    fark = [p - en for p in puanlar]
    sec = puanlar.index(en)
    renk = [YESIL if i == sec else "#9CA3AF" for i in range(ck.N)]
    fig = go.Figure(go.Bar(x=list(range(ck.N)), y=fark, marker_color=renk,
                           hovertemplate="kaydırma %{x}: en iyiye göre %{y:.1f}<extra></extra>"))
    if gercek is not None:
        fig.add_vline(x=gercek, line_dash="dot", line_color=TURUNCU,
                      annotation_text=f"gerçek k = {gercek}", annotation_position="top")
    return _duzen(fig, baslik, 340, "Kaydırma", "En iyi adaya göre puan farkı (0 = en iyi)", efsane=False)


def basari_egrisi(seriler: dict, baslik, adlar=None, renkler=None, x_ad="Metin uzunluğu (harf)",
                  hedef=0.9, log_x=True):
    """seriler: ad -> [{'uzunluk','oran','alt','ust'}]. %95 Wilson aralığı gölgelidir."""
    fig = go.Figure()
    for ad, veri in seriler.items():
        renk = (renkler or YONTEM_RENK).get(ad, MAVI)
        etiket = (adlar or ck.YONTEM_ADLARI).get(ad, str(ad))
        x = [d["uzunluk"] for d in veri]
        fig.add_trace(go.Scatter(x=x + x[::-1], y=[d["ust"] * 100 for d in veri] + [d["alt"] * 100 for d in veri][::-1],
                                 fill="toself", fillcolor=renk, opacity=0.12, line=dict(width=0),
                                 hoverinfo="skip", showlegend=False))
        fig.add_trace(go.Scatter(x=x, y=[d["oran"] * 100 for d in veri], mode="lines+markers", name=etiket,
                                 line=dict(color=renk, width=2.5), marker=dict(size=7),
                                 hovertemplate=etiket + "<br>%{x} harf: %{y:.0f}%<extra></extra>"))
    if hedef:
        fig.add_hline(y=hedef * 100, line_dash="dot", line_color=GRI,
                      annotation_text=f"%{hedef * 100:.0f} başarı", annotation_position="bottom right")
    if log_x:
        fig.update_xaxes(type="log")
    fig.update_yaxes(range=[-2, 104])
    return _duzen(fig, baslik, 440, x_ad, "Başarı (%)")


def yerine_basari(veri: list, baslik="Yerine koyma şifresi: çözülen harf oranı ~ metin uzunluğu"):
    x = [d["uzunluk"] for d in veri]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[d["en_cok"] * 100 for d in veri], mode="markers", name="en iyi deneme",
                             marker=dict(symbol="triangle-up", size=9, color=YESIL)))
    fig.add_trace(go.Scatter(x=x, y=[d["en_az"] * 100 for d in veri], mode="markers", name="en kötü deneme",
                             marker=dict(symbol="triangle-down", size=9, color=KIRMIZI)))
    fig.add_trace(go.Scatter(x=x, y=[d["ortalama"] * 100 for d in veri], mode="lines+markers", name="ortalama ± sapma",
                             line=dict(color=MAVI, width=2.5),
                             error_y=dict(type="data", array=[d["sapma"] * 100 for d in veri], color=MAVI)))
    fig.update_xaxes(type="log"); fig.update_yaxes(range=[-2, 104])
    return _duzen(fig, baslik, 420, "Metin uzunluğu (harf)", "Doğru çözülen harf (%)")


def yakinsama(gecmis: list, baslik="Tepe tırmanma: puan her turda nasıl iyileşiyor?"):
    fig = go.Figure(go.Scatter(x=list(range(1, len(gecmis) + 1)), y=gecmis, mode="lines+markers",
                               line=dict(color=TURKUAZ, width=2.5)))
    return _duzen(fig, baslik, 320, "Tur (yeniden başlatmalar ardışık)", "log-olasılık", efsane=False)


def vigenere_ic(profil, ic_ref, ic_rnd, secilen=None, baslik="Anahtar uzunluğu için çakışma indeksi (IC)"):
    ls = [l for l, _ in profil]
    renk = [YESIL if l == secilen else MAVI for l in ls]
    fig = go.Figure(go.Bar(x=[str(l) for l in ls], y=[v for _, v in profil], marker_color=renk,
                           hovertemplate="uzunluk %{x}: IC %{y:.4f}<extra></extra>"))
    fig.add_hline(y=ic_ref, line_dash="dash", line_color=TURUNCU,
                  annotation_text=f"Türkçe ≈ {ic_ref:.3f}", annotation_position="top left")
    fig.add_hline(y=ic_rnd, line_dash="dash", line_color=GRI,
                  annotation_text=f"rastgele = {ic_rnd:.3f}", annotation_position="bottom left")
    return _duzen(fig, baslik, 340, "Denenen anahtar uzunluğu", "Ortalama IC", efsane=False)


def homofonik_entropi(liste, baslik="Sembol sayısı arttıkça dağılım düzleşir"):
    ad = [d["ad"].replace("Homofonik ", "H ") for d in liste]
    fig = go.Figure(go.Bar(x=ad, y=[d["entropi"] for d in liste],
                           marker_color=[MAVI] + [TURUNCU] * (len(liste) - 1),
                           text=[f"{d['entropi']:.2f}" for d in liste], textposition="outside", cliponaxis=False,
                           hovertemplate="%{x}<br>entropi %{y:.2f} bit<extra></extra>"))
    fig.update_yaxes(range=[0, max(d["entropi"] for d in liste) * 1.15])
    return _duzen(fig, baslik, 360, None, "bit / sembol", efsane=False)


def homofonik_ic(liste, baslik="Çakışma indeksi (düşük = frekans analizi zor)"):
    ad = [d["ad"].replace("Homofonik ", "H ") for d in liste]
    fig = go.Figure(go.Scatter(x=ad, y=[d["ic"] for d in liste], mode="lines+markers",
                               line=dict(color=KIRMIZI, width=2.5), marker=dict(size=8)))
    return _duzen(fig, baslik, 320, None, "IC", efsane=False)


def homofonik_dagilim(tablo: dict, baslik="Her harfe ayrılan sembol sayısı"):
    sirali = sorted(tablo, key=lambda h: -len(tablo[h]))
    fig = go.Figure(go.Bar(x=sirali, y=[len(tablo[h]) for h in sirali], marker_color=TURUNCU,
                           text=[len(tablo[h]) for h in sirali], textposition="outside", cliponaxis=False))
    return _duzen(fig, baslik, 320, "Harf", "Sembol sayısı", efsane=False)


def sembol_frekans(tokenlar: list, baslik="Şifreli metindeki sembol frekansları (sıralı)"):
    from collections import Counter
    c = Counter(tokenlar).most_common()
    t = sum(v for _, v in c) or 1
    fig = go.Figure(go.Bar(x=[f"{s:02d}" for s, _ in c], y=[100 * v / t for _, v in c], marker_color=MAVI,
                           hovertemplate="sembol %{x}: %{y:.2f}%<extra></extra>"))
    fig.update_xaxes(showticklabels=False)
    return _duzen(fig, baslik, 320, "Semboller (sıklığa göre)", "%", efsane=False)


def hece_kodu_tekil(veri, baslik="Yalnızca bir kez görülen sembol oranı (tekil oran)"):
    x = [d["uzunluk"] for d in veri]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[d["harf_tekil"] * 100 for d in veri], mode="lines+markers",
                             name="Harf düzeyi (29 sembol)", line=dict(color=MAVI, width=2.5)))
    fig.add_trace(go.Scatter(x=x, y=[d["hece_tekil"] * 100 for d in veri], mode="lines+markers",
                             name="Hece düzeyi", line=dict(color=TURUNCU, width=2.5)))
    fig.update_xaxes(type="log")
    return _duzen(fig, baslik, 380, "Metin uzunluğu (harf)", "Tekil sembol oranı (%)")


def hece_kodu_farkli(veri, baslik="Metinde görülen farklı sembol sayısı"):
    x = [d["uzunluk"] for d in veri]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=[d["harf_farkli"] for d in veri], mode="lines+markers",
                             name="Harf düzeyi", line=dict(color=MAVI, width=2.5)))
    fig.add_trace(go.Scatter(x=x, y=[d["hece_farkli"] for d in veri], mode="lines+markers",
                             name="Hece düzeyi", line=dict(color=TURUNCU, width=2.5)))
    fig.update_xaxes(type="log")
    return _duzen(fig, baslik, 380, "Metin uzunluğu (harf)", "Farklı sembol")


def renkli_cozum_html(cozum: str, dogru: str) -> str:
    """Çözülen metinde doğru harfler yeşil, yanlışlar kırmızı gösterilir."""
    ci, cikti = 0, []
    dogru_h = [h for h in dogru if h in ck.IDX]
    for ch in cozum:
        if ch in ck.IDX:
            ok = ci < len(dogru_h) and dogru_h[ci] == ch
            ci += 1
            cikti.append(f"<span style='color:{YESIL if ok else KIRMIZI};"
                         f"{'' if ok else 'font-weight:700;text-decoration:underline;'}'>{html.escape(ch)}</span>")
        else:
            cikti.append(html.escape(ch))
    return ("<div style='font-family:ui-monospace,Menlo,Consolas,monospace;font-size:1.05rem;"
            "line-height:1.7;word-break:break-word'>" + "".join(cikti) + "</div>")
