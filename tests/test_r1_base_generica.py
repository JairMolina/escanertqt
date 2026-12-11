"""v1.4.135: base genérica de la R1 (grabada en serie fuera de la web) y su alta por Bluetooth.

- ESP32: la plantilla 5.0 en modo genérico (TQT-R1-V30-XXXX, sin clave); la web la reconoce por su app_sha256, le
  asigna el nombre de la R1 elegida y una clave propia, y al confirmar el arranque la registra (MAC + ESP32 R1 FW 5.0).
- STM32: cargador + 4.9 + identidad de relleno válida (TQT_R1_V30_0000); no se registra nada al grabarla.
"""
import _aislamiento as iso
import base64, hashlib, secrets, subprocess, sys, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.database import db, inventario as inv
from app.main import app
from app.services import r2_enrollment as enroll, esp32_firmware as fw, esp32_ota as ota, tqt_hex as hx
from test_esp32_ota import attestation


class R1BaseGenericaTests(unittest.TestCase):
    def setUp(self):
        db.init_db()
        self.card = iso.crear_par(iso.nuevo_lote()['id'], version='30')
        self.r1 = inv.get_pcb(self.card['r1']['id'])
        self.operator = 'r1base@test.invalid'
        template = fw.normalize((fw.ROOT/'firmware/esp32_r1/TQT_R1_ESP_V5_0.merged.bin').read_bytes(), 'x.bin', 'R1')[1]
        self.generic, self.gmeta = fw.r1_generic(template, '3.0')
        self.peer = ec.generate_private_key(ec.SECP256R1())
        pub = self.peer.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        self.info = dict(nombre='TQT-R1-V30-XXXX', hw='3.0', fw='5.0', mac=self.r1['mac'], ota_protocol=1, boot_valid=True,
                         enrollment=1, nonce=secrets.token_hex(16), device_pub=pub.hex(), enroll_key_id=enroll.key_id(),
                         app_sha256=fw.r1_generic_app_sha256(self.generic), chunk=500)

    def prepare(self, info=None):
        return enroll.prepare(self.r1['id'], 'cualquiera', info or self.info, self.operator)

    def post_prepare(self, info=None):
        with patch('app.services.usuarios.validar_sesion', return_value={
                'email': self.operator, 'rol': 'general', 'modulos': ['escaner-tqt']}):
            return TestClient(app, base_url='https://testserver').post(
                f'/api/esp32/enroll/prepare/{self.r1["id"]}',
                json={'firmware_id': 'cualquiera', 'device': self.info if info is None else info})

    def test_api_alta_r1_50_y_confirmacion_de_arranque(self):
        response = self.post_prepare()
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        *_, secret = self.decrypt(result)
        with db.get_db() as c:
            versions, _ = fw.r1_esp32(c, [(self.r1['nombre'], '30')])
        self.assertNotIn(self.r1['nombre'], versions)  # preparar no acredita la grabación
        boot = attestation(dict(nombre=self.r1['nombre'], hw='3.0', fw='5.0', app_sha256=self.info['app_sha256']),
                           secret, self.r1['mac'], partition=0x10000)
        with patch('app.services.usuarios.validar_sesion', return_value={
                'email': self.operator, 'rol': 'general', 'modulos': ['escaner-tqt']}):
            done = TestClient(app, base_url='https://testserver').post(
                f'/api/esp32/enroll/result/{result["id"]}', json=boot)
        self.assertEqual(done.status_code, 200, done.text)
        self.assertTrue(done.json()['registered'])
        self.assertEqual(done.json()['fw'], '5.0')

    def test_api_rechaza_version_no_aprobada_y_hash_desconocido(self):
        for field, value in [('fw', '4.0'), ('fw', '5.1'), ('app_sha256', '0'*64)]:
            with self.subTest(field=field, value=value):
                response = self.post_prepare(dict(self.info, **{field: value}))
                self.assertEqual(response.status_code, 400, response.text)
                self.assertIn('Base genérica de la R1 no reconocida', response.json()['detail'])

    def test_api_rechaza_version_malformada(self):
        for version in ['', '5', 'cinco', '5.0\n', '5.0-extra', '5.'+'0'*14]:
            with self.subTest(version=version):
                response = self.post_prepare(dict(self.info, fw=version))
                self.assertEqual(response.status_code, 422, response.text)

    def decrypt(self, result):
        ticket = base64.b64decode(result['ticket'])
        pub = bytes.fromhex(self.info['device_pub']); nonce = bytes.fromhex(self.info['nonce']); mac = ota.mac(self.info['mac'])
        sig = utils.encode_dss_signature(int.from_bytes(ticket[222:254], 'big'), int.from_bytes(ticket[254:286], 'big'))
        enroll.signing_key().public_key().verify(sig, enroll.LABEL+pub+nonce+mac+ticket[:222], ec.ECDSA(hashes.SHA256()))
        shared = self.peer.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ticket[1:66]))
        key = hashlib.sha256(enroll.LABEL+shared+nonce+mac).digest()
        return fw.PROFILE_V2.unpack(AESGCM(key).decrypt(ticket[66:78], ticket[78:222], enroll.LABEL+nonce+mac))

    def test_imagen_esp32_generica(self):
        self.assertEqual((self.gmeta['nombre'], self.gmeta['hw'], self.gmeta['fw'], self.gmeta['schema'], self.gmeta['key_id']),
                         ('TQT-R1-V30-XXXX', '3.0', '5.0', 3, ''))
        self.assertTrue(self.gmeta['bootstrap'])
        with self.assertRaises(ValueError):   # no entra al catálogo de la web
            fw.normalize(self.generic, 'g.bin', 'R1')
        self.assertFalse(ota.capability(self.r1['id'])['eligible'])
        self.assertTrue(ota.capability(self.r1['id'])['needs_enrollment'])

    def test_alta_registra_mac_y_esp32_y_habilita_ota_stm(self):
        result = self.prepare()
        profile = self.decrypt(result)
        magic, schema, hw, fwv, name, module, flags, secret = profile
        self.assertEqual((magic, schema, flags), (fw.MAGIC_R1, 2, 1))
        self.assertEqual((hw.rstrip(b'\0'), fwv.rstrip(b'\0'), name.rstrip(b'\0').decode()), (b'3.0', b'5.0', self.r1['nombre']))
        self.assertTrue(any(secret))
        self.assertNotIn(secret, base64.b64decode(result['ticket']))
        boot = attestation(dict(nombre=self.r1['nombre'], hw='3.0', fw='5.0', app_sha256=self.info['app_sha256']),
                           secret, self.r1['mac'], partition=0x10000)
        done = enroll.finish(result['id'], boot, self.operator)
        self.assertTrue(done['registered'])
        self.assertEqual((done['fw'], done['pcb']['mac']), ('5.0', self.r1['mac']))
        self.assertEqual(inv.get_pcb(self.r1['id'])['firmware'], self.r1['firmware'])   # el del STM32 no cambia
        with db.get_db() as c:
            efw, vig = fw.r1_esp32(c, [(self.r1['nombre'], '30')])
        self.assertEqual(efw[self.r1['nombre']], '5.0')
        cap = ota.capability(self.r1['id'])
        self.assertTrue(cap['eligible'] and cap['stm_ota'])

    def test_rechazos(self):
        otra = inv.get_pcb(iso.crear_par(iso.nuevo_lote()['id'], version='30')['r1']['id'])
        for field, value in [('enroll_key_id', '0'*16), ('hw', '2.0'), ('app_sha256', '0'*64), ('enrollment', 0),
                             ('nombre', 'TQT-R1-V30-0001'), ('fw', '4.9'), ('boot_valid', False),
                             ('mac', otra['mac'])]:   # MAC de otra tarjeta: no es esta R1
            with self.assertRaises(ValueError, msg=field):
                self.prepare(dict(self.info, **{field: value}))
        self.prepare()
        with self.assertRaises(ValueError):   # misma sesión BLE
            self.prepare()

    def test_stm32_generico(self):
        sys.path.insert(0, str(fw.ROOT/'tools'))
        import r1_base_generica as gen
        texto, mem, ident, perfil = gen.stm32('3.0')
        self.assertEqual((ident['nombre'], ident['hw'], ident['fw'], ident['id_r']), ('TQT_R1_V30_0000', '3.0', '4.9', '0000'))
        leido = hx.leer_identidad(mem)
        self.assertEqual(leido['nombre'], 'TQT_R1_V30_0000')
        self.assertIn(0x08000000, mem); self.assertIn(hx.APP3_BEGIN, mem); self.assertIn(hx.RECORD_BEGIN, mem)
        # El archivo del repo es el que generaría hoy el generador
        repo = fw.ROOT/'firmware/r1_base_generica/TQT_R1_STM32_BASE_4.9_GENERICA_HW30.hex'
        self.assertEqual(repo.read_text(encoding='ascii'), texto)
        img, _ = gen.esp32('3.0')
        self.assertEqual((fw.ROOT/'firmware/r1_base_generica/TQT_R1_ESP32_BASE_GENERICA_HW30.bin').read_bytes(), img)


if __name__ == '__main__':
    unittest.main()
