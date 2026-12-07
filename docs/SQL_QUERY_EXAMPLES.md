# Contoh query SQL Workspace

Jalankan satu statement per eksekusi. ASC berarti nilai kecil atau waktu lama tampil lebih dahulu. DESC membalik urutan. Untuk nilai urut yang sama, tambahkan ID sebagai kolom urut terakhir jika hasil harus stabil.

## Interval dan batas

Bucket 30 menit mengikuti awal jam dan setengah jam (:00 dan :30). Sampel pada 08:30:00 masuk bucket 08:30. Kolom `waktu` bertipe DATETIME dan menyimpan tanggal serta jam tanpa offset. `UNIX_TIMESTAMP(waktu)` dan `FROM_UNIXTIME` memakai zona waktu sesi MariaDB. Workspace mengikuti zona sesi server. Untuk perbandingan antar instalasi, samakan konteks zona waktu saat menafsirkan hasil. Perubahan offset DST dapat memengaruhi konversi epoch. `DATE_FORMAT` pada DQL 6b mengelompokkan jam dari DATETIME secara langsung.

Jumlah menunjukkan banyaknya pengukuran. Persentase membagi jumlah kategori dengan total pengukuran parameter yang memiliki batas. `NULLIF(total, 0)` menghasilkan persentase NULL jika penyebutnya nol. Query DQL 4 dengan LEFT JOIN menampilkan parameter tanpa batas. Bandingkan rata-rata dalam parameter dan satuan yang sama.

## Query

### DQL 1

Minimum, maksimum, dan rata-rata per parameter. Hasil diurutkan menurut ID parameter ASC.

```sql
SELECT id_parameter, MIN(nilai) AS nilai_min, MAX(nilai) AS nilai_max, ROUND(AVG(nilai),2) AS nilai_avg FROM pengukuran GROUP BY id_parameter ORDER BY id_parameter;
```

### DQL 2

Hitung nilai yang terukur per parameter. COUNT(nilai) mengabaikan NULL. Urutan ID parameter ASC.

```sql
SELECT id_parameter, COUNT(nilai) AS jumlah_terukur FROM pengukuran GROUP BY id_parameter ORDER BY id_parameter;
```

### DQL 3

Rata-rata setiap parameter per bucket 30 menit, diurutkan menurut rata-rata DESC. Gunakan ID parameter dan satuan masing-masing untuk interpretasi.

```sql
SELECT id_parameter, FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu)/1800)*1800) AS interval_30_menit, ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran GROUP BY id_parameter, interval_30_menit ORDER BY rata_rata DESC;
```

### DQL 3 - P002

Bucket 30 menit untuk P002 dengan rata-rata ASC.

```sql
SELECT id_parameter, FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu)/1800)*1800) AS interval_30_menit, ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran WHERE id_parameter='P002' GROUP BY id_parameter, interval_30_menit ORDER BY rata_rata ASC;
```

### DQL 4

Klasifikasikan pengukuran yang memiliki konfigurasi batas. Urutan waktu ASC. Nilai tepat pada batas termasuk Normal.

```sql
SELECT pg.id_pengukuran, pg.id_parameter, pg.nilai, bp.batas_min, bp.batas_max, pg.waktu, CASE WHEN pg.nilai < bp.batas_min THEN 'Di Bawah Batas' WHEN pg.nilai > bp.batas_max THEN 'Di Atas Batas' ELSE 'Normal' END AS status_pengukuran FROM pengukuran pg JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter ORDER BY pg.waktu;
```

### DQL 4 - termasuk parameter tanpa batas

LEFT JOIN mempertahankan setiap pengukuran. Baris tanpa konfigurasi mendapat status Batas Belum Diatur. Urutan waktu ASC.

```sql
SELECT pg.id_pengukuran, pg.id_parameter, pg.nilai, bp.batas_min, bp.batas_max, pg.waktu, CASE WHEN bp.id_parameter IS NULL THEN 'Batas Belum Diatur' WHEN pg.nilai < bp.batas_min THEN 'Di Bawah Batas' WHEN pg.nilai > bp.batas_max THEN 'Di Atas Batas' ELSE 'Normal' END AS status_pengukuran FROM pengukuran pg LEFT JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter ORDER BY pg.waktu;
```

### DQL 5

Tampilkan nilai dan satuan per sensor dalam rentang waktu inklusif. Urutan ID sensor lalu waktu ASC. Rentang contoh dapat kosong pada database tim.

```sql
SELECT p.id_sensor,p.id_parameter,p.nama_parameter,p.satuan,pg.nilai,pg.waktu FROM pengukuran pg JOIN parameter p ON pg.id_parameter=p.id_parameter WHERE pg.waktu BETWEEN '2026-12-03 08:30:00' AND '2026-12-03 09:30:00' ORDER BY p.id_sensor,pg.waktu;
```

### DQL 6a

Kelompokkan menurut parameter dan timestamp yang sama persis. Urutan waktu lalu ID parameter ASC.

```sql
SELECT id_parameter,waktu,ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran GROUP BY id_parameter,waktu ORDER BY waktu ASC,id_parameter;
```

### DQL 6b

Kelompokkan menurut parameter dan jam kalender. DATE_FORMAT menghasilkan teks dengan menit dan detik 00. Urutan jam lalu ID parameter ASC.

```sql
SELECT id_parameter,DATE_FORMAT(waktu,'%Y-%m-%d %H:00:00') AS jam_pengukuran,ROUND(AVG(nilai),2) AS rata_rata FROM pengukuran GROUP BY id_parameter,DATE_FORMAT(waktu,'%Y-%m-%d %H:00:00') ORDER BY jam_pengukuran ASC,id_parameter;
```

### DQL 7

Hitung pengukuran di dalam dan di luar batas per parameter. Urutan jumlah di luar batas DESC. Parameter tanpa batas dikeluarkan dari kedua kategori.

```sql
SELECT pg.id_parameter,COUNT(CASE WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 1 END) AS jumlah_di_luar_batas,COUNT(CASE WHEN pg.nilai >= bp.batas_min AND pg.nilai <= bp.batas_max THEN 1 END) AS jumlah_di_dalam_batas FROM pengukuran pg JOIN batas_parameter bp ON pg.id_parameter=bp.id_parameter GROUP BY pg.id_parameter ORDER BY jumlah_di_luar_batas DESC;
```

### DQL 7 - persentase di luar batas

Urutan persentase di luar batas DESC, lalu ID parameter ASC.

```sql
WITH ringkasan AS (
    SELECT pg.id_parameter, COUNT(*) AS total,
           COUNT(CASE WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 1 END) AS jumlah_di_luar_batas,
           COUNT(CASE WHEN pg.nilai BETWEEN bp.batas_min AND bp.batas_max THEN 1 END) AS jumlah_di_dalam_batas
    FROM pengukuran pg
    JOIN batas_parameter bp ON pg.id_parameter = bp.id_parameter
    GROUP BY pg.id_parameter
)
SELECT id_parameter, total, jumlah_di_luar_batas, jumlah_di_dalam_batas,
       ROUND(100.0 * jumlah_di_luar_batas / NULLIF(total, 0), 2) AS persen_di_luar_batas,
       ROUND(100.0 * jumlah_di_dalam_batas / NULLIF(total, 0), 2) AS persen_di_dalam_batas
FROM ringkasan
ORDER BY persen_di_luar_batas DESC, id_parameter ASC;
```

### DQL 7 - persentase di dalam batas

Urutan persentase di dalam batas DESC, lalu ID parameter ASC.

```sql
WITH ringkasan AS (
    SELECT pg.id_parameter, COUNT(*) AS total,
           COUNT(CASE WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 1 END) AS jumlah_di_luar_batas,
           COUNT(CASE WHEN pg.nilai BETWEEN bp.batas_min AND bp.batas_max THEN 1 END) AS jumlah_di_dalam_batas
    FROM pengukuran pg
    JOIN batas_parameter bp ON pg.id_parameter = bp.id_parameter
    GROUP BY pg.id_parameter
)
SELECT id_parameter, total, jumlah_di_luar_batas, jumlah_di_dalam_batas,
       ROUND(100.0 * jumlah_di_luar_batas / NULLIF(total, 0), 2) AS persen_di_luar_batas,
       ROUND(100.0 * jumlah_di_dalam_batas / NULLIF(total, 0), 2) AS persen_di_dalam_batas
FROM ringkasan
ORDER BY persen_di_dalam_batas DESC, id_parameter ASC;
```

### JOIN 1

Ringkasan nilai per sensor dan per parameter beserta satuannya. Urutan tidak ditentukan.

```sql
SELECT s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter,p.satuan,COUNT(pg.id_pengukuran) AS jumlah,MIN(pg.nilai) AS minimum,MAX(pg.nilai) AS maksimum,ROUND(AVG(pg.nilai),2) AS rata_rata FROM sensor s JOIN parameter p ON s.id_sensor=p.id_sensor JOIN pengukuran pg ON p.id_parameter=pg.id_parameter GROUP BY s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter,p.satuan;
```

### JOIN 2

Persentase pengukuran di luar batas per sensor dan parameter. Urutan persentase DESC. Parameter tanpa batas tidak ikut dihitung.

```sql
SELECT s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter,COUNT(*) AS total,ROUND(100.0*COUNT(CASE WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 1 END)/NULLIF(COUNT(*),0),2) AS persen_di_luar_batas FROM sensor s JOIN parameter p ON s.id_sensor=p.id_sensor JOIN pengukuran pg ON p.id_parameter=pg.id_parameter JOIN batas_parameter bp ON p.id_parameter=bp.id_parameter GROUP BY s.id_sensor,s.nama_sensor,p.id_parameter,p.nama_parameter ORDER BY persen_di_luar_batas DESC;
```

### JOIN 3

Rata-rata per tanaman, parameter, dan bucket 30 menit. Kolom sesi_30_menit berisi bucket jam kalender. Urutan tanaman, bucket, lalu parameter ASC.

```sql
SELECT t.id_tanaman,t.nama_tanaman,p.id_parameter,p.nama_parameter,p.satuan,FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(pg.waktu)/1800)*1800) AS sesi_30_menit,ROUND(AVG(pg.nilai),2) AS rata_rata FROM tanaman t JOIN sensor s ON t.id_tanaman=s.id_tanaman JOIN parameter p ON s.id_sensor=p.id_sensor JOIN pengukuran pg ON p.id_parameter=pg.id_parameter GROUP BY t.id_tanaman,t.nama_tanaman,p.id_parameter,p.nama_parameter,p.satuan,sesi_30_menit ORDER BY t.id_tanaman,sesi_30_menit,p.id_parameter;
```

### JOIN 4

Cari sensor dengan jumlah pengukuran nol, termasuk sensor tanpa parameter. Urutan ID sensor ASC.

```sql
SELECT s.id_sensor,s.nama_sensor,COUNT(pg.id_pengukuran) AS jumlah_pengukuran FROM sensor s LEFT JOIN parameter p ON s.id_sensor=p.id_sensor LEFT JOIN pengukuran pg ON p.id_parameter=pg.id_parameter GROUP BY s.id_sensor,s.nama_sensor HAVING COUNT(pg.id_pengukuran)=0 ORDER BY s.id_sensor;
```

### SUBQUERY 1

Tampilkan pengukuran P002 di atas rata-rata P002 dengan subquery berkorelasi. Urutan nilai DESC. Dump referensi memetakan P002 ke Kelembapan Tanah Kapasitif (%). Periksa pemetaan pada instalasi tim sebelum menjalankan analisis.

```sql
SELECT pg.id_pengukuran,pg.id_parameter,pg.nilai,pg.waktu FROM pengukuran pg WHERE pg.id_parameter='P002' AND pg.nilai > (SELECT AVG(p2.nilai) FROM pengukuran p2 WHERE p2.id_parameter=pg.id_parameter) ORDER BY pg.nilai DESC;
```

### Verifikasi P002

Periksa nama dan satuan parameter yang tersedia.

```sql
SELECT id_parameter, nama_parameter, satuan FROM parameter WHERE id_parameter = 'P002';
```

### Fungsi waktu

Bandingkan tipe DATETIME dan teks hasil DATE_FORMAT, perubahan waktu, komponen kalender, dan waktu sesi. Urutan ID pengukuran ASC.

```sql
SELECT id_pengukuran, FROM_UNIXTIME(UNIX_TIMESTAMP(waktu)) AS waktu_sesi,
       FROM_UNIXTIME(UNIX_TIMESTAMP(waktu), '%H:%i') AS jam_menit,
       DATE_FORMAT(waktu, '%Y-%m-%d %H:%i:%s') AS waktu_teks,
       TIMESTAMPDIFF(MINUTE, waktu, TIMESTAMPADD(MINUTE, 30, waktu)) AS selisih_menit,
       DATE_ADD(waktu, INTERVAL 30 MINUTE) AS tambah,
       DATE_SUB(waktu, INTERVAL 30 MINUTE) AS kurang,
       YEAR(waktu) AS tahun, MONTH(waktu) AS bulan, DAY(waktu) AS hari,
       HOUR(waktu) AS jam, MINUTE(waktu) AS menit, SECOND(waktu) AS detik,
       NOW() AS sekarang, NOW(6) AS sekarang_presisi, UNIX_TIMESTAMP() AS epoch_sekarang
FROM pengukuran ORDER BY id_pengukuran LIMIT 5;
```

### Fungsi statistik

Bandingkan simpangan baku dan varians populasi dengan versi sampel. Fungsi sampel membutuhkan minimal dua nilai. Urutan ID parameter ASC.

```sql
SELECT id_parameter, STDDEV(nilai) AS simpangan_pop, STDDEV_POP(nilai) AS simpangan_pop_eksplisit,
       STDDEV_SAMP(nilai) AS simpangan_sampel, VARIANCE(nilai) AS varians_pop,
       VAR_POP(nilai) AS varians_pop_eksplisit, VAR_SAMP(nilai) AS varians_sampel
FROM pengukuran GROUP BY id_parameter ORDER BY id_parameter;
```

### Fungsi matematika

Contoh bilangan positif untuk akar dan logaritma. MOD mengembalikan sisa pembagian.

```sql
SELECT POWER(3, 2) AS pangkat, SQRT(9) AS akar, 10 / MOD(8, 3) AS pembagian,
       MOD(8, 3) AS sisa, LOG(10) AS log_natural, LOG(2, 8) AS log_basis_dua,
       LOG10(100) AS log_basis_sepuluh, EXP(1) AS eksponensial;
```

### Rentang kosong

Contoh variasi DQL 5 dengan tanggal lebih awal. Pada fixture, hasilnya nol baris.

```sql
SELECT p.id_sensor,p.id_parameter,p.nama_parameter,p.satuan,pg.nilai,pg.waktu FROM pengukuran pg JOIN parameter p ON pg.id_parameter=p.id_parameter WHERE pg.waktu BETWEEN '2000-01-01 08:30:00' AND '2000-01-01 09:30:00' ORDER BY p.id_sensor,pg.waktu;
```

### Denominator nol

Aggregate tanpa GROUP BY tetap menghasilkan satu baris pada himpunan kosong. NULLIF mengubah penyebut nol menjadi NULL.

```sql
SELECT COUNT(*) AS total, 100.0 * COUNT(*) / NULLIF(COUNT(*), 0) AS persentase
FROM pengukuran WHERE 1 = 0;
```

### VIEW laporan

Jalankan setelah administrator memasang view dan memberikan SELECT. Urutan tidak ditentukan.

```sql
SELECT * FROM v_laporan_pengukuran;
```

## Provisioning view opsional

Di DBeaver, administrator memilih schema Verdant, meninjau lalu menjalankan `database/views_reporting.sql`. Setelah itu, administrator memberikan privilege `SELECT` khusus pada `v_laporan_pengukuran` kepada akun workspace dengan username dan host yang sesuai instalasi. View memakai `SQL SECURITY INVOKER`, sehingga akun juga memerlukan SELECT pada tabel sumber. Gunakan DQL 4 dengan LEFT JOIN jika view belum tersedia. Login workspace tetap dapat digunakan tanpa view.
