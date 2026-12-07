/*******************************************************************************
 * PROYECTO : TQT - R1 PRINCIPAL, modulo Bluetooth (ESP32-WROOM-32E-N4)
 * FIRMWARE : ESP32 V5.0 - HW 3.0 / 4.0
 *
 * Funcion original (ESP32_BLE_SERIAL.ino), sin cambios de protocolo:
 *  - Servicio 4fafc201-... / caracteristica beb5483e-...: cada escritura de 4 caracteres
 *    (PPON, POFF, I1_1, PC_?, ...) se reenvia al STM32 por Serial2 (IO16 RX / IO17 TX, 115200) con CR LF.
 *  - Del STM32: "NAME:xxx" (nombre BLE, responde OK), "VIVO" (SIMON), "MAC" (MAC BLE), "RESET".
 * Nuevo en 5.0:
 *  - OTA del propio ESP32 por BLE (mismo esquema firmado de R2/R3).
 *  - OTA del STM32: la imagen llega firmada por BLE, se verifica y se guarda en la particion stmimg;
 *    despues se graba por el cargador del STM32 (tqt_stm.cpp). Si se interrumpe, se reanuda sola.
 *  - Advertising con autorreparacion, watchdog, reinicio de recuperacion acotado (como R2 5.0).
 *  - Si el nombre recibido del STM32 no cambia, ya no se reinicia en cada arranque del STM32.
 *******************************************************************************/
#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEUtils.h>
#include <BLEServer.h>
#include <EEPROM.h>
#include <esp_task_wdt.h>
#include <esp_bt.h>
#include <esp_system.h>
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "tqt_profile.h"
#include "tqt_ota.h"
#include "tqt_enrollment.h"
#include "tqt_notify.h"
#include "tqt_stm.h"

#define SERVICE_UUID        "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define CHARACTERISTIC_UUID "beb5483e-36e1-4688-b7f5-ea07361b26a8"
#define EEPROM_SIZE 64
#define NAME_ADDR   0
#define RX2_PIN 16
#define TX2_PIN 17
#define SERIAL2_BAUD_RATE 115200
#define WDT_TIMEOUT_MS 15000
#define POWER_STABILIZATION_MS 300
#define BLE_ADV_RESTART_DELAY_MS 250UL
#define BLE_ADV_CONFIRM_MS 4000UL
#define BLE_ADV_MAX_RETRIES 5
#define RECOVERY_MAGIC 0x52315635UL
#define RECOVERY_MAX 3

const uint8_t LED_BLE_PIN = 32;   // LED_BLE -> R29 -> Q9 -> LED azul

BLEServer *pServer = nullptr;
BLECharacteristic *pCharacteristic = nullptr;
volatile bool deviceConnected = false;
volatile bool advertisingRestartPending = false;
volatile uint32_t disconnectMillis = 0;
volatile bool advConfirmed = false, advFailed = false;
uint32_t advRequestMillis = 0;
uint8_t advRetries = 0;
RTC_NOINIT_ATTR uint32_t recoveryMagic;
RTC_NOINIT_ATTR uint32_t recoveryCount;
String activeDeviceName;
bool watchdogSubscribed = false;
uint32_t previousLedMillis = 0; bool ledState = LOW;
String serial0Buffer, serial2Buffer;
// Escrituras BLE de 4 caracteres: se encolan en el callback y se reenvian desde loop().
struct Cmd4 { char c[5]; };
QueueHandle_t bleQueue = nullptr;
volatile bool restartRequested = false;

/******************************************************************************* WATCHDOG */
void initWatchdog() {
    esp_task_wdt_config_t config = {}; config.timeout_ms = WDT_TIMEOUT_MS; config.idle_core_mask = 0; config.trigger_panic = true;
    esp_err_t err = esp_task_wdt_init(&config);
    if (err == ESP_ERR_INVALID_STATE) err = esp_task_wdt_reconfigure(&config);
    if (err != ESP_OK) return;
    if (esp_task_wdt_status(NULL) == ESP_OK) { watchdogSubscribed = true; return; }
    watchdogSubscribed = esp_task_wdt_add(NULL) == ESP_OK;
}
/******************************************************************************* NOMBRE BLE */
bool isValidDeviceName(const String &n) {
    if (n.length() == 0 || n.length() > 24 || (uint8_t)n[0] == 0xFF) return false;
    for (size_t i = 0; i < n.length(); ++i) if ((uint8_t)n[i] < 32 || (uint8_t)n[i] > 126) return false;
    return true;
}
void loadDeviceName() {
    activeDeviceName = tqtProfile.nombre;
    if (!EEPROM.begin(EEPROM_SIZE)) return;
    String stored = EEPROM.readString(NAME_ADDR);
    if (isValidDeviceName(stored)) activeDeviceName = stored;   // el STM32 manda su nombre con NAME:
}
/******************************************************************************* RECUPERACION */
void recoveryRestart(const char *why, bool essential) {
    if (recoveryMagic != RECOVERY_MAGIC) { recoveryMagic = RECOVERY_MAGIC; recoveryCount = 0; }
    if (recoveryCount >= RECOVERY_MAX && essential) {
        Serial.println(F("[RECUPERACION] Nuevo intento en 10 s."));
        for (int i = 0; i < 100; ++i) { delay(100); if (watchdogSubscribed) esp_task_wdt_reset(); }
    } else if (recoveryCount >= RECOVERY_MAX) { Serial.println(F("[RECUPERACION] Tope alcanzado: se sigue sin reiniciar.")); return; }
    if (recoveryCount < RECOVERY_MAX) ++recoveryCount;
    Serial.print(F("[RECUPERACION] ")); Serial.println(why); Serial.flush(); delay(100); ESP.restart();
}
// Nunca reiniciar mientras se graba el STM32 (lo dejaria a medias; se reanudaria, pero mejor no provocarlo).
bool r1SafeToRestart() { return !tqtStmOwnsSerial() && tqtStmPhase() != STM_RUNNING; }
bool r1RadioOk() { return advConfirmed || deviceConnected; }
/******************************************************************************* BLE */
class ServerCb : public BLEServerCallbacks {
    void onConnect(BLEServer *) override { deviceConnected = true; tqtOtaConnected(); advertisingRestartPending = false; }
    void onDisconnect(BLEServer *) override { deviceConnected = false; tqtOtaDisconnected(); advertisingRestartPending = true; disconnectMillis = millis(); }
};
class CharCb : public BLECharacteristicCallbacks {
    void onWrite(BLECharacteristic *c) override {
        String v = c->getValue();
        if (v.length() != 4) { Serial.println(F("Error: se esperaban 4 caracteres")); return; }
        Cmd4 m; memcpy(m.c, v.c_str(), 4); m.c[4] = 0;
        if (bleQueue) xQueueSend(bleQueue, &m, 0);
    }
};
void onGapEvent(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *param) {
    if (event == ESP_GAP_BLE_ADV_STOP_COMPLETE_EVT) { if (param->adv_stop_cmpl.status == ESP_BT_STATUS_SUCCESS) advConfirmed = false; return; }
    if (event != ESP_GAP_BLE_ADV_START_COMPLETE_EVT) return;
    if (param->adv_start_cmpl.status == ESP_BT_STATUS_SUCCESS) advConfirmed = true; else advFailed = true;
}
void requestAdvertising() { advConfirmed = false; advFailed = false; advRequestMillis = millis(); advertisingRestartPending = false; BLEDevice::startAdvertising(); }
void initBLE(const char *name) {
    if (!BLEDevice::init(name)) recoveryRestart("BLE no inicio", true);
    BLEDevice::setCustomGapHandler(onGapEvent);
    tqtNotifyBegin();
    BLEDevice::setMTU(517);
    esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_DEFAULT, ESP_PWR_LVL_N0);
    esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_ADV, ESP_PWR_LVL_N0);
    pServer = BLEDevice::createServer();
    if (!pServer) recoveryRestart("servidor BLE no disponible", true);
    pServer->setCallbacks(new ServerCb());
    BLEService *svc = pServer->createService(SERVICE_UUID);
    pCharacteristic = svc->createCharacteristic(CHARACTERISTIC_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_WRITE);
    pCharacteristic->setCallbacks(new CharCb());
    if (!svc->start()) recoveryRestart("servicio BLE no inicio", true);
    tqtOtaInit(pServer);
    BLEAdvertising *a = BLEDevice::getAdvertising();
    a->addServiceUUID(SERVICE_UUID); a->setScanResponse(true); a->setMinPreferred(0x06); a->setMinPreferred(0x12);
    requestAdvertising();
    if (esp_bt_controller_get_status() != ESP_BT_CONTROLLER_STATUS_ENABLED) recoveryRestart("controlador Bluetooth no habilitado", true);
}
void processBLEAdvertising() {
    if (deviceConnected) return;
    if (advertisingRestartPending && (uint32_t)(millis() - disconnectMillis) >= BLE_ADV_RESTART_DELAY_MS) { requestAdvertising(); return; }
    if (advConfirmed) { advRetries = 0; if (recoveryCount) recoveryCount = 0; return; }
    if (advertisingRestartPending) return;
    uint32_t waited = (uint32_t)(millis() - advRequestMillis);
    if (waited >= BLE_ADV_CONFIRM_MS || (advFailed && waited >= 500)) {
        if (advRetries < BLE_ADV_MAX_RETRIES) { ++advRetries; requestAdvertising(); }
        else if (r1SafeToRestart()) { recoveryRestart("el advertising BLE no arranca", false); advRetries = 0; requestAdvertising(); }
    }
}
void processLed() {
    if (deviceConnected) { if (!ledState) { ledState = HIGH; digitalWrite(LED_BLE_PIN, HIGH); } return; }
    if ((uint32_t)(millis() - previousLedMillis) >= 500) { previousLedMillis = millis(); ledState = !ledState; digitalWrite(LED_BLE_PIN, ledState); }
}
/******************************************************************************* PUENTE SERIAL CON EL STM32 */
void processStmLine(String input) {
    input.trim();
    tqtStmLine(input);
    if (input.startsWith("NAME:")) {
        String n = input.substring(5);
        if (!isValidDeviceName(n)) { Serial2.println("ERROR"); return; }
        if (n == activeDeviceName) { Serial2.println("OK"); return; }   // 5.0: sin reinicio si no cambia
        EEPROM.writeString(NAME_ADDR, n);
        if (EEPROM.commit()) { Serial2.println("OK"); Serial.print(F("Nombre actualizado: ")); Serial.println(n); restartRequested = true; }
        else Serial2.println("ERROR");
    }
    else if (input.equalsIgnoreCase("VIVO")) Serial2.println("SIMON");
    else if (input.equalsIgnoreCase("MAC")) Serial2.println(BLEDevice::getAddress().toString().c_str());
    else if (input.equalsIgnoreCase("RESET")) { Serial2.println("OK"); restartRequested = true; }
    else if (input.startsWith("FWVER:") || input.startsWith("TQTBL") || input.startsWith("BL_") || input.length() == 0) {}
    else { Serial.print(F("Dato serial 2: ")); Serial.println(input); Serial2.println("ERROR"); }
}
void processSerial2() {
    while (Serial2.available() > 0) {
        char c = (char)Serial2.read();
        if (c == '\n') { if (serial2Buffer.length()) processStmLine(serial2Buffer); serial2Buffer = ""; continue; }
        if (c == '\r') continue;
        if ((uint8_t)c >= 32 && (uint8_t)c <= 126) { if (serial2Buffer.length() < 96) serial2Buffer += c; else serial2Buffer = ""; }
    }
}
void forwardBleCommands() {
    Cmd4 m;
    // 5.0: los comandos BLE se reenvian aun con una OTA en curso; solo se descartan mientras la grabacion del STM32 usa Serial2
    if (tqtStmOwnsSerial()) { while (bleQueue && xQueueReceive(bleQueue, &m, 0) == pdTRUE) {} return; }
    while (bleQueue && xQueueReceive(bleQueue, &m, 0) == pdTRUE) { Serial2.println(m.c); Serial.println(m.c); }
}
void processConsole() {
    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\n') {
            serial0Buffer.trim();
            if (serial0Buffer.equalsIgnoreCase("INFO")) {
                Serial.print(F("TQT_INFO {\"nombre\":\"")); Serial.print(activeDeviceName); Serial.print(F("\",\"perfil\":\"")); Serial.print(tqtProfile.nombre);
                Serial.print(F("\",\"hw\":\"")); Serial.print(tqtProfile.hw); Serial.print(F("\",\"fw\":\"")); Serial.print(tqtProfile.fw);
                Serial.print(F("\",\"stm_fw\":\"")); Serial.print(tqtStmFw()); Serial.print(F("\",\"mac\":\"")); Serial.print(BLEDevice::getAddress().toString().c_str());
                Serial.print(F("\",\"key_id\":\"")); Serial.print(tqtOtaKeyId()); Serial.println(F("\"}"));
            }
            serial0Buffer = ""; continue;
        }
        if (c != '\r' && serial0Buffer.length() < 32) serial0Buffer += c;
    }
}
/******************************************************************************* SETUP / LOOP */
void setup() {
    pinMode(LED_BLE_PIN, OUTPUT); digitalWrite(LED_BLE_PIN, LOW);
    if (recoveryMagic != RECOVERY_MAGIC || esp_reset_reason() == ESP_RST_POWERON) { recoveryMagic = RECOVERY_MAGIC; recoveryCount = 0; }
    tqtLoadEnrollment();
    Serial.begin(115200); delay(50);
    Serial.print(F("\r\n TQT R1 ESP32 FW ")); Serial.print(tqtProfile.fw); Serial.print(F(" / HW ")); Serial.println(tqtProfile.hw);
    delay(POWER_STABILIZATION_MS);
    bleQueue = xQueueCreate(8, sizeof(Cmd4));
    if (!bleQueue) recoveryRestart("no se pudo crear la cola BLE", true);
    loadDeviceName();
    Serial2.setRxBufferSize(1024);
    Serial2.begin(SERIAL2_BAUD_RATE, SERIAL_8N1, RX2_PIN, TX2_PIN);
    tqtStmEarlyResume();   // grabacion pendiente: entra en la ventana de rescate de 2.5 s del cargador del STM32
    initWatchdog();
    if (!watchdogSubscribed) recoveryRestart("watchdog no disponible", true);
    delay(100);
    Serial.print(F("Iniciando con nombre: ")); Serial.println(activeDeviceName);
    initBLE(activeDeviceName.c_str());
    tqtOtaBootReady(bleQueue != nullptr && watchdogSubscribed && tqtStmPartition() != nullptr);
    Serial.print(F("Direccion MAC: ")); Serial.println(BLEDevice::getAddress().toString().c_str());
    Serial.println(F("[BOOT] Sistema listo."));
}
void loop() {
    tqtOtaTick();
    processLed();
    processBLEAdvertising();
    if (!tqtStmOwnsSerial()) { processSerial2(); forwardBleCommands(); }
    processConsole();
    // Cambio de nombre: el reinicio espera a que no haya cliente BLE (no corta una OTA ni una consulta en curso).
    if (restartRequested && r1SafeToRestart() && !tqtOtaBusy() && !deviceConnected) { Serial.flush(); delay(100); BLEDevice::deinit(); ESP.restart(); }
    if (watchdogSubscribed) esp_task_wdt_reset();
    delay(1);
}
