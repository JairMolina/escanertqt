"""v1.4.131: /api/stm32/fw-desactualizadas marca en el monitor (Tarjetas) las R1/R2 en proceso con FW anterior al vigente;
las tarjetas FINALIZADAS no se marcan (misma regla que Programación)."""
import _aislamiento as iso
import unittest
from app.database import db, inventario as inv
from app.services import fw_vigencia, stm32_firmware as sf


class FwDesactualizadasMonitorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def setUp(self):
        self.card = iso.crear_par(iso.nuevo_lote()['id'], version='30')
        inv.set_mac(self.card['r1']['id'], iso.mac_unica()); inv.set_mac(self.card['r2']['id'], iso.mac_unica())
        with db.transaction() as c:
            c.execute("UPDATE pcb_inventario SET firmware='1.0' WHERE id IN (?,?)", (self.card['r1']['id'], self.card['r2']['id']))
            sf.ensure(c)
            ap = [r for r in sf.rows(c, 'R1', '30') if sf.public(r)['release_status'] == 'aprobado']
        self.vig_r1 = ap[0]['fw'] if ap else None

    def test_en_proceso_se_marca(self):
        d = fw_vigencia.desactualizadas()
        self.assertTrue(self.vig_r1)
        self.assertEqual(d['r1'].get(self.card['r1']['id']), self.vig_r1)
        self.assertIn(self.card['r2']['id'], d['r2'])

    def test_multihw_cuenta_para_hw30(self):
        d = fw_vigencia.desactualizadas()
        with db.get_db() as c:
            multi = [r['fw'] for r in sf.rows(c, 'R1') if ',' in r['hw'] and sf.hw_match(r['hw'], '30')
                     and sf.public(r)['release_status'] == 'aprobado']
        if multi:   # la vigente de HW 3.0 debe considerar los FW multi-HW
            self.assertEqual(fw_vigencia._vnum(d['r1'][self.card['r1']['id']]) >= fw_vigencia._vnum(max(multi, key=fw_vigencia._vnum)), True)

    def test_finalizada_no_se_marca(self):
        tid = inv.get_pcb(self.card['r1']['id'])['tarjeta_id']
        with db.transaction() as c:
            c.execute("INSERT INTO tqt_finalizada_manual VALUES (?, 'prueba v1.4.131', 'test', 0)", (tid,))
        d = fw_vigencia.desactualizadas()
        self.assertNotIn(self.card['r1']['id'], d['r1'])
        self.assertNotIn(self.card['r2']['id'], d['r2'])

    def test_js_usa_la_marca(self):
        from pathlib import Path
        js = Path(__file__).resolve().parents[1] / 'app' / 'static' / 'js'
        self.assertIn("/api/stm32/fw-desactualizadas", (js / 'sec_tarjetas.js').read_text(encoding='utf-8'))
        self.assertIn("fw-old", (js / 'escritorio.js').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
