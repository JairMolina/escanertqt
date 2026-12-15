"""v1.4.139: secciones plegables de Caiquén (HTML válido para el JS que las recuerda)."""
import re
import unittest
from pathlib import Path

ESTATICOS = Path(__file__).resolve().parents[1] / "app" / "static"


class TestCaiquenPlegar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ESTATICOS / "caiquen.html").read_text(encoding="utf-8")

    def test_claves_e_ids_unicos(self):
        for patron in (r'data-pl="([^"]+)"', r'\sid="([^"]+)"'):
            vistos = re.findall(patron, self.html)
            self.assertTrue(vistos)
            self.assertEqual(len(vistos), len(set(vistos)), patron)

    def test_plegables_balanceados(self):
        self.assertEqual(self.html.count("<details"), self.html.count("</details>"))
        self.assertEqual(self.html.count("<details"), self.html.count("<summary>"))

    def test_plegar_se_carga_antes_que_las_vistas(self):
        orden = [self.html.index(f"/static/js/caiquen{n}.js") for n in ("", "_plegar", "_lote", "_recibir", "_emparejar", "_dashboard")]
        self.assertEqual(orden, sorted(orden))

    def test_ids_que_usa_el_js_existen(self):
        for js in ("recibir", "recibir212", "emparejar"):
            codigo = (ESTATICOS / "js" / f"caiquen_{js}.js").read_text(encoding="utf-8")
            for i in set(re.findall(r"\$\('(\w+)'\)", codigo)):
                self.assertIn(f'id="{i}"', self.html, f"{js}: {i}")


if __name__ == "__main__":
    unittest.main()
