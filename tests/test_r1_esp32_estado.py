"""v1.4.133: la R1 lleva STM32 + ESP32. La web expone la versión del ESP32 de cada R1 (según la bitácora:
instalación por serial u OTA verificada) y la vigente del catálogo, para que Programación solo marque
«Actualizada» con los dos al día (parcial: «Falta ESP32» morado / «Falta STM32» azul)."""
import _aislamiento as iso
import hashlib
import json
import time
import unittest
from app.database import db, inventario as inv
from app.services import esp32_firmware as ef, stm32_programming as sp


class R1Esp32EstadoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        with db.transaction() as c:
            ef.ensure(c)
            for fid, fw in (('t133-r1-a', '1.0'), ('t133-r1-b', '5.0')):
                img = ('img' + fid).encode()
                c.execute('INSERT OR IGNORE INTO esp32_firmwares VALUES(?,?,?,?,?,?,?,?,?,?)',
                          (fid, '3.0', fw, fid + '.bin', hashlib.sha256(img).hexdigest(), json.dumps({'kind': 'R1', 'hw': '3.0', 'fw': fw}),
                           img, time.time(), 'test', 'R1'))

    def setUp(self):
        self.card = iso.crear_par(iso.nuevo_lote()['id'], version='30')
        self.r1 = inv.get_pcb(self.card['r1']['id'])

    def item(self):
        return next(i for i in inv.listar_pcb(tipo='R1', limit=5000)['items'] if i['id'] == self.r1['id'])

    def test_sin_registro_esp32(self):
        it = self.item()
        self.assertIsNone(it['esp32_fw'])
        self.assertEqual(it['esp32_vigente'], '5.0')
        st = sp.observed_state(self.r1['id'])
        self.assertEqual((st['esp32_fw'], st['esp32_vigente']), (None, '5.0'))

    def test_serial_y_luego_ota(self):
        n = self.r1['nombre']
        db.log_evento('ESP32_PROGRAMADA', None, None, f'{n}; firmware_id=t133-r1-a; ESP32 R1 FW 1.0; base_sha256=x', 'test')
        self.assertEqual(self.item()['esp32_fw'], '1.0')
        db.log_evento('ESP32_OTA_VERIFICADA', None, None, f'{n.replace("-", "_")}; ESP32 R1 FW 5.0; job=j; sha=s', 'test')
        self.assertEqual(self.item()['esp32_fw'], '5.0')
        self.assertEqual(sp.observed_state(self.r1['id'])['esp32_fw'], '5.0')

    def test_eventos_r2_no_cuentan(self):
        db.log_evento('ESP32_OTA_VERIFICADA', None, None, f'{self.r1["nombre"]}; FW 4.2; job=j; sha=s', 'test')
        self.assertIsNone(self.item()['esp32_fw'])


if __name__ == '__main__':
    unittest.main()
