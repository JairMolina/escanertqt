"""v1.4.118: tarjetas devueltas de HW 2.0. La web elige el firmware por el HW de la placa (pcb.version)."""
import _aislamiento as iso
import json
import unittest
from app.database import db, inventario as inv
from app.services import esp32_firmware as f, esp32_ota as ota, stm32_firmware as sf, stm32_programming as sp, tqt_hex as hx

R2 = f.ROOT / 'firmware/esp32_r2'


class Hw20Esp32Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def setUp(self):
        self.card20 = iso.crear_par(iso.nuevo_lote()['id'], macs=False, version='20')
        self.card30 = iso.crear_par(iso.nuevo_lote()['id'], macs=False, version='30')

    def test_generic_base_profile_is_hw20(self):
        meta, _, _ = f.inspect((R2 / 'TQT_R2_HW20_BASE_V4_0_GENERIC.merged.bin').read_bytes())
        self.assertEqual((meta['hw'], meta['fw'], meta['nombre'], meta['schema']), ('2.0', '4.0', 'TQT_R2_V20_XXXX', 3))
        self.assertTrue(meta['bootstrap'])

    def test_generic_base_follows_board_hw(self):
        with db.get_db() as c:
            self.assertEqual(f.generic_base(c, '30'), 'base-R2-v40-generic')
            self.assertEqual(f.generic_base(c, '20'), 'base-R2-hw20-v40-generic')
            self.assertIsNone(f.generic_base(c, '40'))
        self.assertEqual(ota.capability(self.card20['r2']['id'])['generic_base_id'], 'base-R2-hw20-v40-generic')
        self.assertEqual(ota.capability(self.card30['r2']['id'])['generic_base_id'], 'base-R2-v40-generic')

    def test_catalogues_never_mix_hw(self):
        ids20 = [i['id'] for i in f.catalogue('20')['items']]
        ids30 = [i['id'] for i in f.catalogue('30')['items']]
        self.assertIn('base-R2-hw20-v40-generic', ids20)
        self.assertFalse(set(ids20) & set(ids30))
        self.assertTrue(all(i['hw'] == '2.0' for i in f.catalogue('20')['items']))

    @unittest.skipUnless((R2 / 'TQT_R2_HW20_V4_2.merged.bin').is_file(), 'falta TQT_R2_HW20_V4_2.merged.bin')
    def test_latest_hw20_is_default_and_personalized_with_v20_name(self):
        self.assertEqual(f.catalogue('20')['default_id'], 'base-R2-hw20-v42')
        meta, image = f.prepare(self.card20['r2']['id'])
        self.assertEqual((meta['hw'], meta['fw']), ('2.0', '4.2'))
        self.assertTrue(meta['nombre'].replace('_', '-').startswith('TQT-R2-V20-'))
        self.assertEqual(f.inspect(image)[0]['nombre'], meta['nombre'])
        with self.assertRaises(ValueError):    # un FW de HW 3.0 nunca se entrega a una 2.0
            f.prepare(self.card20['r2']['id'], 'base-R2-v42')


class Hw20Stm32Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def test_r1_and_r3_hw20_seeded_as_beta_only_for_hw20(self):
        for kind, ident, fw in [('R1', 'seed-R1-hw20-fw44', '4.4'), ('R3', 'seed-R3-hw20-fw11', '1.1')]:
            cat = sf.catalogue(kind, '20')
            item = next(i for i in cat['items'] if i['id'] == ident)
            self.assertEqual((item['hw'], item['fw'], item['release_status']), ('2.0', fw, 'beta'))
            self.assertNotIn(ident, [i['id'] for i in sf.catalogue(kind, '30')['items']])
            with db.get_db() as c:
                meta, image = sf.selected(c, kind, '20', ident)   # beta: solo si el operador la elige
                self.assertEqual(meta['id'], ident)
                with self.assertRaises(ValueError):
                    sf.selected(c, kind, '30', ident)

    def test_r1_hw20_preview_writes_v20_identity(self):
        card = iso.crear_par(iso.nuevo_lote()['id'], version='20')
        inv.set_mac(card['r1']['id'], iso.mac_unica()); inv.set_mac(card['r2']['id'], iso.mac_unica())
        with self.assertRaises(ValueError):          # beta: sin elección explícita no hay FW aprobado para HW 2.0
            sp.preview(card['r1']['id'])
        data, image = sp.preview(card['r1']['id'], firmware_id='seed-R1-hw20-fw44')
        self.assertEqual((data['identity']['hw'], data['identity']['fw']), ('2.0', '4.4'))
        self.assertEqual(data['identity']['nombre'], 'TQT_R1_V20_' + card['r1']['serie'])
        mem, _ = sf.parse(image)
        self.assertEqual(hx.leer_identidad(mem)['nombre'], data['identity']['nombre'])
        card30 = iso.crear_par(iso.nuevo_lote()['id'], version='30')
        inv.set_mac(card30['r1']['id'], iso.mac_unica()); inv.set_mac(card30['r2']['id'], iso.mac_unica())
        with self.assertRaises(ValueError):          # el HEX de HW 2.0 no se graba en una 3.0
            sp.preview(card30['r1']['id'], firmware_id='seed-R1-hw20-fw44')

    def test_r1_hw20_profile_comes_from_hex(self):
        with db.get_db() as c:
            meta, _ = sf.selected(c, 'R1', '20', 'seed-R1-hw20-fw44')
        self.assertEqual(meta['origin'], 'perfil interno')
        self.assertTrue(meta['identity_removed'])


if __name__ == '__main__':
    unittest.main()
