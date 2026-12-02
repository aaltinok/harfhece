# Türkçenin Harf ve Hece Yapısı, Klasik Şifrelerin Kırılmasını Nasıl Etkiler? (TÜBİTAK 2204-A)

## Çalıştırma
```
pip install -r requirements.txt
streamlit run harfhece.py
```
TDK sözlüğünü `veri/tdk_sozluk.json` olarak ekleyin (bkz. `veri/BENIOKU.txt`).

## Dosyalar
| Dosya | Görev |
|---|---|
| `harfhece.py` | Streamlit arayüzü (9 sekme) |
| `cekirdek.py` | Saf Python çekirdek: veri okuma, heceleme, istatistik, şifreler, çözücüler, deneyler |
| `gorsel.py` | Tüm grafikler (tek görsel dil) |
| `testler/test_cekirdek.py` | Birim testleri: `python -m pytest -q` veya `python testler/test_cekirdek.py` |

## Araştırma sorusu ve hipotezler
Soru: Türkçenin harf ve hece düzeyindeki istatistiksel yapısı, klasik şifrelerin kırılma başarısını ve
gereken metin uzunluğunu nasıl etkiler? Hipotezler H1–H4 uygulamanın Giriş sekmesindedir.

## Dürüstlük notları
- Heceleme doğruluk testindeki "altın veri" elle hazırlanmıştır; öğretmenle doğrulayıp genişletin.
- Sonuçlar yalnızca gerçek TDK verisiyle anlamlıdır; yerleşik örnek metin demo içindir.
