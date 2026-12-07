# MASTER PROMPT — Verdant V6 Release, Testing & Documentation

## 1. Peran dan tujuan
Bertindak sebagai software engineer, QA engineer dan release engineer. Lakukan audit hasil implementasi Verdant V6 (Database Schema Explorer & Interactive ERD), perbaiki regresi yang terbukti, jalankan pengujian, perbarui dokumentasi pengguna, dan siapkan perubahan untuk rilis ke repository yang sama: https://github.com/ImTheBug-1/Verdant-Plant-Monitoring, branch `main`. Target tag `v6.0.0` hanya jika belum dipakai dan release gate terpenuhi. Ini pekerjaan lanjutan, bukan pembangunan ulang. Tidak ada izin commit/push otomatis: pemilik menjalankan sendiri setelah review.

Sumber acuan: `VERDANT_V6_SCHEMA_EXPLORER.md` (spesifikasi), `README_VERDANT_V6.md` (draft panduan pengguna, jika tersedia), source dan tests aktual. Source lokal dan hasil pengujian mengalahkan klaim fitur di draft. Root sebelumnya `C:\Users\mfahr\Documents\rafli\Bu Sulis`; temukan aktual dengan `git rev-parse --show-toplevel`. Jangan mengasumsikan V6 sudah selesai. Jika belum, inventaris gap; implementasikan kekurangan dalam scope V6 dengan perubahan minimal, atau laporkan blocker jika tidak dapat diselesaikan. Jangan mengimplementasikan SQL Laboratory, fitur kuis/tutor dalam dashboard, atau DDL bebas; latihan SQL hanya dokumentasi/smoke test.

## 2. Preflight dan perlindungan data
- Periksa `git status --short --branch`, `git remote -v`, branch, `git log -5 --oneline`, tag lokal/remote bila jaringan tersedia, dan diff. Jangan reset, clean, force push, overwrite perubahan pengguna, merge otomatis atau mengubah remote.
- Audit `dashboard/app.py`, `database.py`, `workspace.py`, modul metadata aktual, static/templates, tests, `database/schema.sql`, provisioning SQL, `requirements.txt`, `.env.example`, `scripts/setup.ps1`, `scripts/run.ps1`, README dan docs. Catat Python, SQLGlot, MariaDB dan versi dependency aktual tanpa mencetak credential. Pastikan konfigurasi .env dibaca seperti sebelumnya.
- Jangan ubah schema/data database produksi, kredensial, hash, secret atau firmware/PHP yang tidak terkait. Jangan menjalankan ulang import schema pada DB berisi data. Untuk pengujian mutasi, gunakan database disposable terisolasi dengan akun terbatas, fixture dan config terpisah; jangan menulis file `.env` aktif. Jika tidak tersedia, mock/unit test dan tandai integrasi belum diuji. Jangan menghentikan proses pengguna atau melakukan instalasi global.
- Audit `.gitignore` dan file tracked/staged: `.env`, `.env.*` sensitif, secret/header lokal, config PHP lokal, dump historis, file SQL provisioning berisi password, venv, log, backup, cache, video dan file test sementara tidak boleh ikut. Schema-only dan template placeholder boleh. Jika rahasia sudah tracked, laporkan path tanpa nilai; minta rotasi dan prosedur remediasi, jangan rewrite history.

## 3. Acceptance criteria dan testing
Catat status per tes: PASS, FAIL, BLOCKED, NOT RUN. PASS hanya jika benar-benar diuji; jangan menghitung fixture sebagai bukti MariaDB aktual. Catat command, expected vs actual, lingkungan, exit code dan bukti non-sensitif. Jalankan unit/regression existing sebelum dan setelah fix. Dari root pada Windows:

```powershell
Push-Location .\dashboard
try {
    & .\.venv-local\Scripts\python.exe -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
    & .\.venv-local\Scripts\python.exe -B -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
} finally { Pop-Location }
```

Sesuaikan runner jika repo memakai runner lain. Periksa bahwa tes existing aman sebelum dijalankan. Tambahkan automated tests yang belum tersedia, bukan sekadar checklist manual.

| ID | Area | Expected |
|---|---|---|
| T01 | Setup dan run | setup tidak overwrite .env; startup localhost; dependencies sehat |
| T02 | Overview | Tanaman, Tangki, Lingkungan; filter, statistik, empty state benar |
| T03 | Analytics | Filter waktu/parameter, grafik dan tooltip; tidak regresi |
| T04 | Explorer Data | 7 tabel approved, filter, sorting, pagination sesuai existing |
| T05 | Structure | Nama kolom, tipe lengkap, nullable/default/extra; PK/FK/UNIQUE aktual, bukan tebakan dari MUL |
| T06 | Relations | FK incoming/outgoing, column pairs berurutan, ON UPDATE/DELETE dan navigasi ke target |
| T07 | Indexes | Unique/nonunique, urutan composite, prefix, tipe bila tersedia |
| T08 | DDL preview | SHOW CREATE read-only, copy, aman dari XSS; tidak ada eksekusi DDL |
| T09 | ERD | Semua objek approved yang tersedia, edge FK aktual, isolated/self/composite/multiple FK pada fixture, kardinalitas berdasarkan unique dan nullable |
| T10 | Interaksi ERD | Pan, zoom, drag, fit/reset, search, highlight, klik node, keyboard; export SVG/PNG jika diimplementasikan |
| T11 | Refresh/error | Loading, empty/error, missing VIEW, stale response, timeout, koneksi ditutup |
| T12 | Metadata auth | Anonymous/expired session ditolak; exact allowlist schema/object; no arbitrary information_schema query; no secret/trace |
| T13 | SQL positif | Query metadata V6 dan regresi V5 sesuai whitelist aktual |
| T14 | SQL negatif | DDL/DCL/TCL mentah, cross-schema, multi statement, file, dynamic SQL, DML ke VIEW tetap ditolak |
| T15 | DML regression | Konfirmasi, commit, rollback, expiry, batas affected rows, WHERE wajib; disposable DB saja |
| T16 | Isolasi | Endpoint metadata tidak commit/rollback atau berbagi transaksi DML pending |
| T17 | Browser | Login/logout, refresh, navigasi, responsive, error UI; tidak ada console error yang relevan |
| T18 | Clean install/update | Fresh clone atau copy repo tanpa .env, setup template, update pengguna lama mempertahankan konfigurasi; dokumentasikan apa yang betul diuji |

Uji fixture constraint khusus: PK komposit, FK komposit, FK nullable, unique FK (maksimum 1:1), FK tidak unique (maksimum 1:N), unique subset/superset, NULL/default literal, beberapa FK ke target yang sama. Jangan menganggap setiap tabel induk wajib memiliki child. Metadata backend memakai query tetap terparameter, koneksi least privilege, scope configured schema dan allowlist; jangan hardcode relasi.

## 4. Smoke test SQL (read-only)
Eksekusi satu per satu di workspace terautentikasi dan bila tersedia bandingkan hasil dengan DBeaver read-only pada database yang sama. Verifikasi nama aktual via schema. Hasil kosong bukan kegagalan jika tidak ada data. Jika workspace membatasi hasil, bedakan pagination/limit dari kesalahan query.

```sql
SHOW TABLES;
```
```sql
DESCRIBE sensor;
```
```sql
SHOW CREATE TABLE sensor;
```
```sql
SHOW INDEX FROM sensor;
```
```sql
SHOW KEYS FROM sensor;
```
```sql
SHOW FULL COLUMNS FROM sensor;
```
```sql
SHOW COLUMNS FROM sensor;
```
```sql
SHOW CREATE VIEW v_laporan_pengukuran;
```
Terakhir hanya jika VIEW approved ada dan privilege SHOW VIEW scoped memadai. Tidak membuat VIEW otomatis. Jika alias SHOW tidak didukung parser secara aman, laporkan gap dan jangan melemahkan validator.

```sql
SELECT id_parameter, COUNT(nilai) AS jumlah,
       MIN(nilai) AS minimum, MAX(nilai) AS maksimum,
       ROUND(AVG(nilai), 2) AS rata_rata
FROM pengukuran GROUP BY id_parameter;
```
```sql
SELECT id_parameter,
       FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu)/1800)*1800) AS interval_30_menit,
       ROUND(AVG(nilai), 2) AS rata_rata
FROM pengukuran GROUP BY id_parameter, interval_30_menit
ORDER BY rata_rata DESC;
```
```sql
SELECT s.id_sensor, p.id_parameter, COUNT(m.id_pengukuran) AS jumlah
FROM sensor s LEFT JOIN parameter p ON s.id_sensor=p.id_sensor
LEFT JOIN pengukuran m ON p.id_parameter=m.id_parameter
GROUP BY s.id_sensor, p.id_parameter;
```
```sql
SELECT m.id_parameter, m.nilai,
       CASE WHEN m.nilai IS NULL OR b.batas_min IS NULL OR b.batas_max IS NULL THEN 'Belum diketahui'
            WHEN m.nilai BETWEEN b.batas_min AND b.batas_max THEN 'Normal'
            ELSE 'Di luar batas' END AS status_nilai
FROM pengukuran m LEFT JOIN batas_parameter b ON m.id_parameter=b.id_parameter
LIMIT 100;
```
```sql
SELECT id_parameter, STDDEV_POP(nilai) AS deviasi, VAR_POP(nilai) AS varians
FROM pengukuran GROUP BY id_parameter;
```
```sql
SELECT id_parameter, nilai, waktu FROM pengukuran
WHERE id_parameter='P002' AND nilai > (SELECT AVG(nilai) FROM pengukuran WHERE id_parameter='P002');
```

Negative tests: gunakan validator/unit test atau disposable DB, bukan mengeksekusi statement destruktif di DB aktif. Pastikan bentuk CREATE VIEW, CREATE OR REPLACE VIEW, DROP VIEW/TABLE, ALTER TABLE, TRUNCATE, GRANT/REVOKE, raw COMMIT/ROLLBACK, akses mysql/information_schema bebas, SHOW DATABASES/GRANTS, multi-statement dan DML ke VIEW ditolak sebelum eksekusi. Uji identifier invalid dan cross-schema. Jangan tambahkan hak global, FILE, DDL atau root ke workspace. Jika perlu SHOW VIEW, sediakan provisioning opsional hanya pada VIEW approved, audit verify_grants dan dokumentasikan; jangan apply tanpa izin.

## 5. Manual testing dan laporan
Jika browser/tool/database tidak tersedia, buat checklist bagi pemilik (jangan klaim PASS). Jalankan dashboard dengan `scripts/run.ps1` ketika aman. Login workspace di `/explorer`, pilih sensor, lihat PK/FK, klik referensi, buka Structure/Relations/Indexes/DDL dan ERD. Cocokkan metadata dengan DBeaver. Uji perubahan pilihan tabel cepat, refresh, data kosong, tampilan mobile, logout. Uji ekspor jika tersedia. Overview dan Analytics tetap berjalan. Simpan screenshot hanya bila diizinkan dan bebas rahasia.

Buat `docs/V6_TEST_REPORT.md`: environment, baseline commit, daftar test ID/expected/actual/status, total automated tests aktual, daftar regresi dan fix, known limitations, pengujian manual tertunda, release recommendation. Buat `docs/V6_SQL_TESTS.md` atau update dokumentasi query existing tanpa duplikasi: query aman, output columns, cara verifikasi; pisahkan latihan dasar/lanjut dan tandai query DDL/window functions yang belum tersedia. Jangan menyatakan angka baris database yang tidak diverifikasi.

## 6. README terbaru
Update root `README.md` (bukan sekadar tambah file versi tanpa memperbarui README utama), pertahankan informasi hardware/ingest dan fitur lama yang masih valid. Gunakan draft `README_VERDANT_V6.md` bila diberikan, tapi sinkronkan dengan kode nyata. Wajib mencakup:
- Deskripsi, versi, fitur V6 yang lulus/yang masih terbatas, fitur existing; screenshot opsional.
- Jalur A: sudah clone, stop Flask, backup config privat, git status, switch main dan pull --ff-only, setup dependency, run; tidak import ulang data.
- Jalur B: pengguna Download ZIP, clone baru atau ekstrak ZIP baru, pindah config privat dan jangan overwrite folder lama.
- Jalur C: instal baru Git/Python/XAMPP/DBeaver, clone, setup, schema-only import di DB kosong, konfigurasi .env, workspace grant/hash/secret, snapshot data bila disetujui.
- Run harian, XAMPP MySQL wajib, Apache hanya untuk PHP ingest, URL halaman, cara stop, troubleshooting 1045/2003/port/policy, penanganan VIEW/grant dan schema metadata auth.
- Cara pakai PK/FK/ERD, query smoke test, batas whitelist, latihan DDL hanya di sandbox DBeaver, link ke report tes dan docs. Jangan menjanjikan fitur yang belum diuji; dokumentasikan exact route/tab yang ditemukan.
- Update changelog V6 (gunakan existing CHANGELOG.md atau docs/CHANGELOG.md), sebut perubahan dan kompatibilitas. Jangan mendokumentasikan tag yang belum dipublish sebagai sudah tersedia.

## 7. Release gate dan GitHub
Rilis direkomendasikan hanya jika automated tests lulus, security dan scope tidak regresi, schema/ERD inti dan smoke test yang relevan telah diverifikasi pada MariaDB, README akurat, tidak ada credential di diff, serta pemilik menyetujui. Bila browser/DB belum tersedia atau ada kegagalan kritis, beri status NOT READY dan langkah verifikasi; jangan menandai tag rilis.

Codex hanya menyiapkan file dan laporan, tidak melakukan staging/commit/tag/push tanpa persetujuan eksplisit. Berikan command berikut kepada pemilik, sesuaikan file staging dengan perubahan aktual; jangan stage file rahasia atau draft yang tidak dimaksudkan untuk publik.

```powershell
# Dari root repository, setelah hasil tes direview:
git status --short --branch
git remote -v
git branch --show-current
git --no-pager diff --stat
git add --dry-run .
# Stage hanya path source/tests/docs yang telah disetujui (contoh):
# git add -- dashboard/... README.md docs/...
git --no-pager diff --cached --stat
git --no-pager diff --cached
# Jika staging benar dan branch main sesuai:
git commit -m "V6 - Schema Explorer, interactive ERD and release tests"
git push origin main
# Jika push berhasil dan tag belum ada secara lokal maupun remote:
git tag --list v6.0.0
git ls-remote --tags origin refs/tags/v6.0.0
git tag -a v6.0.0 -m "Verdant V6 - Database Schema Explorer"
git push origin v6.0.0
```
Jika remote lebih maju atau push ditolak, stop; jelaskan cara review dan integrasi perubahan, jangan force push. Jika tag sudah ada, jangan timpa; laporkan dan sepakati versi patch. GitHub Release (opsional) dibuat dari tag setelah owner menyetujui, gunakan changelog dan known limitations. Jangan mengklaim upload selesai tanpa bukti remote.

## 8. Output akhir Codex
Berikan ringkasan fitur yang benar-benar tersedia, file changed, perubahan grant dan whitelist, hasil tes aktual (PASS/FAIL/BLOCKED/NOT RUN), gap dan risiko, lokasi README/test report/changelog, command run dan manual test yang tersisa, `git diff --stat` serta rekomendasi READY/NOT READY dengan alasan. Tidak perlu menampilkan secrets. Jangan menutup dengan klaim sukses jika masih ada blocker.
