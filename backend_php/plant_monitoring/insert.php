<?php

header("Content-Type: application/json; charset=UTF-8");
date_default_timezone_set("Asia/Jakarta");

if ($_SERVER["REQUEST_METHOD"] !== "POST") {
    http_response_code(405);
    echo json_encode([
        "status" => "error",
        "message" => "Method not allowed"
    ]);
    exit;
}

$configFile = __DIR__ . '/config.local.php';
if (!is_file($configFile)) {
    http_response_code(503);
    echo json_encode(["status" => "error", "message" => "Konfigurasi ingest belum tersedia"]);
    exit;
}
require $configFile;
if (!is_string($api_key ?? null) || $api_key === '') {
    http_response_code(503);
    echo json_encode(["status" => "error", "message" => "Konfigurasi ingest belum tersedia"]);
    exit;
}

$providedKey = $_POST["api_key"] ?? "";
if (!is_string($providedKey) || !hash_equals($api_key, $providedKey)) {
    http_response_code(401);
    echo json_encode([
        "status" => "error",
        "message" => "Invalid API key"
    ]);
    exit;
}

mysqli_report(MYSQLI_REPORT_ERROR | MYSQLI_REPORT_STRICT);

try {
    $conn = new mysqli(
        $host,
        $user,
        $pass,
        $db,
        $port
    );

    $conn->set_charset("utf8mb4");

} catch (Throwable $e) {
    http_response_code(500);
    echo json_encode([
        "status" => "error",
        "message" => "Koneksi database gagal"
    ]);
    exit;
}

$parameters = [
    "P001" => "soil_res",
    "P002" => "soil_cap",
    "P003" => "temp_air",
    "P004" => "humidity_air",
    "P005" => "light_lux",
    "P006" => "temp_water",
    "P007" => "water_level"
];

$sensors = [
    "S001" => ["soil_res"],
    "S002" => ["soil_cap"],
    "S003" => ["temp_air", "humidity_air"],
    "S004" => ["light_lux"],
    "S005" => ["temp_water"],
    "S006" => ["water_level"]
];

function validValue($value) {
    return $value !== null
        && $value !== ""
        && is_numeric($value)
        && is_finite((float)$value);
}

$inserted = 0;
$invalid = 0;

try {

    $conn->begin_transaction();

    $stmt = $conn->prepare(
        "INSERT INTO pengukuran
         (id_parameter, nilai, waktu)
         VALUES (?, ?, NOW())"
    );

    foreach ($parameters as $id => $field) {

        $value = $_POST[$field] ?? null;

        if (!validValue($value)) {
            $invalid++;
            continue;
        }

        $nilai = (float)$value;

        $stmt->bind_param(
            "sd",
            $id,
            $nilai
        );

        $stmt->execute();
        $inserted++;
    }

    $stmt->close();

    $stmtStatus = $conn->prepare(
        "INSERT INTO status_sensor
         (id_sensor, status, waktu)
         VALUES (?, ?, NOW())"
    );

    foreach ($sensors as $idSensor => $fields) {

        $valid = true;

        foreach ($fields as $field) {

            if (!validValue($_POST[$field] ?? null)) {
                $valid = false;
                break;
            }
        }

        $statusSensor = $valid ? "Aktif" : "Error";

        $stmtStatus->bind_param(
            "ss",
            $idSensor,
            $statusSensor
        );

        $stmtStatus->execute();
    }

    $stmtStatus->close();

    $conn->commit();

    http_response_code(200);

    echo json_encode([
        "status" => "success",
        "message" => "Data berhasil disimpan",
        "inserted" => $inserted,
        "invalid" => $invalid
    ]);

} catch (Throwable $e) {

    $conn->rollback();

    http_response_code(500);

    echo json_encode([
        "status" => "error",
        "message" => "Gagal menyimpan data"
    ]);
}

$conn->close();
