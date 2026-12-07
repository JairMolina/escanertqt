#pragma once
#include <BLEServer.h>
#include <BLECharacteristic.h>
#include <BLE2902.h>
#include <esp_gatts_api.h>
// Notifica sin tocar el valor guardado de la caracteristica: la tarea BLE lo reescribe en
// onRead() y BLECharacteristic::notify() lo copia sin candado (carrera en Bluedroid 3.3.13).
void tqtNotifyBegin();
void tqtNotifyRaw(BLEServer *server, BLECharacteristic *c, const uint8_t *data, uint16_t size);
