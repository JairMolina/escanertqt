"""v1.4.135: STM32 de la R1 (HW 3.0) con la base GENÉRICA 4.9, una tarjeta tras otra, por J-Link.

Conecta UNA R1 al J-Link: el programa la detecta (lee su UID), graba cargador V1.1 + 4.9 + registro + identidad de
relleno (TQT_R1_V30_0000), lee de vuelta las páginas escritas, compara byte a byte y reinicia la tarjeta. Después
espera a que la desconectes y conectes la siguiente. Una tarjeta ya grabada en esta sesión (mismo UID) no se repite.

La configuración guardada en EEPROM no se borra (igual que la grabación por J-Link desde la web).
Luego, en la web: ESP32 genérico -> alta por Bluetooth -> «Actualizar STM32 por Bluetooth» a 5.0 con sus datos reales.

Uso:  python programar_stm32.py            (o doble clic en programar_stm32.cmd)
      python programar_stm32.py --comprobar  (revisa archivos y J-Link, sin conectar a la tarjeta)
Solo usa la biblioteca estándar de Python.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DEVICE, SPEED = 'STM32F103RE', 4000
UID_ADDR, PAGE, FLASH_BEGIN = 0x1FFFF7E8, 0x800, 0x08000000


def leer_hex(texto):
    mem, base = {}, 0
    for n, linea in enumerate(texto.splitlines(), 1):
        linea = linea.strip()
        if not linea:
            continue
        if not linea.startswith(':'):
            raise ValueError(f'HEX: línea {n} inválida')
        raw = bytes.fromhex(linea[1:])
        if sum(raw) & 0xFF or len(raw) != raw[0]+5:
            raise ValueError(f'HEX: suma o largo inválido en la línea {n}')
        size, off, tipo, data = raw[0], int.from_bytes(raw[1:3], 'big'), raw[3], raw[4:-1]
        if tipo == 0:
            for i, b in enumerate(data):
                mem[base+off+i] = b
        elif tipo == 1:
            break
        elif tipo == 4:
            base = int.from_bytes(data, 'big') << 16
        elif tipo == 2:
            base = int.from_bytes(data, 'big') << 4
    return mem


def paginas(mem):
    ps = sorted({(a-FLASH_BEGIN)//PAGE for a in mem})
    rangos = []
    for p in ps:
        if rangos and rangos[-1][1] == p:
            rangos[-1][1] = p+1
        else:
            rangos.append([p, p+1])
    return [(FLASH_BEGIN+a*PAGE, (b-a)*PAGE) for a, b in rangos]


def buscar_jlink():
    """Mismo orden que el agente de la estación: PATH, SEGGER y el J-Link que trae STM32CubeIDE."""
    found = shutil.which('JLink.exe')
    if found:
        return found
    for root in (Path(os.environ.get('ProgramFiles', 'C:/Program Files')),
                 Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)'))):
        files = sorted((root/'SEGGER').glob('JLink*/JLink.exe'), reverse=True)
        if files:
            return str(files[0])
    for root in (Path('C:/ST'), Path(os.environ.get('ProgramFiles', 'C:/Program Files'))/'ST'):
        files = sorted(root.glob('STM32CubeIDE*/STM32CubeIDE/plugins/com.st.stm32cube.ide.mcu.externaltools.jlink*/tools/bin/JLink.exe'), reverse=True)
        if files:
            return str(files[0])
    sys.exit('No se encontró JLink.exe en SEGGER ni en STM32CubeIDE.')


def commander(exe, carpeta, comandos, timeout=90):
    (carpeta/'cmd.jlink').write_text('\n'.join(comandos)+'\n', encoding='ascii')
    args = [exe, '-Device', DEVICE, '-If', 'SWD', '-Speed', str(SPEED), '-AutoConnect', '1',
            '-ExitOnError', '1', '-NoGui', '1', '-CommandFile', 'cmd.jlink']
    p = subprocess.run(args, cwd=carpeta, capture_output=True, text=True, errors='replace', timeout=timeout,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return p.returncode, (p.stdout or '')+(p.stderr or '')


def leer_uid(exe, carpeta):
    uid = carpeta/'uid.bin'
    uid.unlink(missing_ok=True)
    try:
        # Sin detener la CPU: la tarjeta recién grabada sigue corriendo mientras se espera que la desconecten.
        code, _ = commander(exe, carpeta, [f'savebin uid.bin, 0x{UID_ADDR:08X}, 0xC', 'q'], timeout=20)
    except subprocess.TimeoutExpired:
        return None
    data = uid.read_bytes() if uid.exists() else b''
    if code or len(data) != 12 or data in (bytes(12), b'\xff'*12):
        return None
    return data.hex().upper()


def grabar(exe, carpeta, hex_name, mem, source_root=None):
    shutil.copyfile((Path(source_root) if source_root else AQUI)/hex_name, carpeta/'firmware.hex')
    segs = paginas(mem)
    code, traza = commander(exe, carpeta, ['r', 'h', 'loadfile firmware.hex', 'h'] +
                            [f'savebin rb{i}.bin, 0x{a:08X}, 0x{n:X}' for i, (a, n) in enumerate(segs)] + ['q'], timeout=180)
    if code:
        raise RuntimeError('J-Link falló al grabar:\n'+traza[-1500:])
    for i, (a, n) in enumerate(segs):
        parte = carpeta/f'rb{i}.bin'
        data = parte.read_bytes() if parte.exists() else b''
        if len(data) != n:
            raise RuntimeError('Lectura incompleta: no se confirma la grabación.')
        for off, b in enumerate(data):
            esperado = mem.get(a+off)
            if esperado is not None and esperado != b:
                raise RuntimeError(f'La verificación difiere en 0x{a+off:08X}.')
        parte.unlink()
    code, traza = commander(exe, carpeta, ['r', 'g', 'q'], timeout=30)
    if code:
        raise RuntimeError('Grabada y verificada, pero no se pudo reiniciar:\n'+traza[-800:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--manifiesto', default='MANIFIESTO_HW30.json')
    ap.add_argument('--comprobar', action='store_true')
    a = ap.parse_args()
    man = json.loads((AQUI/a.manifiesto).read_text(encoding='utf-8'))['stm32']
    data = (AQUI/man['archivo']).read_bytes()
    if hashlib.sha256(data).hexdigest() != man['sha256']:
        sys.exit('El HEX cambió; no se graba una base distinta a la del manifiesto.')
    mem = leer_hex(data.decode('ascii'))
    exe = buscar_jlink()
    ident = man['identidad']
    print(f"Base genérica STM32 FW {man['fw']} · HW {ident['hw']} · identidad {ident['nombre']} verificada ({len(mem)} bytes).")
    print('J-Link:', exe)
    if a.comprobar:
        print('Comprobación terminada sin conectar a ninguna tarjeta.')
        return
    hechas, ultimo = set(), None
    with tempfile.TemporaryDirectory(prefix='tqt_r1_base_') as tmp:
        carpeta = Path(tmp)
        print('Conecta UNA R1 al J-Link (con alimentación). Ctrl+C para salir.')
        while True:
            uid = leer_uid(exe, carpeta)
            if not uid:
                if ultimo:
                    print('Tarjeta desconectada. Conecta la siguiente R1…')
                ultimo = None
                time.sleep(1)
                continue
            if uid == ultimo:
                time.sleep(1)
                continue
            ultimo = uid
            if uid in hechas:
                print(f'UID {uid}: ya se grabó en esta sesión; desconéctala y conecta otra.')
                continue
            print(f'R1 detectada · UID {uid}. Grabando base 4.9 genérica…')
            t0 = time.time()
            try:
                grabar(exe, carpeta, man['archivo'], mem)
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                print('✗ NO se confirma esta tarjeta:', e)
                print('  Revisa el conector y la alimentación; desconecta y vuelve a conectarla para reintentar.')
                continue
            hechas.add(uid)
            print(f'✓ Grabada, verificada y reiniciada en {time.time()-t0:.1f} s ({len(hechas)} en esta sesión). Desconéctala.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nSesión terminada.')
