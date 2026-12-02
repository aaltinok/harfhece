# -*- coding: utf-8 -*-
"""
cekirdek.py
Türkçe harf/hece istatistiği ve klasik şifre analizi çekirdeği.

Saf Python'dur (Streamlit, pandas, plotly gerektirmez); bu sayede birim testlerle
sınanabilir ve arayüzden bağımsız çalışır.

Araştırma sorusu:
    Türkçenin harf ve hece düzeyindeki istatistiksel yapısı, klasik şifrelerin
    kırılma başarısını ve gereken metin uzunluğunu nasıl etkiler?
"""
from __future__ import annotations

import json
import math
import random
import re
from collections import Counter, defaultdict
from functools import cached_property, lru_cache
from pathlib import Path

# --------------------------------------------------------------------------
# 1. Sabitler
# --------------------------------------------------------------------------
ALFABE = "abcçdefgğhıijklmnoöprsştuüvyz"
N = len(ALFABE)                      # 29
IDX = {h: i for i, h in enumerate(ALFABE)}
SINIR = N                            # n-gram tablolarında kelime sınırı simgesi
M = N + 1                            # tablo genişliği (29 harf + sınır)
UNLULER = frozenset("aeıioöuü")
KALIN = frozenset("aıou")
INCE = frozenset("eiöü")
KALIPLAR = ("V", "CV", "VC", "CVC", "VCC", "CVCC")   # Türkçenin 6 hece kalıbı

HARF_ADI = {
    "a": "a", "b": "be", "c": "ce", "ç": "çe", "d": "de", "e": "e", "f": "fe",
    "g": "ge", "ğ": "yu-mu-şak-ge", "h": "he", "ı": "ı", "i": "i", "j": "je",
    "k": "ke", "l": "le", "m": "me", "n": "ne", "o": "o", "ö": "ö", "p": "pe",
    "r": "re", "s": "se", "ş": "şe", "t": "te", "u": "u", "ü": "ü", "v": "ve",
    "y": "ye", "z": "ze",
}

_TR = str.maketrans({"I": "ı", "İ": "i", "Â": "a", "â": "a", "Î": "i", "î": "i",
                     "Û": "u", "û": "u"})

YONTEM_ADLARI = {
    "tek_harf": "Tek harf frekansı",
    "ki_kare": "Ki-kare",
    "bigram": "Harf ikilisi (bigram)",
    "hece": "Hece modeli",
    "sozluk": "Sözlük isabeti",
    "bigram_hece": "Bigram + hece",
}

ORNEK_METIN = (
    "Dil, insanların düşüncelerini ve duygularını başkalarına aktarmak için kullandığı en önemli araçtır. "
    "Türkçe, eklemeli bir dildir ve kelimeler kök ile eklerden oluşur. Bu yapı sayesinde tek bir kökten çok "
    "sayıda yeni kelime türetilebilir. Her kelime bir ya da daha fazla heceden oluşur ve hecelerin dizilişi "
    "ses uyumu kurallarına bağlıdır. Öğrenciler okulda kitap okuyarak, yazı yazarak ve arkadaşlarıyla "
    "konuşarak dilin kurallarını öğrenir. "
    "Eski çağlardan beri insanlar mesajlarını gizlemek için şifreleme yöntemleri kullanmıştır. En eski "
    "yöntemlerden biri, alfabedeki her harfi belirli bir sayı kadar kaydırmaktır. Bu yönteme Sezar şifresi "
    "denir. Ancak her dilin harfleri aynı sıklıkla kullanılmaz. Türkçede a ve e harfleri çok sık geçerken j "
    "ve ö harfleri oldukça nadirdir. Şifreyi çözmek isteyen kişi, şifreli metindeki harflerin sayısını sayar "
    "ve en sık geçen sembolü dildeki en sık harfle eşleştirmeye çalışır. Bu yönteme frekans analizi adı verilir. "
    "Metin ne kadar uzunsa istatistikler o kadar güvenilir olur. Kısa bir mesajda harflerin dağılımı dilin "
    "gerçek dağılımından çok farklı olabilir. Bu yüzden kısa mesajları çözmek çok daha zordur. Şifreleme "
    "yapanlar da bu zayıflığı bilir ve sık kullanılan harflere birden fazla sembol vererek frekansları "
    "saklamaya çalışır. Bilgisayarlar sayesinde artık milyonlarca anahtarı birkaç saniyede denemek mümkündür. "
    "Okulumuzdaki bilişim kulübü, Türkçenin sesleri ve heceleri üzerinde bir araştırma yapıyor. Kulüp üyeleri "
    "sözlükteki bütün kelimeleri heceleyerek hangi hece yapılarının daha çok kullanıldığını hesaplıyor. "
    "Kelimelerin çoğu iki ya da üç heceden oluşur. Bu bilgiler hem dil bilimcilere hem de şifre çözmek "
    "isteyenlere yardımcı olur çünkü doğal bir dilin düzeni rastgele bir dizinin düzenine hiç benzemez."
)


# --------------------------------------------------------------------------
# 2. Metin temizleme ve veri okuma
# --------------------------------------------------------------------------
def tr_kucult(s: str) -> str:
    """Türkçeye uygun küçültme (I→ı, İ→i) ve şapkalı harfleri (â,î,û) sadeleştirme."""
    return s.translate(_TR).lower()


def temizle(kelime: str) -> str:
    """Yalnızca 29 harfi tutar."""
    return "".join(h for h in tr_kucult(kelime) if h in IDX)


def kelimelere_ayir(metin: str):
    """Metni kelimelere ayırır. Alfabe dışı harf (q, w, x…) içeren kelimeler atılır.
    Döner: (kelime listesi, atılan kelime sayısı)."""
    sonuc, atilan = [], 0
    for t in re.findall(r"[^\W\d_]+", tr_kucult(metin)):
        if all(h in IDX for h in t):
            sonuc.append(t)
        else:
            atilan += 1
    return sonuc, atilan


def _coz(ham: bytes) -> str:
    for kod in ("utf-8-sig", "cp1254"):
        try:
            return ham.decode(kod)
        except UnicodeDecodeError:
            continue
    return ham.decode("utf-8", errors="replace")


def sozluk_ayikla(ham: bytes):
    """TDK sözlük dosyasını okur (JSON dizisi ya da satır satır JSON).
    Döner: (benzersiz kelime listesi, bilgi sözlüğü, köken sözlüğü)."""
    metin = _coz(ham).strip()
    veri = []
    try:
        veri = json.loads(metin)
        if isinstance(veri, dict):
            liste = next((v for v in veri.values() if isinstance(v, list)), None)
            veri = liste if liste is not None else []
    except json.JSONDecodeError:
        veri = []
        for satir in metin.splitlines():
            satir = satir.strip().rstrip(",")
            if not satir or satir in ("[", "]"):
                continue
            try:
                veri.append(json.loads(satir))
            except json.JSONDecodeError:
                continue

    gorulen, kelimeler, koken = set(), [], {}
    bilgi = {"ham_madde": 0, "atilan": 0, "cok_kelimeli": 0}
    for oge in veri:
        if isinstance(oge, dict):
            madde = oge.get("madde") or oge.get("kelime") or oge.get("word") or ""
            lisan = oge.get("lisan") or oge.get("koken") or oge.get("etimoloji") or ""
        else:
            madde, lisan = str(oge), ""
        if not madde:
            continue
        bilgi["ham_madde"] += 1
        parcalar, atilan = kelimelere_ayir(madde)
        bilgi["atilan"] += atilan
        if len(parcalar) > 1:
            bilgi["cok_kelimeli"] += 1
        for p in parcalar:
            if len(p) >= 2 and p not in gorulen:
                gorulen.add(p)
                kelimeler.append(p)
                if lisan and isinstance(lisan, str):
                    koken[p] = lisan
    bilgi["kelime"] = len(kelimeler)
    return kelimeler, bilgi, koken


# --------------------------------------------------------------------------
# 3. Heceleme
# --------------------------------------------------------------------------
@lru_cache(maxsize=300_000)
def _hecele_t(k: str) -> tuple:
    """Kural motoru. Giriş temizlenmiş küçük harfli kelimedir.
    İki ünlü arasında: 0–1 ünsüz → ünsüz sonraki heceye; ≥2 ünsüz → son ünsüz sonraki
    heceye, öncekiler önceki heceye (tür-kçe, ens-ti-tü, ilk-ba-har)."""
    poz = [i for i, h in enumerate(k) if h in UNLULER]
    if not poz:
        return (k,) if k else ()
    heceler, bas = [], 0
    for m, s in zip(poz, poz[1:]):
        fark = s - m - 1
        sinir = m + 1 if fark <= 1 else s - 1
        heceler.append(k[bas:sinir])
        bas = sinir
    heceler.append(k[bas:])
    return tuple(heceler)


def kural_hecele(kelime: str) -> list:
    return list(_hecele_t(temizle(kelime)))


def hecele(kelime: str, istisna: dict | None = None) -> list:
    """Kullanıcı istisnası > ünlüsüz kısaltma (harf adları) > kural motoru."""
    k = temizle(kelime)
    if not k:
        return []
    if istisna and k in istisna:
        return list(istisna[k])
    if not any(h in UNLULER for h in k):
        return [HARF_ADI[h] for h in k]
    return list(_hecele_t(k))


def kalip(hece: str) -> str:
    return "".join("V" if c in UNLULER else "C" for c in hece)


def kalip_gecerli(hece: str) -> bool:
    return kalip(hece) in KALIPLAR


def uyumsuzluk_nedenleri(kelime: str) -> list:
    """Kelimenin 'öz Türkçe kalıbına' uymayan yönlerini otomatik bulur (ipucu niteliğinde)."""
    k = temizle(kelime)
    neden = []
    if len(k) >= 2 and k[0] not in UNLULER and k[1] not in UNLULER:
        neden.append("kelime başında ünsüz kümesi")
    son = 0
    for h in reversed(k):
        if h in UNLULER:
            break
        son += 1
    if son >= 3:
        neden.append("kelime sonunda üç ünsüz")
    dis = [h for h in _hecele_t(k) if not kalip_gecerli(h)]
    if dis:
        neden.append("6 kalıp dışı hece: " + ", ".join(f"{h} ({kalip(h)})" for h in dis[:3]))
    unluler = [h for h in k if h in UNLULER]
    if any(h in KALIN for h in unluler) and any(h in INCE for h in unluler):
        neden.append("büyük ünlü uyumuna aykırı")
    return neden


# --------------------------------------------------------------------------
# 4. İstatistik fonksiyonları
# --------------------------------------------------------------------------
def harf_sayac(kelimeler) -> Counter:
    c = Counter()
    for k in kelimeler:
        c.update(k)
    return c


def yuzdeler(sayac: Counter, anahtarlar=ALFABE) -> dict:
    t = sum(sayac.get(a, 0) for a in anahtarlar) or 1
    return {a: 100.0 * sayac.get(a, 0) / t for a in anahtarlar}


def konum_sayaclari(kelimeler) -> dict:
    """harf -> (başta, ortada, sonda). Tek harfli kelimeler dışarıda bırakılır."""
    bas, orta, son = Counter(), Counter(), Counter()
    for k in kelimeler:
        if len(k) < 2:
            continue
        bas[k[0]] += 1
        son[k[-1]] += 1
        orta.update(k[1:-1])
    return {h: (bas[h], orta[h], son[h]) for h in ALFABE}


def ngram_sayac(kelimeler, n: int) -> Counter:
    c = Counter()
    for k in kelimeler:
        for i in range(len(k) - n + 1):
            c[k[i:i + n]] += 1
    return c


def entropi(sayac) -> float:
    t = sum(sayac.values())
    if t == 0:
        return 0.0
    return -sum(v / t * math.log2(v / t) for v in sayac.values() if v)


def kosullu_entropi(ngramlar: Counter) -> float:
    """H(X_n | X_1…X_{n-1}) — n-gram sayaçlarından (kelime içi)."""
    ctx = Counter()
    for g, c in ngramlar.items():
        ctx[g[:-1]] += c
    t = sum(ngramlar.values())
    if t == 0:
        return 0.0
    return -sum(c / t * math.log2(c / ctx[g[:-1]]) for g, c in ngramlar.items() if c)


def fazlalik(h: float) -> float:
    """Dilin fazlalığı R = 1 − H / log2(29)."""
    return 1.0 - h / math.log2(N)


def benzersizlik_mesafesi(h: float):
    """Tek alfabeli yerine koyma için U = log2(29!) / (log2(29) − H)."""
    d = math.log2(N) - h
    if d <= 0:
        return None
    return math.log2(math.factorial(N)) / d


def ic_idx(dizi) -> float:
    """Çakışma indeksi (indeks listesi için)."""
    n = len(dizi)
    if n < 2:
        return 0.0
    c = Counter(dizi)
    return sum(v * (v - 1) for v in c.values()) / (n * (n - 1))


def ic_beklenen(yuzde: dict) -> float:
    t = sum(yuzde.values()) or 1
    return sum((v / t) ** 2 for v in yuzde.values())


def hece_listesi(kelimeler) -> list:
    return [_hecele_t(k) for k in kelimeler]


def wilson(k: int, n: int, z: float = 1.96):
    """Başarı oranı ve %95 Wilson güven aralığı."""
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    m = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, m - h), min(1.0, m + h)


# --------------------------------------------------------------------------
# 5. N-gram log tabloları (Dirichlet yumuşatmalı), kelime sınırı simgeli
# --------------------------------------------------------------------------
def ngram_tablolari(kelimeler, alfa: float = 1.0):
    """Döner: (lt1[30], lt2[30*30], lt3[30*30*30]) — doğal logaritma.
    lt2[b*M+c] = log P(c|b), lt3[(a*M+b)*M+c] = log P(c|a,b); sınır simgesi = 29."""
    B = SINIR
    c1 = [0] * M
    c2 = [0] * (M * M)
    c3 = [0] * (M ** 3)
    for w in kelimeler:
        s = [B, B] + [IDX[h] for h in w] + [B]
        for i in range(2, len(s)):
            a, b, c = s[i - 2], s[i - 1], s[i]
            c3[(a * M + b) * M + c] += 1
            c2[b * M + c] += 1
            c1[c] += 1
    t1 = sum(c1) + 0.5 * M
    p1 = [(x + 0.5) / t1 for x in c1]
    p2 = [0.0] * (M * M)
    for b in range(M):
        ctx = sum(c2[b * M:(b + 1) * M])
        for c in range(M):
            p2[b * M + c] = (c2[b * M + c] + alfa * p1[c]) / (ctx + alfa)
    p3 = [0.0] * (M ** 3)
    for a in range(M):
        for b in range(M):
            base = (a * M + b) * M
            ctx = sum(c3[base:base + M])
            for c in range(M):
                p3[base + c] = (c3[base + c] + alfa * p2[b * M + c]) / (ctx + alfa)
    lg = math.log
    return [lg(x) for x in p1], [lg(x) for x in p2], [lg(x) for x in p3]


# --------------------------------------------------------------------------
# 6. Şifreler
# --------------------------------------------------------------------------
def sezar_sifrele(metin: str, k: int) -> str:
    return "".join(ALFABE[(IDX[h] + k) % N] if h in IDX else h for h in metin)


def sezar_coz(metin: str, k: int) -> str:
    return sezar_sifrele(metin, -k)


def vigenere_sifrele(metin: str, anahtar: str, ters: bool = False) -> str:
    a = [IDX[h] for h in temizle(anahtar)]
    if not a:
        return metin
    i, cikti = 0, []
    for ch in metin:
        if ch in IDX:
            d = a[i % len(a)]
            cikti.append(ALFABE[(IDX[ch] + (-d if ters else d)) % N])
            i += 1
        else:
            cikti.append(ch)
    return "".join(cikti)


def vigenere_coz(metin: str, anahtar: str) -> str:
    return vigenere_sifrele(metin, anahtar, ters=True)


def rastgele_anahtar(rng: random.Random) -> list:
    """plain → cipher permütasyonu."""
    p = list(range(N))
    rng.shuffle(p)
    return p


def yerine_sifrele(metin: str, anahtar: list) -> str:
    return "".join(ALFABE[anahtar[IDX[h]]] if h in IDX else h for h in metin)


def anahtar_tersi(anahtar: list) -> list:
    t = [0] * N
    for p, c in enumerate(anahtar):
        t[c] = p
    return t


def anahtar_uygula(metin: str, cozum: list) -> str:
    """cozum: cipher → plain permütasyonu."""
    return "".join(ALFABE[cozum[IDX[h]]] if h in IDX else h for h in metin)


def harf_dogrulugu(a: str, b: str) -> float:
    """İki metindeki harf konumlarının eşleşme oranı (boşluklar sayılmaz)."""
    pa = [x for x in a if x in IDX]
    pb = [x for x in b if x in IDX]
    n = min(len(pa), len(pb))
    return sum(1 for i in range(n) if pa[i] == pb[i]) / n if n else 0.0


# ---- Homofonik --------------------------------------------------------------
def homofonik_tablo(yuzde: dict, n_sembol: int) -> dict:
    """Her harfe en az 1 sembol; kalanlar frekansla orantılı (en büyük kalan yöntemi).
    Döner: harf -> [sembol numaraları]."""
    n_sembol = max(n_sembol, N)
    toplam = sum(yuzde.values()) or 1
    kalan = n_sembol - N
    ham = {h: yuzde.get(h, 0) / toplam * kalan for h in ALFABE}
    adet = {h: 1 + int(ham[h]) for h in ALFABE}
    eksik = n_sembol - sum(adet.values())
    for h in sorted(ALFABE, key=lambda x: ham[x] - int(ham[x]), reverse=True)[:eksik]:
        adet[h] += 1
    tablo, sira = {}, 0
    for h in ALFABE:
        tablo[h] = list(range(sira, sira + adet[h]))
        sira += adet[h]
    return tablo


def homofonik_sifrele(metin: str, tablo: dict, tohum: int = 0) -> list:
    """Döner: kelime listesi; her kelime sembol numaraları listesidir."""
    rng = random.Random(tohum)
    return [[rng.choice(tablo[h]) for h in w if h in tablo] for w in metin.split()]


def homofonik_coz(kelimeler: list, tablo: dict) -> str:
    ters = {s: h for h, ss in tablo.items() for s in ss}
    return " ".join("".join(ters[s] for s in w) for w in kelimeler)


def sembol_metni(kelimeler: list, genislik: int = 2) -> str:
    return "  ".join(" ".join(f"{s:0{genislik}d}" for s in w) for w in kelimeler)


def sembol_ozeti(tokenlar: list) -> dict:
    """Düz sembol listesi için: adet, farklı, tekil oranı, entropi, IC, en sık sembol payı."""
    n = len(tokenlar)
    c = Counter(tokenlar)
    tekil = sum(1 for v in c.values() if v == 1)
    return {
        "adet": n, "farkli": len(c),
        "tekil_oran": tekil / len(c) if c else 0.0,
        "entropi": entropi(c), "ic": ic_idx(tokenlar),
        "en_sik_pay": max(c.values()) / n if n else 0.0,
    }


def hece_kodu_sifrele(kelimeler: list, rng: random.Random):
    """Her farklı heceye rastgele bir numara. Döner: (token kelimeleri, tablo)."""
    heceler = sorted({h for k in kelimeler for h in _hecele_t(k)})
    ids = list(range(len(heceler)))
    rng.shuffle(ids)
    tablo = dict(zip(heceler, ids))
    return [[tablo[h] for h in _hecele_t(k)] for k in kelimeler], tablo


# --------------------------------------------------------------------------
# 7. Model: veriye bağlı tüm istatistikler ve çözücüler
# --------------------------------------------------------------------------
class Model:
    """Sözlük kelimeleri (betimsel istatistik için tümü, deneyler için %80 eğitim /
    %20 sınama bölünmesi) ve doğal metinden oluşur."""

    def __init__(self, sozluk, dogal=None, kaynak="", dogal_kaynak="",
                 uyarilar=None, koken=None, tohum=42):
        self.tum = list(sozluk)
        self.dogal = list(dogal or [])
        self.kaynak, self.dogal_kaynak = kaynak, dogal_kaynak
        self.uyarilar = list(uyarilar or [])
        self.koken = koken or {}
        self.tohum = tohum
        rng = random.Random(tohum)
        idx = list(range(len(self.tum)))
        rng.shuffle(idx)
        if len(self.tum) >= 200:
            kes = int(len(idx) * 0.8)
            self.egitim = [self.tum[i] for i in idx[:kes]]
            self.sinama = [self.tum[i] for i in idx[kes:]]
            self.bolunmus = True
        else:
            self.egitim, self.sinama = self.tum, self.tum
            self.bolunmus = False

    # ---- betimsel (tüm sözlük) ----
    @cached_property
    def harf_sayac(self): return harf_sayac(self.tum)

    @cached_property
    def harf_yuzde(self): return yuzdeler(self.harf_sayac)

    @cached_property
    def konum(self): return konum_sayaclari(self.tum)

    @cached_property
    def bigram(self): return ngram_sayac(self.tum, 2)

    @cached_property
    def trigram(self): return ngram_sayac(self.tum, 3)

    @cached_property
    def dogal_yuzde(self):
        return yuzdeler(harf_sayac(self.dogal)) if self.dogal else None

    @cached_property
    def heceler(self): return hece_listesi(self.tum)

    @cached_property
    def hece_sayac(self): return Counter(h for hs in self.heceler for h in hs)

    @cached_property
    def kalip_sayac(self):
        c = Counter()
        for h, v in self.hece_sayac.items():
            c[kalip(h)] += v
        return c

    @cached_property
    def hece_adedi_sayac(self): return Counter(len(hs) for hs in self.heceler)

    @cached_property
    def ortalama_hece(self):
        return sum(len(h) for h in self.heceler) / len(self.heceler) if self.heceler else 0.0

    @cached_property
    def entropiler(self) -> dict:
        h0 = entropi(self.harf_sayac)
        h1 = kosullu_entropi(self.bigram)
        h2 = kosullu_entropi(self.trigram)
        return {"H0": h0, "H1": h1, "H2": h2, "hece": entropi(self.hece_sayac)}

    @cached_property
    def ic_ref(self): return ic_beklenen(self.harf_yuzde)

    @cached_property
    def kural_disi(self) -> list:
        """6 kalıp dışı hece içeren kelimeler: (kelime, nedenler)."""
        sonuc = []
        for k, hs in zip(self.tum, self.heceler):
            if any(not kalip_gecerli(h) for h in hs):
                sonuc.append((k, uyumsuzluk_nedenleri(k)))
        return sonuc

    # ---- deney modeli (yalnız eğitim bölümü) ----
    @cached_property
    def egitim_yuzde(self): return yuzdeler(harf_sayac(self.egitim))

    @cached_property
    def egitim_ic(self): return ic_beklenen(self.egitim_yuzde)

    @cached_property
    def tablolar(self): return ngram_tablolari(self.egitim)

    @cached_property
    def lt1(self): return self.tablolar[0]

    @cached_property
    def lt2(self): return self.tablolar[1]

    @cached_property
    def lt3(self): return self.tablolar[2]

    @cached_property
    def ref_sira(self) -> list:
        y = self.egitim_yuzde
        return sorted(range(N), key=lambda i: -y[ALFABE[i]])

    @cached_property
    def hece_lp(self):
        c = Counter(h for k in self.egitim for h in _hecele_t(k))
        t, v, e = sum(c.values()), len(c), 0.01
        payda = t + e * (v + 1)
        return {h: math.log((n + e) / payda) for h, n in c.items()}, math.log(e / payda)

    @cached_property
    def hece_ort_uzunluk(self):
        harf = sum(len(k) for k in self.egitim)
        hece = sum(len(_hecele_t(k)) for k in self.egitim)
        return harf / hece if hece else 2.5

    @cached_property
    def egitim_kumesi(self): return frozenset(self.egitim)

    # ---- örnek pencere ----
    def pencere(self, uzunluk: int, kaynak: str, rng: random.Random) -> str:
        """Yaklaşık `uzunluk` harflik, boşluklarla ayrılmış metin. kaynak: 'dogal' | 'sinama'."""
        if kaynak == "dogal" and self.dogal:
            kel = self.dogal
            i = rng.randrange(len(kel))
            secilen, say = [], 0
            while say < uzunluk:
                w = kel[i % len(kel)]
                secilen.append(w)
                say += len(w)
                i += 1
        else:
            secilen, say = [], 0
            while say < uzunluk:
                w = rng.choice(self.sinama)
                secilen.append(w)
                say += len(w)
        metin = " ".join(secilen)
        # tam `uzunluk` harfe kırp
        sayac, cikti = 0, []
        for ch in metin:
            if ch in IDX:
                if sayac == uzunluk:
                    break
                sayac += 1
            cikti.append(ch)
        return "".join(cikti).strip()

    # ---- puanlayıcılar ----
    def _bigram_puani(self, kelimeler_idx) -> float:
        lt, s = self.lt2, 0.0
        for w in kelimeler_idx:
            a = SINIR
            for c in w:
                s += lt[a * M + c]
                a = c
            s += lt[a * M + SINIR]
        return s

    def _hece_puani(self, kelimeler_str) -> float:
        """Hece başına ortalama log-olasılık × (harf sayısı / ortalama hece uzunluğu).
        Toplam yerine ortalama kullanılır; aksi hâlde az hece üreten bozuk adaylar ödüllendirilir."""
        d, taban = self.hece_lp
        top, n_hece, harf = 0.0, 0, 0
        for w in kelimeler_str:
            harf += len(w)
            for h in _hecele_t(w):
                top += d.get(h, taban)
                n_hece += 1
        if n_hece == 0:
            return taban * harf
        return top / n_hece * (harf / self.hece_ort_uzunluk)

    def sezar_puanlari(self, sifreli: str, yontem: str) -> list:
        """29 kaydırma için puan (yüksek = daha iyi). Kaydırma k: çözüm = harf − k."""
        cw = [[IDX[h] for h in w if h in IDX] for w in sifreli.split()]
        cw = [w for w in cw if w]
        toplam = sum(len(w) for w in cw)
        p1 = [self.egitim_yuzde[h] / 100.0 for h in ALFABE]
        puanlar = []
        for k in range(N):
            aday = [[(c - k) % N for c in w] for w in cw]
            if yontem == "tek_harf":
                s = sum(self.lt1[c] for w in aday for c in w)
            elif yontem == "ki_kare":
                say = Counter(c for w in aday for c in w)
                s = -sum((say.get(i, 0) - p1[i] * toplam) ** 2 / max(p1[i] * toplam, 1e-9)
                         for i in range(N))
            elif yontem == "bigram":
                s = self._bigram_puani(aday)
            else:
                str_aday = ["".join(ALFABE[c] for c in w) for w in aday]
                if yontem == "hece":
                    s = self._hece_puani(str_aday)
                elif yontem == "sozluk":
                    vurus = sum(1 for w in str_aday if w in self.egitim_kumesi)
                    s = vurus + 1e-4 * self._bigram_puani(aday)
                elif yontem == "bigram_hece":
                    s = self._bigram_puani(aday) + self._hece_puani(str_aday)
                else:
                    raise ValueError(yontem)
            puanlar.append(s)
        return puanlar

    def sezar_kir(self, sifreli: str, yontem: str = "bigram_hece"):
        p = self.sezar_puanlari(sifreli, yontem)
        k = max(range(N), key=lambda i: p[i])
        return k, p

    # ---- Vigenère ----
    def vigenere_ic_profili(self, sifreli: str, maks: int = 12) -> list:
        harfler = [IDX[h] for h in sifreli if h in IDX]
        sonuc = []
        for L in range(1, maks + 1):
            ics = [ic_idx(harfler[j::L]) for j in range(L) if len(harfler[j::L]) >= 2]
            sonuc.append((L, sum(ics) / len(ics) if ics else 0.0))
        return sonuc

    def vigenere_kir(self, sifreli: str, maks: int = 12):
        """Çakışma indeksiyle anahtar uzunluğu + sütun başına ki-kare ile anahtar harfleri."""
        profil = self.vigenere_ic_profili(sifreli, maks)
        esik = (self.egitim_ic + 1.0 / N) / 2
        L = next((l for l, v in profil if v >= esik), max(profil, key=lambda t: t[1])[0])
        harfler = [IDX[h] for h in sifreli if h in IDX]
        anahtar = []
        for j in range(L):
            kol = "".join(ALFABE[c] for c in harfler[j::L])
            if not kol:
                anahtar.append("a")
                continue
            p = self.sezar_puanlari(kol, "ki_kare")
            anahtar.append(ALFABE[max(range(N), key=lambda i: p[i])])
        return "".join(anahtar), L, profil

    # ---- tek alfabeli yerine koyma: tepe tırmanma ----
    def yerine_kir(self, sifreli: str, yeniden: int = 3, tohum: int = 0, max_tur: int = 40):
        """Rastgele yeniden başlatmalı tepe tırmanma; puan = kelime sınırlı trigram log-olasılığı.
        Döner: dict(anahtar=cipher→plain, cozum, skor, gecmis)."""
        rng = random.Random(tohum)
        kel = [[IDX[h] for h in w if h in IDX] for w in sifreli.split()]
        kel = [w for w in kel if w]
        lt, B = self.lt3, SINIR
        sembol_kelime = defaultdict(set)
        for wi, w in enumerate(kel):
            for c in set(w):
                sembol_kelime[c].add(wi)
        var = sorted(sembol_kelime)
        var_k = set(var)

        def kp(w, k):
            a = b = B
            s = 0.0
            for c in w:
                p = k[c]
                s += lt[(a * M + b) * M + p]
                a, b = b, p
            return s + lt[(a * M + b) * M + B]

        sayim = Counter(c for w in kel for c in w)
        sifre_sira = [c for c, _ in sayim.most_common()] + [c for c in range(N) if c not in sayim]
        k0 = [0] * N
        for c, p in zip(sifre_sira, self.ref_sira):
            k0[c] = p

        def tirman(k, gecmis):
            ws = [kp(w, k) for w in kel]
            top = sum(ws)
            for _ in range(max_tur):
                iyi = False
                ciftler = [(i, j) for i in var for j in range(N)
                           if j != i and (j not in var_k or i < j)]
                rng.shuffle(ciftler)
                for i, j in ciftler:
                    k[i], k[j] = k[j], k[i]
                    et = sembol_kelime[i] | sembol_kelime.get(j, set())
                    eski = sum(ws[x] for x in et)
                    yeni = {x: kp(kel[x], k) for x in et}
                    ys = sum(yeni.values())
                    if ys > eski + 1e-9:
                        for x, v in yeni.items():
                            ws[x] = v
                        top += ys - eski
                        iyi = True
                    else:
                        k[i], k[j] = k[j], k[i]
                gecmis.append(top)
                if not iyi:
                    break
            return top

        en_iyi, en_k, gecmis = -1e18, None, []
        for r in range(max(1, yeniden)):
            if r == 0 or en_k is None:
                k = k0[:]
            elif r % 2 == 1:
                k = en_k[:]
                for _ in range(6):
                    a, b = rng.sample(range(N), 2)
                    k[a], k[b] = k[b], k[a]
            else:
                k = list(range(N))
                rng.shuffle(k)
            s = tirman(k, gecmis)
            if s > en_iyi:
                en_iyi, en_k = s, k[:]
        return {"anahtar": en_k, "cozum": anahtar_uygula(sifreli, en_k),
                "skor": en_iyi, "gecmis": gecmis}

    # ---- şifre türü tanılama ----
    @cached_property
    def referans_bigram(self):
        """Düz Türkçe pencerelerde harf başına ortalama bigram log-olasılığı (ort, sapma)."""
        rng = random.Random(7)
        degerler = []
        for _ in range(60):
            w = self.pencere(80, "sinama", rng).split()
            idx = [[IDX[h] for h in x] for x in w]
            n = sum(len(x) for x in idx) or 1
            degerler.append(self._bigram_puani(idx) / n)
        ort = sum(degerler) / len(degerler)
        sd = math.sqrt(sum((d - ort) ** 2 for d in degerler) / len(degerler))
        return ort, max(sd, 1e-6)

    def sifre_turu_tani(self, metin: str) -> dict:
        harfler = [IDX[h] for h in tr_kucult(metin) if h in IDX]
        bosluksuz = [c for c in metin if not c.isspace()]
        alfabe_disi = [c for c in bosluksuz if tr_kucult(c) not in IDX]
        sonuc = {"harf": len(harfler), "ic": ic_idx(harfler),
                 "farkli_sembol": len(set(bosluksuz)),
                 "entropi": entropi(Counter(bosluksuz)),
                 "ic_ref": self.egitim_ic, "ic_rastgele": 1.0 / N}
        if len(bosluksuz) < 20:
            sonuc.update(tahmin="Yetersiz uzunluk", aciklama="En az 20–30 karakter gerekir.")
            return sonuc
        if len(alfabe_disi) >= 0.3 * len(bosluksuz):
            sayilar = re.findall(r"\d+", metin)
            if len(sayilar) >= 10 and sum(c.isdigit() for c in bosluksuz) >= 0.6 * len(bosluksuz):
                sembol_say = len(set(sayilar))          # "07 12 45" gibi sayı grupları = semboller
            else:
                sembol_say = len(set(bosluksuz))
            if sembol_say > N:
                sonuc.update(tahmin="Homofonik şifre veya kod (çok sayıda sembol)",
                             aciklama=f"{sembol_say} farklı sembol var; 29 harften fazla olduğu "
                                      "için tek alfabeli yerine koyma olamaz.")
            else:
                sonuc.update(tahmin="Sembollü tek alfabeli yerine koyma",
                             aciklama=f"{sembol_say} farklı sembol var; frekans analizi uygulanabilir.")
            return sonuc
        esik = (self.egitim_ic + 1.0 / N) / 2
        if sonuc["ic"] < esik - 0.004:
            sonuc.update(tahmin="Çok alfabeli şifre (Vigenère benzeri) veya rastgele dizi",
                         aciklama="Çakışma indeksi Türkçe değerinin belirgin altında; "
                                  "anahtar uzunluğu IC profiliyle aranmalı.")
            return sonuc
        ort, sd = self.referans_bigram
        w = [[IDX[h] for h in x if h in IDX] for x in tr_kucult(metin).split()]
        w = [x for x in w if x]
        n = sum(len(x) for x in w) or 1
        d0 = self._bigram_puani(w) / n
        if d0 >= ort - 3 * sd:
            sonuc.update(tahmin="Düz Türkçe metin",
                         aciklama="Harf ikilileri Türkçe ile uyumlu; şifrelenmemiş görünüyor.")
            return sonuc
        k, p = self.sezar_kir(tr_kucult(metin), "bigram")
        d1 = p[k] / n
        if d1 >= ort - 3 * sd:
            sonuc.update(tahmin=f"Sezar şifresi (kaydırma {k})", sezar_k=k,
                         aciklama="Bir kaydırma metni Türkçe ikili dağılımına dönüştürüyor.")
        else:
            sonuc.update(tahmin="Tek alfabeli yerine koyma",
                         aciklama="IC Türkçeye yakın ama hiçbir kaydırma metni Türkçeleştirmiyor.")
        return sonuc


def model_olustur(yol=None, sozluk_bayt: bytes | None = None, metin_bayt: bytes | None = None) -> Model:
    """Veri kaynaklarından Model kurar. Sözlük yoksa yerleşik örnek metne düşer (uyarıyla)."""
    uyarilar, koken, bilgi = [], {}, {}
    if sozluk_bayt is None and yol and Path(yol).exists():
        sozluk_bayt = Path(yol).read_bytes()
        ad = Path(yol).name
    else:
        ad = "yüklenen sözlük"
    if sozluk_bayt:
        kelimeler, bilgi, koken = sozluk_ayikla(sozluk_bayt)
        if not kelimeler:
            uyarilar.append("Sözlük dosyası okundu ancak kelime çıkarılamadı; örnek veri kullanılıyor.")
        else:
            kaynak = f"TDK sözlüğü ({ad}): {bilgi['kelime']:,} kelime"
    else:
        kelimeler = []
    if not kelimeler:
        kelimeler, _ = kelimelere_ayir(ORNEK_METIN)
        kelimeler = [k for k in dict.fromkeys(kelimeler) if len(k) >= 2]
        kaynak = "Yerleşik örnek metin (yalnızca demo)"
        uyarilar.append("TDK sözlük dosyası bulunamadı: sonuçlar yalnızca demo amaçlıdır. "
                        "Gerçek analiz için veri/tdk_sozluk.json ekleyin veya kenar çubuğundan yükleyin.")
    if metin_bayt:
        dogal, atilan = kelimelere_ayir(_coz(metin_bayt))
        dogal_kaynak = f"Yüklenen metin: {len(dogal):,} kelime"
    else:
        dogal, _ = kelimelere_ayir(ORNEK_METIN)
        dogal_kaynak = f"Yerleşik örnek metin: {len(dogal):,} kelime"
    model = Model(kelimeler, dogal, kaynak, dogal_kaynak, uyarilar, koken)
    model.bilgi = bilgi
    return model


# --------------------------------------------------------------------------
# 8. Heceleme doğruluk testi (elle hazırlanmış altın veri — öğretmenle doğrulanmalı)
# --------------------------------------------------------------------------
_ALTIN_HAM = {
    "Öz Türkçe": (
        "ki-tap ka-lem o-kul an-ne a-ra-ba el-ma kar-deş ar-ka-daş ço-cuk çi-çek ke-le-bek pen-ce-re "
        "san-dal-ye öğ-ret-men öğ-ren-ci bil-gi-sa-yar mer-ha-ba dün-ya sı-nıf yağ-mur a-ğaç de-ğil "
        "göz-lük gök-yü-zü tür-ki-ye an-ka-ra is-tan-bul iz-mir ü-tü hay-van kır-mı-zı ye-şil ma-vi "
        "sa-rı be-yaz gü-neş a-yak-ka-bı bah-çe ça-lış-mak gel-mek ye-din-ci"),
    "Ünlü ardışık": "sa-at a-i-le şi-ir da-i-re ma-a-le-sef te-o-rem mu-a-vin sa-at-çi",
    "Üç ünsüz": "ilk-ba-har son-ba-har ens-ti-tü türk-çe alt-mış dört-lü kurt-lar",
    "Bileşik": ("il-ko-kul baş-kent ha-nı-me-li ge-ce-kon-du ku-zey-ba-tı gü-ney-do-ğu "
                "siv-ri-si-nek ilk-ba-har"),
    "Alıntı": ("prog-ram prob-lem stra-te-ji kris-tal kla-sik sis-tem tek-no-lo-ji te-le-viz-yon "
               "te-le-fon fo-toğ-raf krip-tog-ra-fi is-tas-yon de-mok-ra-si cum-hu-ri-yet hür-ri-yet "
               "dok-tor pro-fe-sör kam-yon bi-sik-let çi-ko-la-ta ga-ze-te klav-ye trak-tör"),
    "Tek heceli": "kırk dört sert kalp ilk alt üst at su ev göz tren plan stres spor grup fren gram kral",
}


def altin_veri() -> list:
    """[(kelime, doğru heceler listesi, kategori)] — yinelenenler elenir."""
    sonuc, gorulen = [], set()
    for kat, ham in _ALTIN_HAM.items():
        for j in ham.split():
            heceler = j.split("-")
            kelime = "".join(heceler)
            if kelime in gorulen:
                continue
            gorulen.add(kelime)
            sonuc.append((kelime, heceler, kat))
    return sonuc


def heceleme_dogrulugu(fonksiyon=None, istisna=None) -> dict:
    """Altın veri üzerinde doğruluk. Döner: genel, kategori başına, hata listesi."""
    f = fonksiyon or (lambda k: hecele(k, istisna))
    kat, hatalar = defaultdict(lambda: [0, 0]), []
    dogru = toplam = 0
    for kelime, beklenen, k in altin_veri():
        cikti = f(kelime)
        kat[k][1] += 1
        toplam += 1
        if cikti == beklenen:
            kat[k][0] += 1
            dogru += 1
        else:
            hatalar.append({"kelime": kelime, "beklenen": "-".join(beklenen),
                            "üretilen": "-".join(cikti), "kategori": k})
    return {"genel": dogru / toplam if toplam else 0.0, "dogru": dogru, "toplam": toplam,
            "kategori": {k: (v[0], v[1]) for k, v in kat.items()}, "hatalar": hatalar}


# --------------------------------------------------------------------------
# 9. Deneyler (Monte Carlo)
# --------------------------------------------------------------------------
def _ilerle(cb, oran):
    if cb:
        cb(min(1.0, max(0.0, oran)))


def deney_sezar(model: Model, uzunluklar, tekrar=100, yontemler=None, kaynak="sinama",
                tohum=1, ilerleme=None) -> dict:
    """Doğru kaydırmanın bulunma oranı ~ metin uzunluğu, yönteme göre (%95 Wilson aralığıyla)."""
    yontemler = list(yontemler or YONTEM_ADLARI)
    if kaynak != "dogal" or not model.dogal:
        # Sınama kelimeleri eğitim sözlüğünde tanım gereği yoktur; sözlük isabeti yöntemi
        # bu kaynakta anlamsız olur, bu yüzden dışarıda bırakılır.
        yontemler = [y for y in yontemler if y != "sozluk"]
    rng = random.Random(tohum)
    sonuc = {y: [] for y in yontemler}
    toplam, bitti = len(uzunluklar) * tekrar, 0
    for L in uzunluklar:
        dogru = {y: 0 for y in yontemler}
        n = 0
        for _ in range(tekrar):
            duz = model.pencere(L, kaynak, rng)
            k = rng.randint(1, N - 1)
            c = sezar_sifrele(duz, k)
            n += 1
            for y in yontemler:
                if model.sezar_kir(c, y)[0] == k:
                    dogru[y] += 1
            bitti += 1
            _ilerle(ilerleme, bitti / toplam)
        for y in yontemler:
            p, lo, hi = wilson(dogru[y], n)
            sonuc[y].append({"uzunluk": L, "oran": p, "alt": lo, "ust": hi, "n": n})
    return sonuc


def deney_yerine(model: Model, uzunluklar, tekrar=3, yeniden=2, kaynak="sinama",
                 tohum=2, ilerleme=None) -> list:
    """Tek alfabeli yerine koyma: tepe tırmanmayla çözülen harf oranı ~ metin uzunluğu."""
    rng = random.Random(tohum)
    sonuc = []
    toplam, bitti = len(uzunluklar) * tekrar, 0
    for L in uzunluklar:
        oranlar = []
        for t in range(tekrar):
            duz = model.pencere(L, kaynak, rng)
            e = rastgele_anahtar(rng)
            c = yerine_sifrele(duz, e)
            r = model.yerine_kir(c, yeniden=yeniden, tohum=rng.randrange(10**6))
            oranlar.append(harf_dogrulugu(duz, r["cozum"]))
            bitti += 1
            _ilerle(ilerleme, bitti / toplam)
        ort = sum(oranlar) / len(oranlar)
        sd = math.sqrt(sum((o - ort) ** 2 for o in oranlar) / len(oranlar))
        sonuc.append({"uzunluk": L, "ortalama": ort, "sapma": sd,
                      "en_az": min(oranlar), "en_cok": max(oranlar), "n": len(oranlar)})
    return sonuc


def deney_vigenere(model: Model, anahtar_uzunluklari, uzunluklar, tekrar=15, kaynak="sinama",
                   tohum=3, ilerleme=None) -> dict:
    """Anahtarın tamamen doğru bulunma oranı ~ metin uzunluğu, anahtar uzunluğuna göre."""
    rng = random.Random(tohum)
    sonuc = {}
    toplam, bitti = len(anahtar_uzunluklari) * len(uzunluklar) * tekrar, 0
    for AL in anahtar_uzunluklari:
        satir = []
        for L in uzunluklar:
            dogru = 0
            for _ in range(tekrar):
                duz = model.pencere(L, kaynak, rng)
                anahtar = "".join(rng.choice(ALFABE) for _ in range(AL))
                c = vigenere_sifrele(duz, anahtar)
                tahmin, _, _ = model.vigenere_kir(c, maks=max(12, AL + 4))
                dogru += int(tahmin == anahtar)
                bitti += 1
                _ilerle(ilerleme, bitti / toplam)
            p, lo, hi = wilson(dogru, tekrar)
            satir.append({"uzunluk": L, "oran": p, "alt": lo, "ust": hi, "n": tekrar})
        sonuc[AL] = satir
    return sonuc


def deney_homofonik(model: Model, sembol_sayilari, uzunluk=1500, kaynak="sinama", tohum=4) -> list:
    """Sembol sayısı arttıkça sembol dağılımı düzleşir mi? (entropi, IC, en sık sembol payı)."""
    rng = random.Random(tohum)
    metin = model.pencere(uzunluk, kaynak, rng)
    cikti = []
    duz = [IDX[h] for h in metin if h in IDX]
    ref = {"sembol_sayisi": N, "ad": "Düz metin (harf)", "entropi": entropi(Counter(duz)),
           "ic": ic_idx(duz), "en_sik_pay": max(Counter(duz).values()) / len(duz)}
    cikti.append(ref)
    for ns in sembol_sayilari:
        tablo = homofonik_tablo(model.egitim_yuzde, ns)
        tok = [s for w in homofonik_sifrele(metin, tablo, tohum) for s in w]
        o = sembol_ozeti(tok)
        cikti.append({"sembol_sayisi": ns, "ad": f"Homofonik ({ns} sembol)", "entropi": o["entropi"],
                      "ic": o["ic"], "en_sik_pay": o["en_sik_pay"]})
    return cikti


def deney_hece_kodu(model: Model, uzunluklar, kaynak="sinama", tohum=5) -> list:
    """Harf düzeyi ile hece düzeyi kodlamanın tekrar eden sembol oranı (frekans analizi için
    gereken veri miktarının göstergesi)."""
    rng = random.Random(tohum)
    _, tablo = hece_kodu_sifrele(model.egitim, rng)
    sonuc = []
    for L in uzunluklar:
        metin = model.pencere(L, kaynak, rng)
        kel = metin.split()
        harf_tok = [IDX[h] for h in metin if h in IDX]
        hece_tok = [h for w in kel for h in _hecele_t(w)]
        ho = sembol_ozeti(harf_tok)
        so = sembol_ozeti(hece_tok)
        sonuc.append({"uzunluk": L, "harf_farkli": ho["farkli"], "hece_farkli": so["farkli"],
                      "harf_tekil": ho["tekil_oran"], "hece_tekil": so["tekil_oran"],
                      "harf_entropi": ho["entropi"], "hece_entropi": so["entropi"],
                      "hece_adedi": so["adet"], "harf_adedi": ho["adet"]})
    return sonuc


def sifre_entropi_karsilastirma(model: Model, uzunluk=1200, kaynak="sinama", tohum=6) -> list:
    """Aynı metnin farklı şifrelerdeki sembol başına entropisi."""
    rng = random.Random(tohum)
    metin = model.pencere(uzunluk, kaynak, rng)
    harfler = lambda s: [IDX[h] for h in s if h in IDX]
    satirlar = [("Düz metin", entropi(Counter(harfler(metin))))]
    satirlar.append(("Sezar", entropi(Counter(harfler(sezar_sifrele(metin, 7))))))
    satirlar.append(("Yerine koyma",
                     entropi(Counter(harfler(yerine_sifrele(metin, rastgele_anahtar(rng)))))))
    satirlar.append(("Vigenère (anahtar 6)",
                     entropi(Counter(harfler(vigenere_sifrele(metin, "kalemi"))))))
    tablo = homofonik_tablo(model.egitim_yuzde, 60)
    tok = [s for w in homofonik_sifrele(metin, tablo, tohum) for s in w]
    satirlar.append(("Homofonik (60 sembol)", entropi(Counter(tok))))
    satirlar.append(("Rastgele harf dizisi", math.log2(N)))
    return satirlar


def hece_gecis(heceler_listesi, top: int = 15):
    """En sık `top` hece arasındaki kelime içi ardışık geçiş sayıları. Döner: (etiketler, matris)."""
    c = Counter(h for hs in heceler_listesi for h in hs)
    en = [h for h, _ in c.most_common(top)]
    idx = {h: i for i, h in enumerate(en)}
    mat = [[0] * len(en) for _ in en]
    for hs in heceler_listesi:
        for a, b in zip(hs, hs[1:]):
            if a in idx and b in idx:
                mat[idx[a]][idx[b]] += 1
    return en, mat


def klavye_ozeti(yuzde: dict) -> dict:
    """Q ve F klavyede satırlara düşen harf payı (%)."""
    q = {"üst": "ertyuıopğü", "ana": "asdfghjklşi", "alt": "zcvbnmöç"}
    f = {"üst": "fgğıodrnhp", "ana": "uiaeütkmlyş", "alt": "jövcçzsb"}
    t = sum(yuzde.get(h, 0) for h in ALFABE) or 1
    return {ad: {s: sum(yuzde.get(h, 0) for h in hs) / t * 100 for s, hs in d.items()}
            for ad, d in (("Q", q), ("F", f))}
