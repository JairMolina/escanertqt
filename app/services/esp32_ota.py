"""Per-unit BLE OTA authorization, encrypted transport and verified results.

No unit key is returned by this API. It lives in the private production SQLite
and in the device's personalized serial installation image, never in Git/catalog.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
import struct
import time
import zlib
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from app.database import db, inventario as inv
from app.services import esp32_firmware as fw

INFO_LABEL=b'TQT-OTA-INFO-v1'
DATA_LABEL=b'TQT-OTA-DATA-v1'
STM_LABEL=b'TQT-STM-v1'      # v1.4.123: manifiesto de una imagen del STM32 de la R1 (.tqtstm)
LIFETIME=3600
GRABANDO_S=600       # v1.4.148: una grabación sin resultado deja de considerarse en curso a los 10 min
NOMBRE_S=45          # tras grabar el STM32 la web todavía puede reiniciar la R1 para corregir su nombre Bluetooth


def ensure(c):
    fw.ensure(c)
    c.execute('''CREATE TABLE IF NOT EXISTS esp32_ota_jobs (
        id TEXT PRIMARY KEY, pcb INTEGER NOT NULL, firmware TEXT NOT NULL,
        state TEXT NOT NULL, created REAL NOT NULL, operator TEXT NOT NULL,
        payload TEXT NOT NULL, result TEXT)''')


def fixed(value,size):
    if not isinstance(value,str): raise ValueError('Campo OTA inválido.')
    try: raw=value.encode('ascii')
    except UnicodeError as e: raise ValueError('Campo OTA debe ser ASCII.') from e
    if not 0<len(raw)<size or b'\0' in raw: raise ValueError('Longitud de campo OTA inválida.')
    return raw.ljust(size,b'\0')


def hex_bytes(value,size):
    if not isinstance(value,str) or not re.fullmatch('[a-f0-9]{'+str(size*2)+'}',value):
        raise ValueError('Nonce, hash o prueba OTA inválida.')
    return bytes.fromhex(value)


def version(value):
    if not isinstance(value,str) or len(value)>15 or not re.fullmatch(r'\d+(?:\.\d+)+',value):
        raise ValueError('Versión OTA inválida.')
    return tuple(int(v) for v in value.split('.'))


def mac(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}',value):
        raise ValueError('MAC OTA inválida.')
    return bytes.fromhex(value.replace(':',''))


def verify_info(info,key,pcb,allow_missing_mac=False):
    r1=pcb['tipo']=='R1'
    unit=pcb['tipo']
    if info.get('ota_protocol')!=1 or info.get('boot_valid') is not True or version(info.get('fw'))<((5,0) if r1 else (4,0)):
        raise ValueError(f'La {unit} debe confirmar su arranque y capacidad OTA; instala una base OTA por serial primero.')
    if info.get('nombre') not in (pcb['nombre'],pcb['nombre'].replace('-','_')) or not isinstance(info.get('hw'),str) or info['hw'].replace('.','')!=pcb['version']:
        raise ValueError(f'El nombre/HW de la {unit} Bluetooth no coincide con el inventario.')
    actual_mac=mac(info.get('mac'))
    if (pcb.get('mac') and actual_mac!=mac(pcb['mac'])) or (not pcb.get('mac') and not allow_missing_mac):
        raise ValueError(f'La MAC Bluetooth no coincide con la {unit} elegida.')
    if info.get('key_id')!=hashlib.sha256(key).hexdigest()[:16]:
        raise ValueError(f'Credencial OTA distinta; reinstala el ESP32 de esta {unit} por serial desde la web.')
    partition=info.get('partition')
    if type(partition) is not int or partition not in (fw.R1_OTA_PARTITIONS if r1 else (0x10000,0x150000)):
        raise ValueError('Partición OTA de origen incompatible.')
    payload=(INFO_LABEL+hex_bytes(info.get('nonce'),16)+hex_bytes(info.get('app_sha256'),32)+
             fixed(info['nombre'],24)+fixed(info['hw'],8)+fixed(info['fw'],16)+mac(info['mac'])+
             b'\x01'+struct.pack('<I',partition))
    proof=hmac.new(key,payload,hashlib.sha256).digest()
    if not hmac.compare_digest(proof,hex_bytes(info.get('proof'),32)):
        raise ValueError('La placa no presentó una prueba OTA auténtica.')


def r1_confirmada(c,pcb):
    """v1.4.148: ¿la R1 demostró tener su clave? La clave se guarda ANTES de grabar por serial, así que tenerla no
    prueba nada: hace falta una instalación, un alta o una OTA que la placa haya confirmado."""
    if c.execute("SELECT 1 FROM esp32_ota_jobs WHERE pcb=? AND state='verified'",(pcb['id'],)).fetchone(): return True
    return pcb['nombre'].replace('_','-') in fw.r1_esp32(c,[(pcb['nombre'].replace('_','-'),pcb['version'])])[0]


def grabando(c,tarjeta_id,con_nombre=False):
    """v1.4.148: nombre de la R1/R2 de la tarjeta que se está grabando por Bluetooth, o None.

    con_nombre: incluye los segundos posteriores en que la web corrige el nombre de la R1 (las campañas esperan)."""
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='esp32_ota_jobs'").fetchone(): return None
    now=time.time()
    for r in c.execute("SELECT j.state,j.created,j.result,p.nombre FROM esp32_ota_jobs j JOIN pcb_inventario p ON p.id=j.pcb "
                       "JOIN tarjetas_produccion t ON p.id IN (t.pcb_r1_id,t.pcb_r2_id) "
                       "WHERE t.id=? AND j.created>? AND j.state IN ('prepared','verified')",(tarjeta_id,now-LIFETIME)):
        if r['state']=='prepared':
            if now-r['created']<GRABANDO_S: return r['nombre']
        elif con_nombre and now-(json.loads(r['result'] or '{}').get('verified_at') or 0)<NOMBRE_S: return r['nombre']
    return None


def exigir_sin_grabar(c,tarjeta_id):
    nombre=grabando(c,tarjeta_id)
    if nombre: raise ValueError(f'La {nombre} se está grabando por Bluetooth. Espera a que termine; si se quedó pendiente, '
                                'compruébala o descártala en Programación (se libera sola a los 10 minutos).')


def capability(pcb_id):
    with db.transaction() as c:
        ensure(c)
        pcb=inv.get_pcb(pcb_id,conn=c)
        if pcb and pcb['tipo']=='R1':   # v1.4.123: la R1 recibe su clave al instalar el ESP32 5.x por serial desde la web
            key=c.execute('SELECT 1 FROM esp32_unit_keys WHERE pcb=?',(pcb_id,)).fetchone()
            # v1.4.135: sin clave también puede tener la base genérica (grabada en serie): se da de alta por Bluetooth
            # v1.4.148: con clave pero sin confirmar (serial a medias) sigue pudiendo darse de alta; no cuenta como lista
            lista=bool(key) and r1_confirmada(c,pcb)
            return dict(eligible=lista,current_fw=pcb.get('firmware') or '',requires_serial=not lista,requires_probe=lista,
                        reason='probe' if lista else 'r1_unconfirmed' if key else 'r1_serial',needs_enrollment=not lista,
                        hw=pcb['version'],generic_base_id=None,stm_ota=lista)
        if not pcb or pcb['tipo']!='R2': raise ValueError('Elige una R1 o una R2.')
        key=c.execute('SELECT 1 FROM esp32_unit_keys WHERE pcb=?',(pcb_id,)).fetchone()
        generic=fw.generic_base(c,pcb['version'])   # v1.4.118: base genérica del HW de la placa (2.0, 3.0, ...)
    current=pcb.get('firmware') or ''
    # Inventory is not a live device probe: clearing FW/MAC must not disable an already provisioned R2.
    # Original 4.0 without OTA is distinguished by its real GATT/INFO response before any write.
    known_old=bool(current and re.fullmatch(r'\d+(?:\.\d+)+',current) and version(current)<(4,0))
    eligible=not known_old
    return dict(eligible=eligible,current_fw=current,requires_serial=not eligible,requires_probe=eligible,
                reason='legacy' if known_old else 'enrollment' if not key else 'probe',needs_enrollment=not bool(key),
                hw=pcb['version'],generic_base_id=generic)


def prepare(pcb_id,firmware_id,info,operator):
    with db.transaction() as c:
        ensure(c)
        pcb=inv.get_pcb(pcb_id,conn=c)
        keyrow=c.execute('SELECT secret FROM esp32_unit_keys WHERE pcb=?',(pcb_id,)).fetchone()
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='r2_programming_attempts'").fetchone():
            if c.execute("SELECT 1 FROM r2_programming_attempts WHERE pcb=? AND state IN ('flashing','queued','running') AND created>?",(pcb_id,time.time()-600)).fetchone():
                raise ValueError('La R2 está programándose o verificándose en la estación.')
        if not pcb or pcb['tipo'] not in ('R1','R2') or not keyrow:
            raise ValueError('Primero instala el ESP32 '+('5.0 de la R1' if pcb and pcb['tipo']=='R1' else 'R2 V4.1')+' por serial desde esta web.')
        r1=pcb['tipo']=='R1'
        key=bytes(keyrow['secret']);verify_info(info,key,pcb,allow_missing_mac=True)
        if c.execute('SELECT 1 FROM pcb_inventario WHERE UPPER(mac)=? AND id!=?',(info['mac'].upper(),pcb_id)).fetchone():
            raise ValueError('La MAC Bluetooth ya pertenece a otra PCB; no se inició la actualización.')
        row=next((r for r in fw.rows(c,pcb['version'],pcb['tipo']) if r['id']==firmware_id),None)
        if not row: raise ValueError('Firmware elegido incompatible o inexistente.')
        raw=bytes(row['image'])
        if hashlib.sha256(raw).hexdigest()!=row['sha256']: raise ValueError('El firmware guardado no coincide con su hash.')
        meta,_,layout=fw.inspect(raw,pcb['tipo'])
        if meta['ota_protocol']!=1: raise ValueError('Ese firmware no admite OTA; usa serial para instalarlo.')
        exact=bool(meta.get('exact_name'))
        migration=not r1 and exact and info['nombre']!=pcb['nombre'] and info.get('name_format')!=2
        target_name=(info['nombre'] if migration else pcb['nombre']) if exact else pcb['nombre'].replace('-','_')
        image,meta=fw.personalize(raw,target_name,key,pcb['tipo'],fw.r1_hw(pcb['version']) if r1 else None)
        application=image[layout['start']:layout['end']]
        nonce=hex_bytes(info['nonce'],16)
        manifest=(nonce+hashlib.sha256(application).digest()+struct.pack('<I',len(application))+
                  fixed(meta['nombre'],24)+fixed(meta['hw'],8)+fixed(meta['fw'],16)+mac(info['mac']))
        assert len(manifest)==106
        manifest+=hmac.new(key,manifest,hashlib.sha256).digest()
        session_key=hmac.new(key,DATA_LABEL+nonce,hashlib.sha256).digest()
        cipher=Cipher(algorithms.AES(session_key),modes.CTR(nonce)).encryptor()
        encrypted=cipher.update(application)+cipher.finalize()
        now=time.time()
        # A nonce is used once. Cancellation causes the device to generate a new one.
        previous=c.execute('SELECT payload FROM esp32_ota_jobs WHERE pcb=? AND created>?',(pcb_id,now-LIFETIME)).fetchall()
        if any(json.loads(r['payload'])['nonce']==info['nonce'] for r in previous):
            raise ValueError('Esta sesión OTA ya fue usada; desconecta y vuelve a conectar Bluetooth.')
        identifier=secrets.token_hex(12)
        payload=dict(pcb_id=pcb_id,firmware_id=firmware_id,nombre=meta['nombre'],hw=meta['hw'],fw=meta['fw'],
                     mac=info['mac'].upper(),nonce=info['nonce'],source_partition=info['partition'],
                     chunk_bytes=info.get('chunk',16),migration_required=migration,
                     app_sha256=application[-32:].hex(),transfer_sha256=hashlib.sha256(application).hexdigest(),bytes=len(application))
        c.execute('INSERT INTO esp32_ota_jobs VALUES(?,?,?,?,?,?,?,NULL)',
                  (identifier,pcb_id,firmware_id,'prepared',now,operator,json.dumps(payload)))
        db.log_evento('ESP32_OTA_PREPARADA',None,None,f'{meta["nombre"]}; FW {meta["fw"]}; job={identifier}',operator,conn=c)
        return dict(payload,job_id=identifier,manifest=base64.b64encode(manifest).decode('ascii'),
                    encrypted_image=base64.b64encode(encrypted).decode('ascii'))


def finish(identifier,info,operator):
    with db.transaction() as c:
        ensure(c)
        row=c.execute('SELECT * FROM esp32_ota_jobs WHERE id=?',(identifier,)).fetchone()
        if not row or row['operator']!=operator: raise ValueError('Trabajo OTA no encontrado para este operador.')
        if row['state']=='verified': return json.loads(row['result'])
        if row['state']!='prepared' or time.time()-row['created']>LIFETIME: raise ValueError('Trabajo OTA cancelado o vencido.')
        payload=json.loads(row['payload'])
        if payload.get('target')=='stm32': raise ValueError('Ese trabajo es del STM32; se verifica con su propio resultado.')
        pcb=inv.get_pcb(row['pcb'],conn=c)
        key=c.execute('SELECT secret FROM esp32_unit_keys WHERE pcb=?',(row['pcb'],)).fetchone()
        if not pcb or not key: raise ValueError('Identidad OTA ya no disponible.')
        verify_info(info,bytes(key['secret']),pcb,allow_missing_mac=True)
        if mac(info['mac'])!=mac(payload['mac']): raise ValueError('La MAC cambió entre la autorización y el nuevo arranque.')
        if (info['nombre'],info['hw'],info['fw'],info['app_sha256'])!=(payload['nombre'],payload['hw'],payload['fw'],payload['app_sha256']):
            raise ValueError('La placa no arrancó con la imagen y versión elegidas; no se guarda el resultado.')
        if info['partition']==payload['source_partition'] or info['nonce']==payload['nonce']:
            raise ValueError('La R2 no confirmó el arranque en la partición nueva.')
        if payload.get('migration_required'):
            result=dict(verified=False,migration_required=True,fw=payload['fw'])
            c.execute("UPDATE esp32_ota_jobs SET state='verified',result=? WHERE id=?",(json.dumps(result),identifier))
            return result
        if pcb['tipo']=='R1':   # v1.4.123: ESP32 de la R1: solo MAC (pcb.firmware es la versión del STM32)
            updated=inv.guardar_programacion(pcb['id'],payload['mac'],None,operator,conn=c)
            result=dict(verified=True,pcb=updated,fw=payload['fw'],nombre_ble=info['nombre'],app_sha256=payload['app_sha256'],target='esp32')
            c.execute("UPDATE esp32_ota_jobs SET state='verified',result=? WHERE id=?",(json.dumps(result),identifier))
            db.log_evento('ESP32_OTA_VERIFICADA',None,None,f'{payload["nombre"]}; ESP32 R1 FW {payload["fw"]}; job={identifier}; sha={payload["app_sha256"]}',operator,conn=c)
            return result
        updated=inv.guardar_programacion(pcb['id'],payload['mac'],payload['fw'],operator,conn=c)
        from app.services import r2_programming as r2
        r2.record(c,updated,'ble_ota',info)
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='r2_enrollments'").fetchone():
            c.execute("UPDATE r2_enrollments SET state='verified' WHERE pcb=? AND state IN ('prepared','assigned')",(pcb['id'],))
        result=dict(verified=True,pcb=updated,fw=payload['fw'],nombre_ble=info['nombre'],app_sha256=payload['app_sha256'])
        c.execute("UPDATE esp32_ota_jobs SET state='verified',result=? WHERE id=?",(json.dumps(result),identifier))
        db.log_evento('ESP32_OTA_VERIFICADA',None,None,f'{payload["nombre"]}; FW {payload["fw"]}; job={identifier}; sha={payload["app_sha256"]}',operator,conn=c)
        return result


def cancel(identifier,operator,error=''):
    with db.transaction() as c:
        ensure(c)
        row=c.execute('SELECT * FROM esp32_ota_jobs WHERE id=? AND operator=?',(identifier,operator)).fetchone()
        if not row: raise ValueError('Trabajo OTA no encontrado.')
        if row['state']=='prepared':
            c.execute("UPDATE esp32_ota_jobs SET state='cancelled',result=? WHERE id=?",(json.dumps(dict(verified=False,error=error[:1000])),identifier))
            pcb=inv.get_pcb(row['pcb'],conn=c)
            if error and pcb and pcb['tipo']=='R2':
                from app.services import r2_programming as r2
                r2.ensure(c)
                now=time.time()
                c.execute('INSERT INTO r2_programming_attempts VALUES(?,?,?,?,?,?,?,?,?,?,NULL,?)',
                          ('ota-'+identifier,row['pcb'],row['firmware'],'',operator,'ble_ota','error',now,now,row['payload'],error[:1000]))
            elif error and pcb:   # v1.4.123: la R1 deja constancia del fallo en el historial
                target='STM32' if json.loads(row['payload']).get('target')=='stm32' else 'ESP32'
                db.log_evento('OTA_R1_FALLIDA',None,None,f'{pcb["nombre"]}; {target}; job={identifier}; {error[:300]}',operator,conn=c)
    return dict(cancelled=row['state']!='verified')


# ---------------------------------------------------------------- v1.4.123: OTA del STM32 de la R1 por el ESP32
def stm_container(app,ident,fw_version,hw_list):
    """Imagen .tqtstm versión 2 (igual que laptop/r1_ota.py): cabecera TQTSTM2 + aplicación + identidad."""
    lst=','.join(hw_list)
    if len(lst)>23: raise ValueError('Lista de HW demasiado larga.')
    head=(b'TQTSTM2\0'+struct.pack('<III',64,len(app),zlib.crc32(app))+fw_version.encode('ascii').ljust(16,b'\0')+
          lst.encode('ascii').ljust(24,b'\0')+bytes(4))
    assert len(head)==64
    return head+app+ident


def stm_image(c,pcb_id,firmware_id):
    """Aplicación TQTFWM3 del catálogo + identidad de la placa (la misma que usa la grabación J-Link)."""
    from app.services import stm32_firmware as catalogue, stm32_programming as prog, tqt_hex as hx
    p=inv.get_pcb(pcb_id,conn=c)
    meta,_=catalogue.selected(c,'R1',p['version'],firmware_id)
    preview,_=prog.preview(pcb_id,conn=c,firmware_id=meta['id'])
    profile=preview['profile']
    if profile.get('profile')!=3 or profile.get('app_begin')!=hx.APP3_BEGIN:
        raise ValueError('Ese firmware STM32 no es de la línea con cargador (4.9/5.x); no se actualiza por Bluetooth.')
    mem,_=catalogue.parse(_stored(c,meta['id']))
    app=hx.aplicacion3({a:b for a,b in mem.items() if a<hx.RECORD_BEGIN})
    ident=hx.identidad_bytes(**preview['identity'])
    return meta,preview,stm_container(app,ident,profile['fw'],profile['hw_list'])


def _stored(c,identifier):
    r=c.execute('SELECT image FROM stm32_firmwares WHERE id=?',(identifier,)).fetchone()
    return r['image']


def prepare_stm(pcb_id,firmware_id,info,operator):
    with db.transaction() as c:
        ensure(c)
        pcb=inv.get_pcb(pcb_id,conn=c)
        if not pcb or pcb['tipo']!='R1': raise ValueError('La OTA del STM32 es solo para la R1.')
        keyrow=c.execute('SELECT secret FROM esp32_unit_keys WHERE pcb=?',(pcb_id,)).fetchone()
        if not keyrow: raise ValueError('Primero instala el ESP32 5.0 de esta R1 por serial desde la web (le asigna su clave OTA).')
        key=bytes(keyrow['secret']);verify_info(info,key,pcb,allow_missing_mac=True)
        if info.get('stm_ota')!=1: raise ValueError('El ESP32 de esta R1 no admite la OTA del STM32.')
        if info.get('stm_pending') is True: raise ValueError('El ESP32 tiene una imagen del STM32 pendiente de terminar; espera a que la reintente.')
        if c.execute('SELECT 1 FROM pcb_inventario WHERE UPPER(mac)=? AND id!=?',(info['mac'].upper(),pcb_id)).fetchone():
            raise ValueError('La MAC Bluetooth ya pertenece a otra PCB; no se inició la actualización.')
        meta,preview,image=stm_image(c,pcb_id,firmware_id)
        if preview['identity']['hw']!=info['hw']: raise ValueError('El HW del ESP32 no coincide con el de la identidad del STM32.')
        nonce=hex_bytes(info['nonce'],16)
        manifest=(nonce+hashlib.sha256(image).digest()+struct.pack('<I',len(image))+fixed(info['nombre'],24)+
                  fixed(info['hw'],8)+fixed(preview['profile']['fw'],16)+mac(info['mac']))
        assert len(manifest)==106
        manifest+=hmac.new(key,STM_LABEL+manifest,hashlib.sha256).digest()
        session_key=hmac.new(key,DATA_LABEL+nonce,hashlib.sha256).digest()
        cipher=Cipher(algorithms.AES(session_key),modes.CTR(nonce)).encryptor()
        encrypted=cipher.update(image)+cipher.finalize()
        now=time.time()
        previous=c.execute('SELECT payload FROM esp32_ota_jobs WHERE pcb=? AND created>?',(pcb_id,now-LIFETIME)).fetchall()
        if any(json.loads(r['payload'])['nonce']==info['nonce'] for r in previous):
            raise ValueError('Esta sesión OTA ya fue usada; desconecta y vuelve a conectar Bluetooth.')
        identifier=secrets.token_hex(12)
        payload=dict(target='stm32',pcb_id=pcb_id,firmware_id=meta['id'],nombre=info['nombre'],hw=info['hw'],fw=preview['profile']['fw'],
                     previous_fw=info.get('stm_fw') or '',mac=info['mac'].upper(),nonce=info['nonce'],chunk_bytes=info.get('chunk',16),
                     identity=preview['identity'],transfer_sha256=hashlib.sha256(image).hexdigest(),bytes=len(image),
                     release_status=meta.get('release_status','aprobado'))
        c.execute('INSERT INTO esp32_ota_jobs VALUES(?,?,?,?,?,?,?,NULL)',(identifier,pcb_id,meta['id'],'prepared',now,operator,json.dumps(payload)))
        db.log_evento('STM32_OTA_PREPARADA',None,None,f'{pcb["nombre"]}; FW {payload["fw"]}; job={identifier}',operator,conn=c)
        return dict(payload,job_id=identifier,manifest=base64.b64encode(manifest).decode('ascii'),
                    encrypted_image=base64.b64encode(encrypted).decode('ascii'))


def finish_stm(identifier,info,operator):
    with db.transaction() as c:
        ensure(c)
        row=c.execute('SELECT * FROM esp32_ota_jobs WHERE id=?',(identifier,)).fetchone()
        if not row or row['operator']!=operator: raise ValueError('Trabajo OTA no encontrado para este operador.')
        if row['state']=='verified': return json.loads(row['result'])
        if row['state']!='prepared' or time.time()-row['created']>LIFETIME: raise ValueError('Trabajo OTA cancelado o vencido.')
        payload=json.loads(row['payload'])
        if payload.get('target')!='stm32': raise ValueError('Ese trabajo no es una OTA del STM32.')
        pcb=inv.get_pcb(row['pcb'],conn=c)
        key=c.execute('SELECT secret FROM esp32_unit_keys WHERE pcb=?',(row['pcb'],)).fetchone()
        if not pcb or not key: raise ValueError('Identidad OTA ya no disponible.')
        verify_info(info,bytes(key['secret']),pcb,allow_missing_mac=True)
        if mac(info['mac'])!=mac(payload['mac']): raise ValueError('La MAC cambió durante la actualización.')
        if info['nonce']==payload['nonce']: raise ValueError('La R1 no generó una sesión nueva al terminar; vuelve a leerla.')
        if info.get('stm_pending') is True or info.get('stm_fw')!=payload['fw']:
            raise ValueError('El STM32 no confirmó la versión '+payload['fw']+' (responde «'+str(info.get('stm_fw') or '?')+'»); no se guardó el resultado.')
        updated=inv.guardar_programacion(pcb['id'],payload['mac'],payload['fw'],operator,conn=c)
        result=dict(verified=True,pcb=updated,fw=payload['fw'],previous_fw=payload.get('previous_fw',''),target='stm32',
                    nombre_ble=info['nombre'],transfer_sha256=payload['transfer_sha256'],verified_at=time.time())
        c.execute("UPDATE esp32_ota_jobs SET state='verified',result=? WHERE id=?",(json.dumps(result),identifier))
        db.log_evento('STM32_OTA_VERIFICADA',None,None,f'{pcb["nombre"]}; STM32 FW {payload.get("previous_fw") or "?"} -> {payload["fw"]}; '
                      f'job={identifier}; sha={payload["transfer_sha256"]}',operator,conn=c)
        return result
