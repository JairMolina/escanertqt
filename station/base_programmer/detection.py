"""Consulta INFO de solo diagnóstico; nunca deduce PCB/HW desde el chip USB."""
import json
import re
import time


def port_choice(ports):
    usb=[p.device for p in ports if p.vid is not None]
    return usb[0] if len(usb)==1 else (ports[0].device if len(ports)==1 else '')


def identity(text,items):
    for line in reversed(text.splitlines()):
        if not line.startswith('TQT_INFO '):continue
        try:data=json.loads(line[len('TQT_INFO '):])
        except (ValueError,TypeError):continue
        if not isinstance(data,dict):continue
        cards=set()
        for key in ('nombre','perfil'):
            value=data.get(key,'')
            if not isinstance(value,str):continue
            match=re.match(r'^TQT[-_]R([123])[-_]',value)
            if match:cards.add('R'+match[1])
        if len(cards)!=1:continue
        card=next(iter(cards));hw=data.get('hw')
        if any((i['card'],i['hw'],i['chip'])==(card,hw,'ESP32') for i in items):
            return dict(card=card,hw=hw,chip='ESP32')
    return None


def probe(port,items,stop,timeout=3.5):
    import serial
    if not re.fullmatch(r'COM[1-9]\d*',port):raise ValueError('Selecciona un puerto COM.')
    device=serial.Serial(port=None,baudrate=115200,timeout=.1,write_timeout=.5)
    device.dtr=False;device.rts=False;device.port=port
    try:
        device.open();device.reset_input_buffer()
        # INFO is implemented as a diagnostic command by the TQT firmwares.
        # No reset, bootloader, actuation, erase or eFuse command is sent.
        text='';started=time.monotonic();sent=-1
        while not stop.is_set() and time.monotonic()-started<timeout:
            second=int(time.monotonic()-started)
            if second!=sent:device.write(b'INFO\n');sent=second
            text=(text+device.read(2048).decode('utf-8',errors='replace'))[-16384:]
            found=identity(text,items)
            if found:return found
        return None
    finally:device.close()
