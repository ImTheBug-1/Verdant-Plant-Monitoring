# Laporan pengujian Verdant v6.0.0

## Lingkungan

Audit dilakukan pada branch main di repository Verdant-Plant-Monitoring. HEAD lokal `f4355af` sama dengan origin/main saat preflight. Implementasi V6 awal berada di working tree. Tag `v6.0.0` belum ada secara lokal atau di origin saat diperiksa. [Repository GitHub](https://github.com/ImTheBug-1/Verdant-Plant-Monitoring)

Windows, Python 3.12.6, Flask 3.1.3, Werkzeug 3.1.9, PyMySQL 1.2.4, python-dotenv 1.2.4, SQLGlot 28.10.1, MariaDB XAMPP 10.4.32, dan Chrome headless. MariaDB disposable memakai port loopback terpisah, dengan schema pengukuran standar dan schema komposit. Fixture komposit memakai grant SELECT per tabel dan mencakup PK/FK komposit, FK nullable, beberapa FK, self-reference, CHECK, indeks prefix, serta tabel terisolasi. Seluruh uji mutasi berjalan pada instance disposable.

## Matriks acceptance

| ID | Target | Bukti aktual | Status |
| --- | --- | --- | --- |
| T01 | Setup dan startup localhost | Setup pada salinan baru membuat venv, pip check lulus, dan Chrome membuka dashboard dari run.ps1 | PASS |
| T02 | Overview tiga kelompok, filter dan empty state | Chrome memeriksa grup Tanaman, Tangki, Lingkungan, pilihan periode, kartu statistik, dan respons kosong | PASS |
| T03 | Analytics filter, grafik dan tooltip | Chrome mengubah periode, lokasi, parameter serta memeriksa callback tooltip pada nilai asli dataset | PASS |
| T04 | Explorer filter, sorting dan pagination | API memeriksa tujuh tabel, sorting komposit, tabel tanpa PK dan identifier khusus. Chrome menguji kontrol Data | PASS |
| T05 | Structure dari metadata | Fixture memeriksa kolom, tipe, urutan PK, nullable/default SQL NULL dan string 'NULL', CHECK dan UNIQUE komposit | PASS |
| T06 | FK incoming/outgoing, aturan dan navigasi | MariaDB membuktikan urutan pasangan, ON UPDATE/DELETE, beberapa FK antartabel dan self-reference. Chrome mengikuti FK ke kolom target | PASS |
| T07 | Indexes dan prefix | Fixture dan SHOW INDEX memeriksa keunikan, tipe, urutan komposit dan prefix | PASS |
| T08 | DDL baca-saja, copy dan escaping | Preview dan SHOW diuji pada MariaDB. Chrome menyalin DDL, lalu memastikan markup dalam payload uji dirender sebagai teks | PASS |
| T09 | Isi ERD dan kardinalitas | API membuktikan objek sesuai scope, isolated/self/composite/multiple FK, unique subset/superset, nullable dan view opsional | PASS |
| T10 | ERD interaktif dan ekspor | Chrome memeriksa pan, zoom, drag, fit, reset, pencarian, sorotan FK masuk/keluar, fokus keyboard, serta unduhan SVG dan PNG | PASS |
| T11 | Refresh, error, empty, stale dan timeout | Chrome menguji refresh, balapan respons dan kegagalan layanan. Suite memeriksa missing VIEW, schema kosong, limit dan penutupan koneksi | PASS |
| T12 | Sesi dan scope metadata | Anonymous dan cookie kedaluwarsa menerima 401 sebelum koneksi DB. Objek di luar allowlist ditolak dan error diringkas | PASS |
| T13 | SQL positif V6 dan V5 | 14 smoke query berjalan lewat API dan dibandingkan dengan kolom serta jumlah hasil MariaDB. Regresi V5 membandingkan hasil asli dan hasil normalisasi dalam dua zona waktu | PASS |
| T14 | SQL negatif dan grant | Validator menolak DDL/DCL/TCL mentah, cross-schema, multi-statement, file, dynamic SQL, akses katalog bebas dan DML ke VIEW | PASS |
| T15 | DML, expiry, limit dan WHERE | Tes MariaDB disposable menguji konfirmasi, commit, rollback, expiry dan affected-row limit. Validator menolak UPDATE/DELETE tanpa WHERE | PASS |
| T16 | Isolasi transaksi pending | GET metadata berjalan di tengah UPDATE fixture. Koneksi pending tetap sama, perubahan belum terlihat di koneksi pembaca, rollback berhasil | PASS |
| T17 | Browser, login/logout dan responsive | Chrome headless 1440 px dan emulasi 390 px. Navigasi dan penanganan error diuji tanpa page error yang relevan | PASS |
| T18 | Clean setup dan update | Setup pada salinan tanpa .env menyalin template. Setup kedua mempertahankan checksum konfigurasi fixture | PASS |
| O01 | Instalasi MariaDB operasional dan pembanding DBeaver | Koneksi TCP berdasarkan konfigurasi operasional tidak tersedia. Pembanding PyMySQL dijalankan pada fixture | BLOCKED |
| O02 | Browser lain dan perangkat fisik | Bukti browser berasal dari Chrome headless | NOT RUN |

## Perintah dan hasil

| Pemeriksaan | Hasil aktual |
| --- | --- |
| unittest discover, baseline V6 | 24 tes, exit 0 |
| unittest discover, reproduksi tambahan | Exit 1 saat fixture SELECT-only memperlihatkan edge yang hilang |
| Python -B, unittest discover pada dua schema fixture | 27 tes, exit 0 |
| scripts/setup.ps1, instalasi baru dan pengulangan | Kedua eksekusi exit 0 |
| scripts/run.ps1, pengujian browser dari salinan fixture | Chrome headless exit 0 |
| pip check, node --check, git diff --check | Exit 0 |
| git ls-remote --exit-code --tags origin refs/tags/v6.0.0 | Exit 2, tidak ada ref yang cocok |

Reproduksi suite dari direktori dashboard dengan runner [panduan fixture MariaDB](ADVANCED_SQL_REPORT.md#menjalankan-ulang). Query serta pembanding keluaran ada di [smoke test V6](V6_SQL_TESTS.md).

## Temuan dan perbaikan

- Pagination Data Explorer sekarang mengambil urutan PK dari KEY_COLUMN_USAGE. Tabel tanpa PK menggunakan kolom tersedia, identifier katalog dikutip, dan tabel yang belum ada menghasilkan 404.
- MariaDB 10.4 dapat memperlihatkan key usage dan indeks kepada akun SELECT sambil menyembunyikan TABLE_CONSTRAINTS dan REFERENTIAL_CONSTRAINTS. Metadata sekarang mengambil anggota key dari katalog yang terlihat dan mencocokkan aksi yang kurang dengan definisi server untuk tabel approved. Jalur ini tidak menambah grant.
- Navigasi dari ERD dan Relations memberi fokus pada Structure. Tab Data mengikuti pilihan bila objeknya tabel yang tersedia. ERD mempertahankan bagian kardinalitas yang diketahui saat batas lain tidak tersedia.
- DESC/DESCRIBE mensyaratkan pasangan backtick lengkap. Uji baru memeriksa expiry sesi metadata, skema komposit nyata, SQL smoke, dan metadata pada transaksi pending.

## Keputusan publikasi

**NOT READY untuk publikasi.** Kandidat lulus pada fixture MariaDB dan Chrome. Smoke test baca-saja terhadap instalasi operasional serta persetujuan pemilik masih diperlukan. Definisi VIEW opsional membutuhkan grant scoped SHOW VIEW dan dapat ditahan jika scope atau sintaksnya tidak terverifikasi. Pada akun dengan katalog terbatas, aksi atau CHECK yang tidak dapat diperoleh dari definisi tabel dapat tidak tersedia.

Tinjau path yang akan dipublikasikan. .env, konfigurasi privat PHP/ESP32, provisioning berisi password, dump, log, venv, draft audit, PDF lokal, dan artefak uji tidak termasuk dalam staging kandidat. Staging, commit, tag dan push diserahkan ke pemilik.

### Perintah publikasi manual setelah verifikasi dan persetujuan

```powershell
git status --short --branch
git remote -v
git branch --show-current
git --no-pager diff --stat
git add --dry-run -- README.md CHANGELOG.md dashboard/app.py dashboard/database.py dashboard/workspace.py dashboard/schema_explorer.py dashboard/static/css/style.css dashboard/static/js/schema-explorer.js dashboard/static/js/schema-erd.js dashboard/static/js/sql-workspace.js dashboard/templates/explorer.html dashboard/tests/test_pages.py dashboard/tests/test_workspace.py dashboard/tests/test_schema_explorer.py dashboard/tests/schema_fixture.sql database/grant_schema_view.sql.example docs/ADVANCED_SQL_REPORT.md docs/V6_SQL_TESTS.md docs/V6_TEST_REPORT.md
# Setelah ditinjau, ulangi git add dengan path yang sama tanpa --dry-run.
git --no-pager diff --cached --stat
git --no-pager diff --cached
git tag --list v6.0.0
git ls-remote --tags origin refs/tags/v6.0.0
# Setelah main dan hasil review disetujui:
git commit -m "V6 - Schema Explorer, interactive ERD and release tests"
git push origin main
# Jika push main berhasil, periksa lagi tag sebelum membuatnya:
git tag --list v6.0.0
git ls-remote --tags origin refs/tags/v6.0.0
# Jalankan hanya jika tag masih kosong:
git tag -a v6.0.0 -m "Verdant V6 - Database Schema Explorer"
git push origin v6.0.0
```

Jika remote main bergerak atau push ditolak, tinjau integrasi sebelum melanjutkan. Jika tag sudah ada, pertahankan tag tersebut dan sepakati versi berikutnya. Gunakan [changelog](../CHANGELOG.md) untuk catatan GitHub Release.
