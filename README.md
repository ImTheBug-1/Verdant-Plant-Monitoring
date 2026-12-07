# Verdant Plant Monitoring & Data Analytics

Verdant memantau data tanaman, tangki, dan lingkungan. Flask membaca MariaDB dan menyajikan halaman Jinja dengan aset Chart.js lokal. Overview menampilkan tiga kategori sensor, Trend Analytics menampilkan deret waktu, dan Database Explorer menyediakan pencarian, pengurutan, paginasi, serta SQL Workspace untuk admin lokal.

| Direktori | Isi |
| --- | --- |
| `dashboard/` | Aplikasi Flask, API, template, aset, konfigurasi contoh, dan tes |
| `database/` | Skema tanpa data dan template provisioning akun MariaDB |
| `firmware/PlantMonitoringDB/` | Sketch ESP32 dan template konfigurasi |
| `backend_php/plant_monitoring/` | Endpoint PHP untuk menerima pengukuran |
| `scripts/` | Helper setup dan startup PowerShell |
| `docs/` | Panduan sistem lengkap dan laporan |

## Jalur 1 · Dashboard saja

Siapkan Windows, Git, Python 3.12 dengan Python Launcher, dan XAMPP dengan MySQL/MariaDB berjalan. DBeaver opsional sebagai klien SQL. Flask berjalan tanpa Apache. Dashboard bisa memakai snapshot yang disetujui tanpa ESP32 atau sensor fisik.

### Clone dan siapkan database

Terima undangan repository private dan ganti placeholder dengan URL dari pemilik.

```powershell
git clone '<REPOSITORY_URL>' verdant
Set-Location -LiteralPath .\verdant
py -3.12 --version
```

Di DBeaver, buat koneksi MariaDB dengan driver MariaDB, host `127.0.0.1`, port instalasi (biasanya `3306`), dan akun admin XAMPP milik Anda. Gunakan koneksi ke server lokal tanpa memilih skema saat database belum ada. Buka `database/schema.sql`, kaitkan editor dengan koneksi itu, lalu jalankan seluruh script dengan **Alt+X**. Refresh panel Database Navigator dan periksa tujuh tabel di `db_plant_monitoring`. Gunakan database baru dan kosong untuk import awal. Jika sudah memiliki database berisi data, lewati import awal.

Skema resmi tidak membawa data. Halaman dapat tampil kosong sampai tim mengimpor snapshot yang disetujui. Snapshot schema + data untuk database kosong menggantikan langkah import awal. Snapshot data-only memerlukan skema yang sudah dibuat. Panduan pemeriksaan dan export ada di [panduan database](database/README.md).

### Setup Python dan konfigurasi dashboard

Dari root proyek, jalankan `.\scripts\setup.ps1`. Script membuat `dashboard/.venv-local` bila diperlukan, memasang dependensi, dan menyalin template bila `.env` belum tersedia. Bila script PowerShell diblokir, jalankan perintah manual ini dari root.

```powershell
if (-not (Test-Path -LiteralPath .\dashboard\.venv-local)) {
    py -3.12 -m venv .\dashboard\.venv-local
}
& .\dashboard\.venv-local\Scripts\python.exe -m pip install -r .\dashboard\requirements.txt
if (-not (Test-Path -LiteralPath .\dashboard\.env)) {
    Copy-Item -LiteralPath .\dashboard\.env.example -Destination .\dashboard\.env
}
```

Isi `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, dan `DB_PASSWORD` sesuai instalasi. Untuk dashboard baca-saja, gunakan akun terpisah dengan `SELECT` pada tujuh tabel aplikasi. Python membaca `dashboard/.env` dengan `override=True` sebelum konfigurasi aplikasi, jadi nilai yang tercantum di file menggantikan variabel lingkungan dengan nama sama. Simpan `.env` hanya di mesin sendiri.

### Aktifkan SQL Workspace

1. Salin `database/setup_workspace.sql.example` ke `database/setup_workspace.local.sql`. Ganti placeholder dengan password MariaDB kuat milik Anda dan jalankan file lokal sebagai admin melalui DBeaver. Script memberi `SELECT`, `INSERT`, `UPDATE`, dan `DELETE` per tabel. Gunakan akun `verdant_workspace` terpisah. Jangan memakai akun root, wildcard grant skema atau global, role, atau `WITH GRANT OPTION`. Jika akun sudah ada, periksa grant dan gunakan kredensialnya.
2. Workspace tersambung ke `127.0.0.1` pada `DB_PORT`. Jika MariaDB memilih akun berdasarkan `localhost`, sesuaikan host pada `CREATE USER` dan setiap `GRANT` secara konsisten. Untuk memeriksa akun yang dipilih, hubungkan DBeaver sebagai user workspace dan jalankan `SELECT CURRENT_USER();` serta `SHOW GRANTS;` secara lokal. Hasil grant dapat memuat hash autentikasi.
3. Buat hash password admin aplikasi dan secret sesi dengan interpreter venv. Gunakan password admin yang berbeda dari password MariaDB.

```powershell
& .\dashboard\.venv-local\Scripts\python.exe -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))'
& .\dashboard\.venv-local\Scripts\python.exe -c 'from secrets import token_urlsafe; print(token_urlsafe(48))'
```

4. Tempel hasil lengkap secara lokal ke `SQL_WORKSPACE_ADMIN_HASH` dan `SQL_WORKSPACE_SESSION_SECRET` dalam kutip tunggal. Pertahankan prefix `scrypt:` atau `pbkdf2:` dan bagian setelahnya. Isi `SQL_WORKSPACE_USER` dan `SQL_WORKSPACE_PASSWORD` dengan kredensial MariaDB workspace. Simpan hasil di `.env` lokal dan perlakukan output generator sebagai rahasia.

### Analisis SQL dan laporan

Workspace mendukung agregat, JOIN, LEFT JOIN, subquery, CTE nonrekursif, statistik, matematika, dan bucket waktu. Gunakan [contoh SQL Workspace](docs/SQL_QUERY_EXAMPLES.md) untuk menjalankan laporan. Workspace membatasi satu statement hingga 8.000 karakter, delapan JOIN dalam satu AST, dan lima detik waktu eksekusi MariaDB.

View laporan bersifat opsional. Administrator dapat meninjau dan menjalankan [script provisioning view](database/views_reporting.sql) di DBeaver, lalu memberikan SELECT khusus pada view kepada akun workspace. Workspace dapat langsung memakai contoh JOIN tanpa provisioning tambahan.

### Jalankan dan periksa

```powershell
.\scripts\run.ps1
# Jika script diblokir, gunakan perintah berikut.
# & .\dashboard\.venv-local\Scripts\python.exe .\dashboard\app.py
```

Gunakan satu proses Flask yang bind ke `127.0.0.1`. Halaman tersedia di `http://127.0.0.1:5000/`, `/analytics` dan `/explorer`. Di Explorer, login SQL Workspace dengan password admin aplikasi. Coba satu query per eksekusi.

```sql
SHOW TABLES;
SELECT * FROM pengukuran LIMIT 10;
```

Workspace menampilkan maksimal 500 baris hasil. `UPDATE` dan `DELETE` memerlukan `WHERE`. Setelah konfirmasi, perubahan menunggu **Commit** atau **Rollback** selama 45 detik. Batas default adalah 100 baris terdampak, dikendalikan `SQL_WORKSPACE_MAX_AFFECTED`. Gunakan hanya query baca saat memeriksa pemasangan. Pertahankan SQL Workspace pada localhost.

Tekan **Ctrl+C** di terminal Flask untuk shutdown setelah menyelesaikan transaksi yang pending. Jalankan perintah startup yang sama untuk membuka kembali. Import dan provisioning dilakukan sekali per pemasangan database.

### Tes dan troubleshooting

```powershell
Push-Location -LiteralPath .\dashboard
try {
    & .\.venv-local\Scripts\python.exe -m pip check
    & .\.venv-local\Scripts\python.exe -B -m flask --app app routes
    & .\.venv-local\Scripts\python.exe -B -m unittest discover -s tests -v
} finally {
    Pop-Location
}
```

Tes membaca MariaDB dan memakai fixture untuk autentikasi Workspace. Tes integrasi monitoring dan paginasi memerlukan snapshot yang disetujui dengan lebih dari 10 pengukuran. Skema kosong cukup untuk membuka halaman dan mencoba `SHOW TABLES`. Lihat [laporan pengujian SQL](docs/ADVANCED_SQL_REPORT.md) untuk menjalankan suite dengan fixture MariaDB terisolasi.

| Gejala | Pemeriksaan |
| --- | --- |
| Port 5000 atau 3306 bermasalah | Periksa listener dengan `Get-NetTCPConnection -State Listen`. Cek status MySQL di XAMPP. Untuk benturan Flask, tentukan `PORT` lokal yang kosong di `.env` dan sesuaikan URL. |
| MariaDB 2003 atau HTTP 503 | Periksa host dan port XAMPP. Coba `Test-NetConnection 127.0.0.1 -Port 3306` dengan port yang Anda gunakan. |
| MariaDB 1045 | Periksa password, username, dan pasangan akun/host. Pastikan file `dashboard/.env` yang dibaca benar dan nilainya tersimpan. |
| MariaDB 1044 | Periksa nama database dan grant per tabel. Workspace memeriksa bahwa grant akun terbatas pada tabel aplikasi. |
| Workspace `configured=false` | Cek user non-root, password DB workspace terisi, prefix hash lengkap, serta secret sesi minimal 32 karakter. Mulai ulang Flask setelah mengedit `.env`. |
| HTTP 404 | Periksa URL Flask, port, dan rute dari perintah `flask routes`. Untuk ingest, periksa Apache dan direktori `htdocs/plant_monitoring/`. |
| Driver atau modul hilang | Di DBeaver, pilih MariaDB dan pasang driver MariaDB. Untuk Python, jalankan setup dari venv Python 3.12 dan cek `pip check`. |

## Jalur 2 · Sistem lengkap

Selesaikan jalur dashboard untuk provision MariaDB. Siapkan Apache XAMPP, akun ingest, konfigurasi PHP lokal, Arduino IDE dengan board ESP32 dan library sensor, serta konfigurasi Wi-Fi dan URL endpoint. Gunakan [panduan firmware dan PHP](docs/FULL_SYSTEM.md) untuk pin, alur deployment, dan pemeriksaan aman.

## Bekerja bersama melalui GitHub

```powershell
git status --short
git pull --ff-only
git switch -c feat/nama-perubahan
# Edit dan uji perubahan, lalu stage file yang telah diperiksa.
git add -- '<PATH_FILE>'
git diff --cached --stat
git diff --cached
git commit -m "Jelaskan perubahan"
git push -u origin feat/nama-perubahan
```

Buka pull request untuk review. Database setiap anggota tetap lokal dan GitHub hanya menyinkronkan file yang di-commit. Simpan `.env`, dump privat, dan konfigurasi PHP atau Wi-Fi lokal di luar commit. Pemilik repository dapat mengikuti [laporan rilis dan perintah publikasi manual](docs/RELEASE_REPORT.md).
