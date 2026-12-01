"""Envío SMTP: un corte de conexión tras transmitir el DATA completo no debe contarse como fallo (v1.3.x)."""
import smtplib
import unittest
from unittest import mock

from app.services import correo


class FakeSMTP(smtplib.SMTP):
    """Servidor SMTP falso sin red. `falla` = punto donde cierra la conexión: login, rcpt, data (tras el cuerpo), quit."""
    instancias = []

    def __init__(self, *a, falla=None, **k):
        smtplib.SMTP.__init__(self)
        self.falla, self.cmds, self.cuerpo, self.cerrado = falla, [], b"", False
        self.pend = []
        self.timeout = k.get("timeout")
        FakeSMTP.instancias.append(self)

    def connect(self, *a, **k):
        return (220, b"ok")

    def close(self):
        self.cerrado = True

    def send(self, s):
        if isinstance(s, str):
            s = s.encode()
        if self.cuerpo_activo:
            self.cuerpo += s
            if s.endswith(b"\r\n.\r\n"):
                self.cuerpo_activo = False
                self.pend.append("250" if self.falla != "data" else None)
            return
        self.cmds.append(s.decode().strip().split(" ")[0].upper())
        cmd = self.cmds[-1]
        if cmd == "DATA":
            self.cuerpo_activo = True
            self.pend.append("354")
        elif cmd == "QUIT":
            self.pend.append("221" if self.falla != "quit" else None)
        elif cmd == "RCPT" and self.falla == "rcpt":
            self.pend.append("550")
        else:
            self.pend.append("250")

    cuerpo_activo = False

    def getreply(self):
        r = self.pend.pop(0)
        if r is None:
            self.close()
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        return int(r), b"x"

    def ehlo(self, name=""):
        self.esmtp_features = {"auth": "plain"}
        self.does_esmtp = True
        return 250, b"ok"

    def login(self, u, p, **k):
        if self.falla == "login":
            self.close()
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
        self.cmds.append("LOGIN")
        return 235, b"ok"


ENV = {"TQT_SMTP_HOST": "smtp.test", "TQT_SMTP_PORT": "465", "TQT_SMTP_USER": "a@test.mx", "TQT_SMTP_PASSWORD": "x"}


class TestCorreoSmtp(unittest.TestCase):
    def enviar(self, falla=None):
        FakeSMTP.instancias.clear()
        mk = lambda *a, **k: FakeSMTP(*a, falla=falla, **k)
        with mock.patch.dict("os.environ", ENV), mock.patch.object(smtplib, "SMTP_SSL", mk), mock.patch.object(smtplib, "SMTP", mk):
            return correo.enviar("d@test.mx", "Asunto", "Hola", adjuntos=[("a.xlsx", b"PK" * 50, "application/octet-stream")])

    def test_ok(self):
        mid = self.enviar()
        self.assertTrue(mid.startswith("<") and mid.confirmado)
        self.assertEqual(FakeSMTP.instancias[0].cmds[-3:], ["RCPT", "DATA", "QUIT"])

    def test_corte_tras_data_es_entregado_sin_confirmacion(self):
        mid = self.enviar("data")
        self.assertIsInstance(mid, str)
        self.assertFalse(mid.confirmado)
        self.assertTrue(FakeSMTP.instancias[0].cuerpo.endswith(b"\r\n.\r\n"))
        self.assertEqual(FakeSMTP.instancias[0].cmds.count("DATA"), 1)   # sin reintento
        self.assertTrue(FakeSMTP.instancias[0].cerrado)

    def test_fallo_en_login_sigue_lanzando(self):
        with self.assertRaises(smtplib.SMTPServerDisconnected):
            self.enviar("login")
        self.assertNotIn("DATA", FakeSMTP.instancias[0].cmds)

    def test_rcpt_rechazado_sigue_lanzando(self):
        with self.assertRaises(smtplib.SMTPRecipientsRefused):
            self.enviar("rcpt")

    def test_fallo_en_quit_no_propaga(self):
        mid = self.enviar("quit")
        self.assertTrue(mid.confirmado)
        self.assertTrue(FakeSMTP.instancias[0].cerrado)


if __name__ == "__main__":
    unittest.main()
