# Verdant — V5 / Tahap 03: Advanced SQL Workspace

## Tujuan dan konteks
Incremental update pada monorepo Verdant-Plant-Monitoring (GitHub ImTheBug-1/Verdant-Plant-Monitoring). Root Windows sebelumnya C:\Users\mfahr\Documents\rafli\Bu Sulis; gunakan root aktual, jangan hardcode path. Dashboard Flask/MariaDB sudah berjalan, Overview terpisah Tanaman/Tangki/Lingkungan, Trend Analytics, Explorer, SQL Workspace dengan login admin, CSRF, transaksi dan refresh. Tahap 01/02 selesai; repo sudah dipush. Jangan rebuild, jangan mengubah UI, firmware, PHP, kredensial, data historis, atau melakukan commit/push otomatis. Inspeksi git status, kode aktual, requirements, schema dan test terlebih dahulu; pertahankan perubahan pengguna.

## Audit validator sebelum implementasi
Periksa dashboard/workspace.py, khususnya classify(), FUNCTIONS, NODES, TABLES, connect_workspace(), limit, timeout, grant validation. Catat versi SQLGlot aktual. Untuk setiap contoh, parse dialect mysql, inventaris node, argumen, fungsi internal, hasil normalisasi mysql, dan hasil eksekusi MariaDB. Jangan mengasumsikan nama SQL sama dengan sql_name(). Tambahkan hanya node/argumen/fungsi yang dibutuhkan dan terbukti aman; fail closed terhadap bentuk yang tidak dikenal. Perluas terutama jalur read-only, jangan memperluas grammar DML tanpa kebutuhan. Validasi rekursif seluruh AST, termasuk subquery, CTE dan set operation; resolusi CTE sesuai scope, tidak boleh menjadi bypass nama tabel. Periksa argumen node SELECT dan fungsi, bukan hanya nama kelas. Validasi ulang hasil normalisasi, pastikan semantik dan tipe hasil tetap benar. Jangan mengizinkan anonymous functions secara umum atau fallback parser command. Pertahankan batas SQL 8000 karakter, hasil maksimal 500 baris, timeout server, batas affected rows, autentikasi, CSRF, satu statement, konfirmasi write dan transaksi 45 detik. Uji batas query kompleks, JOIN berlebihan dan timeout. Jangan mengandalkan LIMIT sebagai batas biaya komputasi. Pertahankan larangan akses schema lain, metadata sistem, file I/O, locking SELECT, side effects, variable assignment, administrative statements, stored routines, DDL, multi-statement, SLEEP, BENCHMARK dan fungsi tak dikenal. Jangan memakai root untuk workspace atau menambah grant global. Jangan mengekspos SQL/kredensial sensitif dalam log atau error.

## Fungsi yang diminta
Date/time: FROM_UNIXTIME, UNIX_TIMESTAMP, DATE_FORMAT, TIMESTAMPDIFF, TIMESTAMPADD, DATE_ADD, DATE_SUB, YEAR, MONTH, DAY, HOUR, MINUTE, SECOND, NOW.
Statistik: STDDEV, STDDEV_POP, STDDEV_SAMP, VARIANCE, VAR_POP, VAR_SAMP.
Matematika: POWER, SQRT, MOD, LOG, LOG10, EXP.
Pertahankan MIN/MAX/AVG/COUNT/SUM/ROUND/FLOOR/NULLIF/COALESCE dan struktur CASE, BETWEEN, IS NULL, AND/OR, JOIN, LEFT JOIN, GROUP BY, HAVING, ORDER BY, subquery. Tambahkan dukungan hanya setelah membuktikan AST dan rendering MariaDB benar; laporkan fungsi yang tidak dapat didukung secara aman. Periksa timezone sesi dan DATETIME; jangan mengubah timezone global atau diam-diam menggeser data historis.

## Query acceptance — DQL (satu statement per eksekusi)
```sql
-- DQL 1
SELECT id_parameter, MIN(nilai) AS nilai_min, MAX(nilai) AS nilai_max, ROUND(AVG(nilai),2) AS nilai_avg FROM pengukuran GROUP BY id_parameter ORDER BY id_parameter;
-- DQL 2
SELECT id_parameter, COUNT(nilai) AS jumlah_terukur FROM pengukuran GROUP BY id_parameter ORDER BY id_parameter;
-- DQL 3 original: semua parameter, descending
SELECT id_parameter, FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu)/1800)*1800) AS interval_30_menit, ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran GROUP BY id_parameter, interval_30_menit ORDER BY rata_rata DESC;
-- DQL 3 variant: satu parameter, ascending
SELECT id_parameter, FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu)/1800)*1800) AS interval_30_menit, ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran WHERE id_parameter='P002' GROUP BY id_parameter, interval_30_menit ORDER BY rata_rata ASC;
-- DQL 4
SELECT pg.id_pengukuran, pg.id_parameter, pg.nilai, bp.batas_min, bp.batas_max, pg.waktu, CASE WHEN pg.nilai < bp.batas_min THEN 'Di Bawah Batas' WHEN pg.nilai > bp.batas_max THEN 'Di Atas Batas' ELSE 'Normal' END AS status_pengukuran FROM pengukuran pg JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter ORDER BY pg.waktu;
-- DQL 4 variant: batas belum diatur
SELECT pg.id_pengukuran, pg.id_parameter, pg.nilai, bp.batas_min, bp.batas_max, pg.waktu, CASE WHEN bp.id_parameter IS NULL THEN 'Batas Belum Diatur' WHEN pg.nilai < bp.batas_min THEN 'Di Bawah Batas' WHEN pg.nilai > bp.batas_max THEN 'Di Atas Batas' ELSE 'Normal' END AS status_pengukuran FROM pengukuran pg LEFT JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter ORDER BY pg.waktu;
-- DQL 5
SELECT p.id_sensor,p.id_parameter,p.nama_parameter,p.satuan,pg.nilai,pg.waktu FROM pengukuran pg JOIN parameter p ON pg.id_parameter=p.id_parameter WHERE pg.waktu BETWEEN '2026-12-03 08:30:00' AND '2026-12-03 09:30:00' ORDER BY p.id_sensor,pg.waktu;
-- DQL 6a
SELECT id_parameter,waktu,ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran GROUP BY id_parameter,waktu ORDER BY waktu ASC,id_parameter;
-- DQL 6b
SELECT id_parameter,DATE_FORMAT(waktu,'%Y-%m-%d %H:00:00') AS jam_pengukuran,ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran GROUP BY id_parameter,DATE_FORMAT(waktu,'%Y-%m-%d %H:00:00') ORDER BY jam_pengukuran ASC,id_parameter;
-- DQL 7
SELECT pg.id_parameter,COUNT(CASE WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 1 END) AS jumlah_di_luar_batas,COUNT(CASE WHEN pg.nilai >= bp.batas_min AND pg.nilai <= bp.batas_max THEN 1 END) AS jumlah_di_dalam_batas FROM pengukuran pg JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter GROUP BY pg.id_parameter ORDER BY jumlah_di_luar_batas DESC;
```
Tambahkan varian DQL 7 dengan total, persentase masing-masing kategori, NULLIF denominator, pengurutan masing-masing kategori. Jelaskan jumlah vs persentase dan data tanpa batas. Untuk interval 30 menit gunakan bucket jam; jika sesi sejak sampel pertama dibutuhkan buat varian terpisah. DQL 5 tanggal contoh boleh menghasilkan kosong; gunakan fixture yang mengandung rentang tersebut untuk test.

## Query acceptance — JOIN dan SUBQUERY
```sql
-- JOIN 1
SELECT s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter,p.satuan,COUNT(pg.id_pengukuran) AS jumlah,MIN(pg.nilai) AS minimum,MAX(pg.nilai) AS maksimum,ROUND(AVG(pg.nilai),2) AS rata_rata FROM sensor s JOIN parameter p ON s.id_sensor=p.id_sensor JOIN pengukuran pg ON p.id_parameter=pg.id_parameter GROUP BY s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter,p.satuan;
-- JOIN 2
SELECT s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter,COUNT(*) AS total,ROUND(100.0*COUNT(CASE WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 1 END)/NULLIF(COUNT(*),0),2) AS persen_di_luar_batas FROM sensor s JOIN parameter p ON s.id_sensor=p.id_sensor JOIN pengukuran pg ON p.id_parameter=pg.id_parameter JOIN batas_parameter bp ON p.id_parameter=bp.id_parameter GROUP BY s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter ORDER BY persen_di_luar_batas DESC;
-- JOIN 3: sesi didefinisikan sementara sebagai bucket 30 menit, bukan sesi eksperimen asli
SELECT t.id_tanaman,t.nama_tanaman,p.id_parameter,p.nama_parameter,p.satuan,FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(pg.waktu)/1800)*1800) AS sesi_30_menit,ROUND(AVG(pg.nilai),2) AS rata_rata FROM tanaman t JOIN sensor s ON t.id_tanaman=s.id_tanaman JOIN parameter p ON s.id_sensor=p.id_sensor JOIN pengukuran pg ON p.id_parameter=pg.id_parameter GROUP BY t.id_tanaman,t.nama_tanaman,p.id_parameter,p.nama_parameter,p.satuan,sesi_30_menit ORDER BY t.id_tanaman,sesi_30_menit,p.id_parameter;
-- JOIN 4: sensor tanpa satu pun pengukuran, termasuk sensor tanpa parameter
SELECT s.id_sensor,s.nama_sensor,COUNT(pg.id_pengukuran) AS jumlah_pengukuran FROM sensor s LEFT JOIN parameter p ON s.id_sensor=p.id_sensor LEFT JOIN pengukuran pg ON p.id_parameter=pg.id_parameter GROUP BY s.id_sensor,s.nama_sensor HAVING COUNT(pg.id_pengukuran)=0 ORDER BY s.id_sensor;
-- SUBQUERY 1: P002 contoh, verifikasi bahwa P002 adalah kelembapan tanah pada DB aktual
SELECT pg.id_pengukuran,pg.id_parameter,pg.nilai,pg.waktu FROM pengukuran pg WHERE pg.id_parameter='P002' AND pg.nilai > (SELECT AVG(p2.nilai) FROM pengukuran p2 WHERE p2.id_parameter=pg.id_parameter) ORDER BY pg.nilai DESC;
```
Jangan hardcode S007–S011 sebagai sensor tanpa pengukuran; hasil harus berasal dari data. Jangan mencampur unit atau membandingkan mean parameter fisik yang berbeda tanpa konteks.

## VIEW — opsional, provisioning administrator saja
Siapkan database/views_reporting.sql dan dokumentasi, jangan jalankan pada DB aktif tanpa persetujuan. Definisi tetap, gunakan SQL SECURITY INVOKER, tidak memakai akun DEFINER hardcoded. Contoh:
```sql
CREATE SQL SECURITY INVOKER VIEW v_laporan_pengukuran AS
SELECT pg.id_pengukuran,pg.id_parameter,pg.nilai,pg.waktu,bp.batas_min,bp.batas_max,
CASE WHEN bp.id_parameter IS NULL THEN 'Batas Belum Diatur' WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 'Di luar batas' ELSE 'Normal' END AS status_pengukuran
FROM pengukuran pg LEFT JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter;
```
Administrator DBeaver menerapkan script setelah review; berikan SELECT saja pada view kepada akun workspace yang benar. Jangan grant CREATE VIEW/DDL. Pisahkan allowlist read-only view dari TABLES writable; jangan izinkan view sebagai target DML. Sesuaikan validasi grant secara sempit dan uji penolakan grant tak relevan. View opsional yang belum dipasang tidak boleh membuat workspace gagal login. Query `SELECT * FROM v_laporan_pengukuran;` diuji jika view tersedia. Jangan mengubah schema.sql dasar secara diam-diam; dokumentasikan provisioning opsional. Alternatif tanpa perubahan skema: query DQL 4 variant atau CTE.

## Pengujian dan acceptance
Tambahkan regression tests pada dashboard/tests/test_workspace.py untuk semua contoh asli dan varian di atas, setiap fungsi tambahan, alias grouping, AST normalization, nested queries, CASE, LEFT JOIN, hasil kosong, boundary tepat 30 menit, batas min/max inklusif, denominator nol, serta negative tests keamanan. Uji SQL hasil normalisasi pada MariaDB terisolasi dengan fixture deterministik dan bandingkan hasil query asli termasuk timezone, nilai dan urutan; jangan menulis ke DB aktif. Uji login, CSRF, transaksi, limit dan refresh existing; jangan mengklaim test yang tidak dijalankan. Pertahankan 8 test lama. Pastikan konfigurasi .env dan startup script tetap berfungsi. Jika MariaDB terisolasi tidak tersedia, laporkan blocker dan jalankan unit test yang aman saja. Jangan mengubah DB aktif termasuk view atau grant tanpa izin.

## Deliverables
Implementasi langsung pada source code; update README, docs/SQL_QUERY_EXAMPLES.md (semua contoh, tujuan, keterbatasan, urutan ASC/DESC), docs/ADVANCED_SQL_REPORT.md (AST/function mapping, perubahan, test aktual, hasil dan blocker), optional script view. Jangan memasukkan output data historis, rahasia, log, atau dump ke Git. Laporkan git diff --stat, file yang diubah, cara restart via scripts/run.ps1 dan perintah commit/push manual. Jangan commit atau push.
