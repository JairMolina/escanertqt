"""v1.4.132: al refrescar en vivo, las tablas del monitor conservan el desplazamiento (no regresan arriba)."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / 'app' / 'static' / 'js'


class MonitorScrollTests(unittest.TestCase):
    def test_pintar_tabla_conserva_scroll(self):
        s = (JS / 'escritorio.js').read_text(encoding='utf-8')
        cuerpo = s[s.index('function pintarTabla'):s.index('function alternarOrden')]
        self.assertIn("prev.scrollTop", cuerpo)
        self.assertIn("nueva.scrollTop = top", cuerpo)
        self.assertIn("preventScroll: true", cuerpo)
        self.assertLess(cuerpo.index('prev.scrollTop'), cuerpo.index('host.replaceChildren(tabla(o))'))

    def test_panel_tarjetas_conserva_scroll(self):
        s = (JS / 'sec_tarjetas.js').read_text(encoding='utf-8')
        self.assertIn("panel.scrollTop = panelTop", s)


if __name__ == '__main__':
    unittest.main()
