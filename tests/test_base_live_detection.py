"""Pruebas puras/serial simulada y proceso local de prueba; sin tarjetas."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from station.base_programmer import live,detection


class LiveDetectionTests(unittest.TestCase):
    items=[dict(card=card,hw=hw,chip='ESP32') for card in ('R1','R2','R3') for hw in ('2.0','3.0','4.0') if card=='R1' or (card=='R2' and hw!='4.0') or (card=='R3' and hw=='4.0')]

    def test_stream_handles_partial_utf8_ansi_and_carriage_returns(self):
        out=[];reader=live.Lines(out.append)
        raw='\x1b[1AConexión\rWriting at 0x0000 45.5%\r\nHash of data verified.'.encode()
        for byte in raw:reader.feed(bytes([byte]))
        reader.feed(b'',final=True)
        self.assertEqual(out,['Conexión','Writing at 0x0000 45.5%','Hash of data verified.'])
        self.assertEqual(live.progress(out[1]),('Escribiendo · 45.5 %',45.5))
        self.assertIsNone(live.progress(out[2])[1],'Un hash parcial no es el éxito total')

    def test_log_is_emitted_while_child_is_running_not_at_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);target=folder/'worker.log';ack=folder/'ack'
            target.write_text('stale previous card\n')
            script="import sys,time;from pathlib import Path;p=Path(sys.argv[1]);a=Path(sys.argv[2]);p.write_text('Writing at 0x0000 25.0%\\n',encoding='utf-8');end=time.monotonic()+1.5\nwhile not a.exists() and time.monotonic()<end:time.sleep(.02)\nif not a.exists():sys.exit(5)\nwith p.open('a',encoding='utf-8') as f:f.write('Hash of data verified.\\n')"
            seen=[]
            def receive(line):
                seen.append(line)
                if '25.0%' in line:ack.touch()
            code=live.run([sys.executable,'-c',script,str(target),str(ack)],target,3,receive)
            self.assertEqual(code,0);self.assertEqual(len(seen),2)
            self.assertNotIn('stale',str(seen))

    def test_timeout_does_not_report_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(subprocess.TimeoutExpired):
                live.run([sys.executable,'-c','import time;time.sleep(5)'],Path(tmp)/'timeout.log',.1,lambda line:None)

    def test_usb_port_is_preferred_but_multiple_adapters_are_ambiguous(self):
        bt=SimpleNamespace(device='COM1',vid=None);usb=SimpleNamespace(device='COM3',vid=0x10c4)
        self.assertEqual(detection.port_choice([bt,usb]),'COM3')
        self.assertEqual(detection.port_choice([usb,SimpleNamespace(device='COM4',vid=0x1a86)]),'')
        self.assertEqual(detection.port_choice([]),'')

    def test_only_supported_consistent_complete_identity_selects_base(self):
        for card,hw in [('R1','2.0'),('R1','3.0'),('R2','3.0'),('R3','4.0')]:
            raw='TQT_INFO '+json.dumps(dict(nombre='TQT-'+card+'-V30-0000',hw=hw,fw='5.0'))
            self.assertEqual(detection.identity(raw,self.items),dict(card=card,hw=hw,chip='ESP32'))
            self.assertIsNone(detection.identity(raw[:-1],self.items))
        for value in [dict(nombre='ESP32',hw='3.0'),dict(nombre='TQT-R2-V40-0000',hw='4.0'),dict(nombre='TQT-R3-V30-0000',hw='3.0'),dict(nombre='TQT-R1-V30-0000',perfil='TQT_R2_V30_0000',hw='3.0')]:
            self.assertIsNone(detection.identity('TQT_INFO '+json.dumps(value),self.items))
        self.assertIsNone(detection.identity('boot:0x3\nwaiting for download\n',self.items))

    def test_probe_sends_only_info_and_releases_port(self):
        device=Mock();device.read.return_value=b'TQT_INFO {"nombre":"TQT_R1_V30_0000","hw":"3.0"}\n'
        with patch('serial.Serial',return_value=device):
            result=detection.probe('COM3',self.items,threading.Event())
        self.assertEqual(result['card'],'R1');device.write.assert_called_once_with(b'INFO\n')
        self.assertFalse(device.dtr);self.assertFalse(device.rts);device.close.assert_called_once()
        device=Mock();device.open.side_effect=OSError('Puerto ocupado')
        with patch('serial.Serial',return_value=device):
            with self.assertRaises(OSError):detection.probe('COM3',self.items,threading.Event())
        device.close.assert_called_once();device.write.assert_not_called()


if __name__=='__main__':unittest.main()
