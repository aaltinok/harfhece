# -*- coding: utf-8 -*-
"""Birim testleri. Çalıştırma:  python -m pytest -q   (ya da)   python testler/test_cekirdek.py"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cekirdek as ck


def _model():
    return ck.model_olustur(None, None, None)


# ---- metin temizleme -------------------------------------------------------
def test_buyuk_I_ve_sapkali_harfler():
    assert ck.tr_kucult("Iğdır") == "ığdır"
    assert ck.tr_kucult("İSTANBUL") == "istanbul"
    assert ck.temizle("ÇAĞRI") == "çağrı"
    assert ck.temizle("kâğıt") == "kağıt"
    assert ck.temizle("rüzgâr") == "rüzgar"
    assert ck.temizle("sükûnet") == "sükunet"


def test_kelimelere_ayir_yabanci_harf_atilir():
    kel, atilan = ck.kelimelere_ayir("Acı biber, taxi ve ağaç-ev")
    assert "acı" in kel and "biber" in kel and "ağaç" in kel
    assert "taxi" not in kel and atilan == 1


def test_sozluk_json_dizisi_ve_satir_satir():
    dizi = '[{"madde":"acı biber"},{"madde":"kâğıt","lisan":"Far."},{"madde":"a"}]'.encode("utf-8")
    kel, bilgi, koken = ck.sozluk_ayikla(dizi)
    assert kel == ["acı", "biber", "kağıt"] and koken["kağıt"] == "Far."
    jsonl = '{"madde":"elma"}\n{"madde":"armut"}\n'.encode("cp1254")
    kel2, _, _ = ck.sozluk_ayikla(jsonl)
    assert kel2 == ["elma", "armut"]


# ---- heceleme --------------------------------------------------------------
def test_eski_hatalar_duzeldi():
    assert ck.kural_hecele("türkçe") == ["türk", "çe"]
    assert ck.kural_hecele("ilkbahar") == ["ilk", "ba", "har"]
    assert ck.kural_hecele("enstitü") == ["ens", "ti", "tü"]
    assert ck.kural_hecele("kristal") == ["kris", "tal"]
    assert ck.kural_hecele("tren") == ["tren"]


def test_hecele_kisaltma_ve_istisna():
    assert ck.hecele("TBMM") == ["te", "be", "me", "me"]
    assert ck.hecele("başkent", {"başkent": ["başk", "ent"]}) == ["başk", "ent"]


def test_altin_veri_dogrulugu():
    r = ck.heceleme_dogrulugu()
    assert r["toplam"] >= 90
    assert r["genel"] == 1.0, r["hatalar"]


def test_kalip_ve_uyumsuzluk():
    assert ck.kalip("kırk") == "CVCC" and ck.kalip_gecerli("kırk")
    assert not ck.kalip_gecerli("kris")
    nedenler = " ".join(ck.uyumsuzluk_nedenleri("kristal"))
    assert "başında ünsüz kümesi" in nedenler
    assert any("uyumuna aykırı" in n for n in ck.uyumsuzluk_nedenleri("kitap"))


# ---- istatistik ------------------------------------------------------------
def test_entropi_ve_fazlalik():
    assert abs(ck.entropi({"a": 1, "b": 1}) - 1.0) < 1e-12
    assert abs(ck.fazlalik(__import__("math").log2(29))) < 1e-12
    m = _model()
    e = m.entropiler
    assert e["H0"] > e["H1"] >= e["H2"] - 1e-9          # bağlam entropiyi düşürür
    assert 0 < ck.benzersizlik_mesafesi(e["H0"]) < 1000


def test_ngram_tablolari_olasilik_toplami_1():
    import math
    m = _model()
    lt3 = m.lt3
    for a, b in [(ck.SINIR, ck.SINIR), (ck.IDX["a"], ck.IDX["r"])]:
        base = (a * ck.M + b) * ck.M
        assert abs(sum(math.exp(lt3[base + c]) for c in range(ck.M)) - 1) < 1e-9


# ---- şifreler --------------------------------------------------------------
def test_sezar_gidis_donus():
    for k in range(29):
        assert ck.sezar_coz(ck.sezar_sifrele("merhaba dünya ığş", k), k) == "merhaba dünya ığş"


def test_vigenere_gidis_donus():
    m = "ankara türkiyenin başkentidir"
    assert ck.vigenere_coz(ck.vigenere_sifrele(m, "kalem"), "kalem") == m


def test_yerine_koyma_gidis_donus():
    rng = random.Random(1)
    e = ck.rastgele_anahtar(rng)
    assert sorted(e) == list(range(29))
    c = ck.yerine_sifrele("merhaba dünya", e)
    assert ck.anahtar_uygula(c, ck.anahtar_tersi(e)) == "merhaba dünya"


def test_homofonik_tablo_ve_gercekten_homofonik():
    m = _model()
    tablo = ck.homofonik_tablo(m.egitim_yuzde, 60)
    assert sum(len(v) for v in tablo.values()) == 60
    assert all(len(v) >= 1 for v in tablo.values())       # hiçbir harf açıkta kalmaz
    tum = [s for v in tablo.values() for s in v]
    assert len(tum) == len(set(tum))                      # semboller çakışmaz
    assert len(tablo["a"]) > len(tablo["j"])              # sık harf = çok sembol
    s = ck.homofonik_sifrele("aaaaaaaaaaaaaaaaaaaa", tablo, 3)
    assert len({x for w in s for x in w}) > 1             # aynı harf farklı semboller alır
    duz = "merhaba dünya şeker ağaç"
    assert ck.homofonik_coz(ck.homofonik_sifrele(duz, tablo, 5), tablo) == duz


def test_hece_kodu():
    rng = random.Random(2)
    tok, tablo = ck.hece_kodu_sifrele(["kitap", "kalem"], rng)
    assert len(tok[0]) == 2 and len(set(tablo.values())) == len(tablo)


# ---- çözücüler -------------------------------------------------------------
def test_sezar_cozucu_uzun_metinde_dogru():
    m = _model()
    rng = random.Random(3)
    duz = m.pencere(150, "dogal", rng)
    for k in (3, 11, 20):
        c = ck.sezar_sifrele(duz, k)
        for y in ck.YONTEM_ADLARI:
            assert m.sezar_kir(c, y)[0] == k, (y, k)


def test_vigenere_cozucu():
    m = _model()
    rng = random.Random(4)
    duz = m.pencere(400, "dogal", rng)
    c = ck.vigenere_sifrele(duz, "kalem")
    anahtar, L, _ = m.vigenere_kir(c)
    assert L in (5, 10) and anahtar.startswith("kalem")


def test_yerine_cozucu_mekanigi():
    # Küçük örnek veriyle eğitim=sınama olduğundan bu test çözücünün mekaniğini doğrular.
    m = _model()
    rng = random.Random(5)
    duz = m.pencere(300, "dogal", rng)
    c = ck.yerine_sifrele(duz, ck.rastgele_anahtar(rng))
    r = m.yerine_kir(c, yeniden=3, tohum=1)
    assert ck.harf_dogrulugu(duz, r["cozum"]) > 0.9
    assert r["gecmis"] == sorted(r["gecmis"]) or len(r["gecmis"]) >= 1


def test_tani():
    m = _model()
    rng = random.Random(6)
    duz = m.pencere(200, "dogal", rng)
    assert "Düz Türkçe" in m.sifre_turu_tani(duz)["tahmin"]
    assert "Sezar" in m.sifre_turu_tani(ck.sezar_sifrele(duz, 5))["tahmin"]
    assert "yerine koyma" in m.sifre_turu_tani(ck.yerine_sifrele(duz, ck.rastgele_anahtar(rng)))["tahmin"]
    assert "Çok alfabeli" in m.sifre_turu_tani(ck.vigenere_sifrele(duz, "gizlianahtar"))["tahmin"]
    tablo = ck.homofonik_tablo(m.egitim_yuzde, 60)
    hom = ck.sembol_metni(ck.homofonik_sifrele(duz, tablo, 1))
    assert "Homofonik" in m.sifre_turu_tani(hom)["tahmin"]


def test_deneyler_calisir():
    m = _model()
    r = ck.deney_sezar(m, [10, 60], tekrar=10, yontemler=["bigram", "hece"])
    assert set(r) == {"bigram", "hece"} and 0 <= r["bigram"][0]["oran"] <= 1
    assert r["bigram"][1]["alt"] <= r["bigram"][1]["oran"] <= r["bigram"][1]["ust"]
    h = ck.deney_homofonik(m, [29, 60, 100], uzunluk=600)
    assert h[-1]["entropi"] > h[0]["entropi"]             # semboller arttıkça entropi artar
    hk = ck.deney_hece_kodu(m, [100, 400])
    assert hk[0]["hece_tekil"] >= hk[0]["harf_tekil"]
    assert len(ck.sifre_entropi_karsilastirma(m)) == 6


def test_klavye_ozeti():
    ozet = ck.klavye_ozeti({h: 1.0 for h in ck.ALFABE})
    for d in ozet.values():
        assert abs(sum(d.values()) - 100) < 1e-9


if __name__ == "__main__":      # pytest olmadan çalıştırma
    ad = [k for k in dict(globals()) if k.startswith("test_")]
    basarisiz = 0
    for a in ad:
        try:
            globals()[a]()
            print("OK   ", a)
        except Exception as e:                      # noqa: BLE001
            basarisiz += 1
            print("HATA ", a, "->", type(e).__name__, e)
    print(f"\n{len(ad) - basarisiz}/{len(ad)} test geçti")
    sys.exit(1 if basarisiz else 0)
