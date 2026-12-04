"""Genera la variante HW 2.0 de un proyecto Arduino de la R2 (sin tocar el original).

Uso: python variante_hw20.py TQT_R2_V4_2            -> TQT_R2_HW20_V4_2
     python variante_hw20.py TQT_R2_BASE_V4_0_GENERIC -> TQT_R2_HW20_BASE_V4_0_GENERIC

Diferencias R2 HW 2.0 frente a 3.0 (esquemáticos EAGLE comparados el 2026-12-04):
- Relevadores: mismos pines y misma lógica (IO14 R_01, IO12 R_02, IO26 R_C, activos en alto).
- LED_BLE está en IO35, que en el ESP32 solo es entrada: el LED de la 2.0 no se puede encender.
  IO32 e IO33 son ADC_01/ADC_02 (entradas con pull-up), por eso no se manejan como salida.
- IO27 (R_S) acciona el relevador K1 de la 2.0 (R1_S/R2_S hacia IN_1/IN_2). El FW original de la 2.0
  lo activaba junto con R_C en cada pulso PPON/POFF; esta variante hace lo mismo.
- Perfil: HW "2.0" y nombre TQT-R2-V20-... (la base genérica anuncia TQT_R2_V20_XXXX).
"""
import re, shutil, sys
from pathlib import Path

here = Path(__file__).resolve().parent
src = here / sys.argv[1]
dst = here / sys.argv[1].replace('TQT_R2_', 'TQT_R2_HW20_', 1)
if dst.exists(): shutil.rmtree(dst)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns('build'))
(dst / (src.name + '.ino')).rename(dst / (dst.name + '.ino'))
ino = dst / (dst.name + '.ino')

def sub(path, old, new, count=None):
    t = path.read_text(encoding='utf-8')
    n = t.count(old)
    assert n and (count is None or n == count), (path.name, old, n)
    path.write_text(t.replace(old, new), encoding='utf-8')

# perfil: HW y nombre plantilla
prof = dst / 'tqt_profile.cpp'
t = prof.read_text(encoding='utf-8')
t2 = re.sub(r'"TQT_R2_CFG_V1", (\d+), "3\.0"', r'"TQT_R2_CFG_V1", \1, "2.0"', t)
t2 = t2.replace('TQT-R2-V30-', 'TQT-R2-V20-').replace('TQT_R2_V30_', 'TQT_R2_V20_')
assert t2 != t and '"2.0"' in t2; prof.write_text(t2, encoding='utf-8')

# LED: sin salida en HW 2.0
sub(ino, 'const uint8_t LED_BLE_PIN      = 32;  // LED_BLE -> R29 -> Q9 -> LED',
    '// HW 2.0: LED_BLE esta en IO35 (solo entrada en el ESP32) y IO32/IO33 son las entradas ADC_01/ADC_02.\n'
    '// El LED de la 2.0 no se puede encender; no se maneja ningun pin como LED.\n'
    'static inline void ledBleInit() {}\nstatic inline void ledBleWrite(uint8_t) {}', 1)
sub(ino, 'pinMode(LED_BLE_PIN, OUTPUT);', 'ledBleInit();', 1)
sub(ino, 'digitalWrite(LED_BLE_PIN, ', 'ledBleWrite(')
t = ino.read_text(encoding='utf-8'); assert 'LED_BLE_PIN' not in t, 'quedo un uso de LED_BLE_PIN'

# IO27 (R_S) acompaña a R_C en cada pulso, como el FW original de la HW 2.0
sub(ino, 'const uint8_t RELAY_RS_PIN     = 27;  // R_S; no aparece conectado en el diagrama de relés mostrado',
    'const uint8_t RELAY_RS_PIN     = 27;  // HW 2.0: R_S -> Q2/Q3 -> rele K1 (R1_S/R2_S hacia IN_1/IN_2)', 1)
t = ino.read_text(encoding='utf-8')
n = t.count('        digitalWrite(RELAY_COMMON_PIN, HIGH);\n')
assert n == 2, n
t = t.replace('        digitalWrite(RELAY_COMMON_PIN, HIGH);\n',
              '        digitalWrite(RELAY_COMMON_PIN, HIGH);\n        digitalWrite(RELAY_RS_PIN, HIGH);   // HW 2.0: K1 junto con R_C\n')
t = t.replace('R_02=0, R_S=0"', 'R_02=0, R_S=1"').replace('R_02=1, R_S=0"', 'R_02=1, R_S=1"')
ino.write_text(t, encoding='utf-8')
(dst / 'LEEME_HW20.md').write_text('# ' + dst.name + '\n\n' + __doc__.split('\n', 2)[2], encoding='utf-8')
print('ok', dst)
