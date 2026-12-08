"""v1.4.130: la vista de Programacion R1/R3 compara el HW de la placa contra la LISTA de HW de un FW multi-HW
(«2.0,3.0,4.0»). Antes comparaba el texto completo y una R1 HW 3.0 con 4.4 salia «Actualizada» aunque la 5.0 estaba aprobada."""
import _aislamiento  # noqa: F401  (debe ser lo primero)
import re
import unittest
from pathlib import Path

from app.services import stm32_firmware as sf

JS = (Path(__file__).resolve().parents[1] / 'app' / 'static' / 'js' / 'stm32_programacion.js').read_text(encoding='utf-8')


def hw_key(hw):   # espejo de hwKey en stm32_programacion.js
    return re.sub(r'\.', '', re.sub(r'^V', '', str(hw or ''), flags=re.I))


def hw_match(lista, hw):   # espejo de hwMatch
    return any(x.strip() and hw_key(x.strip()) == hw_key(hw) for x in str(lista or '').split(','))


class FwMultiHwEstadoTests(unittest.TestCase):
    def test_la_vista_usa_la_lista_de_hw(self):
        self.assertIn('hwMatch(f.hw, hw)', JS)
        self.assertNotIn('hwKey(f.hw) === hwKey(hw)', JS)
        self.assertIn(".split(',').some(", JS)

    def test_espejo_coincide_con_el_servidor(self):
        for lista in ('3.0', '2.0', '2.0,3.0,4.0', '4.0'):
            for hw in ('20', '30', '40', '3.0', 'V30'):
                if not hw.upper().startswith('V'):
                    self.assertEqual(hw_match(lista, hw), sf.hw_match(lista, hw), (lista, hw))
        self.assertTrue(hw_match('2.0,3.0,4.0', '30'))
        self.assertFalse(hw_match('2.0', '30'))


if __name__ == '__main__':
    unittest.main()
