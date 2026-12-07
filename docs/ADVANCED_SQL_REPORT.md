# Laporan Advanced SQL Workspace

## Audit validator

SQLGlot 28.10.1 diperiksa dengan parser dan generator MySQL. Versi ini dikunci di requirements karena nama node, bentuk argumen, dan transformasi generator adalah bagian dari validasi. Sebelum perubahan, `classify()` memeriksa kelas node dan nama fungsi kanonik. Semua nama CTE dikumpulkan ke satu set untuk seluruh statement. Opsi SELECT belum diperiksa per argumen, dan hasil generator belum diparse ulang. Koneksi workspace sudah memakai akun non-root, pemeriksaan grant, transaksi READ ONLY untuk query baca, serta timeout sesi.

| Sintaks MariaDB | AST bawaan MySQL SQLGlot 28.10.1 | AST dan SQL workspace |
| --- | --- | --- |
| FROM_UNIXTIME | `UnixToTime` / `UNIX_TO_TIME`, argumen `this, format` | Panggilan native berargumen satu atau dua. Bentuk satu argumen menghasilkan nilai waktu dan bentuk dua argumen menghasilkan teks. |
| UNIX_TIMESTAMP, NOW | `Anonymous(this, expressions)` | Nama persis dan aritas nol atau satu. Presisi NOW dibatasi ke 0–6. |
| DATE_FORMAT | `TimeToStr` / `TIME_TO_STR`, argumen `this, format` | Dua argumen native. Generator bawaan dapat membuang DATE eksplisit dari argumen pertama. |
| TIMESTAMPDIFF | `TimestampDiff` / `TIMESTAMPDIFF`, argumen `this, expression, unit` | Unit `Var` divalidasi. Generator menulis `TIMESTAMPDIFF(MINUTE, waktu, ...)` sesuai urutan MariaDB. |
| TIMESTAMPADD | `Anonymous`, unit berupa `Column` dengan `Identifier` polos | Tiga argumen native dengan unit sederhana yang diizinkan. |
| DATE_ADD, DATE_SUB | `DateAdd` / `DATE_ADD`, `DateSub` / `DATE_SUB`, argumen `this, expression, unit` | Dua argumen native dan node `Interval(this, unit)` divalidasi. Pertahankan DATE eksplisit serta tipe interval numerik dan teks. |
| YEAR, MONTH, DAY, HOUR, MINUTE, SECOND | Kelas sesuai nama, argumen `this`. YEAR, MONTH, DAY dapat memuat `TsOrDsToDate` | Render kembali fungsi kalender. `TsOrDsToDate` dirender sebagai DATE jika perlu oleh generator MySQL. |
| STDDEV, STDDEV_POP, STDDEV_SAMP | `Stddev`, `StddevPop`, `StddevSamp`, argumen `this` | Pertahankan bentuk masing-masing. |
| VARIANCE, VAR_POP, VAR_SAMP | `Variance`, `VariancePop`, `Variance`, argumen `this` | VARIANCE tetap typed. VAR_POP dan VAR_SAMP dipertahankan sebagai panggilan native satu argumen. Generator bawaan merender VAR_SAMP sebagai VARIANCE dan mengubah statistik dari sampel ke populasi. |
| POWER, SQRT, EXP | `Pow` / `POWER(this, expression)`, `Sqrt(this)`, `Exp(this)` | Pertahankan bentuk fungsi. |
| MOD, LOG, LOG10 | `Mod(this, expression)`; `Ln(this)` atau `Log(this, expression)`; `Log(this=10, expression)` | Pertahankan aritas dan bentuk panggilan native. Contoh `10 / MOD(8, 3)` menghasilkan 5. |
| CASE, AND/OR, BETWEEN, IS NULL | `Case(this, ifs, default)`, `If(this, true, false)`, `And/Or(this, expression)`, `Between(this, low, high)`, `Is(this, expression)` dengan `Null` | Semua cabang dan operand diperiksa. |

Panggilan native di atas memakai `Anonymous` dengan nama dan aritas eksplisit. Semua argumennya tetap ditelusuri. Fungsi analitik baru tersedia di jalur baca. MOD pada DML dipertahankan karena sudah didukung sebelumnya.

SELECT memeriksa daftar argumen per node. JOIN merujuk ke sumber melalui `this`, dengan opsi `on, side, kind, using, method`. `Subquery(this, alias)` dan operasi set diperiksa sampai ke query anak. CTE nonrekursif memakai `With(expressions)` dan `CTE(this, alias)`. Badan CTE melihat scope luar dan CTE pendahulu dalam WITH yang sama. Pembacaan tabel memeriksa identifier tanpa qualifier terhadap tabel aplikasi, CTE yang terlihat, atau view laporan. Target DML diperiksa terhadap tabel aplikasi. View hanya menerima grant SELECT pada skema konfigurasi.

Output generator diparse dan divalidasi lagi sebelum eksekusi. Query baca biasa menambahkan LIMIT 501 sebagai penanda truncation dengan maksimum 500 baris untuk klien. Scope pemeriksaan mencakup paling banyak 1.000 node, kedalaman AST 48, delapan JOIN, serta 24 node SELECT, operasi set, dan CTE gabungan. MariaDB tetap membatasi komputasi dengan `max_statement_time=5` dan menunggu kunci InnoDB paling lama tiga detik. Jalur write tetap membutuhkan konfirmasi, batas affected rows, dan transaksi 45 detik.

## Query asli dan normalisasi

Tabel ini merangkum node AST khas di parser MySQL bawaan, keluaran generator workspace, dan jumlah baris **fixture sintetis**. Query lengkap ada di [SQL Query Examples](SQL_QUERY_EXAMPLES.md). Semua hasil di bawah dibandingkan dengan eksekusi query asli di sesi UTC dan UTC+07:00, termasuk tipe kolom MariaDB. Urutan dibandingkan saat contoh memakai ORDER BY. JOIN 1 dan view dibandingkan sebagai kumpulan baris dengan multiplicity.

| Contoh | Node AST khas | Bentuk SQL setelah normalisasi | Baris |
| --- | --- | --- | ---: |
| DQL 1 | Min, Max, Round, Avg, Group, Ordered | Agregat dan ORDER BY id_parameter dipertahankan. | 3 |
| DQL 2 | Count, Group, Ordered | COUNT(nilai) dipertahankan. | 3 |
| DQL 3 | UnixToTime, Anonymous, Floor, Div, Mul | FROM_UNIXTIME dan UNIX_TIMESTAMP tetap native. GROUP BY memakai alias interval dan ORDER BY rata_rata DESC. | 7 |
| DQL 3 P002 | UnixToTime, Anonymous, Where | Filter P002 dan ORDER BY rata_rata ASC dipertahankan. | 4 |
| DQL 4 | Join, Case, If | Alias tabel ditulis dengan AS. Kondisi CASE dan ORDER BY waktu dipertahankan. | 11 |
| DQL 4 LEFT JOIN | Join(side=LEFT), Case, Is, Null | LEFT JOIN dan pemeriksaan IS NULL dipertahankan. | 12 |
| DQL 5 | Join, Between | JOIN dan batas BETWEEN inklusif dipertahankan. | 10 |
| DQL 6a | Avg, Round, Group | GROUP BY id_parameter, waktu dipertahankan. | 12 |
| DQL 6b | TimeToStr, Group | DATE_FORMAT(waktu, '%Y-%m-%d %H:00:00') tetap dipakai di SELECT dan GROUP BY. | 5 |
| DQL 7 | Case, If, Count, And, Or | COUNT(CASE WHEN ...) dan urutan jumlah di luar batas DESC dipertahankan. | 2 |
| DQL 7 persen di luar batas | With, CTE, Count, Between, Div, Nullif, Round | WITH ringkasan, NULLIF(total, 0), dan urutan persen di luar batas DESC dipertahankan. | 2 |
| DQL 7 persen di dalam batas | With, CTE, Count, Between, Div, Nullif, Round | WITH ringkasan, NULLIF(total, 0), dan urutan persen di dalam batas DESC dipertahankan. | 2 |
| JOIN 1 | Join, Count, Min, Max, Avg, Round | Dua JOIN dan GROUP BY per sensor dan parameter dipertahankan. | 3 |
| JOIN 2 | Join, Count, Case, Div, Nullif, Round | Tiga JOIN dan persentase dengan NULLIF dipertahankan. | 2 |
| JOIN 3 | Join, UnixToTime, Anonymous, Floor, Div, Mul | Bucket native, alias sesi_30_menit dan tiga kolom urut dipertahankan. | 6 |
| JOIN 4 | Join, Count, Having, EQ | Dua LEFT JOIN dan HAVING COUNT(pg.id_pengukuran) = 0 dipertahankan. | 2 |
| SUBQUERY 1 | Subquery, Avg, And, EQ, GT | Korelasi p2.id_parameter = pg.id_parameter dipertahankan. | 4 |
| Verifikasi P002 | Column, Where, EQ | Kolom nama dan satuan serta filter P002 dipertahankan. | 1 |
| Fungsi waktu | UnixToTime, TimeToStr, TimestampDiff, DateAdd, DateSub, Anonymous, node kalender | Fungsi dan format MariaDB dipertahankan, termasuk interval numerik dan LIMIT 5. | 5 |
| Fungsi statistik | Stddev, StddevPop, StddevSamp, Variance, VariancePop | VAR_SAMP dan VAR_POP tetap native, dengan hasil sampel dan populasi yang berbeda pada fixture. | 3 |
| Fungsi matematika | Pow, Sqrt, Div, Mod, Ln, Log, Exp | MOD, LOG, dan LOG10 tetap berupa panggilan. | 1 |
| Rentang kosong | Join, Between | Variasi DQL 5 dengan batas tanggal lebih awal. | 0 |
| Denominator nol | Count, Div, Nullif | NULLIF(COUNT(*), 0) menghasilkan persentase NULL. | 1 |
| VIEW laporan | Table, Star | SELECT * FROM v_laporan_pengukuran LIMIT 501. | 12 |

## Pengujian aktual

Python 3.12 dan MariaDB 10.4.32 dari XAMPP dipakai pada instance terisolasi dengan direktori data baru, port loopback tersendiri, skema proyek, serta fixture deterministik. Semua **15 tes lulus**, termasuk delapan tes lama. Seluruh fungsi yang diminta lulus dalam bentuk yang didokumentasikan. Unit TIMESTAMPADD dan TIMESTAMPDIFF mencakup MICROSECOND hingga YEAR. DATE_ADD dan DATE_SUB juga menerima unit interval gabungan MariaDB.

- Perbandingan query asli dan hasil normalisasi mencakup 24 contoh dokumentasi, CTE berantai, CTE di subquery, UNION ALL, INTERSECT, EXCEPT, dan EXISTS berkorelasi. Kasus tambahan membandingkan interval numerik dan teks, DATE eksplisit, dan format tanggal dinamis.
- Fixture mencakup 08:29:59 dan 08:30:00, batas minimum dan maksimum, pengukuran tanpa batas, sensor tanpa parameter, rentang kosong, dan penyebut nol. Sesi uji memakai offset UTC dan UTC+07:00 serta waktu NOW yang dibekukan. Koneksi workspace mengikuti zona waktu sesi yang diberikan server.
- Query yang melebihi batas kompleksitas ditolak. API memotong hasil menjadi 500 baris. Tes timeout memeriksa konfigurasi produksi lima detik, lalu memakai batas 0,01 detik pada satu koneksi uji untuk memicu dan memeriksa galat timeout MariaDB yang sebenarnya.
- Tes API memeriksa autentikasi, CSRF, konfirmasi, batas affected rows, Rollback, pembatalan lewat handler kedaluwarsa, Commit, serta data terbaru pada endpoint Overview dan Explorer. Refresh browser memakai JavaScript yang sudah ada. Perilaku browser diperiksa dari handler JavaScript, sementara GET setelah Commit dijalankan lewat Flask test client.
- Akun workspace diuji sebelum pemasangan view melalui koneksi dan SELECT tabel. View dipasang dan diuji hanya pada fixture. Tes grant menolak hak tulis ke view, wildcard, role, grant lintas skema, dan grant option.
- `scripts/run.ps1` dijalankan dari salinan aplikasi dengan .env fixture. Endpoint sesi melaporkan konfigurasi aktif dan endpoint monitoring membaca fixture. `pip check` pada interpreter .venv-local lulus.
- Pemetaan P002 pada dump referensi dan fixture adalah Kelembapan Tanah Kapasitif (%). Pemetaan instalasi aktif dapat diperiksa dengan query verifikasi di dokumentasi contoh.

## Menjalankan ulang

1. Siapkan instance MariaDB disposable pada port loopback berbeda. Sebagai administrator fixture, muat `database/schema.sql`, `dashboard/tests/workspace_fixture.sql`, lalu `database/views_reporting.sql` pada schema `db_plant_monitoring`.
2. Pada instance disposable, buat akun `verdant_fixture_read` dan `verdant_fixture_ws` yang dapat terhubung melalui loopback, dengan password fixture yang sama. Beri akun baca SELECT pada tabel aplikasi. Beri akun workspace SELECT, INSERT, UPDATE, DELETE per tabel aplikasi seperti template provisioning, dan SELECT khusus pada view. Untuk menguji hasil DDL view di V6, beri akun workspace fixture tambahan `SHOW VIEW` pada view laporan saja.
3. Dari direktori `dashboard`, set `VERDANT_SQL_TEST_PORT` dan `VERDANT_SQL_TEST_PASSWORD`. Gunakan pemanggilan di bawah agar konfigurasi fixture untuk delapan tes lama diterapkan setelah import `app`, termasuk pada checkout yang mempunyai .env lokal.
4. Untuk tes integrasi komposit V6, muat juga `dashboard/tests/schema_fixture.sql` pada instance disposable yang sama. Buat akun `verdant_composite_read` dan `verdant_composite_ws` dengan host loopback serta password fixture yang sama. Berikan masing-masing `SELECT` per tabel pada `verdant_v6_fixture.tanaman`, `sensor`, `parameter`, `tangki`, dan `status_sensor`. Cakupan fixture sengaja melewati `fixture_private`. Set `$env:VERDANT_COMPOSITE_FIXTURE = '1'`. Jangan memuat fixture ke instance operasional.

```powershell
@'
import os
import unittest

import app  # Load the local .env before overriding the fixture connection.

os.environ.update(
    DB_HOST="127.0.0.1",
    DB_PORT=os.environ["VERDANT_SQL_TEST_PORT"],
    DB_NAME="db_plant_monitoring",
    DB_USER="verdant_fixture_read",
    DB_PASSWORD=os.environ["VERDANT_SQL_TEST_PASSWORD"],
)
result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
raise SystemExit(not result.wasSuccessful())
'@ | & .\.venv-local\Scripts\python.exe -
```
