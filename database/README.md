# Database Verdant

`schema.sql` adalah skema rilis tanpa data, diturunkan dari DDL dump lokal. Skema memakai InnoDB dan `utf8mb4_general_ci`, sesuai tabel MariaDB aktif yang diperiksa. Script membuat tujuh tabel lebih dulu, menambahkan primary key dan indeks, menandai ID pengukuran dan status sebagai AUTO_INCREMENT, lalu menambahkan foreign key. Nilai pencacah dari snapshot dihilangkan.

| Tabel | Primary key | Referensi |
| --- | --- | --- |
| tanaman | id_tanaman | |
| tangki | id_tangki | |
| sensor | id_sensor | tanaman, tangki |
| parameter | id_parameter | sensor |
| batas_parameter | id_batas | parameter, dengan indeks unik untuk id_parameter |
| pengukuran | id_pengukuran | parameter |
| status_sensor | id_status | sensor |

Skema ditujukan untuk MariaDB XAMPP. SQL Workspace menggunakan pengaturan sesi MariaDB seperti `max_statement_time`. Untuk import awal melalui DBeaver, gunakan sambungan admin ke server MariaDB anggota tim, buka `schema.sql`, jalankan dengan **Alt+X**, dan refresh Database Navigator. Gunakan skema kosong. Verifikasi lokal bisa dilakukan dengan SQL berikut.

```sql
USE db_plant_monitoring;
SHOW TABLES;
SHOW CREATE TABLE pengukuran;
SELECT COUNT(*) FROM pengukuran;
```

## Snapshot dan klasifikasi

- `db_plant_monitoring.sql` adalah dump asli lokal yang berisi data. Biarkan file ini di luar Git. Rilis schema-only dapat menampilkan tabel tanpa pengukuran dan grafik kosong.
- Untuk menyiapkan snapshot tim, gunakan **Tools → Backup** pada koneksi MariaDB DBeaver jika native client tersedia. Pilih skema `db_plant_monitoring` dan tujuh tabel aplikasi. Untuk data-only, pilih opsi tanpa DDL. Simpan export di lokasi privat dan tinjau tabel serta isi data sebelum meminta persetujuan pemilik.
- Periksa export untuk data historis, nama/lokasi pribadi, kredensial, akun dan grant, tabel sistem, `DEFINER`, serta statement destruktif. Bagikan snapshot yang disetujui melalui kanal tim yang ditentukan pemilik. Repo ini menyediakan skema resmi saja.
- Untuk data-only, gunakan database tim yang sudah memiliki skema dan masih kosong. Jika FK aktif, masukkan data tanaman dan tangki, lalu sensor, parameter, batas_parameter dan pengukuran, serta status_sensor setelah sensor. Snapshot schema + data yang disetujui diimpor sebagai pengganti skema awal ke database kosong. Tinjau target koneksi sebelum **Alt+X** dan refresh setelahnya. Hindari import ulang ke database berisi data.

`setup_workspace.sql.example` adalah template provisioning terpisah. Salin ke `setup_workspace.local.sql`, ganti password dan host akun sesuai README, lalu jalankan dengan akun admin milik anggota tim. Gunakan file lokal yang diabaikan Git.
