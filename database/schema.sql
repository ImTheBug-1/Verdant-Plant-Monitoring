-- Verdant schema-only export. Apply once to a new, empty team database.
CREATE DATABASE IF NOT EXISTS `db_plant_monitoring` CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE `db_plant_monitoring`;

CREATE TABLE `batas_parameter` (
  `id_batas` varchar(10) NOT NULL,
  `id_parameter` varchar(10) NOT NULL,
  `batas_min` float NOT NULL,
  `batas_max` float NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `parameter` (
  `id_parameter` varchar(10) NOT NULL,
  `id_sensor` varchar(10) NOT NULL,
  `nama_parameter` varchar(60) NOT NULL,
  `satuan` varchar(10) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `pengukuran` (
  `id_pengukuran` bigint(20) NOT NULL,
  `id_parameter` varchar(10) NOT NULL,
  `nilai` float NOT NULL,
  `waktu` datetime NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `sensor` (
  `id_sensor` varchar(10) NOT NULL,
  `nama_sensor` varchar(50) NOT NULL,
  `jenis_lokasi` enum('Tanaman','Tangki','Lingkungan') NOT NULL,
  `id_tanaman` varchar(10) DEFAULT NULL,
  `id_tangki` varchar(10) DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `status_sensor` (
  `id_status` bigint(20) NOT NULL,
  `id_sensor` varchar(10) NOT NULL,
  `status` enum('Aktif','Error') NOT NULL,
  `waktu` datetime NOT NULL DEFAULT current_timestamp()
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `tanaman` (
  `id_tanaman` varchar(10) NOT NULL,
  `nama_tanaman` varchar(50) NOT NULL,
  `jenis_tanaman` varchar(50) DEFAULT NULL,
  `tanggal_tanam` date DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

CREATE TABLE `tangki` (
  `id_tangki` varchar(10) NOT NULL,
  `nama_tangki` varchar(50) NOT NULL,
  `kapasitas_liter` float DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

ALTER TABLE `batas_parameter`
  ADD PRIMARY KEY (`id_batas`),
  ADD UNIQUE KEY `id_parameter` (`id_parameter`);

ALTER TABLE `parameter`
  ADD PRIMARY KEY (`id_parameter`),
  ADD KEY `id_sensor` (`id_sensor`);

ALTER TABLE `pengukuran`
  ADD PRIMARY KEY (`id_pengukuran`),
  ADD KEY `idx_parameter_waktu` (`id_parameter`,`waktu`);

ALTER TABLE `sensor`
  ADD PRIMARY KEY (`id_sensor`),
  ADD KEY `id_tanaman` (`id_tanaman`),
  ADD KEY `id_tangki` (`id_tangki`);

ALTER TABLE `status_sensor`
  ADD PRIMARY KEY (`id_status`),
  ADD KEY `id_sensor` (`id_sensor`);

ALTER TABLE `tanaman`
  ADD PRIMARY KEY (`id_tanaman`);

ALTER TABLE `tangki`
  ADD PRIMARY KEY (`id_tangki`);

ALTER TABLE `pengukuran`
  MODIFY `id_pengukuran` bigint(20) NOT NULL AUTO_INCREMENT;

ALTER TABLE `status_sensor`
  MODIFY `id_status` bigint(20) NOT NULL AUTO_INCREMENT;

ALTER TABLE `batas_parameter`
  ADD CONSTRAINT `batas_parameter_ibfk_1` FOREIGN KEY (`id_parameter`) REFERENCES `parameter` (`id_parameter`);

ALTER TABLE `parameter`
  ADD CONSTRAINT `parameter_ibfk_1` FOREIGN KEY (`id_sensor`) REFERENCES `sensor` (`id_sensor`);

ALTER TABLE `pengukuran`
  ADD CONSTRAINT `pengukuran_ibfk_1` FOREIGN KEY (`id_parameter`) REFERENCES `parameter` (`id_parameter`);

ALTER TABLE `sensor`
  ADD CONSTRAINT `sensor_ibfk_1` FOREIGN KEY (`id_tanaman`) REFERENCES `tanaman` (`id_tanaman`),
  ADD CONSTRAINT `sensor_ibfk_2` FOREIGN KEY (`id_tangki`) REFERENCES `tangki` (`id_tangki`);

ALTER TABLE `status_sensor`
  ADD CONSTRAINT `status_sensor_ibfk_1` FOREIGN KEY (`id_sensor`) REFERENCES `sensor` (`id_sensor`);
