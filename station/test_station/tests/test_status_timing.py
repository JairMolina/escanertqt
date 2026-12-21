"""v0.6.3: sin retardo especial de Status, ACK prioritario y barrera S29 intacta."""
import threading
import time
import unittest
from tqtstation.serial_port import SerialLink
from tqtstation.reporting import report_html


class Port:
    def __init__(self):
        self.is_open = True
        self.writes = []
    def write(self, payload):
        self.writes.append((time.monotonic(), payload))
        return len(payload)
    def flush(self): pass


# Respuesta real de la R1 0128 (FW 5.0) a $SMSG=Status, 2026-12-21.
S38 = ('AT$POST=1,0,"S38|BLK;0|OUT1;0|OUT2;0|OUT3;1|INT1;0|INT2;0|INT3;0|EST1;0|EST2;0|EST3;0|MOTOR;0|SEN_MOT;0|TIEMPO;0'
       '|DBG;0|VIVA;1|TQT;3|ON;0|OFF;1|PB;1|err;0|RESET;1|VER;5.0|HW;3.0|MOV;0|AMP;0.0|AMPMAX;4.0|DIR;2|CAUSA;0|MS;0'
       '|MSPICO;0|MSREF;0|SAL;0|Mensaje;2.0|IDR;0115|MACR;8C:8C:29:C3:D6:9A|ID;0128|MAC;8c:8c:29:c3:f7:12|CRC;EB73"')


class PortRX(Port):
    """Entrega una línea y, ya procesada, anota si la consulta sigue pendiente y detiene el lector."""
    def __init__(self, trama, link):
        super().__init__()
        self.datos, self.link, self.in_waiting = [(trama + '\r\n').encode()], link, 512
    def read(self, n):
        if self.datos:
            d = self.datos[0]
            self.datos = [d[n:]] if d[n:] else []
            return d[:n]
        self.link.pendiente_al_terminar = self.link._pending_status.is_set()
        self.link._running.clear()
        return b''


class StatusTimingTests(unittest.TestCase):
    def link(self, quiet=.025):
        logs=[]
        link=SerialLink(lambda x:None, logs.append)
        link._serial=Port()
        link._running.set()
        link.command_quiet_s=quiet
        return link,logs

    def test_no_extra_status_delay_attribute(self):
        link,_=self.link()
        self.assertFalse(hasattr(link,'status_quiet_s'))

    def test_status_uses_same_guard_as_other_commands(self):
        link,_=self.link(.060)
        link.send(b'$SMSG=ON\r\n')
        t1=link._serial.writes[-1][0]
        link.send(b'$SMSG=Status\r\n')
        t2=link._serial.writes[-1][0]
        self.assertGreaterEqual(t2-t1,.055)
        self.assertLess(t2-t1,.25)

    def test_status_uses_rx_guard_not_one_second(self):
        link,_=self.link(.05)
        link._last_rx=time.monotonic()
        started=time.monotonic()
        link.send(b'$SMSG=Status\r\n')
        elapsed=time.monotonic()-started
        self.assertGreaterEqual(elapsed,.045)
        self.assertLess(elapsed,.30)

    def test_ack_has_priority_when_status_pending(self):
        link,_=self.link(.9)
        link._pending_status.set()
        started=time.monotonic()
        link.send(b'$OK\r\n')
        self.assertLess(time.monotonic()-started,.2)
        self.assertEqual(link._serial.writes[-1][1],b'$OK\r\n')
        self.assertTrue(link._pending_status.is_set())

    def test_pending_status_blocks_next_motor_command_until_s29(self):
        link,_=self.link(.02)
        link.send(b'$SMSG=Status\r\n')
        done=threading.Event()
        def worker():
            link.send(b'$SMSG=OFF\r\n')
            done.set()
        thread=threading.Thread(target=worker)
        thread.start()
        time.sleep(.07)
        self.assertFalse(done.is_set())
        self.assertEqual([v for t,v in link._serial.writes],[b'$SMSG=Status\r\n'])
        link._pending_status.clear() # llegada del S29 válido
        thread.join(2)
        self.assertTrue(done.is_set())
        self.assertEqual(link._serial.writes[-1][1],b'$SMSG=OFF\r\n')

    def _leer(self, trama):
        """Pasa una línea por el lector real y devuelve (enlace, líneas aceptadas)."""
        lineas = []
        link = SerialLink(lineas.append, lambda t: None)
        link.ack_delay_s = 0
        link._serial = PortRX(trama, link)
        link._running.set()
        link._pending_status.set()
        lector = threading.Thread(target=link._read)
        lector.start()
        lector.join(3)
        self.assertFalse(lector.is_alive())
        return link, lineas

    def test_s38_fw50_libera_la_consulta_pendiente(self):
        """v1.4.145: con R1 FW 5.0 la respuesta es S38; antes la consulta quedaba pendiente para siempre."""
        for trama in (S38, S38.replace('"S38|', '"S30|'), S38.replace('"S38|', '"S29|')):
            link, lineas = self._leer(trama)
            self.assertEqual(lineas, [trama])
            self.assertFalse(link.pendiente_al_terminar, trama[:20])

    def test_s38_incompleta_no_libera_ni_sirve_de_evidencia(self):
        for trama in (S38[:-1], S38.replace('|MAC;8c:8c:29:c3:f7:12', '')):
            link, lineas = self._leer(trama)
            self.assertEqual(lineas, [])
            self.assertTrue(link.pendiente_al_terminar)

    def test_report_displays_zero_extra_status_and_guard(self):
        report={'report_schema':'tqt-station/0.6.3','date':'2026-10-13T13:00:00-06:00',
                'card':'TQT_R1_V30_0036','result':'aprobado',
                'serial_timing':{'ack_delay_ms':180,'status_quiet_ms':0,'command_quiet_ms':300},
                'steps':[],'communication_quality':{},'serial_health':{},'inventory_check':{},'warnings':[]}
        html=report_html(report)
        self.assertIn('Espera adicional Status</th><td>0 ms',html)
        self.assertIn('Guardia de canal</th><td>300 ms',html)
        self.assertIn('Espera ACK configurada</th><td>180 ms',html)
        self.assertIn('TEST STATION v0.6.3',html)

if __name__=='__main__': unittest.main()
