"""v1.4.123: OTA de la R1 por Web Bluetooth.

- STM32: la web arma la imagen .tqtstm (TQTSTM2) con la aplicacion 5.0 del catalogo y la identidad de la placa,
  firma el manifiesto con el prefijo TQT-STM-v1 y cifra con AES-CTR; el resultado solo se guarda cuando el ESP32
  confirma la version nueva del STM32 en una sesion nueva.
- ESP32: la plantilla R1 5.0 (perfil TQT_R1_CFG_V1) se personaliza con el nombre, el HW y la clave de la placa.
- Trama S30: el campo AMP (corriente del motor) se agrega despues de MOV.
"""
import _aislamiento as iso
import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
import unittest
import zlib
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from app.database import db, inventario as inv
from app.services import esp32_firmware as fw, esp32_ota as ota, stm32_firmware as sf, tqt_hex as hx
from app.services import test_station as ts

RETIRED50 = 'seed-R1-multihw-fw50'   # v1.4.128: semilla 5.0 S30 retirada
FIX50 = sf.ROOT / 'tests/fixtures/r1_multihw_fw50_s30.hex'   # la misma imagen, ahora solo como dato de prueba
_fw50 = {}


def fw50():
    """Registra el HEX 5.0 de prueba como lo haria un operador (beta) y devuelve su id."""
    if 'id' not in _fw50:
        _fw50['id'] = sf.save(FIX50.read_text(encoding='ascii'), 'R1', FIX50.name, '', '', OPER)['id']
    return _fw50['id']


OPER = 'prueba-ota-r1'


def card(version='30'):
    c = iso.crear_par(iso.nuevo_lote()['id'], version=version)
    inv.set_mac(c['r2']['id'], iso.mac_unica())
    return c


def give_key(pcb_id):
    key = secrets.token_bytes(32)
    with db.transaction() as c:
        ota.ensure(c)
        c.execute('INSERT OR REPLACE INTO esp32_unit_keys VALUES(?,?,?)', (pcb_id, key, time.time()))
    return key


def info(pcb, key, mac, fw_esp='5.0', stm_fw='4.9', pending=False, partition=0x10000, nonce=None, nombre=None, hw=None, app_sha256=None):
    hw = hw or pcb['version'][0] + '.' + pcb['version'][1:]
    value = dict(nombre=nombre or pcb['nombre'], hw=hw, fw=fw_esp, mac=mac, ota_protocol=1, boot_valid=True,
                 key_id=hashlib.sha256(key).hexdigest()[:16], nonce=(nonce or secrets.token_bytes(16)).hex(),
                 app_sha256=app_sha256 or secrets.token_bytes(32).hex(), partition=partition, chunk=180,
                 stm_fw=stm_fw, stm_pending=pending, stm_ota=1)
    # mismo armado que tqt_ota.cpp (prueba TQT-OTA-INFO-v1), escrito aqui de forma independiente
    message = (b'TQT-OTA-INFO-v1' + bytes.fromhex(value['nonce']) + bytes.fromhex(value['app_sha256']) +
               value['nombre'].encode().ljust(24, b'\0') + value['hw'].encode().ljust(8, b'\0') +
               value['fw'].encode().ljust(16, b'\0') + bytes.fromhex(mac.replace(':', '')) + b'\x01' + struct.pack('<I', partition))
    value['proof'] = hmac.new(key, message, hashlib.sha256).hexdigest()
    return value


def decrypt(key, nonce, data):
    session = hmac.new(key, b'TQT-OTA-DATA-v1' + nonce, hashlib.sha256).digest()
    d = Cipher(algorithms.AES(session), modes.CTR(nonce)).decryptor()
    return d.update(data) + d.finalize()


class StmCatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def test_fw50_uploaded_beta_for_hw20_30_40_only(self):
        ident = fw50()
        for hw in ('20', '30', '40'):
            items = {i['id']: i for i in sf.catalogue('R1', hw)['items']}
            self.assertIn(ident, items, hw)
            self.assertEqual((items[ident]['fw'], items[ident]['release_status']), ('5.0', 'beta'))
        self.assertNotIn(ident, [i['id'] for i in sf.catalogue('R1', '50')['items']])

    def test_v1428_s30_seed_is_retired_only_while_beta(self):
        meta, image = sf.inspect(FIX50.read_text(encoding='ascii'), 'R1', '', '')
        meta['release_status'] = 'beta'
        row = (RETIRED50, 'R1', meta['hw'], meta['fw'], 'r1_multihw_fw50.hex', 'x' * 64, meta['source_sha256'], json.dumps(meta), image, 3, 'sistema')
        with db.transaction() as c:
            sf.ensure(c)
            c.execute('INSERT OR REPLACE INTO stm32_firmwares VALUES(?,?,?,?,?,?,?,?,?,?,?)', row)
        ids = [i['id'] for i in sf.catalogue('R1', '30')['items']]
        self.assertNotIn(RETIRED50, ids)   # en beta: se borra y no se vuelve a sembrar
        self.assertFalse((sf.ROOT / 'firmware/stm32_r1/r1_multihw_fw50.hex').exists())
        meta['release_status'] = 'aprobado'
        with db.transaction() as c:
            c.execute('INSERT OR REPLACE INTO stm32_firmwares VALUES(?,?,?,?,?,?,?,?,?,?,?)', row[:7] + (json.dumps(meta),) + row[8:])
        self.assertIn(RETIRED50, [i['id'] for i in sf.catalogue('R1', '30')['items']])   # aprobado: nunca se quita solo
        with db.transaction() as c:
            c.execute('DELETE FROM stm32_firmwares WHERE id=?', (RETIRED50,))

    def test_fw50_hex_has_no_identity_and_profile3(self):
        mem, _ = hx.leer_hex(FIX50)
        p = hx.leer_perfil(mem)
        self.assertEqual((p['profile'], p['fw'], p['hw_list']), (3, '5.0', ['2.0', '3.0', '4.0']))
        self.assertFalse(any(a >= hx.RECORD_BEGIN for a in mem))


class StmOtaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def setUp(self):
        self.pair = card('30')
        self.pcb = inv.get_pcb(self.pair['r1']['id'])
        self.key = give_key(self.pcb['id'])
        self.mac = self.pcb.get('mac') or iso.mac_unica()

    def prepare(self, **kw):
        i = info(self.pcb, self.key, self.mac, **kw)
        return i, ota.prepare_stm(self.pcb['id'], fw50(), i, OPER)

    def test_capability_reports_stm_ota_with_key(self):
        # v1.4.148: la clave se guarda antes de grabar por serial; sola no cuenta como alta
        cap = ota.capability(self.pcb['id'])
        self.assertFalse(cap['eligible'] or cap['stm_ota'])
        self.assertEqual((cap['reason'], cap['needs_enrollment']), ('r1_unconfirmed', True))
        db.log_evento('ESP32_PROGRAMADA', None, None, f"{self.pcb['nombre']}; firmware_id=x; ESP32 R1 FW 5.0; base_sha256=x", OPER)
        cap = ota.capability(self.pcb['id'])
        self.assertTrue(cap['eligible'] and cap['stm_ota'])
        self.assertEqual(cap['reason'], 'probe')
        other = card('30')
        cap = ota.capability(other['r1']['id'])
        self.assertFalse(cap['eligible'] or cap['stm_ota'])
        self.assertEqual(cap['reason'], 'r1_serial')

    def test_manifest_container_and_cipher_match_device_format(self):
        i, job = self.prepare()
        nonce = bytes.fromhex(i['nonce'])
        manifest = base64.b64decode(job['manifest'])
        self.assertEqual(len(manifest), 138)
        body, sig = manifest[:106], manifest[106:]
        self.assertEqual(sig, hmac.new(self.key, b'TQT-STM-v1' + body, hashlib.sha256).digest())
        # un manifiesto del ESP32 (sin prefijo) no sirve para el STM32 y viceversa
        self.assertNotEqual(sig, hmac.new(self.key, body, hashlib.sha256).digest())
        image = decrypt(self.key, nonce, base64.b64decode(job['encrypted_image']))
        self.assertEqual(body[:16], nonce)
        self.assertEqual(body[16:48], hashlib.sha256(image).digest())
        self.assertEqual(struct.unpack_from('<I', body, 48)[0], len(image))
        self.assertEqual(body[52:76].rstrip(b'\0').decode(), self.pcb['nombre'])
        self.assertEqual(body[76:84].rstrip(b'\0').decode(), '3.0')
        self.assertEqual(body[84:100].rstrip(b'\0').decode(), '5.0')
        self.assertEqual(body[100:106], bytes.fromhex(self.mac.replace(':', '')))
        # contenedor TQTSTM2 = cabecera + aplicacion del catalogo + identidad de HW 3.0
        self.assertEqual(image[:8], b'TQTSTM2\0')
        hlen, alen, crc = struct.unpack_from('<III', image, 8)
        app = image[hlen:hlen + alen]
        self.assertEqual((hlen, crc, len(image)), (64, zlib.crc32(app), 64 + alen + 76))
        self.assertEqual(image[20:36].rstrip(b'\0'), b'5.0')
        self.assertEqual(image[36:60].rstrip(b'\0'), b'2.0,3.0,4.0')
        base, _ = hx.leer_hex(FIX50)
        self.assertEqual(app, hx.aplicacion3(base))
        ident = image[-76:]
        self.assertEqual(struct.unpack_from('<I', ident, 72)[0], zlib.crc32(ident[:72]))
        self.assertEqual(ident[54:62].rstrip(b'\0'), b'3.0')
        self.assertEqual(ident[62:70].rstrip(b'\0'), b'5.0')
        self.assertEqual(ident[8:31].rstrip(b'\0').decode(), job['identity']['nombre'])
        self.assertEqual((job['target'], job['previous_fw'], job['release_status']), ('stm32', '4.9', 'beta'))

    def test_finish_requires_new_session_and_new_stm_version(self):
        i, job = self.prepare()
        with self.assertRaises(ValueError):   # misma sesion
            ota.finish_stm(job['job_id'], dict(i, stm_fw='5.0'), OPER)
        with self.assertRaises(ValueError):   # el STM32 sigue en 4.9
            ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='4.9'), OPER)
        with self.assertRaises(ValueError):   # imagen pendiente
            ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0', pending=True), OPER)
        with self.assertRaises(ValueError):   # otro operador
            ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0'), 'otro')
        with self.assertRaises(ValueError):   # el trabajo del STM32 no se cierra como OTA del ESP32
            ota.finish(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0', partition=0x190000), OPER)
        done = ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0'), OPER)
        self.assertTrue(done['verified'])
        self.assertEqual((done['fw'], done['previous_fw'], done['target']), ('5.0', '4.9', 'stm32'))
        from app.services import stm32_programming
        observed = stm32_programming.observed_state(self.pcb['id'])
        self.assertEqual((observed['source'], observed['firmware']), ('verified_ota', '5.0'))
        self.assertEqual(observed['verified_at'], done['verified_at'])
        pcb = inv.get_pcb(self.pcb['id'])
        self.assertEqual((pcb['firmware'], pcb['mac'].upper()), ('5.0', self.mac.upper()))
        # repetir el resultado devuelve lo mismo sin volver a escribir
        self.assertEqual(ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0'), OPER)['fw'], '5.0')

    def test_refusals_before_any_transfer(self):
        with self.assertRaises(ValueError):   # el ESP32 tiene una imagen pendiente
            self.prepare(pending=True)
        with self.assertRaises(ValueError):   # ESP32 sin OTA (4.x)
            self.prepare(fw_esp='4.4')
        with self.assertRaises(ValueError):   # clave distinta
            i = info(self.pcb, secrets.token_bytes(32), self.mac)
            ota.prepare_stm(self.pcb['id'], fw50(), i, OPER)
        with self.assertRaises(ValueError):   # nombre de otra placa
            self.prepare(nombre='TQT-R1-V30-9999')
        with self.assertRaises(ValueError):   # el ESP32 dice otro HW
            self.prepare(hw='2.0')
        with self.assertRaises(ValueError):   # FW sin cargador (4.4) no va por Bluetooth
            i = info(self.pcb, self.key, self.mac)
            legacy = next(x['id'] for x in sf.catalogue('R1', '30')['items'] if x['fw'].startswith('4.') and x['fw'] != '4.9')
            ota.prepare_stm(self.pcb['id'], legacy, i, OPER)
        i, job = self.prepare()
        with self.assertRaises(ValueError):   # el nonce no se reutiliza
            ota.prepare_stm(self.pcb['id'], fw50(), i, OPER)

    def test_r2_refused(self):
        with self.assertRaises(ValueError):
            ota.prepare_stm(self.pair['r2']['id'], fw50(), info(self.pcb, self.key, self.mac), OPER)

    def test_confirmed_by_verified_ota(self):
        _, job = self.prepare()
        self.assertEqual(ota.capability(self.pcb['id'])['reason'], 'r1_unconfirmed')
        ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0'), OPER)
        self.assertTrue(ota.capability(self.pcb['id'])['stm_ota'])

    def test_recording_window(self):
        def estado(**kw):
            with db.get_db() as c: return ota.grabando(c, self.pair['id'], **kw)
        def edad(jid, s):
            with db.transaction() as c: c.execute('UPDATE esp32_ota_jobs SET created=? WHERE id=?', (time.time() - s, jid))
        self.assertIsNone(estado())
        _, job = self.prepare()
        self.assertEqual(estado(), self.pcb['nombre'])
        with self.assertRaisesRegex(ValueError, 'grabando por Bluetooth'):
            ts.web_create(self.pair['id'], OPER)
        with db.get_db() as c:
            self.assertIsNone(ota.grabando(c, card()['id']))   # otra tarjeta no se bloquea
        edad(job['job_id'], ota.GRABANDO_S + 1)
        self.assertIsNone(estado())
        edad(job['job_id'], 5)
        ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0'), OPER)
        self.assertIsNone(estado())
        self.assertEqual(estado(con_nombre=True), self.pcb['nombre'])   # aún puede reiniciarse para corregir el nombre
        _, otro = self.prepare()
        ota.cancel(otro['job_id'], OPER)
        self.assertIsNone(estado())

    def test_cancel_logs_failure(self):
        i, job = self.prepare()
        self.assertTrue(ota.cancel(job['job_id'], OPER, 'stm_verify')['cancelled'])
        with self.assertRaises(ValueError):
            ota.finish_stm(job['job_id'], info(self.pcb, self.key, self.mac, stm_fw='5.0'), OPER)
        with db.get_db() as c:
            row = c.execute("SELECT detalle FROM escaneos WHERE evento='OTA_R1_FALLIDA' AND detalle LIKE ? ORDER BY id DESC LIMIT 1",
                            ('%' + job['job_id'] + '%',)).fetchone()
        self.assertIn('STM32', row[0])

    def test_routes_need_session(self):
        from app.main import app
        client = iso.cliente_sin_sesion(app)
        r = client.post(f'/api/esp32/ota/stm/prepare/{self.pcb["id"]}', json=dict(firmware_id=fw50(), info={}))
        self.assertIn(r.status_code, (401, 403))


class EspTemplateTests(unittest.TestCase):
    """La plantilla del catalogo (si esta en el repo) se personaliza con nombre, HW y clave de la placa."""
    PATH = fw.ROOT / 'firmware/esp32_r1/TQT_R1_ESP_V5_0.merged.bin'

    @classmethod
    def setUpClass(cls):
        db.init_db()
        if not cls.PATH.is_file():
            raise unittest.SkipTest('plantilla R1 5.0 no incluida')

    def test_template_normalized_and_personalized(self):
        meta, image, _ = fw.normalize(self.PATH.read_bytes(), self.PATH.name, 'R1')
        self.assertEqual((meta['fw'], meta['ota_protocol']), ('5.0', 1))
        self.assertEqual(meta['nombre'], 'TQT-R1-V' + meta['hw'].replace('.', '') + '-0000')
        key = secrets.token_bytes(32)
        for hw in ('2.0', '3.0', '4.0'):
            out, m = fw.personalize(bytes(image), 'TQT-R1-V' + hw.replace('.', '') + '-0123', key, 'R1', hw)
            self.assertEqual((m['nombre'], m['hw'], m['fw']), ('TQT-R1-V' + hw.replace('.', '') + '-0123', hw, '5.0'))
            again, _, _ = fw.inspect(out, 'R1')
            self.assertEqual(again['hw'], hw)
        with db.get_db() as c:
            self.assertIn('base-R1-v50', [r['id'] for r in fw.rows(c, '30', 'R1')])

    def test_esp_ota_personalizes_and_verifies_new_boot(self):
        pair = card('30')
        pcb = inv.get_pcb(pair['r1']['id'])
        key = give_key(pcb['id'])
        mac = pcb.get('mac') or iso.mac_unica()
        i = info(pcb, key, mac, partition=0x10000)
        job = ota.prepare(pcb['id'], 'base-R1-v50', i, OPER)
        manifest = base64.b64decode(job['manifest'])
        self.assertEqual(manifest[106:], hmac.new(key, manifest[:106], hashlib.sha256).digest())   # sin prefijo STM
        app = decrypt(key, bytes.fromhex(i['nonce']), base64.b64decode(job['encrypted_image']))
        at = app.find(fw.MAGIC_R1)
        prof = app[at:at + 128]
        self.assertEqual((prof[20:28].rstrip(b'\0'), prof[44:68].rstrip(b'\0').decode(), prof[96:128]), (b'3.0', pcb['nombre'], key))
        self.assertEqual((job['nombre'], job['hw'], job['fw']), (pcb['nombre'], '3.0', '5.0'))
        with self.assertRaises(ValueError):   # misma sesion y misma particion: no arranco la imagen nueva
            ota.finish(job['job_id'], info(pcb, key, mac, partition=0x10000, nonce=bytes.fromhex(i['nonce']),
                                           app_sha256=job['app_sha256']), OPER)
        done = ota.finish(job['job_id'], info(pcb, key, mac, partition=0x190000, app_sha256=job['app_sha256']), OPER)
        self.assertTrue(done['verified'])
        self.assertEqual(done['target'], 'esp32')
        self.assertEqual(inv.get_pcb(pcb['id'])['firmware'], pcb['firmware'])   # pcb.firmware es la version del STM32


class S30Tests(unittest.TestCase):
    def test_s30_parsed_with_amp_and_s29_still_accepted(self):
        f29 = ts.S29_FIELDS
        self.assertEqual(ts.S30_FIELDS, f29[:f29.index('MOV') + 1] + ('AMP',) + f29[f29.index('MOV') + 1:])
        vals = {k: '0' for k in ts.S30_FIELDS}
        vals.update(MOV='20', AMP='1.4')
        line = 'AT$POST=1,0,"S30|' + '|'.join(k + ';' + vals[k] for k in ts.S30_FIELDS) + '"'
        parsed = ts.parse_s29(line)
        self.assertIsNotNone(parsed)
        self.assertEqual((parsed['AMP'], parsed['MOV'], parsed['Mensaje']), ('1.4', '20', '0'))
        line29 = 'AT$POST=1,0,"S29|' + '|'.join(k + ';' + vals[k] for k in f29) + '"'
        self.assertIsNotNone(ts.parse_s29(line29))
        # S30 con los campos de la S29 (falta AMP) no se acepta
        self.assertIsNone(ts.parse_s29(line29.replace('S29|', 'S30|')))


def s38_line(fields, vals, sep='|', spav=';', crc=None):
    """Trama S38 como la arma el FW 5.0: el CRC cubre desde la 'S' hasta el separador anterior a 'CRC'."""
    body = 'S38' + sep + sep.join(k + spav + vals[k] for k in fields[:-1]) + sep
    if crc is None:
        crc = '%04X' % ts.crc16_ccitt(body.encode())
    return 'AT$POST=1,0,"' + body + 'CRC' + spav + crc + '"'


class S38Tests(unittest.TestCase):
    """v1.4.127: R1 FW 5.0 con diagnóstico remoto (AMPMAX, DIR, CAUSA, MS, MSPICO, MSREF, SAL) y CRC."""

    def setUp(self):
        self.vals = {k: '0' for k in ts.S38_FIELDS}
        self.vals.update(MOV='23', AMP='4.9', AMPMAX='4.0', DIR='1', CAUSA='2', MS='1089', MSPICO='245',
                         MSREF='1532', SAL='1', Mensaje='3.0')

    def test_crc16_ccitt_false_check_value(self):
        self.assertEqual(ts.crc16_ccitt(b'123456789'), 0x29B1)

    def test_field_order(self):
        f30 = ts.S30_FIELDS
        at = f30.index('AMP') + 1
        self.assertEqual(ts.S38_FIELDS, f30[:at] + ('AMPMAX', 'DIR', 'CAUSA', 'MS', 'MSPICO', 'MSREF', 'SAL') + f30[at:] + ('CRC',))
        self.assertEqual(len(ts.S38_FIELDS), 38)

    def test_s38_parsed_with_valid_crc(self):
        parsed = ts.parse_s29(s38_line(ts.S38_FIELDS, self.vals))
        self.assertIsNotNone(parsed)
        self.assertEqual((parsed['CAUSA'], parsed['AMPMAX'], parsed['MSREF'], parsed['MOV']), ('2', '4.0', '1532', '23'))

    def test_s38_with_other_separators(self):
        self.assertIsNotNone(ts.parse_s29(s38_line(ts.S38_FIELDS, self.vals, sep='#', spav=':')))

    def test_s38_with_bad_crc_or_altered_field_is_rejected(self):
        line = s38_line(ts.S38_FIELDS, self.vals)
        self.assertIsNone(ts.parse_s29(s38_line(ts.S38_FIELDS, self.vals, crc='0000')))
        self.assertIsNone(ts.parse_s29(line.replace('CAUSA;2', 'CAUSA;0')))
        self.assertIsNone(ts.parse_s29(s38_line(ts.S38_FIELDS, self.vals, crc='ZZZZ')))

    def test_s38_with_missing_field_is_rejected(self):
        fields = tuple(k for k in ts.S38_FIELDS if k != 'SAL')
        self.assertIsNone(ts.parse_s29(s38_line(fields, self.vals)))


if __name__ == '__main__':
    unittest.main()
