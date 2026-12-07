# Verdant V6 · Smoke test SQL

Buka `/explorer`, login SQL Workspace, lalu jalankan satu blok SQL per eksekusi. Gunakan akun workspace berizin per objek. Jalankan pembanding di DBeaver dengan koneksi baca-saja ke schema yang sama. Pakai zona waktu sesi yang sama saat membandingkan bucket. Schema tanpa hasil pengukuran dapat mengembalikan hasil kosong.

## Dasar · Metadata

```sql
SHOW TABLES;
```

Harapkan satu kolom nama objek. Cocokkan tujuh tabel aplikasi dan keberadaan view opsional dengan navigator DBeaver.

```sql
DESCRIBE sensor;
```

Harapkan `Field`, `Type`, `Null`, `Key`, `Default`, dan `Extra`. Verifikasi FK di **Relations** atau constraint DBeaver. `MUL` menunjukkan indeks dan tidak cukup untuk menyimpulkan FK.

```sql
SHOW CREATE TABLE sensor;
```

Harapkan `Table` dan `Create Table`. Cocokkan deklarasi PK, indeks, dan FK dengan tab Structure, Indexes, dan Relations.

```sql
SHOW INDEX FROM sensor;
```

```sql
SHOW KEYS FROM sensor;
```

Kedua perintah menampilkan hasil yang sama. Periksa `Key_name`, `Non_unique`, `Seq_in_index`, `Column_name`, `Sub_part`, dan `Index_type`. Statistik perkiraan seperti `Cardinality` pada hasil MariaDB berbeda makna dari kardinalitas relasi ERD.

```sql
SHOW FULL COLUMNS FROM sensor;
```

```sql
SHOW COLUMNS FROM sensor;
```

Bandingkan tipe, nullability, dan default. Bentuk `FULL` menambahkan `Collation`, `Privileges`, dan `Comment`.

```sql
SHOW CREATE VIEW v_laporan_pengukuran;
```

Jalankan jika view tersedia dan akun memiliki grant scoped `SHOW VIEW`. Harapkan kolom `View`, `Create View`, `character_set_client`, dan `collation_connection`. Header output Verdant menghilangkan akun definer. Lihat [template grant opsional](../database/grant_schema_view.sql.example).

## Lanjut · Regresi analisis V5

Periksa kolom hasil dan nilai terhadap query yang sama di DBeaver. Dataset fixture menyediakan hasil yang dapat direproduksi untuk kasus pembanding lebih lengkap dalam [contoh V5](SQL_QUERY_EXAMPLES.md).

```sql
SELECT id_parameter, COUNT(nilai) AS jumlah, MIN(nilai) AS minimum,
       MAX(nilai) AS maksimum, ROUND(AVG(nilai), 2) AS rata_rata
FROM pengukuran GROUP BY id_parameter;
```

Bandingkan hitungan nilai non-NULL serta agregat per `id_parameter`.

```sql
SELECT id_parameter,
       FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu) / 1800) * 1800) AS interval_30_menit,
       ROUND(AVG(nilai), 2) AS rata_rata
FROM pengukuran GROUP BY id_parameter, interval_30_menit
ORDER BY rata_rata DESC;
```

Periksa kolom `interval_30_menit` mengikuti batas menit 00/30 dan rata-rata sesuai isi bucket.

```sql
SELECT s.id_sensor, p.id_parameter, COUNT(m.id_pengukuran) AS jumlah
FROM sensor s LEFT JOIN parameter p ON s.id_sensor = p.id_sensor
LEFT JOIN pengukuran m ON p.id_parameter = m.id_parameter
GROUP BY s.id_sensor, p.id_parameter;
```

Periksa sensor tanpa pengukuran tetap muncul dengan `jumlah` nol.

```sql
SELECT m.id_parameter, m.nilai,
       CASE WHEN m.nilai IS NULL OR b.batas_min IS NULL OR b.batas_max IS NULL THEN 'Belum diketahui'
            WHEN m.nilai BETWEEN b.batas_min AND b.batas_max THEN 'Normal'
            ELSE 'Di luar batas' END AS status_nilai
FROM pengukuran m LEFT JOIN batas_parameter b ON m.id_parameter = b.id_parameter
LIMIT 100;
```

Periksa `status_nilai` berdasarkan nilai dan batas, termasuk parameter tanpa batas.

```sql
SELECT id_parameter, STDDEV_POP(nilai) AS deviasi, VAR_POP(nilai) AS varians
FROM pengukuran GROUP BY id_parameter;
```

Periksa statistik populasi per parameter, dengan toleransi pembulatan saat diperlukan.

```sql
SELECT id_parameter, nilai, waktu FROM pengukuran
WHERE id_parameter = 'P002'
  AND nilai > (SELECT AVG(nilai) FROM pengukuran WHERE id_parameter = 'P002');
```

Setiap `nilai` yang muncul harus melebihi rata-rata P002. Hasil dapat kosong bila pengukuran P002 belum tersedia.

## Batas Workspace dan pengujian negatif

Satu statement per eksekusi. Batas keluaran query umum 500 baris, 64 kolom, dan waktu eksekusi MariaDB 5 detik per statement. SQL mentah untuk DDL, DCL, TCL, akses bebas ke katalog sistem, dynamic SQL, dan window functions berada di luar whitelist. Pengujian penolakan dijalankan melalui validator dan fixture disposable. Gunakan sandbox DBeaver terpisah untuk latihan DDL atau window functions. Commit dan Rollback perubahan Workspace tersedia melalui tombol di UI.
