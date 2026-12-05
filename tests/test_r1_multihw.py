"""v1.4.121: R1 FW 4.9 multi-HW (perfil TQTFWM3, lista 2.0,3.0,4.0). La web la ofrece a las R1 de HW 2.0, 3.0
y 4.0, escribe en la identidad el HW REAL de la placa y arma la primera grabacion por J-Link con el cargador
V1.1 + aplicacion + registro de arranque + identidad. Una placa de otro HW (5.0) no la recibe."""
import _aislamiento as iso
import hashlib
import struct
import unittest
import zlib
from app.database import db, inventario as inv
from app.services import stm32_firmware as sf, stm32_programming as sp, tqt_hex as hx

SEED = 'seed-R1-multihw-fw49'
R1 = sf.ROOT / 'firmware/stm32_r1'


def card(version):
    c = iso.crear_par(iso.nuevo_lote()['id'], version=version)
    inv.set_mac(c['r1']['id'], iso.mac_unica()); inv.set_mac(c['r2']['id'], iso.mac_unica())
    return c


class MultiHwProfileTests(unittest.TestCase):
    def test_profile3_read_from_seed(self):
        mem, _ = hx.leer_hex(R1 / 'r1_multihw_fw49.hex')
        p = hx.leer_perfil(mem)
        self.assertEqual((p['profile'], p['fw'], p['hw_list'], p['app_begin']), (3, '4.9', ['2.0', '3.0', '4.0'], 0x08004000))
        self.assertFalse(any(a < 0x08004000 or a >= hx.RECORD_BEGIN for a in mem))

    def test_legacy_profile2_unchanged(self):
        mem, _ = hx.leer_hex(R1 / 'fw43_base.hex')
        p = hx.leer_perfil(mem)
        self.assertEqual((p['profile'], p['hw_list'], p['app_begin']), (2, [p['hw']], hx.FLASH_BEGIN))

    def test_identity_must_be_in_list(self):
        mem, _ = hx.leer_hex(R1 / 'r1_multihw_fw49.hex')
        p = hx.leer_perfil(mem)
        for hw in ('2.0', '3.0', '4.0'):
            hx.comprobar_perfil(dict(hw=hw, fw='4.9'), p)
        for hw, fw in (('5.0', '4.9'), ('3.1', '4.9'), ('3.0', '5.0')):
            with self.assertRaises(ValueError):
                hx.comprobar_perfil(dict(hw=hw, fw=fw), p)
        self.assertEqual(hx.hw_de_lista(p, '20'), '2.0')
        self.assertIsNone(hx.hw_de_lista(p, '50'))

    def test_bootloader_matches_record(self):
        data = sf.bootloader()
        self.assertLessEqual(len(data), hx.BOOTLOADER_MAX)
        # el texto TQTFWM3 que el cargador usa para buscar el perfil no se confunde con un perfil
        self.assertIn(hx.PROFILE3_MAGIC, data)


class MultiHwCatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def test_seed_offered_to_hw20_30_40_as_beta_and_not_to_hw50(self):
        for hw in ('20', '30', '40'):
            items = {i['id']: i for i in sf.catalogue('R1', hw)['items']}
            self.assertIn(SEED, items, hw)
            self.assertEqual((items[SEED]['hw'], items[SEED]['fw'], items[SEED]['release_status']), ('2.0,3.0,4.0', '4.9', 'beta'))
            self.assertEqual(items[SEED]['hw_list'], ['2.0', '3.0', '4.0'])
        self.assertNotIn(SEED, [i['id'] for i in sf.catalogue('R1', '50')['items']])
        with db.get_db() as c:
            with self.assertRaises(ValueError):
                sf.selected(c, 'R1', '50', SEED)

    def test_upload_with_bootloader_rejected(self):
        mem, starts = hx.leer_hex(R1 / 'r1_multihw_fw49.hex')
        mem.update({hx.FLASH_BEGIN + i: b for i, b in enumerate(sf.bootloader())})
        with self.assertRaises(ValueError):
            sf.inspect(hx.emitir_hex(mem, starts), 'R1')


class MultiHwPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def check_first_flash(self, version, hw):
        c = card(version)
        data, image = sp.preview(c['r1']['id'], firmware_id=SEED)
        self.assertEqual((data['identity']['hw'], data['identity']['fw']), (hw, '4.9'))
        self.assertEqual(data['identity']['nombre'], 'TQT_R1_V' + version + '_' + c['r1']['serie'])
        mem, _ = sf.parse(image)
        bl = sf.bootloader()
        self.assertEqual(bytes(mem[hx.FLASH_BEGIN + i] for i in range(len(bl))), bl)
        base, _ = hx.leer_hex(R1 / 'r1_multihw_fw49.hex')
        app = hx.aplicacion3(base)
        self.assertEqual(bytes(mem[hx.APP3_BEGIN + i] for i in range(len(app))), app)
        rec = bytes(mem[hx.RECORD_BEGIN + i] for i in range(32))
        magic, size, crc = struct.unpack_from('<III', rec)
        self.assertEqual((magic, size, crc), (0x43525154, len(app), zlib.crc32(app)))
        self.assertEqual(rec[12:20].rstrip(b'\0'), b'4.9')
        self.assertEqual(struct.unpack_from('<I', rec, 28)[0], zlib.crc32(rec[:28]))
        ident = hx.leer_identidad(mem)
        self.assertEqual((ident['hw'], ident['fw'], ident['nombre']), (hw, '4.9', data['identity']['nombre']))
        # lo mismo que revisa el agente de la estacion antes de grabar
        hx.comprobar_perfil(ident, hx.leer_perfil(mem))
        self.assertEqual(hashlib.sha256(image.encode('ascii')).hexdigest(), data['hex_sha256'])

    def test_hw20_first_flash(self): self.check_first_flash('20', '2.0')
    def test_hw30_first_flash(self): self.check_first_flash('30', '3.0')
    def test_hw40_first_flash(self): self.check_first_flash('40', '4.0')

    def test_hw50_refused(self):
        c = card('50')
        with self.assertRaises(ValueError):
            sp.preview(c['r1']['id'], firmware_id=SEED)

    def test_default_still_approved_4x_for_hw30(self):
        # la 4.9 queda en beta: sin elegirla a mano, una HW 3.0 sigue recibiendo el FW aprobado de antes
        c = card('30')
        data, _ = sp.preview(c['r1']['id'])
        self.assertNotEqual(data['firmware_id'], SEED)


if __name__ == '__main__':
    unittest.main()
