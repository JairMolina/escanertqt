"""CLI real de esptool con ROM simulada; no abre puertos ni escribe hardware."""
import contextlib
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from station.base_programmer import core


@unittest.skipUnless(importlib.util.find_spec('esptool'), 'Requiere entorno de compilación con esptool 5.1.0')
class EspSerialTransportTests(unittest.TestCase):
    def setUp(self):
        import esptool
        self.tool=esptool
        self.assertEqual(esptool.__version__,'5.1.0')
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name);self.image=self.folder/'base.bin';self.image.write_bytes(b'fake flash payload')
        self.baud=115200;self.connections=[];self.writes=0
        self.rom=SimpleNamespace(CHIP_NAME='ESP32',IS_STUB=False,secure_download_mode=False,
            _port=SimpleNamespace(port='COM3',close=lambda:None),
            get_chip_description=lambda:'ESP32-D0WD-V3',get_chip_features=lambda:[],
            get_crystal_freq=lambda:40,get_usb_mode=lambda:None,
            change_baud=self.change_baud,soft_reset=lambda _:None)

    def change_baud(self,baud):self.baud=baud

    def connect(self,ports,**options):
        baud=options['initial_baud'];self.connections.append(baud)
        if baud!=self.baud:raise self.tool.FatalError('No serial data received: ROM conserva otro baud')
        self.rom.IS_STUB=False
        return self.rom

    def stub(self,esp):esp.IS_STUB=True;return esp

    def write(self,esp,files,**options):
        self.assertTrue(options['erase_all'])
        self.assertEqual(files[0][0],0)
        self.assertEqual(Path(files[0][1].name),self.image)
        self.writes+=1

    def cli(self,args,target):
        with target.open('w',encoding='utf-8') as out,contextlib.redirect_stdout(out),contextlib.redirect_stderr(out), \
             patch.object(self.tool,'get_default_connected_device',side_effect=self.connect), \
             patch.object(self.tool,'run_stub',side_effect=self.stub), \
             patch.object(self.tool,'read_mac',side_effect=lambda esp:print('MAC: 02:00:00:00:00:64')), \
             patch.object(self.tool,'attach_flash'),patch.object(self.tool,'write_flash',side_effect=self.write):
            try:self.tool.main(args)
            except self.tool.FatalError as exc:print(str(exc));return 1
        return 0

    def process(self,command,**options):
        index=command.index('--esp-worker')
        return SimpleNamespace(returncode=self.cli(command[index+2:],Path(command[index+1])))

    def test_previous_mac_baud_reproduces_failure_before_flash(self):
        args=['--chip','esp32','--port','COM3','--baud','460800','--before','no-reset','--after','no-reset','--no-stub','read-mac']
        self.assertEqual(self.cli(args,self.folder/'old-mac.log'),0)
        self.assertEqual(self.baud,460800)
        with patch.object(core.subprocess,'run',side_effect=self.process):
            with self.assertRaisesRegex(RuntimeError,'No serial data received'):
                core.esptool('COM3',self.image,self.folder)
        self.assertEqual(self.writes,0)

    def test_identification_then_flash_reconnects_without_manual_reset(self):
        with patch.object(core.subprocess,'run',side_effect=self.process):
            self.assertEqual(core.esptool('COM3',self.image,self.folder,read_mac=True),'02:00:00:00:00:64')
            self.assertEqual(self.baud,115200,'La identificación debe conservar el baud ROM entre procesos')
            self.assertEqual(self.writes,0,'Identificar nunca debe borrar ni escribir flash')
            core.esptool('COM3',self.image,self.folder)
        self.assertEqual(self.connections,[115200,115200])
        self.assertEqual(self.writes,1)
        self.assertEqual(self.baud,460800)


if __name__=='__main__':unittest.main()
