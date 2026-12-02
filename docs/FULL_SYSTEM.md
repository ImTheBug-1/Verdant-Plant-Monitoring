# Sistem lengkap Verdant

ESP32 mengirim form HTTP ke `/plant_monitoring/insert.php`. PHP menyimpan `pengukuran` dan `status_sensor` di MariaDB. Flask membaca database yang sama melalui koneksi terpisah.

## PHP di Apache XAMPP

1. Selesaikan provisioning database di [panduan database](../database/README.md). Pemilik snapshot perlu menyediakan baris referensi `P001` sampai `P007` di `parameter` dan `S001` sampai `S006` di `sensor`, berikut relasi induknya. Skema kosong tidak memiliki ID tersebut.
2. Untuk pemasangan baru, salin `backend_php/plant_monitoring/config.local.php.example` ke `config.local.php` di direktori yang sama. Isi host, port, nama database, user, password, dan API key lokal. Gunakan port MySQL dari instalasi Anda. Tetapkan API key acak berbentuk heksadesimal agar kompatibel dengan payload form firmware.
3. Gunakan akun ingest khusus dengan `INSERT` pada `db_plant_monitoring.pengukuran` dan `db_plant_monitoring.status_sensor`. Untuk instalasi tim baru, buat akun dengan host yang cocok lalu gunakan template berikut pada server tim. Simpan versi berpassword secara lokal.

```sql
CREATE USER 'verdant_ingest'@'127.0.0.1' IDENTIFIED BY '<PASSWORD_DB_INGEST>';
GRANT INSERT ON `db_plant_monitoring`.`pengukuran` TO 'verdant_ingest'@'127.0.0.1';
GRANT INSERT ON `db_plant_monitoring`.`status_sensor` TO 'verdant_ingest'@'127.0.0.1';
```

4. Untuk deployment baru, salin hanya `insert.php` dan `config.local.php` ke `htdocs/plant_monitoring/` pada XAMPP. Aktifkan Apache dengan PHP dan ekstensi `mysqli`. Pakai host LAN dan port Apache yang dapat dijangkau ESP32. Batasi akses endpoint HTTP ke jaringan perangkat yang tepercaya.

Kontrak form menggunakan `application/x-www-form-urlencoded`. Kolom `api_key` wajib, dengan pengukuran berikut.

| Parameter | Sensor | Field form |
| --- | --- | --- |
| P001 | S001 | soil_res |
| P002 | S002 | soil_cap |
| P003 | S003 | temp_air |
| P004 | S003 | humidity_air |
| P005 | S004 | light_lux |
| P006 | S005 | temp_water |
| P007 | S006 | water_level |

Tes tanpa menulis ke MariaDB dapat dilakukan dengan lint `php -l` untuk kedua file dan HTTP GET ke endpoint. Untuk XAMPP pada port 80, gunakan `curl.exe -i http://127.0.0.1/plant_monitoring/insert.php` dan harapkan HTTP 405. Endpoint memeriksa metode request sebelum membuka koneksi MariaDB. Setelah konfigurasi tersedia, form POST dengan API key yang sengaja salah harus mendapat HTTP 401. Gunakan data uji dengan API key valid hanya pada instalasi disposable yang terpisah dan disetujui.

## Sketch ESP32

1. Buka `firmware/PlantMonitoringDB/PlantMonitoringDB.ino` di Arduino IDE. Pasang platform **esp32 by Espressif Systems** dan pilih board yang sesuai perangkat fisik. Model board spesifik, versi core ESP32, dan versi library yang digunakan sebelumnya belum terdokumentasi di sumber. Catat versi yang berhasil diverifikasi oleh tim.
2. Pasang library yang menyediakan header `DHT.h` (DHT sensor library untuk DHT11, beserta Adafruit Unified Sensor jika memakai library Adafruit), `BH1750.h`, `OneWire.h`, dan `DallasTemperature.h`. Header `WiFi.h`, `HTTPClient.h`, dan `Wire.h` berasal dari platform ESP32. Sketch memakai `BH1750::begin`, `readLightLevel`, `getTempCByIndex` dan API ESP32 untuk ADC.
3. Salin `secrets.local.h.example` ke `secrets.local.h` dalam folder sketch. Isi SSID, password Wi-Fi, URL Apache dari jaringan ESP32, serta API key yang sama dengan PHP. Gunakan mode **Verify** untuk kompilasi tanpa upload.

| Sensor atau bus | Pin pada source |
| --- | --- |
| Soil resistif | GPIO 34 |
| Soil kapasitif | GPIO 35 |
| Water level | GPIO 32 |
| DHT11 | GPIO 4 |
| DS18B20 | GPIO 18 |
| BH1750 melalui I²C | SDA GPIO 21, SCL GPIO 22 |

Sketch menggunakan ADC 12-bit, serial 115200, interval kirim 30 detik dan durasi logging 60 menit. Tabel menunjukkan penetapan pin pada kode. Gunakan dokumentasi perangkat untuk wiring listrik.
