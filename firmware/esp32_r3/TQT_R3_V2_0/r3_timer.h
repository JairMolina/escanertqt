#pragma once
#include <stdint.h>
// Logica pura de la R3 (sin Arduino). Equivale al main.c STM32 FW 1.1, con la
// cancelacion a 15 s y activacion adicional por BLE. Se llama cada ~1 ms.
enum R3State { R3_BOOT, R3_STOPPED, R3_RELEASE, R3_READY, R3_VALIDATE, R3_RETRY, R3_ON1, R3_OFF, R3_ON2 };
struct R3Timer {
  static const uint32_t SAMPLE_MS = 10U;
  static const uint32_t START_N = 200U, START_OK = 180U;
  static const uint32_t CANCEL_N = 1500U, CANCEL_OK = 1200U; // 15 s, 80 %
  static const uint32_t BOOT_MS = 10000U, STOP_MS = 1000U, RETRY_MS = 50U;
  static const uint32_t ON1_MS = 3000U, OFF_MS = 3000U, ON2_MS = 180000U;
  R3State st;
  uint32_t t0, next, n, ok;
  bool relay, armed, cancelling, evStart, evStop, evPress;
  void begin(uint32_t now, bool skipBoot) {
    st = skipBoot ? R3_READY : R3_BOOT; t0 = now; next = now; n = 0U; ok = 0U;
    relay = false; armed = false; cancelling = false; evStart = false; evStop = false; evPress = false;
  }
  bool inCycle() { return st == R3_ON1 || st == R3_OFF || st == R3_ON2; }
  bool idle() { return st == R3_READY || st == R3_STOPPED || st == R3_RELEASE || st == R3_BOOT; }
  uint32_t remainingMs(uint32_t now) {
    uint32_t e = now - t0;
    if (st == R3_ON1) return e >= ON1_MS ? ON2_MS + OFF_MS : ON1_MS - e + OFF_MS + ON2_MS;
    if (st == R3_OFF) return e >= OFF_MS ? ON2_MS : OFF_MS - e + ON2_MS;
    if (st == R3_ON2) return e >= ON2_MS ? 0U : ON2_MS - e;
    return 0U;
  }
  void start(uint32_t now) {
    st = R3_ON1; t0 = now; relay = true; armed = false; cancelling = false; evStart = true;
  }
  void stop(uint32_t now) {
    st = R3_STOPPED; t0 = now; relay = false; armed = false; cancelling = false; evStop = true;
  }
  bool bleStart(uint32_t now) {
    if (st != R3_READY && st != R3_VALIDATE && st != R3_RETRY) return false;
    start(now); return true;
  }
  bool bleCancel(uint32_t now) {
    if (!inCycle()) return false;
    stop(now); return true;
  }
  // Muestra cada 10 ms. Tras una pausa larga (borrado de flash) no inventa muestras.
  bool due(uint32_t now) {
    if ((uint32_t)(now - next) >= 0x80000000U) return false;
    next = (uint32_t)(now - next) > 50U ? now + SAMPLE_MS : next + SAMPLE_MS;
    return true;
  }
  void tick(uint32_t now, bool pressed) {
    uint32_t e = now - t0;
    if (st == R3_BOOT) { if (e >= BOOT_MS) st = R3_READY; }
    else if (st == R3_STOPPED) { if (e >= STOP_MS) st = R3_RELEASE; }
    else if (st == R3_RELEASE) { if (!pressed) st = R3_READY; }
    else if (st == R3_RETRY) { if (e >= RETRY_MS) st = R3_READY; }
    else if (st == R3_ON1) { if (e >= ON1_MS) { relay = false; st = R3_OFF; t0 = now; } }
    else if (st == R3_OFF) { if (e >= OFF_MS) { relay = true; st = R3_ON2; t0 = now; } }
    else if (st == R3_ON2) { if (e >= ON2_MS) { stop(now); return; } }
    if (st == R3_READY && pressed) { st = R3_VALIDATE; n = 0U; ok = 0U; next = now; evPress = true; }
    if (st == R3_VALIDATE && due(now)) {
      if (n >= START_N) {
        if (ok >= START_OK) start(now);
        else { st = R3_RETRY; t0 = now; }
        return;
      }
      n = n + 1U; if (pressed) ok = ok + 1U;
    }
    if (!inCycle()) return;
    if (!armed) { if (!pressed) armed = true; return; }
    if (!cancelling && pressed) { cancelling = true; n = 0U; ok = 0U; next = now + SAMPLE_MS; evPress = true; return; }
    if (cancelling && due(now)) {
      n = n + 1U; if (pressed) ok = ok + 1U;
      if (n >= CANCEL_N) {
        cancelling = false;
        if (ok >= CANCEL_OK && pressed) stop(now);
      }
    }
  }
};
