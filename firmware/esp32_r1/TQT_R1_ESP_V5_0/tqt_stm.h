#pragma once
#include <Arduino.h>
#include <esp_partition.h>
// Grabacion del STM32 de R1 a traves de su cargador (USART1 <-> Serial2 del ESP32). Ver tqt_blproto.h.
// Imagen en la particion "stmimg": cabecera de 64 bytes (TQTSTM2) + aplicacion + identidad de 76 bytes.
// hw_list: HW compatibles del firmware ("2.0,3.0,4.0"), igual que el perfil TQTFWM3 de la aplicacion; el cargador
// V1.1 lo vuelve a revisar contra la identidad grabada en la tarjeta antes de borrar.
enum StmPhase : uint8_t { STM_IDLE, STM_RUNNING, STM_VERIFY, STM_DONE, STM_FAILED };
struct StmHeader { char magic[8]; uint32_t headerSize, appSize, appCrc; char fw[16]; char hw_list[24]; uint8_t reserved[4]; };
static_assert(sizeof(StmHeader) == 64, "cabecera STM");
const esp_partition_t *tqtStmPartition();
// Valida la imagen guardada: tamanos, vectores de arranque, CRC de la aplicacion, version, HW de la tarjeta en la
// lista de la imagen, y la identidad (nombre de la tarjeta, su HW real y la version).
bool tqtStmImageValid(uint32_t total, const char *fw16, const char *hw8, const char *unitName24, StmHeader *out = nullptr);
// Lanza la tarea de grabacion (usa Serial2 en exclusiva). sha256: el del manifiesto firmado; queda guardado con una
// etiqueta HMAC de la clave de la tarjeta para poder reanudar solo una imagen autentica.
bool tqtStmStart(uint32_t total, const uint8_t sha256[32]);
StmPhase tqtStmPhase();
const char *tqtStmError();
uint32_t tqtStmOffset();
uint32_t tqtStmTotal();
bool tqtStmOwnsSerial();               // loop() no lee Serial2 mientras es true
void tqtStmLine(const String &line);   // lineas de la aplicacion STM32 (FWVER:..., TQTBL1 x)
void tqtStmTick(bool hold);            // verificacion final y reanudacion pendiente (hold: hay una descarga STM en curso)
void tqtStmEarlyResume();              // en setup(): si hay grabacion pendiente, empieza de inmediato (ventana de rescate)
String tqtStmFw();                     // version que reporto la aplicacion STM32 ("" si no se sabe)
bool tqtStmPending();                  // hay una grabacion sin terminar guardada en NVS
void tqtStmClearPending();
