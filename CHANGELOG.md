# Changelog

## v6.0.0 · Kandidat rilis

### Ditambahkan

- Tab Structure, Relations, Indexes dan DDL serta ERD interaktif dengan ekspor SVG/PNG lokal.
- API metadata terautentikasi yang membaca schema terkonfigurasi melalui akun SQL Workspace.
- Enam bentuk read-only `SHOW` metadata dan template grant `SHOW VIEW` opsional untuk view laporan.
- Fixture MariaDB untuk PK/FK komposit, beberapa FK antartabel, self-reference, default literal, dan kardinalitas berdasarkan indeks unik.

### Diperbaiki

- Data Explorer mengurutkan berdasarkan urutan kolom PK aktual dan menangani tabel tanpa PK, identifier katalog khusus, serta objek yang belum ada.
- FK tetap terbaca ketika MariaDB memperlihatkan key usage kepada akun `SELECT` tetapi menyembunyikan katalog constraint. Aturan FK yang tersedia diverifikasi dari definisi tabel jika diperlukan.
- Navigasi dari ERD mempertahankan fokus keyboard. Tab Data mengikuti pilihan tabel dari Schema Explorer.

### Kompatibilitas

- Windows dan Python 3.12 dengan MariaDB/XAMPP. Paket rilis tidak memerlukan migrasi schema aplikasi.
- Overview, Analytics, SQL V5, autentikasi, CSRF, konfirmasi DML, Commit dan Rollback tetap tersedia. Periksa [laporan uji dan batasan](docs/V6_TEST_REPORT.md).
