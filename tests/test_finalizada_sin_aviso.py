"""v1.4.121: una tarjeta FINALIZADA (sellada; su primera carga fue por J-Link) no se marca «Desactualizada» aunque
haya una version mas nueva en el catalogo. Las tarjetas en proceso si muestran el aviso, porque aun se actualizan."""
import _aislamiento as iso
import unittest
from app.database import db, inventario as inv
from app.services import r2_programming as r2p, stm32_programming as sp


def r2_state(pcb_id):
    return next(i for i in r2p.statuses()['items'] if i['pcb_id'] == pcb_id)


class FinalizadaSinAvisoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def setUp(self):
        self.card = iso.crear_par(iso.nuevo_lote()['id'], version='30')
        inv.set_mac(self.card['r1']['id'], iso.mac_unica()); inv.set_mac(self.card['r2']['id'], iso.mac_unica())
        with db.transaction() as c:   # FW viejo registrado en las dos placas
            c.execute("UPDATE pcb_inventario SET firmware='1.0' WHERE id IN (?,?)", (self.card['r1']['id'], self.card['r2']['id']))

    def tarjeta_id(self):
        return inv.get_pcb(self.card['r1']['id'])['tarjeta_id']

    def test_en_proceso_muestra_desactualizada(self):
        s = r2_state(self.card['r2']['id'])
        self.assertEqual(s['state'], 'outdated')
        self.assertTrue(s['latest_fw'])
        item = next(i for i in inv.listar_pcb(tipo='R1', limit=5000)['items'] if i['id'] == self.card['r1']['id'])
        self.assertFalse(item['tarjeta_finalizada'])
        self.assertFalse(sp.observed_state(self.card['r1']['id'])['finalizada'])

    def test_finalizada_sin_aviso(self):
        with db.transaction() as c:
            c.execute("INSERT INTO tqt_finalizada_manual VALUES (?, 'prueba v1.4.121', 'test', 0)", (self.tarjeta_id(),))
        s = r2_state(self.card['r2']['id'])
        self.assertEqual((s['state'], s['latest_fw']), ('final', None))
        item = next(i for i in inv.listar_pcb(tipo='R1', limit=5000)['items'] if i['id'] == self.card['r1']['id'])
        self.assertTrue(item['tarjeta_finalizada'])
        self.assertTrue(sp.observed_state(self.card['r1']['id'])['finalizada'])


if __name__ == '__main__':
    unittest.main()
