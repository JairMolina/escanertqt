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
            c.execute("DELETE FROM esp32_firmwares WHERE tipo='R1'")   # catálogo R1 controlado por la prueba
            # 1.0 solo HW 3.0; 5.0 multi-HW 3.0/4.0; 9.0 solo HW 4.0 (v1.4.134: el vigente depende del HW de la placa)
            for fid, fw, compat in (('t133-r1-a', '1.0', None), ('t133-r1-b', '5.0', '3.0,4.0'), ('t134-r1-c', '9.0', '4.0')):
                img = ('img' + fid).encode()
                meta = {'kind': 'R1', 'hw': '3.0', 'fw': fw}
                if compat: meta['hw_compat'] = compat
                c.execute('INSERT INTO esp32_firmwares VALUES(?,?,?,?,?,?,?,?,?,?)',
                          (fid, '3.0', fw, fid + '.bin', hashlib.sha256(img).hexdigest(), json.dumps(meta), img, time.time(), 'test', 'R1'))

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

    def test_vigente_y_catalogo_por_hw(self):
        r1_40 = inv.get_pcb(iso.crear_par(iso.nuevo_lote()['id'], version='40')['r1']['id'])
        with db.transaction() as c:
            ids = lambda hw: [r['id'] for r in ef.rows(c, hw, 'R1') if r['id'].startswith('t13')]
            self.assertEqual(ids('30'), ['t133-r1-b', 't133-r1-a'])
            self.assertEqual(ids('4.0'), ['t134-r1-c', 't133-r1-b'])
            self.assertEqual(ids('20'), [])
            # binarios del repo: el JSON «hw_compat» se aplica a la entrada guardada
            repo = {r['id']: ef.r1_hw_list(r) for r in ef.rows(c, '', 'R1') if r['id'].startswith('base-R1')}
            fw, vig = ef.r1_esp32(c, [(self.r1['nombre'], '30'), (r1_40['nombre'], '40')])
        self.assertEqual((vig[self.r1['nombre']], vig[r1_40['nombre']]), ('5.0', '9.0'))
        if 'base-R1-v50' in repo: self.assertEqual(repo['base-R1-v50'], ['2.0', '3.0', '4.0'])
        if 'base-R1-ble' in repo: self.assertEqual(repo['base-R1-ble'], ['3.0'])
        it40 = next(i for i in inv.listar_pcb(tipo='R1', limit=5000)['items'] if i['id'] == r1_40['id'])
        self.assertEqual(it40['esp32_vigente'], '9.0')

    def test_eventos_r2_no_cuentan(self):
        db.log_evento('ESP32_OTA_VERIFICADA', None, None, f'{self.r1["nombre"]}; FW 4.2; job=j; sha=s', 'test')
        self.assertIsNone(self.item()['esp32_fw'])


if __name__ == '__main__':
    unittest.main()
