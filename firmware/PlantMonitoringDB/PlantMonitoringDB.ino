#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <DHT.h>
#include <BH1750.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <math.h>

#include "secrets.local.h"

#define SOIL_RES_PIN 34
#define SOIL_CAP_PIN 35
#define WATER_PIN    32

#define DHT_PIN      4
#define DHT_TYPE     DHT11

#define DS18B20_PIN  18

#define I2C_SDA      21
#define I2C_SCL      22

DHT dht(DHT_PIN, DHT_TYPE);

BH1750 lightMeter;

OneWire oneWire(DS18B20_PIN);
DallasTemperature ds18b20(&oneWire);

// Soil Resistif
const int RES_DRY = 3200;
const int RES_WET = 1200;

// Soil Kapasitif
const int CAP_DRY = 3000;
const int CAP_WET = 1300;

// Water Level
const int WATER_EMPTY = 0;
const int WATER_FULL = 3000;

// Interval pengiriman: 30 detik
const unsigned long INTERVAL = 30000UL;

// Durasi logging: 60 menit
const unsigned long LOG_DURATION = 3600000UL;

// Timer
unsigned long startLogging = 0;
unsigned long previousMillis = 0;
unsigned long lastWiFiAttempt = 0;

// Status logging
bool loggingFinished = false;
bool bhReady = false;

float toPercent(int raw, int nilai0, int nilai100) {

  if (nilai0 == nilai100) {
    return NAN;
  }

  float percent =
    (raw - nilai0) * 100.0 /
    (nilai100 - nilai0);

  return constrain(percent, 0.0, 100.0);
}

String formatValue(float value) {

  if (!isfinite(value)) {
    return "";
  }

  return String(value, 2);
}

void connectWiFi() {

  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  Serial.println("Menghubungkan WiFi...");

  WiFi.begin(WIFI_SSID, WIFI_PASS);

  unsigned long startTime = millis();

  while (
    WiFi.status() != WL_CONNECTED &&
    millis() - startTime < 10000
  ) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {

    Serial.println("WiFi terhubung!");

    Serial.print("IP ESP32: ");
    Serial.println(WiFi.localIP());

  } else {

    Serial.println("WiFi belum terhubung.");
  }
}

void sendToDatabase(
  float soilRes,
  float soilCap,
  float tempAir,
  float humidityAir,
  float lightLux,
  float tempWater,
  float waterLevel
) {

  if (WiFi.status() != WL_CONNECTED) {

    if (millis() - lastWiFiAttempt >= 10000) {
      lastWiFiAttempt = millis();
      connectWiFi();
    }

    if (WiFi.status() != WL_CONNECTED) {
      Serial.println("Data tidak terkirim: WiFi offline.");
      return;
    }
  }

  String postData =
    "api_key=" + String(API_KEY) +

    "&soil_res=" +
    formatValue(soilRes) +

    "&soil_cap=" +
    formatValue(soilCap) +

    "&temp_air=" +
    formatValue(tempAir) +

    "&humidity_air=" +
    formatValue(humidityAir) +

    "&light_lux=" +
    formatValue(lightLux) +

    "&temp_water=" +
    formatValue(tempWater) +

    "&water_level=" +
    formatValue(waterLevel);

  HTTPClient http;

  http.setConnectTimeout(5000);
  http.setTimeout(10000);

  if (!http.begin(SERVER_URL)) {
    Serial.println("Gagal membuka koneksi HTTP.");
    return;
  }

  http.addHeader(
    "Content-Type",
    "application/x-www-form-urlencoded"
  );

  Serial.println();
  Serial.println("Mengirim data ke database...");

  int httpCode = http.POST(postData);

  Serial.print("HTTP Response: ");
  Serial.println(httpCode);

  if (httpCode > 0) {

    String response = http.getString();

    Serial.println("Respons PHP:");
    Serial.println(response);

    if (
      httpCode == 200 &&
      response.indexOf("\"status\":\"success\"") >= 0
    ) {
      Serial.println("Data berhasil disimpan ke MySQL!");
    } else {
      Serial.println("GAGAL menyimpan data ke MySQL!");
    }

  } else {

    Serial.print("HTTP Error: ");
    Serial.println(http.errorToString(httpCode));
  }

  http.end();
}

void printLoggingTime() {

  unsigned long elapsed =
    millis() - startLogging;

  unsigned long remaining =
    elapsed >= LOG_DURATION
      ? 0
      : LOG_DURATION - elapsed;

  unsigned long elapsedMinutes =
    elapsed / 60000UL;

  unsigned long elapsedSeconds =
    (elapsed / 1000UL) % 60UL;

  unsigned long remainingMinutes =
    remaining / 60000UL;

  unsigned long remainingSeconds =
    (remaining / 1000UL) % 60UL;

  Serial.println();
  Serial.println("[ WAKTU LOGGING ]");

  Serial.printf(
    "Berjalan   : %02lu:%02lu\n",
    elapsedMinutes,
    elapsedSeconds
  );

  Serial.printf(
    "Sisa waktu : %02lu:%02lu\n",
    remainingMinutes,
    remainingSeconds
  );
}

void stopLogging() {

  if (loggingFinished) {
    return;
  }

  loggingFinished = true;

  Serial.println();
  Serial.println("================================");
  Serial.println("       LOGGING SELESAI");
  Serial.println("================================");
  Serial.println("Durasi pengukuran: 60 menit");
  Serial.println("Pengiriman data dihentikan.");
  Serial.println("ESP32 tetap menyala.");
  Serial.println("Tekan EN/RESET untuk sesi baru.");
  Serial.println("================================");

  // Matikan WiFi setelah logging selesai
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

void setup() {

  Serial.begin(115200);
  delay(1000);

  Serial.println();
  Serial.println("==============================");
  Serial.println(" SMART PLANT MONITORING");
  Serial.println(" ESP32 + DHT11 + MYSQL");
  Serial.println(" AUTO STOP: 60 MENIT");
  Serial.println("==============================");

  // ADC
  analogReadResolution(12);

  analogSetPinAttenuation(
    SOIL_RES_PIN, ADC_11db
  );

  analogSetPinAttenuation(
    SOIL_CAP_PIN, ADC_11db
  );

  analogSetPinAttenuation(
    WATER_PIN, ADC_11db
  );

  pinMode(SOIL_RES_PIN, INPUT);
  pinMode(SOIL_CAP_PIN, INPUT);
  pinMode(WATER_PIN, INPUT);

  // DHT11
  dht.begin();

  // DS18B20
  ds18b20.begin();

  Serial.print("DS18B20 ditemukan: ");
  Serial.println(ds18b20.getDeviceCount());

  // BH1750
  Wire.begin(I2C_SDA, I2C_SCL);

  bhReady = lightMeter.begin(
    BH1750::CONTINUOUS_HIGH_RES_MODE
  );

  if (bhReady) {
    Serial.println("BH1750 terdeteksi.");
  } else {
    Serial.println("BH1750 tidak terdeteksi!");
  }

  // WiFi
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);

  connectWiFi();

  // Mulai timer
  startLogging = millis();

  // Pembacaan pertama
  previousMillis = startLogging - INTERVAL;

  Serial.println();
  Serial.println("================================");
  Serial.println(" LOGGING DIMULAI");
  Serial.println(" Durasi   : 60 menit");
  Serial.println(" Interval : 30 detik");
  Serial.println("================================");
}

void loop() {

  // Jika logging selesai
  if (loggingFinished) {
    delay(1000);
    return;
  }

  // Cek apakah durasi sudah 1 jam
  if (millis() - startLogging >= LOG_DURATION) {
    stopLogging();
    return;
  }

  // Interval pembacaan 30 detik
  if (millis() - previousMillis < INTERVAL) {
    return;
  }

  previousMillis = millis();

  int rawRes = analogRead(SOIL_RES_PIN);

  float soilRes = toPercent(
    rawRes, RES_DRY, RES_WET
  );

  int rawCap = analogRead(SOIL_CAP_PIN);

  float soilCap = toPercent(
    rawCap, CAP_DRY, CAP_WET
  );

  float tempAir = dht.readTemperature();
  float humidityAir = dht.readHumidity();

  float lightLux = NAN;

  if (bhReady) {

    lightLux = lightMeter.readLightLevel();

    if (lightLux < 0) {
      lightLux = NAN;
    }
  }

  ds18b20.requestTemperatures();

  float tempWater =
    ds18b20.getTempCByIndex(0);

  if (
    tempWater == DEVICE_DISCONNECTED_C ||
    tempWater < -55 ||
    tempWater > 125
  ) {
    tempWater = NAN;
  }

  int rawWater = analogRead(WATER_PIN);

  float waterLevel = toPercent(
    rawWater,
    WATER_EMPTY,
    WATER_FULL
  );

  Serial.println();
  Serial.println("==============================");
  Serial.println(" HASIL PEMBACAAN SENSOR");
  Serial.println("==============================");

  Serial.println("[ TANAMAN 1 ]");
  Serial.printf(
    "Soil Resistif : %.2f %% | ADC: %d\n",
    soilRes, rawRes
  );

  Serial.println("[ TANAMAN 2 ]");
  Serial.printf(
    "Soil Kapasitif: %.2f %% | ADC: %d\n",
    soilCap, rawCap
  );

  Serial.println("[ LINGKUNGAN ]");
  Serial.printf(
    "Suhu Udara    : %.2f C\n",
    tempAir
  );

  Serial.printf(
    "Kelembapan RH : %.2f %%\n",
    humidityAir
  );

  Serial.printf(
    "Cahaya        : %.2f Lux\n",
    lightLux
  );

  Serial.println("[ TANGKI AIR ]");
  Serial.printf(
    "Suhu Air      : %.2f C\n",
    tempWater
  );

  Serial.printf(
    "Level Air     : %.2f %% | ADC: %d\n",
    waterLevel, rawWater
  );

  printLoggingTime();

  // Jangan mulai pengiriman baru
  // jika waktu sudah mencapai 1 jam
  if (millis() - startLogging >= LOG_DURATION) {
    stopLogging();
    return;
  }

  sendToDatabase(
    soilRes,
    soilCap,
    tempAir,
    humidityAir,
    lightLux,
    tempWater,
    waterLevel
  );

  Serial.println("==============================");
}
