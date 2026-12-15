"""Verificación de catálogo y grabación local; nunca consulta la web ni su DB."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from firmware.r1_base_generica import programar_stm32 as stm
from station.base_programmer import setup_support


class Cancelled(Exception): pass


def catalog(root):
    root=Path(root).resolve()
    data=json.loads((root/'catalog.json').read_text(encoding='utf-8'))
    if data.get('schema')!=1 or not data.get('items'): raise ValueError('Catálogo inválido.')
    ids=set()
    for item in data['items']:
        if item['card'] not in ('R1','R2','R3') or item['chip'] not in ('ESP32','STM32') or item['hw'] not in ('2.0','3.0','4.0'):
            raise ValueError('Variante desconocida.')
        if item['id'] in ids: raise ValueError('Base duplicada.')
        ids.add(item['id']); image(root,item)
    return data


def image(root,item):
    root=Path(root).resolve(); path=(root/item['filename']).resolve()
    if path.parent!=root: raise ValueError('Ruta de base fuera del catálogo.')
    raw=path.read_bytes()
    if len(raw)!=item['bytes'] or hashlib.sha256(raw).hexdigest()!=item['sha256']:
        raise ValueError('La base no coincide con su SHA-256; no se grabó nada.')
    return path


def download_banner(text):
    return bool(re.search(r'(?m)^(?:boot:0x3\b|rst:[^\r\n]*\bboot:0x3\b)',text) and
                re.search(r'(?m)^waiting for download\r?$',text))


def wait_download(port,stop,log):
    import serial
    device=serial.Serial(port=None,baudrate=115200,timeout=.25)
    device.dtr=False; device.rts=False; device.port=port
    try:
        device.open(); device.reset_input_buffer()
        log('Esperando NUEVO BOOT + RESET en '+port+'…')
        text=''
        while not stop.is_set():
            text=(text+device.read(1024).decode('ascii',errors='replace'))[-8192:]
            if download_banner(text): return
        raise Cancelled()
    finally: device.close()


def worker_command(log_path,args):
    entry=[] if getattr(sys,'frozen',False) else [str(Path(__file__).with_name('app.py'))]
    return [sys.executable,*entry,'--esp-worker',str(log_path),*args]


def esptool(port,path,log_dir,read_mac=False):
    if not re.fullmatch(r'COM[1-9]\d*',port): raise ValueError('Elige un puerto COM válido.')
    target=Path(log_dir)/('esp-mac.log' if read_mac else 'esp-flash.log')
    # Separate workers reconnect at ROM baud. A read-only MAC probe must not
    # leave the ROM at 460800 before the flash worker synchronizes at 115200.
    baud='115200' if read_mac else '460800'
    args=['--chip','esp32','--port',port,'--baud',baud,'--before','no-reset','--after','no-reset']
    args+=['--no-stub','read-mac'] if read_mac else ['write-flash','--erase-all','0x0',str(path)]
    try:
        result=subprocess.run(worker_command(target,args),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,timeout=30 if read_mac else 240,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('ESP32 excedió el tiempo máximo. Revisa alimentación y BOOT; el resultado no está verificado.') from exc
    trace=target.read_text(encoding='utf-8',errors='replace') if target.exists() else ''
    if result.returncode: raise RuntimeError('ESP32 no verificado:\n'+trace[-3000:])
    if read_mac:
        found=re.search(r'MAC:\s*((?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})',trace)
        if not found: raise RuntimeError('No se pudo identificar la MAC antes de grabar.')
        return found[1].upper()
    return trace


def run(root,item,port,series,stop,log,log_dir):
    path=image(root,item); done=set(); previous=None
    with tempfile.TemporaryDirectory(prefix='tqt_bases_') as tmp:
        directory=Path(tmp)
        if item['chip']=='STM32':
            exe=setup_support.find_jlink()
            if not exe:raise ValueError('Falta J-Link. Pulsa Preparar laptop para instalarlo y vuelve a iniciar.')
            exe=str(exe);mem=stm.leer_hex(path.read_text(encoding='ascii'))
            if not mem or min(mem)<stm.FLASH_BEGIN or max(mem)>=stm.FLASH_BEGIN+0x80000: raise ValueError('HEX fuera del STM32.')
            stm.SPEED=1000
            log('J-Link: '+exe+' · conecta UNA '+item['card']+' alimentada.')
        count=0
        while not stop.is_set():
            image(root,item)  # verificar nuevamente justo antes de cada tarjeta
            if item['chip']=='ESP32':
                wait_download(port,stop,log)
                uid=esptool(port,path,log_dir,read_mac=True)
            else:
                uid=stm.leer_uid(exe,directory)
                if not uid or uid==previous:
                    if not uid and previous: log('Desconectada. Conecta la siguiente tarjeta.')
                    previous=uid; stop.wait(1); continue
                previous=uid
            if uid in done:
                log('Ya verificada en esta sesión: '+uid+'. Conecta otra tarjeta.'); continue
            if stop.is_set(): raise Cancelled()
            log('Grabando FW base · '+item['card']+' HW '+item['hw']+' · '+item['chip']+' · '+uid)
            if item['chip']=='ESP32':
                trace=esptool(port,path,log_dir); log(trace[-1400:])
            else:
                stm.grabar(exe,directory,path.name,mem,source_root=path.parent)
            done.add(uid); count+=1
            log('✓ BASE GRABADA Y VERIFICADA · '+uid+' · '+str(count)+' en esta sesión.')
            log(item['next_step'])
            if not series: return count
            log('Cambia de tarjeta. ESP32: soltar BOOT y reiniciar; la siguiente requiere un nuevo BOOT + RESET.')
    return count
