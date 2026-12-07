#include "tqt_stm.h"
#include "tqt_blproto.h"
#include "tqt_profile.h"
#include <Preferences.h>
#include <rom/crc.h>
#include <mbedtls/md.h>
#include <mbedtls/sha256.h>

static volatile StmPhase phase = STM_IDLE;
static volatile bool owns = false;
static volatile uint32_t progress = 0, totalBytes = 0;
static char err[32] = "";
static portMUX_TYPE fwMux = portMUX_INITIALIZER_UNLOCKED;
static char reportedFw[17] = "";        // lo escribe loop() y lo lee el callback BLE de INFO: siempre bajo fwMux
static char expectedFw[17] = "";
static uint32_t verifyStart = 0, lastAsk = 0, pendingAt = 0, bootResent = 0;
static bool resumeArmed = false;
static volatile bool blankSeen = false;  // el cargador avisa que no hay aplicacion valida
static uint8_t retries = 0;

const esp_partition_t *tqtStmPartition() {
    static const esp_partition_t *p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, (esp_partition_subtype_t)0x40, "stmimg");
    return p;
}
static uint32_t crc32Part(const esp_partition_t *p, uint32_t off, uint32_t n) {
    uint8_t b[512]; uint32_t c = 0;
    for (uint32_t i = 0; i < n; i += sizeof b) {
        uint32_t k = min<uint32_t>(sizeof b, n - i);
        if (esp_partition_read(p, off + i, b, k) != ESP_OK) return 0xFFFFFFFFu ^ 0x5A5A5A5Au;
        c = crc32_le(c, b, k);
        if ((i & 0x7FFF) == 0) vTaskDelay(1);
    }
    return c;
}
static bool sha256Part(const esp_partition_t *p, uint32_t n, uint8_t out[32]) {
    mbedtls_sha256_context c; mbedtls_sha256_init(&c); uint8_t b[512]; bool ok = mbedtls_sha256_starts(&c, 0) == 0;
    for (uint32_t i = 0; ok && i < n; i += sizeof b) {
        uint32_t k = min<uint32_t>(sizeof b, n - i);
        ok = esp_partition_read(p, i, b, k) == ESP_OK && mbedtls_sha256_update(&c, b, k) == 0;
        if ((i & 0x7FFF) == 0) vTaskDelay(1);
    }
    ok = ok && mbedtls_sha256_finish(&c, out) == 0; mbedtls_sha256_free(&c); return ok;
}
static bool pendTag(uint32_t total, const uint8_t sha[32], uint8_t tag[32]) {
    uint8_t d[16 + 4 + 32]; memcpy(d, "TQT-STM-PEND-v1", 16); memcpy(d + 16, &total, 4); memcpy(d + 20, sha, 32);
    return mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), tqtProfile.otaKey, 32, d, sizeof d, tag) == 0;
}
static bool sameName(const char *a, const char *b, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        char x = a[i] == '_' ? '-' : a[i], y = b[i] == '_' ? '-' : b[i];
        if (x != y) return false;
        if (!x) return true;
    }
    return true;
}
// Lista "a,b,c" bien formada (igual que list_ok del cargador V1.1): 24 bytes terminados en 0 y rellenos con 0,
// solo digitos, puntos y comas, sin elementos vacios ni de mas de 7 caracteres.
static bool listOk(const char *l) {
    size_t n = strnlen(l, 24);
    if (n == 0 || n == 24) return false;
    for (size_t i = n; i < 24; ++i) if (l[i]) return false;
    size_t run = 0;
    for (size_t i = 0; i < n; ++i) {
        if (l[i] == ',') { if (!run) return false; run = 0; continue; }
        if (!((l[i] >= '0' && l[i] <= '9') || l[i] == '.') || ++run > 7) return false;
    }
    return run != 0;
}
// hw (de la tarjeta) es un elemento exacto de una lista bien formada.
static bool hwInList(const char *hw8, const char *list24) {
    size_t n = strnlen(list24, 24), h = strnlen(hw8, 8);
    if (!listOk(list24) || h == 0 || h == 8) return false;
    for (size_t i = 0; i < n;) {
        size_t e = i; while (e < n && list24[e] != ',') ++e;
        if (e - i == h && !memcmp(list24 + i, hw8, h)) return true;
        i = e + 1;
    }
    return false;
}
// Perfil TQTFWM3 compilado dentro de la aplicacion (alineado a 4, unico): su fw[8] (+24) y hw_list[24] (+32) deben
// ser los de la cabecera. Asi una cabecera alterada se rechaza ANTES de borrar el STM32 (el cargador lo revisa en END).
static bool profileMatches(const esp_partition_t *p, const StmHeader &h) {
    static uint8_t b[512 + 64]; int found = 0; bool same = false;
    char fw8[8] = {0}; memcpy(fw8, h.fw, min<size_t>(8, strnlen(h.fw, 16)));
    for (uint32_t off = 0; off < h.appSize; off += 512) {
        uint32_t k = min<uint32_t>(sizeof b, h.appSize - off);
        if (esp_partition_read(p, 64 + off, b, k) != ESP_OK) return false;
        for (uint32_t i = 0; i < 512 && i + 64 <= k; i += 4) {
            if (memcmp(b + i, "TQTFWM3", 8)) continue;
            if (++found > 1) return false;
            same = !memcmp(b + i + 24, fw8, 8) && !memcmp(b + i + 32, h.hw_list, 24);
        }
        if ((off & 0x7FFF) == 0) vTaskDelay(1);
    }
    return found == 1 && same;
}
bool tqtStmImageValid(uint32_t total, const char *fw16, const char *hw8, const char *unit24, StmHeader *out) {
    const esp_partition_t *p = tqtStmPartition(); StmHeader h;
    if (!p || total < 64 + 1024 + TQTBL_ID_SIZE || total > p->size || esp_partition_read(p, 0, &h, sizeof h) != ESP_OK) return false;
    if (memcmp(h.magic, "TQTSTM2", 8) || h.headerSize != 64 || h.appSize < 1024 || h.appSize > TQTBL_APP_MAX || 64 + h.appSize + TQTBL_ID_SIZE != total) return false;
    if (strncmp(h.fw, fw16, 16) || !hwInList(hw8, h.hw_list) || strnlen(h.fw, 16) > 7) return false;
    // Vectores: pila en RAM (sin los 16 bytes de la peticion) alineada, reset con bit Thumb dentro de la aplicacion
    uint32_t vec[2];
    if (esp_partition_read(p, 64, vec, 8) != ESP_OK) return false;
    if (vec[0] < 0x20000400u || vec[0] > TQTBL_RAM_REQ_ADDR || (vec[0] & 3u) || !(vec[1] & 1u) ||
        vec[1] < TQTBL_APP_START || vec[1] >= TQTBL_APP_START + h.appSize) return false;
    uint8_t id[TQTBL_ID_SIZE];
    if (esp_partition_read(p, 64 + h.appSize, id, sizeof id) != ESP_OK) return false;
    // Identidad TQT1 esquema 2: magic, nombre[8..30], hw[54..61], fw[62..69], CRC32 al final
    uint32_t magic; memcpy(&magic, id, 4); uint32_t crc; memcpy(&crc, id + 72, 4);
    if (magic != 0x31545154u || crc32_le(0, id, 72) != crc) return false;
    if (!sameName((const char *)id + 8, unit24, 23) || strncmp((const char *)id + 54, hw8, 8) || strncmp((const char *)id + 62, fw16, 8)) return false;
    if (crc32Part(p, 64, h.appSize) != h.appCrc || !profileMatches(p, h)) return false;
    if (out) *out = h;
    return true;
}
// ---------------------------------------------------------------- pendiente (NVS): total + sha256 + etiqueta HMAC
static bool readPending(uint32_t &total, uint8_t sha[32]) {
    Preferences s; if (!s.begin("tqt-stm", true)) return false;
    total = s.getUInt("pend", 0); uint8_t tag[32], calc[32];
    bool ok = total && s.getBytes("sha", sha, 32) == 32 && s.getBytes("tag", tag, 32) == 32;
    s.end();
    if (!ok || !pendTag(total, sha, calc)) return false;
    uint8_t d = 0; for (int i = 0; i < 32; ++i) d |= tag[i] ^ calc[i];
    return d == 0;
}
static void writePending(uint32_t total, const uint8_t sha[32]) {
    uint8_t tag[32]; if (!pendTag(total, sha, tag)) return;
    Preferences s; if (s.begin("tqt-stm", false)) { s.putBytes("sha", sha, 32); s.putBytes("tag", tag, 32); s.putUInt("pend", total); s.end(); }
}
bool tqtStmPending() { Preferences s; if (!s.begin("tqt-stm", true)) return false; uint32_t v = s.getUInt("pend", 0); s.end(); return v != 0; }
void tqtStmClearPending() { Preferences s; if (s.begin("tqt-stm", false)) { s.remove("pend"); s.remove("sha"); s.remove("tag"); s.end(); } }
// ---------------------------------------------------------------- protocolo con el cargador
static uint16_t crc16(const uint8_t *p, size_t n) {
    uint16_t c = 0xFFFF;
    while (n--) { c ^= (uint16_t)(*p++) << 8; for (int k = 0; k < 8; ++k) c = (c & 0x8000) ? (c << 1) ^ 0x1021 : c << 1; }
    return c;
}
static void sendFrame(uint8_t cmd, const uint8_t *p, uint16_t n) {
    uint8_t h[4] = { TQTBL_SOF_REQ, cmd, (uint8_t)n, (uint8_t)(n >> 8) };
    uint8_t buf[4 + TQTBL_MAX_PAYLOAD]; memcpy(buf, h + 1, 3); if (n) memcpy(buf + 3, p, n);
    uint16_t c = crc16(buf, 3 + n);
    Serial2.write(h, 4); if (n) Serial2.write(p, n); uint8_t t[2] = { (uint8_t)c, (uint8_t)(c >> 8) }; Serial2.write(t, 2);
}
static String textSeen;
// Espera la respuesta a 'cmd'. Devuelve el status (0..) o -1 si no llega. Guarda texto suelto (BL_BUSY, balizas).
static int waitResp(uint8_t cmd, uint32_t ms, uint8_t *data = nullptr, size_t cap = 0) {
    uint8_t b[4 + TQTBL_MAX_PAYLOAD + 2]; size_t k = 0, need = 0; uint32_t t0 = millis();
    while ((uint32_t)(millis() - t0) < ms) {
        if (!Serial2.available()) { vTaskDelay(1); continue; }
        uint8_t c = Serial2.read();
        if (k == 0 && c != TQTBL_SOF_RESP) { if (c >= 32 && c < 127 && textSeen.length() < 200) textSeen += (char)c; continue; }
        b[k++] = c;
        if (k == 4) { need = 4 + (b[2] | b[3] << 8) + 2; if (need > sizeof b || need < 7) { k = 0; continue; } }
        if (k >= 4 && k == need) {
            k = 0;
            if (crc16(b + 1, need - 3) != (uint16_t)(b[need - 2] | b[need - 1] << 8) || (b[1] & 0x7F) != cmd) continue;
            if (data && cap) memcpy(data, b + 5, min(cap, need - 7));
            return b[4];
        }
    }
    return -1;
}
static int request(uint8_t cmd, const uint8_t *p, uint16_t n, uint32_t ms, int tries, uint8_t *data = nullptr, size_t cap = 0) {
    int r = -1;
    for (int t = 0; t < tries && r < 0; ++t) { while (Serial2.available()) Serial2.read(); sendFrame(cmd, p, n); r = waitResp(cmd, ms, data, cap); }
    return r;
}
static void fail(const char *e) { snprintf(err, sizeof err, "%s", e); phase = STM_FAILED; owns = false; }
static void flashTask(void *) {
    const esp_partition_t *p = tqtStmPartition(); StmHeader h;
    if (esp_partition_read(p, 0, &h, sizeof h) != ESP_OK) { fail("stm_read"); vTaskDelete(nullptr); }
    // 1) pedir el cargador a la aplicacion y saludar. Si la aplicacion no es valida, o el STM32 acaba de reiniciarse
    //    (ventana de rescate de 2.5 s), el cargador ya esta escuchando.
    while (Serial2.available()) Serial2.read();
    textSeen = "";
    Serial2.print("\r\n" TQTBL_ENTER_LINE "\r\n");
    uint8_t hello[24]; int r = -1; uint32_t t0 = millis();
    while (r < 0 && (uint32_t)(millis() - t0) < 8000) {
        sendFrame(TQTBL_CMD_HELLO, nullptr, 0); r = waitResp(TQTBL_CMD_HELLO, 150, hello, sizeof hello);
        if (textSeen.indexOf("BL_BUSY") >= 0) { fail("stm_busy"); vTaskDelete(nullptr); }
    }
    if (r != 0) { fail("stm_no_bootloader"); vTaskDelete(nullptr); }
    // 2) borrar y grabar
    // BEGIN (protocolo 2): tamano, CRC, fw[8], hw_list[24]. El cargador rechaza (E_HW) antes de borrar si el HW de la
    // tarjeta no esta en la lista.
    uint8_t b[16 + TQTBL_MAX_DATA];
    static_assert(TQTBL_BEGIN_LEN == 16 + TQTBL_HWLIST_LEN && TQTBL_MAX_DATA >= TQTBL_HWLIST_LEN, "BEGIN");
    memcpy(b, &h.appSize, 4); memcpy(b + 4, &h.appCrc, 4); memset(b + 8, 0, 8); memcpy(b + 8, h.fw, min<size_t>(8, strnlen(h.fw, 16)));
    memset(b + 16, 0, TQTBL_HWLIST_LEN); memcpy(b + 16, h.hw_list, strnlen(h.hw_list, TQTBL_HWLIST_LEN - 1));
    int rb = request(TQTBL_CMD_BEGIN, b, TQTBL_BEGIN_LEN, 25000, 2);
    if (rb != 0) {
        // BEGIN rechazado antes de borrar: la aplicacion anterior sigue intacta; se arranca de inmediato.
        if (rb > 0) request(TQTBL_CMD_BOOT, nullptr, 0, 2000, 2);
        if (rb == TQTBL_E_HW) tqtStmClearPending();      // esta imagen nunca servira en esta tarjeta: no reintentar
        fail(rb == TQTBL_E_HW ? "stm_hw" : rb == TQTBL_E_LEN ? "stm_bl_old" : "stm_begin"); vTaskDelete(nullptr);
    }
    for (uint32_t off = 0; off < h.appSize; off += TQTBL_MAX_DATA) {
        uint32_t n = min<uint32_t>(TQTBL_MAX_DATA, h.appSize - off);
        memcpy(b, &off, 4);
        if (esp_partition_read(p, 64 + off, b + 4, n) != ESP_OK) { fail("stm_read"); vTaskDelete(nullptr); }
        if (request(TQTBL_CMD_DATA, b, 4 + n, 1500, 4) != 0) { fail("stm_data"); vTaskDelete(nullptr); }
        progress = off + n;
    }
    if (esp_partition_read(p, 64 + h.appSize, b, TQTBL_ID_SIZE) != ESP_OK || request(TQTBL_CMD_IDENT, b, TQTBL_ID_SIZE, 3000, 3) != 0) { fail("stm_ident"); vTaskDelete(nullptr); }
    int re = request(TQTBL_CMD_END, nullptr, 0, 15000, 3);                                                  // END es repetible
    if (re != 0) { if (re == TQTBL_E_HW) tqtStmClearPending(); fail(re == TQTBL_E_HW ? "stm_hw" : "stm_verify"); vTaskDelete(nullptr); }
    // 3) la aplicacion ya quedo registrada en el STM32: deja de estar pendiente. Arrancarla y confirmar su version.
    tqtStmClearPending();
    request(TQTBL_CMD_BOOT, nullptr, 0, 2000, 2);
    portENTER_CRITICAL(&fwMux); reportedFw[0] = 0; portEXIT_CRITICAL(&fwMux);
    verifyStart = millis(); lastAsk = 0; bootResent = 0;
    phase = STM_VERIFY; owns = false;
    vTaskDelete(nullptr);
}
static bool startInternal(uint32_t total) {
    if (phase == STM_RUNNING || phase == STM_VERIFY) return false;
    StmHeader h; const esp_partition_t *p = tqtStmPartition();
    if (!p || esp_partition_read(p, 0, &h, sizeof h) != ESP_OK) return false;
    snprintf(expectedFw, sizeof expectedFw, "%.16s", h.fw);
    err[0] = 0; progress = 0; totalBytes = h.appSize; owns = true; phase = STM_RUNNING;
    if (xTaskCreatePinnedToCore(flashTask, "stm_flash", 6144, nullptr, 1, nullptr, 1) != pdPASS) { fail("stm_task"); return false; }
    return true;
}
bool tqtStmStart(uint32_t total, const uint8_t sha256[32]) {
    if (phase == STM_RUNNING || phase == STM_VERIFY) return false;
    writePending(total, sha256);
    return startInternal(total);
}
// Reanudar solo una imagen cuyo SHA-256 coincide con el del manifiesto firmado guardado con etiqueta HMAC.
static bool resumePending() {
    uint32_t t; uint8_t sha[32], calc[32]; const esp_partition_t *p = tqtStmPartition();
    if (!p || !readPending(t, sha)) { if (tqtStmPending()) tqtStmClearPending(); return false; }
    if (t > p->size || !sha256Part(p, t, calc) || memcmp(calc, sha, 32)) { tqtStmClearPending(); return false; }
    Serial.println(F("[STM] Grabacion pendiente: se reanuda."));
    return startInternal(t);
}
void tqtStmEarlyResume() { resumeArmed = true; if (tqtStmPending()) resumePending(); }
StmPhase tqtStmPhase() { return phase; }
const char *tqtStmError() { return err; }
uint32_t tqtStmOffset() { return progress; }
uint32_t tqtStmTotal() { return totalBytes; }
bool tqtStmOwnsSerial() { return owns; }
String tqtStmFw() { char b[17]; portENTER_CRITICAL(&fwMux); memcpy(b, reportedFw, 17); portEXIT_CRITICAL(&fwMux); return String(b); }
void tqtStmLine(const String &l) {
    if (l.startsWith("FWVER:")) {
        int sp = l.indexOf(' '); String v = l.substring(6, sp > 0 ? sp : l.length());
        portENTER_CRITICAL(&fwMux); snprintf(reportedFw, sizeof reportedFw, "%s", v.c_str()); portEXIT_CRITICAL(&fwMux);
    }
    if (l.startsWith(TQTBL_BEACON " 0")) blankSeen = true;
}
void tqtStmTick(bool hold) {
    uint32_t now = millis();
    if (phase == STM_VERIFY) {
        String fw = tqtStmFw();
        if (fw.length() && fw == expectedFw) { phase = STM_DONE; return; }
        if (fw.length() && fw != expectedFw && (uint32_t)(now - verifyStart) > 20000) { fail("stm_version"); return; }
        if ((uint32_t)(now - verifyStart) > 90000) { fail("stm_no_answer"); return; }
        // Si el BOOT se perdio, el cargador sigue esperando: se repite (la aplicacion ignora esta trama).
        if ((uint32_t)(now - verifyStart) > 15000 && !bootResent) { bootResent = 1; sendFrame(TQTBL_CMD_BOOT, nullptr, 0); }
        if ((uint32_t)(now - verifyStart) > 3000 && (uint32_t)(now - lastAsk) > 2000) { lastAsk = now; Serial2.print("TQT_FWVER?\r\n"); }
        return;
    }
    // Reanudar una grabacion interrumpida (corte, SOS, reinicio, error a medias): la imagen firmada sigue en la particion.
    // Nunca mientras se descarga otra imagen del STM32 (hold).
    if (hold) { blankSeen = false; pendingAt = 0; return; }
    if (phase == STM_IDLE && !resumeArmed) { resumeArmed = true; pendingAt = now; }
    if ((phase == STM_IDLE || phase == STM_FAILED) && blankSeen && !pendingAt && retries < 5) { ++retries; pendingAt = now - 5001; }
    blankSeen = false;
    if ((phase == STM_IDLE || phase == STM_FAILED) && pendingAt && (uint32_t)(now - pendingAt) > 5000) {
        pendingAt = 0;
        if (tqtStmPending()) resumePending();
    }
    if (phase == STM_IDLE && !tqtStmFw().length() && (uint32_t)(now - lastAsk) > 15000 && now > 8000) { lastAsk = now; Serial2.print("TQT_FWVER?\r\n"); }
}
