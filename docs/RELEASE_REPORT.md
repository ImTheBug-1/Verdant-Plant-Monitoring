# Laporan kesiapan rilis Verdant tahap 02

File rilis tim sudah disiapkan. Delapan tes dashboard lulus dengan MariaDB aktif. Pemilik masih perlu mengaudit staging Git secara lokal sebelum mengunggah ke repository private.

## Isi rilis

| Lokasi | Isi atau perubahan |
| --- | --- |
| `README.md` | Instalasi dashboard-only dan sistem lengkap, provisioning, troubleshooting, tes, dan alur kerja tim |
| `.gitignore` | Aturan untuk konfigurasi, venv, cache, log, cadangan, IDE, arsip dan dump lokal |
| `dashboard/` | Aplikasi, semua halaman dan aset lokal, tes, `.env.example`, dan requirements dengan Werkzeug sebagai dependency langsung |
| `database/` | `schema.sql`, panduan import/export, dan template grant per tabel |
| `firmware/PlantMonitoringDB/` | Sketch ESP32 dan template header konfigurasi |
| `backend_php/plant_monitoring/` | Endpoint PHP dan template konfigurasi PHP |
| `scripts/` | Helper `setup.ps1` dan `run.ps1` |
| `docs/` | Panduan sistem lengkap, laporan tahap 01, dan laporan ini |

Kode Flask, UI, dan SQL Workspace tidak berubah pada tahap 02. Pemuatan `dashboard/.env` dari tahap 01 sudah menggunakan `override=True`. Konfigurasi yang sebelumnya tertanam di PHP dan firmware disalin dengan nilai asli ke `config.local.php` dan `secrets.local.h`. Endpoint mempertahankan rute dan field POST. PHP kini menolak konfigurasi kosong dan token non-string, serta mengirim pesan umum jika penyimpanan gagal. Deployment di XAMPP tidak diubah.

## Hasil pengujian

| Pemeriksaan | Hasil |
| --- | --- |
| Python 3.12 dan Flask | `pip check` lulus, semua rute terdaftar, dan `unittest` melaporkan 8 dari 8 lulus |
| MariaDB aktif | Koneksi baca, data Overview, dan Explorer lulus. Ketujuh tabel memakai InnoDB dan `utf8mb4_general_ci`. |
| SQL Workspace | Sesi menunjukkan configured. Test client menjalankan SELECT dengan sesi admin yang dibuat khusus untuk tes, CSRF asli dari aplikasi, dan akun MariaDB workspace yang dikonfigurasi. Pemeriksaan grant dan metadata ruang lingkup transaksi lulus. Login admin menggunakan fixture. Tidak ada DML untuk tes. |
| Setup dan startup | Kedua helper lulus parse PowerShell. Salinan file dashboard dan scripts di direktori sementara berspasi berhasil membuat venv baru, memasang dependency, menyalin template, mempertahankan perubahan `.env` pada setup kedua, serta melayani ketiga halaman dan Chart.js dari port lokal yang berbeda. Belum ada clone dari GitHub. |
| SQL rilis | Tipe dan nullability kolom, primary key, enam foreign key, dan dua kolom auto-increment cocok dengan MariaDB aktif. Tujuh grant template diterima validator Workspace. Skema tanpa data belum diuji melalui restore. Dump asli tetap identik dan dikecualikan. |
| PHP | Lint PHP 8.2.12 lulus. Pemeriksaan lokal tanpa koneksi DB menguji HTTP 405 untuk GET, 503 untuk konfigurasi kosong/hilang, dan 401 untuk key yang salah atau non-string. Pengiriman sensor yang menulis belum diuji. |
| Firmware | Sketch dan template konfigurasi tersedia. Tidak ada core ESP32 atau library sensor di toolchain lokal. Kompilasi dan uji perangkat belum dilakukan. |
| Konfigurasi dan deployment lokal | Byte `.env` dashboard dan dump privat cocok dengan cadangan fase 01. Salinan PHP di XAMPP cocok dengan versi yang sudah terpasang sebelum tahap 02. Proses Flask dan MariaDB aktif tetap berjalan. |

## Audit keamanan sebelum publikasi

File aman untuk staging tercantum dalam blok Git di bawah. Pertahankan pengecualian untuk `dashboard/.env`, kedua venv lama, cache dan log, `.local/`, `docs/codex/`, instruksi tahap 02, `database/db_plant_monitoring.sql`, `backend_php/plant_monitoring/config.local.php`, dan `firmware/PlantMonitoringDB/secrets.local.h`. Template contoh dan `database/schema.sql` termasuk dalam rilis. Dump asli menyimpan data historis dengan izin berbagi yang belum dikonfirmasi.

Kredensial tertanam ditemukan pada versi lama sumber PHP dan ESP32. Cadangan dan deployment lokal juga dapat memuat konfigurasi lama. Jika versi lama pernah dibagikan, tangani rotasi API key, Wi-Fi atau kredensial DB yang terdampak dan pembersihan riwayat secara terpisah sebelum publikasi. Jangan gunakan konfigurasi pemilik untuk anggota tim.

Git CLI tidak tersedia pada PATH dan penanda `.git` tidak ditemukan di root, folder induk yang diperiksa, atau subfolder proyek. Ke-35 kandidat cocok dengan daftar staging dan lulus audit pola serta perbandingan nilai lokal. Pengecualian diperiksa dengan ripgrep memakai aturan ignore. Status tracked/staged, remote, dan `git check-ignore` perlu diperiksa sendiri setelah Git tersedia. Aturan ignore tidak menghapus file yang sudah tracked. Jika audit menemukan file sensitif tracked, keluarkan hanya dari index dengan `git rm --cached -- '<PATH_FILE>'` dan periksa apakah riwayat lama juga mengandungnya sebelum push.

## Publikasi manual oleh pemilik

1. Siapkan Git for Windows. Di GitHub, buat repository **Private** dan kosong tanpa README, license, atau .gitignore bawaan. Tambahkan anggota melalui pengaturan akses repository dan kirim undangan. Gunakan URL repository milik sendiri.
2. Di root monorepo, periksa lokasi kerja dan repository yang mungkin sudah ada. Jika Git menunjuk ke folder induk, selesaikan penempatan repository sebelum staging. Jika ada remote, tinjau URL yang terpasang.

```powershell
git --version
git rev-parse --show-toplevel
git status --short
git remote -v
Get-ChildItem -Force -Recurse -Filter .git | Select-Object FullName
# Hanya jika Git memastikan root ini belum berada dalam repository.
git init
```

3. Periksa pengecualian dan staging. `git check-ignore` harus menampilkan semua jalur privat di bawah. Periksa daftar file dan diff sendiri sebelum commit.

```powershell
git check-ignore -- dashboard/.env database/db_plant_monitoring.sql backend_php/plant_monitoring/config.local.php firmware/PlantMonitoringDB/secrets.local.h .local/ docs/codex/
git ls-files -- dashboard/.env database/db_plant_monitoring.sql backend_php/plant_monitoring/config.local.php firmware/PlantMonitoringDB/secrets.local.h
# git ls-files di atas seharusnya kosong.
git add -- .gitignore README.md dashboard/.gitignore dashboard/.env.example dashboard/app.py dashboard/database.py dashboard/workspace.py dashboard/mock_data.py dashboard/requirements.txt dashboard/static dashboard/templates dashboard/tests
git add -- database/README.md database/schema.sql database/setup_workspace.sql.example
git add -- backend_php/plant_monitoring/insert.php backend_php/plant_monitoring/config.local.php.example firmware/PlantMonitoringDB/PlantMonitoringDB.ino firmware/PlantMonitoringDB/secrets.local.h.example
git add -- scripts/setup.ps1 scripts/run.ps1 docs/RESTRUCTURE_REPORT.md docs/FULL_SYSTEM.md docs/RELEASE_REPORT.md
git status --short
git diff --cached --stat
git diff --cached --name-only
git diff --cached --check
git diff --cached
```

4. Untuk repository baru dengan remote kosong, gunakan perintah berikut setelah review. Jalankan `git remote add` hanya bila `origin` belum ada. Jika repository sudah punya riwayat atau remote berisi commit, gunakan branch aktual dan tinjau riwayat remote. Gunakan branch kerja dan pull request untuk perubahan pada repository yang sudah dipakai tim.

```powershell
git commit -m "Prepare Verdant team release"
git branch -M main
git remote add origin '<REPOSITORY_URL>'
git push -u origin main
```

5. Anggota menerima undangan, melakukan clone, dan mengikuti README untuk database serta konfigurasi pribadi. Setelah schema tersedia, anggota dapat mengimpor snapshot yang disetujui. Gunakan `git pull --ff-only` dari branch tim untuk pembaruan.
