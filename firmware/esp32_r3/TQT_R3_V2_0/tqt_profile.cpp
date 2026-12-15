#include "tqt_profile.h"
// Imagen base: sin numero de unidad ni clave. El alta con ticket firmado asigna
// TQT-R3-V40-NNNN y su clave en NVS.
const volatile TqtProfile tqtProfileStorage __attribute__((used)) = {
    "TQT_R3_CFG_V1", 3, "4.0", "2.0", "TQT-R3-V40-XXXX", "ESP32-WROOM-32E-N4", 3, {0}
};
static TqtProfile loadProfile() {
    TqtProfile value;
    const volatile uint8_t *src = reinterpret_cast<const volatile uint8_t *>(&tqtProfileStorage);
    uint8_t *dst = reinterpret_cast<uint8_t *>(&value);
    for (unsigned i=0;i<sizeof(value);++i) dst[i]=src[i];
    return value;
}
TqtProfile tqtProfile=loadProfile();
