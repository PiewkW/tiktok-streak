<div align="center">

# 🔥 TikTok Streak Automation

**Streak TikTok tetap menyala, ke teman maupun grup, tanpa kirim DM satu per satu.**

[![TikTok Daily Streak](https://github.com/PiewkW/tiktok-streak/actions/workflows/streak.yml/badge.svg)](https://github.com/PiewkW/tiktok-streak/actions/workflows/streak.yml)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-Chrome-43B02A?logo=selenium&logoColor=white)
![Discord](https://img.shields.io/badge/Notifikasi-Discord-5865F2?logo=discord&logoColor=white)
![Telegram](https://img.shields.io/badge/Notifikasi-Telegram-26A5E4?logo=telegram&logoColor=white)

</div>

---

## ✨ Kenapa menarik?

| Fitur | Kegunaan |
|---|---|
| ⏰ Jalan otomatis | GitHub Actions menjalankannya sesuai jadwal, komputer tidak perlu menyala |
| 👤 DM perorangan | Mengirim teks, kartu video, dan foto |
| 👥 DM grup | Mengirim pesan teks ke grup berdasarkan namanya |
| 🛡️ Cek penerima | Judul chat dicocokkan dulu; kalau tidak cocok, pesan batal dikirim |
| 🔔 Laporan | Ringkasan hasil dikirim ke Telegram dan Discord |
| 👨‍👩‍👧 Multi-akun | Banyak akun lewat `TIKTOK_ACCOUNTS_JSON` |
| 🐢 Jeda acak | Ada jeda antar-teman, plus batas harian (`DAILY_CAP`) |

## 🧭 Alur kerja

```mermaid
flowchart LR
    A[⏰ Jadwal / Run manual] --> B[🌐 Chrome login TikTok]
    B --> C{Teman atau grup?}
    C -->|Teman| D[💬 Teks + 🎬 video + 🖼️ foto]
    C -->|Grup| E[💬 Teks]
    D --> F[🔔 Laporan Telegram & Discord]
    E --> F
```

## 🚀 Cara pakai

1. **Fork** atau salin repo ini.
2. Buka **Settings → Secrets and variables → Actions**.
3. Isi secret di bawah.
4. Buka tab **Actions**, pilih **TikTok Daily Streak**, lalu **Run workflow**.

### 🔑 Secrets

| Secret | Wajib | Isi |
|---|:---:|---|
| `TIKTOK_SESSION_ID` | ✅ | Cookie `sessionid` dari tiktok.com |
| `FRIENDS_LIST` | ✅ | Username dan grup, dipisahkan koma |
| `MESSAGE` | | Isi pesan (bawaan: `🔥 Daily Streak`) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | | Notifikasi Telegram |
| `DISCORD_WEBHOOK_URL` | | Notifikasi Discord |
| `STREAK_VIDEO_URL` | | Video yang dibagikan |
| `SHARE_TIMES` | | Jumlah kartu video per teman (bawaan: 2) |
| `DISABLE_VIDEO`, `DISABLE_PHOTO` | | Isi `true` untuk mematikan |
| `PHOTO_DATA_URL` | | Foto sendiri dalam format data URL |
| `DAILY_CAP` | | Batas penerima per akun |
| `TIKTOK_ACCOUNTS_JSON` | | Multi-akun; menggantikan session ID dan daftar teman |
| `TIKTOK_COOKIES` | | Cookie tambahan bila login gagal |

Contoh `FRIENDS_LIST`:

```text
username_teman1,username_teman2,grup:Nama Grup
```

> Nama grup harus sama dengan yang tampil di TikTok, tidak boleh mengandung koma, dan harus unik.

## 🗓️ Jadwal bawaan

Setiap hari sekitar **21.15** dan **00.45 WIB**. GitHub bisa telat menjalankannya. Ubah baris `cron` di `.github/workflows/streak.yml` (memakai waktu UTC).

## 🧪 Mode tes

| Workflow | Fungsi |
|---|---|
| **Test Webhook** | Tes Telegram dan Discord tanpa mengirim DM TikTok |
| **Test Grup** | Kirim ke satu grup saja (grup harus ada di daftar teman) |

Di komputer sendiri:

```bash
pip install -r requirements.txt
python main.py --headful --only-friend "username_teman"
```

## 🔒 Keamanan

- `sessionid` memberi akses ke akunmu. Simpan **hanya** di Secrets.
- File debug bisa berisi isi chat. Hapus artifact setelah dipakai, apalagi kalau repo public.

## ⚠️ Disclaimer

Proyek ini tidak berafiliasi dengan TikTok. Otomatisasi DM dapat melanggar ketentuan TikTok dan membuat akun dibatasi. Gunakan dengan risiko sendiri, hanya untuk teman yang memang mau menerima pesan.

## 🙌 Kredit

- Repo asli: [alexanderfrit/tiktok-streak](https://github.com/alexanderfrit/tiktok-streak)
- Dikembangkan oleh [@PiewkW](https://github.com/PiewkW)
