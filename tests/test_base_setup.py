import _aislamiento as iso
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from station.base_programmer import setup_support as s


class SetupTests(unittest.TestCase):
    def test_no_terms_acceptance_means_no_network_request(self):
        opener=Mock()
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):s.download_jlink(tmp,False,opener=opener)
            opener.open.assert_not_called()
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_only_official_https_redirects_are_allowed(self):
        for url in ['http://www.segger.com/file.exe','https://segger.com.evil.test/a.exe','https://evilsegger.com/a.exe','https://user@segger.com/a.exe','https://segger.com:8443/a.exe']:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):s.require_official_url(url)
        s.require_official_url(s.JLINK_URL);s.require_official_url('https://downloads.segger.com/file.exe')

    def test_download_requires_complete_exe_and_valid_signature(self):
        raw=b'MZ'+bytes(1024*1024)
        response=io.BytesIO(raw);response.url=s.JLINK_URL;response.headers={'Content-Length':str(len(raw))}
        opener=Mock();opener.open.return_value=response
        with tempfile.TemporaryDirectory() as tmp,patch.object(s,'signature',return_value={'status':'Valid','subject':'CN=SEGGER Microcontroller GmbH'}):
            result=s.download_jlink(tmp,True,opener=opener)
            self.assertEqual(result.read_bytes(),raw)
            meta=json.loads(result.with_suffix('.json').read_text())
            self.assertEqual(meta['sha256'],hashlib.sha256(raw).hexdigest())
            request=opener.open.call_args.args[0]
            self.assertEqual(request.get_method(),'POST');self.assertIn(b'accept_license_agreement=accepted',request.data)

    def test_html_and_bad_signature_never_become_cached_installers(self):
        for raw in [b'<html>terms</html>',b'MZ'+bytes(1024*1024)]:
            response=io.BytesIO(raw);response.url=s.JLINK_URL;response.headers={}
            opener=Mock();opener.open.return_value=response
            with tempfile.TemporaryDirectory() as tmp,patch.object(s,'signature',side_effect=ValueError('Firma rechazada')):
                with self.assertRaises(ValueError):s.download_jlink(tmp,True,opener=opener)
                self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_signature_must_be_valid_and_from_segger(self):
        for status,subject,accepted in [('Valid','CN=SEGGER Microcontroller GmbH, O=SEGGER Microcontroller GmbH',True),('Valid','CN=Other Publisher',False),('NotSigned','CN=SEGGER Microcontroller GmbH',False)]:
            result=SimpleNamespace(returncode=0,stdout=json.dumps(dict(status=status,subject=subject)))
            with patch.object(s.subprocess,'run',return_value=result) as run:
                if accepted:self.assertEqual(s.signature(Path("test';literal.exe"))['status'],'Valid')
                else:
                    with self.assertRaises(ValueError):s.signature(Path('test.exe'))
                self.assertIn('TQT_SIGNATURE_PATH',run.call_args.kwargs['env'])
                self.assertNotIn("test';literal.exe",run.call_args.args[0][-1])

    def test_local_install_is_verified_idempotent_and_does_not_replace_other_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'source.exe';source.write_bytes(b'MZ synthetic program')
            target=s.install_program(source,root/'local','1.1.0')
            self.assertEqual(target.read_bytes(),source.read_bytes())
            self.assertEqual(s.install_program(source,root/'local','1.1.0'),target)
            source.write_bytes(b'different build')
            with self.assertRaises(ValueError):s.install_program(source,root/'local','1.1.0')
            self.assertEqual(target.read_bytes(),b'MZ synthetic program')
            with self.assertRaises(ValueError):s.install_program(source,root/'local','../escape')

    def test_segger_installer_is_interactive_and_untrusted_file_is_not_started(self):
        with patch.object(s,'verified_installer',side_effect=ValueError('No válido')),patch.object(s.subprocess,'run') as run:
            with self.assertRaises(ValueError):s.launch_jlink_installer(Path('bad.exe'))
            run.assert_not_called()
        with patch.object(s,'verified_installer',return_value={}),patch.object(s.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run:
            self.assertEqual(s.launch_jlink_installer(Path('valid.exe')),0)
            script=run.call_args.args[0][-1]
            self.assertNotIn('-Silent',script);self.assertIn('-StartDLLUpdater=0',script);self.assertIn('-UpdateExisting=0',script)

    def test_per_user_jlink_install_is_detected_without_opening_probe(self):
        from firmware.r1_base_generica import programar_stm32 as stm
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'USERPROFILE':tmp}),patch.object(stm,'buscar_jlink',side_effect=SystemExit()):
            folder=Path(tmp)/'SEGGER/JLink_V999';folder.mkdir(parents=True);expected=folder/'JLink.exe';expected.write_bytes(b'MZ')
            self.assertEqual(s.find_jlink(),expected)


if __name__=='__main__':unittest.main()
