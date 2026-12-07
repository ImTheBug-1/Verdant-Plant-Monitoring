-- Synthetic fixture only. Load after schema.sql into a disposable instance.
INSERT INTO tanaman (id_tanaman, nama_tanaman) VALUES ('T001', 'Fixture plant');
INSERT INTO sensor (id_sensor, nama_sensor, jenis_lokasi, id_tanaman) VALUES
('S001', 'Fixture A', 'Tanaman', 'T001'), ('S002', 'Fixture B', 'Tanaman', 'T001'),
('S003', 'Fixture C', 'Lingkungan', NULL), ('S004', 'Fixture D', 'Lingkungan', NULL),
('S005', 'Fixture E', 'Lingkungan', NULL);
INSERT INTO parameter VALUES
('P001', 'S001', 'Fixture Temperature', 'C'),
('P002', 'S002', 'Kelembapan Tanah Kapasitif', '%'),
('P003', 'S003', 'Fixture Light', 'lx'),
('P004', 'S004', 'Fixture Unmeasured', '%');
INSERT INTO batas_parameter VALUES ('B001', 'P001', 10, 20), ('B002', 'P002', 40, 80);
INSERT INTO pengukuran (id_parameter, nilai, waktu) VALUES
('P002', 10, '2026-12-03 08:29:59'),
('P002', 40, '2026-12-03 08:30:00'),
('P002', 80, '2026-12-03 08:31:00'),
('P002', 90, '2026-12-03 08:32:00'),
('P001', 10, '2026-12-03 08:33:00'),
('P001', 15, '2026-12-03 08:34:00'),
('P001', 20, '2026-12-03 08:35:00'),
('P003', 300, '2026-12-03 08:36:00'),
('P002', 55, '2026-12-03 09:00:00'),
('P001', 5, '2026-12-03 09:01:00'),
('P002', 75, '2026-12-03 09:30:00'),
('P002', 100, '2026-12-03 09:30:01');
