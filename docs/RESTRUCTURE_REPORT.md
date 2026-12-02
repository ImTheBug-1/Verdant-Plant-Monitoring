# Laporan restrukturisasi Verdant tahap 01

Struktur direktori selesai dipindahkan. Pemeriksaan aplikasi lokal lulus. Verifikasi MariaDB dan kompilasi firmware masih tertunda.

## Pemetaan

| Lokasi lama | Lokasi baru | Alasan |
| --- | --- | --- |
| `Dashboard/` | `dashboard/` | Menyatukan sumber Flask, template, Chart.js, aset, tes, dan konfigurasi lokal |
| `PlantMonitoringDB/PlantMonitoringDB/db_plant_monitoring.sql` | `database/db_plant_monitoring.sql` | Menyimpan dump yang sudah ada di direktori database |
| `PlantMonitoringDB/PlantMonitoringDB/PlantMonitoringDB.ino` | `firmware/PlantMonitoringDB/PlantMonitoringDB.ino` | Mempertahankan nama direktori yang sama dengan sketch Arduino |
| `PlantMonitoringDB/PlantMonitoringDB/plant_monitoring/` | `backend_php/plant_monitoring/` | Mempertahankan struktur sumber PHP dan nama deployment |
| Instruksi tahap 01, prompt V4, dan prompt dashboard V1–V3 | `docs/codex/` | Arsip lokal karena prompt memuat konteks konfigurasi dan sebagian memuat path pribadi |
| `Dashboard/README.md` | `.local/holding/DASHBOARD_README.md` | Arsip petunjuk sebelum pemindahan |
| `PlantMonitoringDB/PlantMonitoringDB/doksliprabowoteddy.txt` | `.local/holding/doksliprabowoteddy.txt` | Fungsi belum terkonfirmasi |
| Direktori lama `PlantMonitoringDB/` setelah isinya dipindahkan | `.local/holding/PlantMonitoringDB/` | Mempermudah rollback |
| `VERDANT_02_GITHUB_RELEASE.md` | Root proyek | Titik masuk tahap berikutnya |

`dashboard/.env` tetap identik secara byte. `app.py` sekarang memuat file tersebut melalui path relatif terhadap file aplikasi dengan `override=True` sebelum impor modul lokal. Dua virtual environment lama tetap berada di direktori yang sama secara efektif pada filesystem Windows, dengan perubahan kapitalisasi direktori induk. `.venv-local` menggunakan Python 3.12.6 dan berhasil menjalankan aplikasi. `.venv` lama mengacu ke instalasi Python 3.14 yang tidak tersedia dan dipertahankan untuk pemulihan.

Aturan ignore root melindungi konfigurasi lokal, venv, cache, log, dump SQL, dan arsip prompt. `.env.example` dikecualikan dari aturan ignore dan aturan yang sudah ada di dashboard dipertahankan. Pencarian folder dan penanda repositori tidak menemukan `.git` di proyek atau induknya. Git CLI tidak tersedia, sehingga status dan aturan ignore tidak dapat diperiksa dengan Git. Aturan `.env` dan pengecualian `.env.example` diperiksa dari pola yang ditulis.

## Hasil pengujian

| Pemeriksaan | Hasil |
| --- | --- |
| Manifest SHA-256 | Semua 2.678 file lama cocok segera setelah pemindahan. Pemeriksaan setelah pengeditan menemukan satu perbedaan yang direncanakan pada `dashboard/app.py`. |
| Sintaks, impor, dan startup Flask | Lulus. Startup dari root merespons HTTP 200 di `127.0.0.1:5000`. Variabel lingkungan lama yang disimulasikan digantikan oleh konfigurasi dashboard. |
| Rute, halaman, dan aset | Semua rute Flask terdaftar. Test client menerima HTTP 200 untuk Overview, Trend Analytics, Explorer, Chart.js, dan CSS. Tes struktur Overview memeriksa tiga bagian secara independen sesuai urutan Tanaman, Tangki, dan Lingkungan. Semua file JavaScript lulus pemeriksaan sintaks. |
| Suite Python | 6 dari 8 lulus sebelum dan sesudah pemindahan. `test_monitoring_matches_database` dan `test_explorer_tables_and_filters` menerima HTTP 503 karena koneksi MariaDB gagal dengan kode 2003. |
| MariaDB dan data dashboard | `SELECT 1` melalui konfigurasi asli gagal dengan kode 2003. Tidak ada listener pada `127.0.0.1:3306`. Tampilan data nyata, filter Explorer, dan grafik dengan data aktif masih perlu diverifikasi saat MariaDB berjalan. |
| SQL Workspace | Endpoint sesi melaporkan `configured=true` dan menyediakan CSRF. Tes login, CSRF, klasifikasi SQL, dan konfirmasi lulus menggunakan fixture tanpa menjalankan DML. Login admin asli, SELECT berizin, grant efektif, serta commit dan rollback transaksi belum diverifikasi. |
| PHP dan XAMPP | Lint PHP 8.2.12 lulus. Hash sumber sama dengan salinan di `htdocs/plant_monitoring/insert.php`. Kontrak firmware memakai POST form ke `/plant_monitoring/insert.php`. Pengujian tidak mengirim data sensor. |
| Arduino | Nama sketch dan direktorinya cocok. Arduino CLI tersedia dari Arduino IDE, tetapi platform ESP32 dan library sketch belum terpasang. Firmware belum dikompilasi atau di-flash. |

SQL Workspace memakai koneksi dengan akun terpisah dan memeriksa hak akses tabel. Implementasi mempertahankan autentikasi sesi dan CSRF, satu pernyataan per eksekusi, persyaratan WHERE pada UPDATE dan DELETE, pembatasan DDL serta operasi admin, lintas skema dan berkas, konfirmasi perubahan, dan transaksi pending 45 detik. Batas default adalah 100 baris terdampak dan 500 baris hasil. Setelah commit, klien memperbarui Explorer dan menginvalidasi data monitoring yang tersimpan. Pemeriksaan ini berasal dari kode dan tes yang disebutkan di atas.

Database aktif dan salinan deployment XAMPP tidak disentuh. Pengujian koneksi memakai operasi baca. GitHub belum disiapkan.

## Menjalankan dari root

```powershell
& .\dashboard\.venv-local\Scripts\python.exe .\dashboard\app.py
```

Prosedur menjalankan ulang suite tersedia di [README proyek](../README.md).

## Pemulihan

1. Gunakan `.local/PHASE01_MANIFEST.csv` untuk membalik pemindahan dari kolom `New` ke `Old`. Manifest memuat SHA-256 awal setiap file. Cadangan sumber dan konfigurasi tersedia di bawah `%LOCALAPPDATA%/VerdantBackups/phase01-20261202-112408/`.
2. Sebelum rollback, pastikan Flask sudah ditutup dan transaksi pending sudah diselesaikan. Pulihkan direktori kosong `PlantMonitoringDB/` dari `.local/holding/` lalu kembalikan dump, sketch, direktori PHP, dan berkas TXT sesuai pemetaan.
3. Kembalikan README dan prompt dashboard ke direktori dashboard, serta instruksi tahap 01 dan prompt V4 ke root. Ubah kapitalisasi `dashboard` menjadi `Dashboard` melalui nama sementara yang belum dipakai. Pertahankan venv di dalamnya.
4. Pulihkan versi awal `Dashboard/app.py` dari cadangan setelah memeriksa apakah ada perubahan baru yang perlu disimpan. Arsipkan README root, aturan ignore root, dan laporan yang dibuat tahap ini jika ingin mengembalikan tampilan direktori awal. Cadangan dan manifest tetap berguna untuk memeriksa hasil rollback.

Setelah verifikasi MariaDB hanya-baca lulus, gunakan `VERDANT_02_GITHUB_RELEASE.md` dari root proyek untuk tahap berikutnya.
