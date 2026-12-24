# AI Video Factory (Çok Kanallı Ücretsiz Video Üretim Sistemi)

Tek bir senaryo + görsel setinden hem **İngilizce** hem **Türkçe**, hem **16:9 YouTube** hem **9:16 Shorts / Reels / TikTok** videoları üreten %100 ücretsiz (sıfır maliyetli) otomasyon sistemi.

## Klasör Yapısı

- `channels/` — Kanal profilleri (ses, dil, altyazı, müzik ayarları). Yeni kanal eklemek için bir JSON kopyalaman yeter.
  - `history_en.json` — *Chronicles of the Unexplained* (İngilizce)
  - `history_tr.json` — *Tarihin Karanlık Sırları* (Türkçe)
- `episodes/` — Bölüm klasörleri (`episode.json` + `images/`).
- `assets/music/` — Telifsiz arka plan müzikleri (`generate_ambient.py` ile otomatik üretilir).
- `output/` — Yüklemeye hazır `.mp4`, `.srt` ve `_metadata.txt` (başlık, açıklama, etiket) dosyaları.

## Kullanım

### 1. Tek komutta 4 video birden üret (EN + TR, 9x16 + 16x9)
```powershell
.\.venv\Scripts\python.exe factory.py --episode episodes\ep01_dancing_plague --all
```

### 2. Sadece tek kanal ve tek format üret
```powershell
.\.venv\Scripts\python.exe factory.py --episode episodes\ep01_dancing_plague --channel channels\history_en.json --format 9x16
```

## Para Kazandıkça Pro Seviyeye Geçiş (Opsiyonel)

- **Seslendirme:** `edge-tts` yerine ElevenLabs API eklenebilir.
- **Animasyon:** Sabit görseller yerine Kling / Runway / Hailuo AI video klipleri doğrudan sahne olarak bağlanabilir.
- **Müzik Kanalı:** Suno / Udio şarkıları için yeni bir kanal profili eklenip aynı motorla klip üretilebilir.
