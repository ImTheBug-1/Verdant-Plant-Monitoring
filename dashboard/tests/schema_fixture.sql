-- Apply on a fresh disposable MariaDB instance only.
CREATE DATABASE verdant_v6_fixture CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE verdant_v6_fixture;

CREATE TABLE tanaman (
    region CHAR(2) NOT NULL,
    plant INT NOT NULL,
    PRIMARY KEY (region, plant)
) ENGINE=InnoDB;

CREATE TABLE sensor (
    revision INT NOT NULL,
    serial INT NOT NULL,
    region CHAR(2) DEFAULT NULL,
    plant INT NOT NULL,
    backup_region CHAR(2) NOT NULL,
    backup_plant INT NOT NULL,
    parent_serial INT DEFAULT NULL,
    parent_revision INT DEFAULT NULL,
    label VARCHAR(30) DEFAULT 'NULL',
    PRIMARY KEY (serial, revision),
    UNIQUE KEY uniq_primary_target (plant, region),
    UNIQUE KEY uniq_backup_revision (backup_region, backup_plant, revision),
    KEY idx_label (label(5)),
    CONSTRAINT check_revision_positive CHECK (revision > 0),
    CONSTRAINT fk_a_sensor_plant FOREIGN KEY (region, plant)
        REFERENCES tanaman (region, plant) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_b_sensor_backup FOREIGN KEY (backup_region, backup_plant)
        REFERENCES tanaman (region, plant) ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT fk_self_sensor FOREIGN KEY (parent_serial, parent_revision)
        REFERENCES sensor (serial, revision) ON UPDATE RESTRICT ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE parameter (
    region CHAR(2) NOT NULL,
    plant INT NOT NULL,
    UNIQUE KEY uniq_region (region),
    CONSTRAINT fk_parameter_plant FOREIGN KEY (region, plant)
        REFERENCES tanaman (region, plant)
) ENGINE=InnoDB;

CREATE TABLE tangki (
    `kode``%` VARCHAR(30) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE fixture_private (
    id INT NOT NULL PRIMARY KEY
) ENGINE=InnoDB;

CREATE TABLE status_sensor (
    id INT NOT NULL PRIMARY KEY,
    CONSTRAINT fk_outside_scope FOREIGN KEY (id) REFERENCES fixture_private (id)
) ENGINE=InnoDB;

INSERT INTO tanaman VALUES ('RG', 1);
INSERT INTO sensor (serial, revision, region, plant, backup_region, backup_plant)
VALUES (2, 1, NULL, 1, 'RG', 1), (1, 2, NULL, 1, 'RG', 1), (1, 3, NULL, 1, 'RG', 1);
INSERT INTO tangki VALUES ('text first'), ('text second');
