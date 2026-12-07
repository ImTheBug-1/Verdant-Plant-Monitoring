# Verdant V6 — Plant Monitoring & Data Analytics

**Panduan instalasi, update, dan penggunaan tim | v6.0.0**

Repository publik: https://github.com/ImTheBug-1/Verdant-Plant-Monitoring

Panduan Windows PowerShell untuk anggota tim. Verdant menggunakan Flask, MariaDB (XAMPP), dan Python 3.12. V6 memperkenalkan Database Schema Explorer dan Interactive ERD, dengan tetap mempertahankan monitoring, analisis SQL V5, dan transaksi melalui UI. VIEW laporan mungkin memerlukan provisioning terpisah.

### Apa yang baru di V6?

- Structure: indikator PK, FK, composite key, UNIQUE, tipe data, nullable, default dan auto increment.
- Relations: relasi masuk/keluar, referensi kolom serta aturan ON DELETE dan ON UPDATE.
- Indexes dan DDL Preview: inspeksi struktur tanpa mengubah database.
- ERD interaktif: zoom, pan, drag, pencarian, navigasi tabel, ekspor SVG/PNG.
- SQL Workspace: SHOW CREATE TABLE, SHOW INDEX/KEYS dan SHOW [FULL] COLUMNS; SHOW CREATE VIEW bersyarat.
- Perbaikan pagination, metadata pada akun SELECT terbatas, serta isolasi transaksi.

**Bukti pengujian:** laporan Codex mencatat 27 tes otomatis, 18 acceptance test, dan 14 smoke query lulus pada MariaDB disposable dan Chrome headless. Verifikasi database operasional belum tercatat dalam laporan tersebut; lakukan smoke test lokal. Pengujian perangkat fisik dan browser lain tidak diklaim lulus. Versi v6.0.0 adalah versi rilis yang dituju; tag dan push harus dikonfirmasi pada GitHub.

## 1. Pilih jalur Anda

| Kondisi | Ikuti |
|---|---|
| Sudah clone dan pernah menjalankan Verdant | A |
| Pernah download ZIP | B |
| Belum pernah memasang Verdant | C |

### A. Update pengguna Git clone

Selesaikan transaksi SQL yang pending, lalu hentikan Flask dengan Ctrl+C. Buka PowerShell di folder repository sendiri (folder yang berisi `dashboard`, `database`, `scripts`).

```powershell
git status
git remote -v
git branch --show-current
```

Pastikan remote mengarah ke repository Verdant dan perubahan lokal telah diamankan. Cadangkan `dashboard/.env` secara privat. Jika ada perubahan source code lokal, simpan/commit pada branch terpisah setelah audit; jangan menggunakan reset --hard atau clean -fdx.

```powershell
git switch main
git pull --ff-only origin main
git log -1 --oneline
```

Jika pull gagal karena konflik atau branch berbeda, jangan force pull; hubungi pemilik proyek. Pastikan commit terbaru sesuai versi yang diumumkan tim. Jika tag V6 sudah dipublikasikan, dapat diperiksa dengan `git tag --list 'v6*'` setelah `git fetch --tags`.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\scripts\setup.ps1
```

Setup memperbarui dependencies dan mempertahankan `.env` yang sudah ada. Tidak perlu import ulang database, membuat akun workspace, atau generate hash lagi apabila konfigurasi sebelumnya masih bekerja. Lanjut ke bagian 5.

### B. Update pengguna Download ZIP

Folder hasil ZIP biasanya tidak memiliki `.git`, sehingga tidak bisa memakai `git pull`. Download ZIP terbaru dari menu Code pada repository publik, atau lebih baik clone repository ke folder baru:

```powershell
git clone https://github.com/ImTheBug-1/Verdant-Plant-Monitoring.git verdant-v6
cd verdant-v6
```

Jika tidak memiliki Git, ekstrak ZIP terbaru dan buka PowerShell di root hasil ekstrak. Jangan menimpa folder lama sebelum backup. Salin secara lokal `dashboard/.env` lama ke lokasi yang sama pada folder baru, jika masih kompatibel. Bila menggunakan hardware, salin juga `backend_php/plant_monitoring/config.local.php` dan `firmware/PlantMonitoringDB/secrets.local.h` secara privat. Jangan salin virtual environment lama; jalankan setup untuk membuatnya kembali. Database tetap berada di XAMPP, bukan di folder ZIP.

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\scripts\setup.ps1
```

Periksa konfigurasi terhadap `.env.example` terbaru, lalu lanjut ke bagian 5. Jika database belum ada, lakukan bagian 3–4.

### C. Instalasi baru

Siapkan Windows, [Python 3.12](https://www.python.org/downloads/) (dengan Python Launcher), [XAMPP](https://www.apachefriends.org/), [DBeaver](https://dbeaver.io/download/) dan [Git](https://git-scm.com/download/win) jika ingin clone/pull.

Buka PowerShell di folder tempat proyek akan disimpan:

```powershell
git --version
py -3.12 --version
git clone https://github.com/ImTheBug-1/Verdant-Plant-Monitoring.git verdant
cd verdant
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\scripts\setup.ps1
```

Alternatif tanpa Git: buka repository, pilih Code → Download ZIP, ekstrak, lalu buka PowerShell di root dan jalankan dua perintah setup terakhir. Tidak perlu Codex.

## 2. Struktur proyek

- `dashboard/`: aplikasi Flask, konfigurasi, template, aset, tes.
- `database/`: skema SQL dan template akun workspace.
- `scripts/`: `setup.ps1` dan `run.ps1`.
- `backend_php/` dan `firmware/`: ingest sensor dan ESP32.
- `docs/`: dokumentasi sistem.

## 3. Instalasi database (sekali saja untuk pengguna baru)

1. Jalankan XAMPP Control Panel, Start MySQL. Apache tidak diperlukan untuk dashboard saja.
2. DBeaver → Database → New Database Connection → MariaDB. Host `127.0.0.1`, port `3306` (atau port aktual XAMPP), username admin lokal (biasanya `root`), password sesuai instalasi (default XAMPP sering kosong). Kosongkan nama database dahulu. Klik Test Connection, Finish.
3. Buka `database/schema.sql` melalui File → Open File. Kaitkan SQL Editor ke koneksi admin. Jalankan seluruh script dengan Alt+X pada server lokal. Refresh navigator dan cek database `db_plant_monitoring` beserta tujuh tabelnya.
4. Jika database sudah berisi data, **lewati import skema**. Jangan reset database. Skema publik tidak memuat data historis; mintalah snapshot yang diizinkan kepada pemilik proyek jika ingin melihat grafik berisi data. Snapshot lengkap digunakan pada database baru kosong sebagai alternatif skema; snapshot data-only diimpor setelah skema tersedia.

## 4. Konfigurasi dashboard dan SQL Workspace (sekali saja)

Buka `dashboard/.env` yang dibuat setup. Isi sesuai mesin sendiri, bukan kredensial pemilik proyek.

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=db_plant_monitoring
DB_USER=verdant_reader
DB_PASSWORD='PASSWORD_READER_LOKAL'
```

Disarankan akun reader khusus. Buat sebagai admin di DBeaver (ganti password placeholder dengan password kuat):

```sql
CREATE USER 'verdant_reader'@'127.0.0.1' IDENTIFIED BY 'PASSWORD_READER_LOKAL';
GRANT SELECT ON db_plant_monitoring.tanaman TO 'verdant_reader'@'127.0.0.1';
GRANT SELECT ON db_plant_monitoring.tangki TO 'verdant_reader'@'127.0.0.1';
GRANT SELECT ON db_plant_monitoring.sensor TO 'verdant_reader'@'127.0.0.1';
GRANT SELECT ON db_plant_monitoring.parameter TO 'verdant_reader'@'127.0.0.1';
GRANT SELECT ON db_plant_monitoring.pengukuran TO 'verdant_reader'@'127.0.0.1';
GRANT SELECT ON db_plant_monitoring.batas_parameter TO 'verdant_reader'@'127.0.0.1';
GRANT SELECT ON db_plant_monitoring.status_sensor TO 'verdant_reader'@'127.0.0.1';
```

Jika akun sudah ada, gunakan kredensial yang benar, jangan membuat ulang. Grant ini khusus reader, bukan workspace. Dashboard dapat menggunakan akun lokal yang telah dikonfigurasi sebelumnya.

### Aktifkan SQL Workspace (opsional jika hanya melihat dashboard)

Dari root proyek:

```powershell
Copy-Item .\database\setup_workspace.sql.example .\database\setup_workspace.local.sql
```

Buka file lokal hasil salinan. Ganti placeholder password sesuai instruksi di file, lalu jalankan melalui koneksi admin DBeaver (Alt+X). Template membuat akun `verdant_workspace` dengan izin terbatas per tabel. Jangan gunakan root atau wildcard grant untuk workspace. Jika akun sudah ada, periksa grant dan gunakan akun tersebut; jangan mereset tanpa alasan.

Generate hash login admin dan secret sesi dari PowerShell:

```powershell
& .\dashboard\.venv-local\Scripts\python.exe -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass("Password admin workspace: ")))'
& .\dashboard\.venv-local\Scripts\python.exe -c 'import secrets; print(secrets.token_hex(32))'
```

Password saat mengetik tidak terlihat. Simpan hasil lengkap hash termasuk prefix `scrypt:` atau `pbkdf2:` dan seluruh secret 64 karakter. Isi bagian berikut dalam `dashboard/.env` (ganti semua placeholder):

```dotenv
SQL_WORKSPACE_USER=verdant_workspace
SQL_WORKSPACE_PASSWORD='PASSWORD_DB_WORKSPACE_LOKAL'
SQL_WORKSPACE_ADMIN_HASH='HASH_LENGKAP_HASIL_GENERATOR'
SQL_WORKSPACE_SESSION_SECRET='SECRET_HASIL_GENERATOR'
SQL_WORKSPACE_MAX_AFFECTED=100
```

Password login website berbeda dari password akun MariaDB. Jangan unggah `.env`, script SQL lokal, hash, secret, atau password ke GitHub. Restart Flask setelah mengubah konfigurasi.

## 5. Menjalankan Verdant sehari-hari (dari semua aplikasi mati)

1. Start MySQL di XAMPP. Untuk sistem sensor fisik melalui PHP, Start Apache juga.
2. Buka PowerShell di root repository sendiri (bukan di folder dashboard). Jalankan:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\scripts\run.ps1
```

Jika script tidak dapat dijalankan, alternatif dari root:

```powershell
& .\dashboard\.venv-local\Scripts\python.exe .\dashboard\app.py
```

Biarkan satu terminal Flask aktif. Buka browser:

| Halaman | URL |
|---|---|
| Overview | http://127.0.0.1:5000/ |
| Trend Analytics | http://127.0.0.1:5000/analytics |
| Database Explorer | http://127.0.0.1:5000/explorer |

Tidak perlu membuka VS Code, Codex, DBeaver, atau mengaktifkan venv manual untuk pemakaian harian. Untuk berhenti, selesaikan transaksi pending dan tekan Ctrl+C di terminal Flask, lalu Stop MySQL jika tidak digunakan aplikasi lain.

## 6. Uji SQL Workspace dan Schema Explorer V6

Login di Database Explorer menggunakan password admin aplikasi asli. Jalankan satu statement per eksekusi.

```sql
SHOW TABLES;
```

```sql
SELECT id_parameter, MIN(nilai) AS minimum,
       MAX(nilai) AS maksimum, ROUND(AVG(nilai), 2) AS rata_rata
FROM pengukuran GROUP BY id_parameter;
```

```sql
SELECT id_parameter,
       FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(waktu) / 1800) * 1800) AS interval_30_menit,
       ROUND(AVG(nilai), 2) AS rata_rata
FROM pengukuran
WHERE id_parameter = 'P002'
GROUP BY id_parameter, interval_30_menit
ORDER BY rata_rata ASC;
```

Query tersebut hanya membaca data. Jika database kosong atau P002 belum tersedia, hasil kosong adalah normal. Jika fungsi ditolak, periksa commit terbaru dan laporkan pesan error. Jangan menonaktifkan validator. VIEW laporan hanya dapat dibaca setelah dibuat oleh admin dan diberikan izin sesuai implementasi terbaru; jangan jalankan CREATE VIEW di workspace. Jika tersedia, lihat `docs/SQL_QUERY_EXAMPLES.md` untuk contoh tambahan.

### Fitur metadata V6

Buka Database Explorer (`/explorer`), login SQL Workspace, dan pilih tabel `sensor`. Pada tampilan schema, periksa bagian berikut (nama tab mengikuti implementasi aktual):

| Bagian | Fungsi |
|---|---|
| Data | Isi tabel, filter, sorting dan pagination |
| Structure | Nama kolom, tipe, NULL/default, PK, FK, UNIQUE, auto increment |
| Relations | FK masuk/keluar, kolom tujuan, ON DELETE/ON UPDATE |
| Indexes | Indeks unik/nonunik dan urutan kolom komposit |
| DDL | Preview definisi tabel/VIEW, read-only |
| ERD | Diagram relasi aktual, kardinalitas, pan/zoom/drag, pencarian dan ekspor SVG/PNG |

PK mengidentifikasi baris; FK mereferensikan key pada tabel lain. Indikator `MUL` bukan bukti FK. Cocokkan hasil Structure, Relations dan ERD dengan constraint aktual di DBeaver. Refresh metadata jika struktur berubah. Schema Explorer tidak mengubah database.

Jalankan query metadata berikut secara terpisah. Dukungan berikut dilaporkan lulus pada pengujian fixture V6; verifikasi kembali pada instalasi sendiri:

```sql
DESCRIBE sensor;
SHOW CREATE TABLE sensor;
SHOW INDEX FROM sensor;
SHOW KEYS FROM sensor;
SHOW FULL COLUMNS FROM sensor;
SHOW COLUMNS FROM sensor;
```

Untuk VIEW approved yang memang tersedia dan memiliki izin yang diperlukan:

```sql
SHOW CREATE VIEW v_laporan_pengukuran;
SELECT * FROM v_laporan_pengukuran;
```

Jalankan satu statement per eksekusi, bukan seluruh blok sekaligus. Untuk instalasi yang memerlukan VIEW laporan, administrator meninjau dan menjalankan `database/views_reporting.sql`, memberikan SELECT khusus pada `v_laporan_pengukuran`, dan mengikuti `database/grant_schema_view.sql.example` untuk privilege SHOW VIEW scoped. Jangan memberikan hak global atau root kepada workspace. Jika akun memiliki akses katalog terbatas, sebagian detail CHECK atau aksi FK mungkin tidak tersedia. Jika VIEW belum tersedia, lewati tes tersebut. `CREATE VIEW`, `CREATE OR REPLACE VIEW`, `ALTER`, `DROP`, DCL, TCL mentah dan akses bebas `information_schema` tetap dibatasi. Metadata internal dibaca backend melalui scope database aplikasi. Gunakan database latihan terisolasi di DBeaver untuk latihan DDL/TCL yang tidak didukung; jangan memakai DB pengukuran asli untuk latihan destruktif.

### Checklist manual

- [ ] Overview dan Analytics tampil seperti sebelumnya.
- [ ] Explorer Data masih bekerja.
- [ ] Structure menampilkan PK/FK/unique yang benar.
- [ ] Relations menampilkan target dan aturan constraint yang benar.
- [ ] Indexes, DDL preview dan copy bekerja jika tersedia.
- [ ] ERD menampilkan relasi aktual; uji zoom, pan, navigasi, ekspor SVG/PNG.
- [ ] Query agregasi dan interval waktu V5 tetap berjalan.
- [ ] Logout dan login kembali; metadata tidak terbuka tanpa sesi yang diperlukan.

Laporkan screenshot atau error tanpa password, hash, secret, dan data sensitif. Lihat [laporan pengujian V6](docs/V6_TEST_REPORT.md) dan [smoke test SQL V6](docs/V6_SQL_TESTS.md).

## 7. Troubleshooting

| Gejala | Solusi |
|---|---|
| `git` tidak dikenal | Instal Git for Windows, buka terminal baru, cek PATH Git |
| `not a git repository` | Masuk ke root hasil clone; pengguna ZIP mengikuti jalur B |
| `py -3.12` tidak ditemukan | Instal Python 3.12 dan Python Launcher |
| Script diblokir | Gunakan RemoteSigned scope Process atau perintah Python manual |
| Modul Python hilang | Jalankan setup kembali |
| MariaDB 2003 | Pastikan MySQL aktif; cek `Test-NetConnection 127.0.0.1 -Port 3306` |
| MariaDB 1045 | Cek password akun DB, port dan host akun, bukan password login web |
| Workspace Setup required | Cek `.env` asli, user non-root, hash lengkap, secret minimal 32 karakter; restart Flask |
| Port 5000 sudah dipakai | Hentikan instance Flask lama setelah memeriksa prosesnya |
| Query baru masih ditolak | Periksa `git log -1 --oneline`, restart Flask dan laporkan error; jangan bypass whitelist |
| PK/FK atau ERD kosong | Login workspace, refresh metadata, cek constraint aktual di DBeaver dan scope akun |
| SHOW CREATE VIEW gagal | Cek keberadaan VIEW approved dan privilege scoped; jangan membuat VIEW dari workspace |

Jika MariaDB 1045 muncul, uji konfigurasi langsung tanpa mencetak password:

```powershell
Push-Location .\dashboard
try {
    & .\.venv-local\Scripts\python.exe -c "import os,pymysql; from dotenv import load_dotenv; load_dotenv('.env',override=True); db=pymysql.connect(host=os.environ['DB_HOST'],port=int(os.environ['DB_PORT']),user=os.environ['SQL_WORKSPACE_USER'],password=os.environ['SQL_WORKSPACE_PASSWORD'],database=os.environ['DB_NAME']); print('CONNECTED'); db.close()"
} finally { Pop-Location }
```

## 8. Pengujian otomatis (opsional untuk pengembang)

Cek dependency dari root repository:

```powershell
& .\dashboard\.venv-local\Scripts\python.exe -m pip check
```

Untuk menjalankan suite integrasi lengkap, ikuti [panduan fixture MariaDB](docs/ADVANCED_SQL_REPORT.md#menjalankan-ulang). Gunakan instance MariaDB disposable dengan port loopback terpisah, schema dan akun fixture sendiri. Jangan memuat fixture atau menjalankan tes mutasi pada database operasional. Laporan pengujian V6 mencatat 27 tes lulus dengan fixture standar dan komposit; hasil tersebut tidak menjamin setiap konfigurasi lokal akan identik.

## 9. Catatan tim

GitHub menyinkronkan source code, bukan data MariaDB live. Setiap laptop memiliki database dan kredensial sendiri. Jangan mengirim password/hash/secret atau dump privat ke repository publik. Untuk penggunaan ESP32 dan PHP, ikuti `docs/FULL_SYSTEM.md` di repository. SQL Workspace tetap dijalankan di localhost.

Panduan ini diselaraskan dengan laporan V6_TEST_REPORT.md, V6_SQL_TESTS.md, ADVANCED_SQL_REPORT.md, dan FULL_SYSTEM.md. Source code working tree terbaru dan hasil smoke test operasional belum diperiksa langsung oleh penyusun panduan. Jika berbeda, ikuti kode dan konfigurasi aktual yang telah diverifikasi. Jangan mengklaim rilis telah diunggah sebelum push dan tag berhasil.
