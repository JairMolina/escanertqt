"""Salida incremental de procesos y fases de progreso, sin acceso a hardware."""
import codecs
import re
import subprocess
import time


class Lines:
    def __init__(self,emit):
        self.emit=emit;self.decoder=codecs.getincrementaldecoder('utf-8')('replace');self.pending=''

    def feed(self,raw,final=False):
        self.pending+=self.decoder.decode(raw,final=final)
        chunks=re.split(r'\r\n|\r|\n',self.pending)
        self.pending='' if final else chunks.pop()
        for chunk in chunks:
            text=re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]','',chunk).strip()
            if text:self.emit(text)


def run(command,target,timeout,emit):
    # Each operation owns its log. Truncate it before launch to avoid replaying
    # the preceding card's output while the new worker starts.
    target.write_bytes(b'')
    process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    started=time.monotonic();lines=Lines(emit)
    with target.open('rb') as stream:
        while True:
            lines.feed(stream.read())
            if process.poll() is not None:
                lines.feed(stream.read(),final=True);return process.returncode
            if time.monotonic()-started>timeout:
                process.kill();process.wait();lines.feed(stream.read(),final=True)
                raise subprocess.TimeoutExpired(command,timeout)
            time.sleep(.08)


def progress(text):
    if 'BASE GRABADA Y VERIFICADA' in text:return ('Base verificada',100)
    if text.startswith('✗'):return ('No se confirmó la grabación',None)
    if 'Writing at ' in text:
        match=re.search(r'(\d+(?:\.\d+)?)\s*%',text)
        if match:return ('Escribiendo · '+match[1]+' %',min(100,float(match[1])))
    if 'Hash of data verified' in text or 'Verifying' in text:return ('Verificando la escritura',None)
    if 'eras' in text.lower():return ('Borrando flash',None)
    if 'Esperando NUEVO' in text:return ('Esperando BOOT + RESET',None)
    if 'Grabando FW base' in text:return ('Preparando la grabación',None)
    if text.startswith('J-Link: grabando'):return ('STM32 · grabando y comprobando por lectura',None)
    if 'Connecting' in text:return ('Conectando con el ESP32',None)
    return None
