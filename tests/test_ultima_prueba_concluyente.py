"""v1.4.107: una prueba posterior no_verificada/interrumpida no anula una aprobada (FINALIZADA, etiqueta Aprobada, migración R3);
una fallida posterior sí."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import itertools
import unittest

from app.database import db

from test_r3_aprobada_finalizada import TestR3AprobadaFinalizada as _Base

CLAVE = "r3_aprobadas_ultima_concluyente_v1_4_107"


class TestUltimaConcluyente(_Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        g = _Base._tarjeta.__globals__
        cls._serie_previa = g['_serie']
        g['_serie'] = itertools.count(9500)

    @classmethod
    def tearDownClass(cls):
        _Base._tarjeta.__globals__['_serie'] = cls._serie_previa
        super().tearDownClass()

    def _estado(self, tid):
        return db.get_tarjeta_by_id(tid)

    def test_no_verificada_posterior_no_anula_pero_fallida_si(self):
        a, _, _, _ = self._tarjeta()
        self._prueba_tqt(a, "aprobado")
        self._prueba_tqt(a, "no_verificado")
        self._prueba_tqt(a, "no_verificado")
        b, _, _, _ = self._tarjeta()
        self._prueba_tqt(b, "aprobado")
        self._prueba_tqt(b, "fallido")
        with db.get_db() as c:
            fin = {r["id"]: r for r in c.execute(
                f"SELECT t.id, {db._SQL_TQT_APROBADA} AS ok FROM tarjetas_produccion t WHERE t.id IN (?,?)", (a, b))}
        self.assertTrue(fin[a]["ok"], "no_verificado posterior no debe anular la aprobada")
        self.assertFalse(fin[b]["ok"], "una fallida posterior sí anula")
        self.assertEqual(self.c.get(f"/api/dymo/label/{a}/xml", params={"aprobada": "true", "tipo": "label"}).status_code, 200)
        self.assertEqual(self.c.get(f"/api/dymo/label/{b}/xml", params={"aprobada": "true"}).status_code, 403)

    def test_migracion_una_vez(self):
        a, _, _, r3a = self._tarjeta()
        self._prueba_tqt(a, "aprobado")
        self._prueba_tqt(a, "no_verificado")
        b, _, _, r3b = self._tarjeta()
        self._prueba_tqt(b, "aprobado")
        self._prueba_tqt(b, "fallido")
        with db.get_db() as c:
            c.execute("UPDATE pcb_inventario SET aprobada=0 WHERE id IN (?,?)", (r3a, r3b))
            c.execute("DELETE FROM ajustes WHERE clave=?", (CLAVE,))
            db._aprobar_r3_ultima_concluyente(c)
            ap = {r["id"]: r["aprobada"] for r in c.execute("SELECT id, aprobada FROM pcb_inventario WHERE id IN (?,?)", (r3a, r3b))}
            c.execute("UPDATE pcb_inventario SET aprobada=0 WHERE id=?", (r3a,))
            db._aprobar_r3_ultima_concluyente(c)
            otra = c.execute("SELECT aprobada FROM pcb_inventario WHERE id=?", (r3a,)).fetchone()[0]
        self.assertTrue(ap[r3a]); self.assertFalse(ap[r3b]); self.assertFalse(otra, "no se repite")


for _n in [n for n in dir(_Base) if n.startswith("test_")]:
    if not hasattr(TestUltimaConcluyente.__dict__.get(_n), "__call__"):
        setattr(TestUltimaConcluyente, _n, None)

if __name__ == "__main__":
    unittest.main()
