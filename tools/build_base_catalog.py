"""Genera exclusivamente bases sin credenciales desde originales comprobados."""
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import r1_base_generica as r1
from app.services import esp32_firmware as ef


def build(destination):
    destination=Path(destination); destination.mkdir(parents=True,exist_ok=True)
    items=[]
    def add(card,hw,chip,raw,version,**details):
        identifier=f'{card}-HW{hw.replace(".","")}-{chip}'
        filename=identifier+('.bin' if chip=='ESP32' else '.hex')
        (destination/filename).write_bytes(raw)
        items.append(dict(id=identifier,card=card,hw=hw,chip=chip,label='FW base',internal_fw=version,
                          filename=filename,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),**details))
    for hw in ('2.0','3.0','4.0'):
        raw,meta=r1.esp32(hw)
        add('R1',hw,'ESP32',raw,meta['fw'],next_step='Alta del ESP32 y actualización STM32 por Bluetooth en la web.')
        text,_,identity,_=r1.stm32(hw)
        add('R1',hw,'STM32',text.encode('ascii'),identity['fw'],next_step='Completar también la base ESP32; después dar de alta en la web.')
    for hw,filename in [('2.0','TQT_R2_HW20_BASE_V4_0_GENERIC.merged.bin'),('3.0','TQT_R2_BASE_V4_0_GENERIC.merged.bin')]:
        raw=(ROOT/'firmware/esp32_r2'/filename).read_bytes()
        meta,_,_=ef.inspect(raw,'R2')
        if not meta.get('bootstrap') or meta['hw']!=hw or meta['key_id']: raise ValueError('Base R2 incompatible.')
        add('R2',hw,'ESP32',raw,meta['fw'],next_step='Alta y actualización por Bluetooth en la web.')
    for hw,name,version in [('2.0','r3_fw11.hex','1.1'),('3.0','r3_fw10.hex','1.0')]:
        path=ROOT/'firmware/stm32_r3'/name; r1.comprobar(path)
        add('R3',hw,'STM32',path.read_bytes(),version,next_step='Esta R3 no tiene OTA; las actualizaciones posteriores usan J-Link desde la web.')
    path=ROOT/'firmware/esp32_r3/BASE_GENERAL_R3_FW_2_0.bin'
    origin=json.loads((path.parent/'ORIGEN.json').read_text(encoding='utf-8'))
    raw=path.read_bytes(); meta,_,_=ef.inspect(raw,'R3')
    if hashlib.sha256(raw).hexdigest()!=origin['files_sha256'][path.name] or not meta.get('bootstrap') or meta['key_id']:
        raise ValueError('Base R3 distinta del original genérico.')
    add('R3','4.0','ESP32',raw,meta['fw'],next_step='Alta y actualización por Bluetooth en la web. Validación física pendiente.')
    result=dict(schema=1,version='1.0.0',items=items)
    (destination/'catalog.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    target=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'station/base_programmer/bases'
    result=build(target)
    print(f"{len(result['items'])} bases verificadas en {target}")
