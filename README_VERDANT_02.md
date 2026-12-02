# Verdant 2 — Ringkasan pekerjaan

Tahap 02 menyiapkan proyek Verdant yang sudah berjalan agar anggota tim bisa memasangnya dari repository GitHub private. Pekerjaan ini mengikuti instruksi `VERDANT_02_GITHUB_RELEASE.md`.

## Yang dibuat dan diperbarui

| Bagian | Hasil |
| --- | --- |
| Panduan tim | [README utama](README.md) mencakup setup dashboard, MariaDB, SQL Workspace, pengujian, dan alur kerja Git. [Panduan sistem lengkap](docs/FULL_SYSTEM.md) menjelaskan deployment PHP di XAMPP serta setup dan pin ESP32. |
| Setup Windows | [setup.ps1](scripts/setup.ps1) membuat venv Python 3.12, memasang dependensi, dan menyalin template jika `.env` belum ada. [run.ps1](scripts/run.ps1) menjalankan Flask dari venv. Werkzeug dicantumkan sebagai dependensi langsung. |
| Database tim | [schema.sql](database/schema.sql) menyediakan tujuh tabel tanpa data historis. [Template akun SQL Workspace](database/setup_workspace.sql.example) memberi izin per tabel. [Panduan database](database/README.md) menjelaskan import dan penggunaan snapshot yang sudah disetujui. |
| Konfigurasi lokal | `.env.example` menyediakan variabel Flask dan SQL Workspace. Konfigurasi yang tertanam di PHP dan ESP32 dipindahkan ke `config.local.php` dan `secrets.local.h`. Keduanya memiliki template terpisah. Rute ingest dan field POST tetap sama. |
| Audit repository | `.gitignore` diperluas untuk mengecualikan konfigurasi asli, dump historis, venv, log, dan arsip lokal. Audit 35 kandidat tahap 02 tidak menemukan nilai kredensial lokal di dalamnya. |

## Hasil pengujian tahap 02

- **8 dari 8 tes Python lulus** dengan MariaDB aktif, termasuk pembacaan monitoring dan Explorer. Query `SELECT` juga berhasil melalui SQL Workspace dengan akun database lokal.
- Helper setup dan startup berhasil dijalankan dari salinan sementara di path berspasi. Setup kedua mempertahankan isi `.env`.
- Sintaks PHP dan respons untuk GET, konfigurasi kosong, serta API key salah diperiksa tanpa menulis ke database.
- Restore skema, kompilasi ESP32, dan pengiriman sensor langsung masih perlu diuji. Database aktif, `.env` asli, dan deployment XAMPP dipertahankan.

## Status GitHub

Publikasi tetap menjadi langkah manual pemilik. Git belum tersedia pada PATH saat tahap 02, sehingga pemeriksaan index, staging, dan remote masih perlu dijalankan. Daftar file serta perintah review, commit, dan push ada di [laporan rilis tahap 02](docs/RELEASE_REPORT.md). Untuk ikut menyertakan ringkasan ini saat staging, jalankan `git add -- README_VERDANT_02.md`.
