<p align="right">
  <a href="README.md">🇬🇧 English</a> | <strong>🇹🇷 Türkçe</strong>
</p>

# `polyglot-png` — Görselin İçinde Çalışan Mini Web Uygulaması

![polyglot-png canlı demo](examples/demo_polyglot.png)

> **Bu resim aslında çalışan bir web uygulaması!**
> Yukarıdaki `examples/demo_polyglot.png` görselini indirip uzantısını `.html` yapın ve tarayıcıda açın — ya da doğrudan `web/index.html` Tarayıcı Stüdyosu'na sürükleyip canlı çalıştırın.

`polyglot-png`, standart PNG ikili (binary) yapısını bozmadan içine tek dosyalık bir HTML/CSS/JS uygulaması gömen **sıfır çalışma zamanı bağımlılıklı Python 3.11+ CLI** aracı ve **çevrimdışı PWA Web Stüdyosu**dur.

---

## Nasıl Çalışır?

```text
[ 8 B PNG Signature ] [ IHDR ] [ IDAT ... ] [ tEXt (polyglot-meta) ] [ tEXt (polyglot-png) ] [ IEND ] (+ opsiyonel ZIP)
```

* **Resim görüntüleyiciler:** Dosyayı %100 geçerli bir PNG olarak açar (tüm chunk'lar IEEE 802.3 CRC-32 doğrulamalıdır, pikseller bayt-bayt korunur).
* **Tarayıcı (`.html` yapıldığında):** Saf ASCII kabuk önceki ikili `IDAT` baytlarından güvenli çıkış yapar, DOM'u temizler, Base64 (+ opsiyonel `DecompressionStream("deflate")` ve `AES-256-GCM` kilit ekranı) ile UTF-8 HTML uygulamasını sıfırdan çalıştırır ve sondaki `<!--` ile `IEND` (+ varsa ZIP) baytlarını gizler.
* **Arşiv araçları (`--zip` ile):** Aynı dosya `.zip` yapıldığında içinden `index.html` ve `README.txt` çıkan geçerli bir **PNG + HTML + ZIP Triple Polyglot** arşividir.

---

## Öne Çıkan Özellikler

- **Sıfır Çalışma Zamanı Bağımlılığı:** Yalnızca Python 3.11+ standart kütüphanesi (`struct`, `zlib`, `argparse`, `pathlib`, `hashlib`, `zipfile` + saf stdlib NIST AES-256-GCM).
- **Deflate Sıkıştırma (`--compress`):** Python `zlib.compress` + tarayıcı `DecompressionStream("deflate")` ile ~%50–75 boyut tasarrufu.
- **AES-256-GCM Parola Kilit Ekranı (`--password`):** `PBKDF2-HMAC-SHA256 + AES-256-GCM` (Python CLI ↔ Web Crypto API çift yönlü tam uyumlu).
- **Çoklu Dosya Paketleyici (`--bundle`):** Ayrı `.css`, `.js` ve yerel görsellerden oluşan bir klasörü otomatik tek HTML'e gömer.
- **Generatif Kapak Üretici (`--auto-cover`):** `Pillow` olmadan saf Python ile HTML'in SHA-256 özetinden benzersiz identicon PNG kapağı üretir.
- **Canlı Geliştirme İzleyici (`watch`):** Kaynak dosya değiştiğinde otomatik yeniden paketler.
- **Kriptografik Bütünlük (`--sha256` / `--meta`):** `polyglot-meta` chunk'ı ile SHA-256 bütünlük doğrulaması.
- **Piksel İçi LSB Steganografi (`--lsb` / `lsb-extract`):** `tEXt`/EXIF chunk'ları silinse bile RGB piksel bitlerinde kurtarma verisi/imza saklar.
- **Triple Polyglot (`--zip`):** Tek dosyada geçerli PNG + canlı HTML + geçerli ZIP arşivi.
- **Çevrimdışı PWA Web Stüdyosu (`web/index.html`):** TR/EN dil desteği, canlı split-pane editör, boyut bütçesi çubuğu, PNG X-Ray, LSB Bit-Plane görüntüleyici ve Sosyal Medya yeniden kodlama simülatörü.

---

## Hızlı Başlangıç (CLI)

```bash
pip install -e ".[dev]"

# Temel paketleme (deflate + metadata temizliği + SHA-256)
polyglot-png pack examples/cover.png examples/business_card.html -o card.png --compress --strip --sha256

# Parola kilitli AES-256-GCM polyglot PNG
polyglot-png pack examples/cover.png examples/business_card.html -o secret.png --compress --password

# Kapaksız generatif identicon PNG + Yaşayan Not Defteri
polyglot-png pack --auto-cover examples/living_notebook.html -o notebook.png --compress

# Çoklu dosya proje paketleme & canlı izleme (watch)
polyglot-png watch examples/cover.png ./my-site --bundle --compress -o dist/app.png

# Triple Polyglot (PNG + HTML + ZIP) + Piksel LSB gizli imza
polyglot-png pack examples/cover.png examples/business_card.html -o triple.png --compress --zip --lsb "imza-2026"
polyglot-png lsb-extract triple.png

# Terminal X-Ray inceleme, doğrulama ve kayıpsız çıkarma
polyglot-png inspect card.png
polyglot-png verify card.png
polyglot-png extract card.png -o extracted.html
```

---

## Hazır Örnekler (`examples/`)

| Dosya | Açıklama |
| :--- | :--- |
| `examples/demo_polyglot.png` | Doğrudan indirip `.html` yapılabilecek self-aware geliştirici kartviziti |
| `examples/living_notebook.png` | Yeni notlar ekleyip kendini yeni bir `.png` olarak kaydedebilen yaşayan not defteri |
| `examples/business_card.html` | 3D tilt, vCard indirme ve kendi PNG kapağını avatar olarak yükleme |
| `examples/snake_game.html` | Sıfır bağımlılıklı Canvas Neon Yılan Oyunu |
| `examples/encrypted_notes.html` | Çevrimdışı `Web Crypto API (AES-256-GCM)` not kasası |
| `examples/living_notebook.html` | Kendi kendini paketleyebilen (self-saving) not defteri |

---

## Güvenlik ve Platform Notları

* Web Stüdyosu'ndaki canlı önizleme, gömülü HTML uygulamasını üst sayfadan izole etmek için kısıtlı `sandbox="allow-scripts allow-downloads"` (`allow-same-origin` olmadan) `<iframe>` içinde çalıştırır.
* Yerel disk ve GitHub Releases dosyayı bayt-bayt korur; çoğu sosyal medya platformu (X, WhatsApp, Instagram) görselleri yeniden kodladığı için yardımcı `tEXt` chunk'larını siler (Web Stüdyosu'ndaki Sosyal Medya Simülatörü ile bunu canlı test edebilirsiniz).

---

## Testler

```bash
pytest
```
