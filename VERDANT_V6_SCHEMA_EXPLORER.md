# Verdant V6 — Database Schema Explorer & Interactive ERD

## Instruksi untuk Codex

Kerjakan incremental update pada repository `ImTheBug-1/Verdant-Plant-Monitoring`, branch `main`. Root lokal yang sebelumnya digunakan: `C:\Users\mfahr\Documents\rafli\Bu Sulis`. Temukan root aktual melalui Git; jangan mengasumsikan path jika berbeda. Ini adalah spesifikasi implementasi, bukan klaim bahwa fitur telah tersedia.

### 1. Audit sebelum mengubah kode
- Jalankan `git status`, inspeksi README, dashboard/app.py, database.py, workspace.py, templates/static, tests, database/schema.sql, script provisioning akun, requirements dan helper PowerShell. Catat versi SQLGlot/MariaDB yang digunakan.
- Identifikasi kontrak API Explorer, autentikasi, koneksi, CSRF, timeout, whitelist AST/fungsi/objek, grant verifier dan transaksi pending. Jangan membuang perubahan lokal atau menimpa konfigurasi pengguna.
- Verifikasi nama tabel/VIEW dan PK/FK aktual dari schema.sql dan metadata DB bila koneksi tersedia. Jangan mengarang nama constraint, tipe kolom, kardinalitas atau PK. Jika DB tidak tersedia, gunakan fixture untuk tes dan laporkan keterbatasan.
- Pertahankan Overview, Analytics, Explorer, seluruh query V5, firmware/PHP, data lokal, akun workspace, serta tema dark forest. Jangan mengubah schema operasional, menghapus data, reset password, atau melakukan commit/push otomatis.

### 2. UI Schema Explorer
Tambahkan tab di Explorer: Data (existing), Structure, Relations, Indexes, DDL; tambah tampilan ERD seluruh skema. Pertahankan navigasi, responsivitas, dan gaya existing.
- Structure: nama kolom, ordinal, tipe lengkap, nullable, default (bedakan NULL dari string), extra/auto_increment, charset/collation bila relevan, indikator PK/FK/UNIQUE dan indeks. Satu kolom dapat memiliki beberapa indikator. Jangan menyamakan MUL dengan FK atau kolom anggota unique komposit dengan unique individual.
- Relations: FK masuk/keluar, nama constraint, pasangan kolom berurutan, tabel tujuan, ON DELETE/ON UPDATE. Klik referensi untuk memilih tabel/kolom terkait. Relasi komposit ditampilkan sebagai satu constraint dengan beberapa pasangan.
- Indexes: nama, unique/nonunique, tipe, urutan kolom, prefix length jika ada. Tampilkan indeks komposit dengan benar.
- DDL: read-only SHOW CREATE TABLE/VIEW, escaped plain text, copy button; tidak ada tombol Execute DDL. Jangan menampilkan definisi VIEW yang mengungkap objek di luar allowlist atau detail definer yang tidak diperlukan.
- Refresh schema manual, loading, empty/error states, waktu refresh, dan penanganan respons request lama saat berpindah tabel. Jangan cache metadata lintas database/user tanpa isolasi.

### 3. Backend metadata
Gunakan Flask dan pola koneksi/error response existing. Usulkan endpoint GET `/api/schema/tables`, `/api/schema/tables/<name>`, `/api/schema/erd` (sesuaikan dengan API existing, dokumentasikan perubahan). Lindungi endpoint dengan autentikasi workspace yang sama; periksa sesi server-side. Jangan mengembalikan credential, query internal sensitif atau stack trace.
- Gunakan koneksi least-privilege akun workspace atau akun metadata read-only khusus jika benar-benar diperlukan; jangan memakai root sebagai fallback. Metadata dari INFORMATION_SCHEMA.COLUMNS, TABLE_CONSTRAINTS, KEY_COLUMN_USAGE, REFERENTIAL_CONSTRAINTS, STATISTICS dan TABLES melalui query internal tetap, parameterized, dengan TABLE_SCHEMA terikat ke database konfigurasi. Join constraint dengan schema, table dan constraint name yang tepat. Batasi referenced schema serta objek ke scope aplikasi. Jangan memberi grant luas atas information_schema/mysql atau membuka akses arbitrer.
- Untuk identifier SHOW yang tidak bisa di-bind, cocokkan terhadap allowlist exact terlebih dahulu dan quote dengan benar. Jangan menerima schema/identifier bebas. Scope tabel existing: tanaman, tangki, sensor, parameter, pengukuran, batas_parameter, status_sensor; konfirmasi VIEW approved (sebelumnya v_laporan_pengukuran) dari kode. Jangan mengekspos tabel tak terdaftar. Jika VIEW belum diprovision, laporkan unavailable tanpa membuat otomatis.
- Kembalikan data terstruktur: tables [{name,kind}], columns [{name,ordinal,type,nullable,default,extra,keys}], constraints [{name,type,columns}], foreign_keys [{name,source_table,target_table,column_pairs,on_delete,on_update}], indexes [{name,unique,type,columns}], ddl (opsional). Jangan mengandalkan nama kolom untuk menebak FK.
- Gunakan timeout, batas ukuran respons, koneksi/cursor ditutup di finally, dan koneksi metadata terpisah dari transaksi DML pending. Jangan commit/rollback transaksi pengguna dari endpoint metadata.

### 4. Interactive ERD
- Render node untuk setiap tabel approved, semua PK/FK yang relevan dan edge untuk FK aktual; dukung isolated tables, composite/self-referencing FK dan beberapa FK antarpasangan tabel. VIEW ditandai tersendiri; jangan menciptakan FK dari definisi VIEW.
- Kardinalitas: FK biasa umumnya parent 1 ke child N (maksimum); FK dengan keunikan yang menjamin seluruh tuple FK unik dapat menjadi maksimum 1:1. Nullable pada salah satu anggota FK dapat membuat referensi parent opsional; parent tidak otomatis wajib punya child. Jika tidak bisa disimpulkan, tandai unknown, bukan tebakan. Uji FK komposit dan unique subset/superset secara benar.
- Zoom, pan, drag node, fit/reset layout, search, highlight incoming/outgoing, klik tabel untuk membuka Structure. Sediakan alternatif daftar relasi yang dapat digunakan keyboard. Layout awal deterministik, label edge dan node tidak bertumpuk sebisa mungkin.
- Ekspor SVG dan PNG secara lokal dengan label yang aman, tidak mengirim data ke layanan eksternal. Prioritaskan SVG jika PNG terkendala; laporkan gap. Gunakan SVG/native JS atau library yang sesuai stack; hindari CDN wajib dan dependency berat. Escape seluruh metadata, jangan innerHTML dengan input database mentah.

### 5. Ekstensi whitelist SQL (read-only)
Tambahkan bentuk terbatas berikut setelah audit parser versi aktual:
```
SHOW CREATE TABLE sensor;
SHOW CREATE VIEW v_laporan_pengukuran;
SHOW INDEX FROM sensor;
SHOW KEYS FROM sensor;
SHOW FULL COLUMNS FROM sensor;
SHOW COLUMNS FROM sensor;
```
Pertahankan DESCRIBE/DESC, SHOW TABLES, EXPLAIN SELECT sesuai dukungan existing. Validasi statement/AST dan seluruh argumen, bukan regex prefix saja; alias yang parser tidak tangani aman harus ditolak dengan pesan jelas. Scope exact nama tabel/VIEW approved, satu statement, tidak ada wildcard schema atau opsi tidak teruji; cegah qualified identifier lintas DB, komentar executable, multi statement, injection, bypass via subquery dan dynamic SQL. SHOW CREATE VIEW hanya bila VIEW approved tersedia dan privilege memadai (SHOW VIEW scoped jika diperlukan). Audit verify_grants dan provisioning agar perubahan grant minimum konsisten; jangan memperluas DML ke VIEW. Jangan diam-diam mengubah izin akun atau database lokal; sediakan script migrasi opsional dengan instruksi administrator jika diperlukan.

INFORMATION_SCHEMA hanya untuk backend metadata tetap pada V6, **bukan whitelist SELECT bebas**. Jika ingin fitur SQL metadata tambahan kelak, desain query template terbatas dan uji terpisah. Tolak SHOW DATABASES/GRANTS/PROCESSLIST, USE/SET, FILE, dynamic SQL serta seluruh DDL/DCL dan TCL mentah sesuai kebijakan V5. CREATE VIEW, CREATE OR REPLACE VIEW, DROP VIEW tetap ditolak; V6 tidak memberi izin membuat VIEW. Commit/Rollback tetap via UI. Pertahankan batas transaksi, max affected, row limit, AST complexity, timeout dan seluruh keamanan existing; ambil angka aktual dari kode.

### 6. Testing dan acceptance criteria
- Jalankan seluruh unit/regression test existing sebelum dan sesudah perubahan. Tambahkan tests endpoint metadata: auth, scope, missing table, missing VIEW, error JSON, NULL/default, PK komposit, FK komposit, multiple FK, unique/nonunique, optionality, indexes, ON UPDATE/DELETE, empty schema, timeout dan connection cleanup.
- Tests whitelist positif untuk setiap SHOW yang didukung; negatif untuk schema lain, nama palsu, multi-statement, komentar executable, SQL injection, SHOW opsi tidak dikenal, CREATE/REPLACE/DROP VIEW, ALTER/DROP TABLE, GRANT/REVOKE, akses sistem, serta DML ke VIEW. Tes bahwa metadata tidak melakukan commit/rollback transaksi DML pending.
- Regression V5: SELECT statistik, JOIN, subquery, interval 30 menit, date functions, CASE/IF, DML commit/rollback, affected-row limit, autentikasi dan CSRF. Jangan melemahkan validator agar test lulus.
- Uji browser manual: pilih sensor, klik FK ke tabel target, lihat incoming/outgoing, refresh, zoom/drag/fit ERD, ekspor, DDL copy, tampilan kecil, state error dan navigasi existing. Uji MariaDB nyata jika tersedia, tanpa mutasi data; jika tidak, tandai belum diuji, jangan klaim lulus.

### 7. Dokumentasi dan delivery
- Update README: fitur V6, screenshot bila tersedia, cara membuka Schema/ERD, setup/update pengguna lama dan baru, query metadata, perubahan grant opsional, batasan DDL, troubleshooting, cara run test. Pertahankan instruksi setup.ps1/run.ps1 dan XAMPP/DBeaver existing.
- Jangan commit `.env`, secrets, password, database historis, log/venv. Jangan push tanpa instruksi. Jangan mengubah firmware/PHP jika tidak relevan.
- Berikan laporan akhir: ringkasan implementasi, file berubah, endpoint/kontrak, perubahan whitelist dan grant, perintah tes dengan hasil aktual, item manual belum diverifikasi, langkah menjalankan lokal, serta `git diff --stat`. Jelaskan setiap keputusan yang menyimpang dari spesifikasi. Jangan mengklaim siap produksi hanya dari unit test.

## Cara memulai
Buka Codex dari root repository dan berikan instruksi: baca file ini sepenuhnya, audit project aktual, implementasikan V6 secara incremental, jalankan pengujian dan laporkan hasil. Prioritas: metadata read-only yang benar, UI Structure/Relations/Indexes/DDL, ERD, ekstensi SHOW, dokumentasi. Jika fitur tambahan sulit, selesaikan inti terlebih dahulu dan catat gap secara eksplisit.
