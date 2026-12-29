"""v1.4.149: /dymo, ventana de lote de R3: ver aprobadas e impresas, filtrar, elegir varias y registrar la marca."""
import pathlib
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[1] / "app" / "static"


class DymoR3AprobadasUi(unittest.TestCase):
    def setUp(self):
        self.html = (RAIZ / "dymo_preview.html").read_text(encoding="utf-8")
        self.js = (RAIZ / "js" / "dymo.js").read_text(encoding="utf-8")
        self.hoja = self.js.split("function hojaLoteR3(")[1].split("$('btnR3Print').addEventListener")[0]

    def test_sin_boton_nuevo_y_ambos_botones_usan_la_ventana_de_lote(self):
        self.assertNotIn("btnR3Aprobadas", self.html + self.js)
        for ident in ('id="btnR3Print"', 'id="btnR3PrintAprob"'):
            self.assertIn(ident, self.html)
        self.assertIn("hojaLoteR3(); return;", self.js)
        self.assertIn("hojaLoteR3(true); return;", self.js)

    def test_filtros_insignias_y_contador(self):
        for texto in ("'Todas'", "'Aprobadas'", "'Aprobadas pendientes'", "'Ya impresas'", "Solo aprobadas sin imprimir",
                      "Solo programadas", "Solo de tarjetas", "Solo sueltas", "Marcar todas", "Quitar todas",
                      "T.badge('Aprobada', 'ok')", "también se imprime", "'aria-live': 'polite'", "'aria-pressed'"):
            self.assertIn(texto, self.hoja)
        self.assertIn("`Impresa ${f}`", self.js)

    def test_datos_frescos_y_seleccion_inicial(self):
        self.assertIn("Promise.all([pedirMarcas(), pedirAprob()])", self.hoja)
        self.assertIn("} else todas.filter(pendienteAprobada).forEach", self.hoja)
        self.assertIn("No se marcó ninguna", self.hoja)
        self.assertIn("apiR3('/api/dymo/r3/impresas')", self.js)
        self.assertNotIn("/api/dymo/r3/aprobadas", self.js)

    def test_marca_solo_r3_en_las_tres_vias_y_sin_tandas_dobles(self):
        self.assertIn("if (!/^TQT-R3-/.test(nombre)) return", self.js)
        cuerpo = self.js.split("async function imprimirR3(")[1].split("async function imprimirParesR3(")[0]
        self.assertEqual(cuerpo.count("await marcarR3(it.nombre, aprobada)"), 2)   # compartida y DYMO Connect
        self.assertIn("() => confirmarR3(it.nombre, aprobada)", cuerpo)   # navegador: pregunta antes de registrar
        self.assertIn("if (state.busy) return;", self.js.split("async function imprimirParesR3(")[1][:200])


if __name__ == "__main__":
    unittest.main()
