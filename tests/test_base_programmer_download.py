import _aislamiento as iso
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.main import app
from app.routers import esp32
from fastapi.testclient import TestClient


class BaseProgrammerDownloadTests(unittest.TestCase):
    def test_missing_or_corrupt_release_is_not_downloadable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.exe'
            with patch.dict(os.environ,{'TQT_BASE_PROGRAMMER_FILE':str(path)}):
                self.assertFalse(esp32.base_programmer_status()['available'])
                path.with_name('release.json').write_text('[]')
                self.assertFalse(esp32.base_programmer_status()['available'])
                path.write_bytes(b'synthetic binary')
                path.with_name('release.json').write_text(json.dumps(dict(version='1.0.0',bytes=16,sha256='0'*64)))
                self.assertFalse(esp32.base_programmer_status()['available'])

    def test_checksum_verified_download_and_authentication(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.exe';raw=b'MZ synthetic test only';path.write_bytes(raw)
            path.with_name('release.json').write_text(json.dumps(dict(version='1.0.0',bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())),encoding='utf-8-sig')
            with patch.dict(os.environ,{'TQT_BASE_PROGRAMMER_FILE':str(path)}):
                self.assertTrue(esp32.base_programmer_status()['available'])
                response=TestClient(app,base_url='https://testserver').get('/api/esp32/base-programmer/download')
                self.assertEqual(response.status_code,200);self.assertEqual(response.content,raw)
                self.assertIn('TQT_Programador_Bases.exe',response.headers['content-disposition'])
                anonymous=iso.cliente_sin_sesion(app)
                self.assertEqual(anonymous.get('/api/esp32/base-programmer/download').status_code,401)

    def test_personal_payload_is_not_offered_on_website(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.exe';path.write_bytes(b'MZ test')
            path.with_name('release.json').write_text(json.dumps(dict(private_payload=True)))
            with patch.dict(os.environ,{'TQT_BASE_PROGRAMMER_FILE':str(path)}):
                self.assertFalse(esp32.base_programmer_status()['available'])

    def test_setup_download_opens_the_installer_by_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'test.exe';raw=b'MZ setup test';path.write_bytes(raw)
            path.with_name('release.json').write_text(json.dumps(dict(version='1.1.0',setup=True,private_payload=False,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())))
            with patch.dict(os.environ,{'TQT_BASE_PROGRAMMER_FILE':str(path)}):
                self.assertTrue(esp32.base_programmer_status()['setup'])
                response=TestClient(app,base_url='https://testserver').get('/api/esp32/base-programmer/download')
                self.assertEqual(response.status_code,200)
                self.assertIn('Instalar_TQT_Bases.exe',response.headers['content-disposition'])
                self.assertEqual(response.content,raw)


if __name__=='__main__':unittest.main()
