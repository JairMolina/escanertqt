"""v1.4.135: base genérica de la R1 (ESP32 + STM32) para grabar en serie, sin identificar cada tarjeta.

Genera, para un HW de la R1 (por omisión 3.0):
- ESP32: la plantilla 5.x del catálogo (`firmware/esp32_r1/TQT_R1_ESP_V5_0.merged.bin`) en modo genérico
  (perfil esquema 3, nombre TQT-R1-V30-XXXX, sin clave). La web le asigna nombre y clave por Bluetooth (alta).
- STM32: cargador V1.1 + aplicación 4.9 multi-HW + registro + identidad de relleno válida
  (TQT_R1_V30_0000, R2 0000, MAC 02:00:00:00:00:00). La OTA 5.x desde la web escribe la identidad real.

Uso:  python tools/r1_base_generica.py [--hw 3.0] [--salida firmware/r1_base_generica]
No abre puertos ni graba hardware.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services import esp32_firmware as ef, tqt_hex as hx  # noqa: E402

ESP32_TEMPLATE = ROOT/'firmware/esp32_r1/TQT_R1_ESP_V5_0.merged.bin'
STM32_APP = ROOT/'firmware/stm32_r1/r1_multihw_fw49.hex'
BOOTLOADER = ROOT/'firmware/stm32_r1/tqt_bootloader_v1.1.bin'
RELLENO = dict(id_r='0000', mac_r='02:00:00:00:00:00')   # MAC administrada localmente: nunca es una R2 real


def sha(data):
    return hashlib.sha256(data).hexdigest()


def comprobar(path):
    meta = json.loads(path.with_name(path.name+'.json').read_text(encoding='utf-8'))
    esperado = meta.get('hex_sha256') or meta.get('sha256')
    if sha(path.read_bytes()) != esperado:
        raise SystemExit(f'{path.name} no coincide con su registro SHA-256.')
    return meta


def esp32(hw):
    plantilla = ef.normalize(ESP32_TEMPLATE.read_bytes(), ESP32_TEMPLATE.name, 'R1')[1]
    imagen, meta = ef.r1_generic(plantilla, hw)
    return imagen, meta


def stm32(hw):
    comprobar(STM32_APP); comprobar(BOOTLOADER)
    mem, _ = hx.leer_hex(STM32_APP)
    perfil = hx.leer_perfil(mem)
    if perfil['profile'] != 3 or perfil['fw'] != '4.9':
        raise SystemExit('Se esperaba la aplicación 4.9 multi-HW (TQTFWM3).')
    hw_real = hx.hw_de_lista(perfil, hw.replace('.', ''))
    if not hw_real:
        raise SystemExit(f'La 4.9 no admite el HW {hw}.')
    identidad = dict(nombre='TQT_R1_V'+hw_real.replace('.', '')+'_0000', hw=hw_real, fw=perfil['fw'], **RELLENO)
    raw = hx.identidad_bytes(**identidad)
    hx.comprobar_perfil(identidad, perfil)
    mem.update({hx.IDENTITY_BEGIN+i: b for i, b in enumerate(raw)})
    mem = hx.componer_base(mem, BOOTLOADER.read_bytes())
    return hx.emitir_hex(mem, []), mem, identidad, perfil


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--hw', default='3.0')
    ap.add_argument('--salida', type=Path, default=ROOT/'firmware/r1_base_generica')
    a = ap.parse_args()
    hwk = a.hw.replace('.', '')
    a.salida.mkdir(parents=True, exist_ok=True)

    img, meta = esp32(a.hw)
    esp_name = f'TQT_R1_ESP32_BASE_GENERICA_HW{hwk}.bin'
    (a.salida/esp_name).write_bytes(img)

    texto, mem, identidad, perfil = stm32(a.hw)
    stm_name = f'TQT_R1_STM32_BASE_4.9_GENERICA_HW{hwk}.hex'
    (a.salida/stm_name).write_bytes(texto.encode('ascii'))

    manifiesto = dict(
        version='1.4.135', hw=a.hw,
        esp32=dict(archivo=esp_name, sha256=sha(img), bytes=len(img), fw=meta['fw'], nombre=meta['nombre'],
                   app_sha256=ef.r1_generic_app_sha256(img), plantilla_sha256=sha(ESP32_TEMPLATE.read_bytes())),
        stm32=dict(archivo=stm_name, sha256=sha(texto.encode('ascii')), fw=perfil['fw'], hw_list=perfil['hw_list'],
                   identidad=identidad, bytes=len(mem), app=STM32_APP.name, cargador=BOOTLOADER.name))
    (a.salida/f'MANIFIESTO_HW{hwk}.json').write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(manifiesto, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
