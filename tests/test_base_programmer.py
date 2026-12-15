import _aislamiento as iso
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from station.base_programmer import core
from tools.build_base_catalog import build
from app.services import esp32_firmware as fw


class BaseProgrammerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name);cls.data=build(cls.root)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_all_supported_variants_and_no_r2_hw40_guess(self):
        items=core.catalog(self.root)['items'];self.assertEqual(len(items),11)
        self.assertEqual({(i['hw'],i['chip']) for i in items if i['card']=='R3'},
                         {('2.0','STM32'),('3.0','STM32'),('4.0','ESP32')})
        self.assertFalse(any(i['card']=='R2' and i['hw']=='4.0' for i in items))

    def test_every_esp32_base_has_no_unit_credential(self):
        for item in self.data['items']:
            if item['chip']!='ESP32':continue
            with self.subTest(item=item['id']):
                meta,_,_=fw.inspect(core.image(self.root,item).read_bytes(),item['card'])
                self.assertTrue(meta['bootstrap']);self.assertEqual(meta['key_id'],'')
                self.assertEqual(meta['hw'],item['hw']);self.assertEqual(meta['fw'],item['internal_fw'])

    def test_modified_file_is_rejected_before_hardware(self):
        item=dict(self.data['items'][0])
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/item['filename'];target.write_bytes(b'bad')
            with patch.object(core,'esptool') as esp,patch.object(core.stm,'buscar_jlink') as jlink:
                with self.assertRaises(ValueError):core.run(temp,item,'COM1',False,threading.Event(),print,temp)
                esp.assert_not_called();jlink.assert_not_called()

    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):core.image(self.root,dict(self.data['items'][0],filename='../firmware.bin'))

    def test_download_boot_requires_complete_fresh_rom_text(self):
        self.assertFalse(core.download_banner('waiting for download\n'))
        self.assertFalse(core.download_banner('rst:0x1,boot:0x13\nwaiting for download\n'))
        self.assertFalse(core.download_banner('boot:0x3\nwaiting for down'))
        self.assertTrue(core.download_banner('rst:0x1 (POWERON_RESET),boot:0x3 (DOWNLOAD_BOOT)\r\nwaiting for download\r\n'))

    def test_invalid_port_prevents_worker_start(self):
        with patch.object(core.subprocess,'run') as process:
            with self.assertRaises(ValueError):core.esptool('COM1 & calc.exe',Path('x.bin'),self.root)
            process.assert_not_called()


if __name__=='__main__':unittest.main()
