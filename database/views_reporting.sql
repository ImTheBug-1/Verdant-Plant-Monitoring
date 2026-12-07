-- Run manually as an administrator after selecting the Verdant schema.
CREATE SQL SECURITY INVOKER VIEW v_laporan_pengukuran AS
SELECT pg.id_pengukuran, pg.id_parameter, pg.nilai, pg.waktu, bp.batas_min, bp.batas_max,
       CASE
           WHEN bp.id_parameter IS NULL THEN 'Batas Belum Diatur'
           WHEN pg.nilai < bp.batas_min OR pg.nilai > bp.batas_max THEN 'Di luar batas'
           ELSE 'Normal'
       END AS status_pengukuran
FROM pengukuran pg
LEFT JOIN batas_parameter bp ON pg.id_parameter = bp.id_parameter;
