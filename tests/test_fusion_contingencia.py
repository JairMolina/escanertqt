"""Fusión de la base local de contingencia con producción (scripts/fusion_contingencia.py). Datos sintéticos."""
import _aislamiento  # noqa: F401  (primera línea: BD temporal)

import importlib.util
import json
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.config import settings

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("fusion_contingencia", RAIZ / "scripts" / "fusion_contingencia.py")
fc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fc)

_s2 = importlib.util.spec_from_file_location("asegurar_esquema", RAIZ / "scripts" / "asegurar_esquema.py")
esquema = importlib.util.module_from_spec(_s2)
_s2.loader.exec_module(esquema)


def _esquema(destino):
    """Base vacía con el esquema real de la web (todas las tablas de todos los módulos)."""
    esquema.main()
    s = sqlite3.connect(settings.DB_PATH)
    d = sqlite3.connect(destino)
    s.backup(d)
    d.execute("PRAGMA foreign_keys=OFF")
    for (t,) in d.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
        if t != "lotes_mensuales":   # la BD de pruebas se comparte con otras clases
            d.execute(f"DELETE FROM {t}")
    d.execute("DELETE FROM lotes_mensuales WHERE id<>(SELECT MIN(id) FROM lotes_mensuales)")
    d.execute("UPDATE lotes_mensuales SET id=1")
    d.execute("DELETE FROM inv_tqtr_tarjetas_borradas")
    d.commit(); d.close(); s.close()


class Fusion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir0 = Path(tempfile.mkdtemp(prefix="fusion_", dir=_aislamiento.TMP))
        cls.molde = cls.dir0 / "molde.db"
        _esquema(cls.molde)

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=self.dir0))
        self.local, self.base, self.prod = self.d / "local.db", self.d / "base.db", self.d / "prod.db"
        shutil.copy(self.molde, self.local)
        # Punto común: placas 1-6 (1,2 en la tarjeta 1; 3 en la tarjeta 2; 4-6 libres)
        self.sql(self.local, *[(f"INSERT INTO pcb_inventario(id,tipo,version,serie,nombre,mac,estado_ciclo,nota) VALUES({i},'R1','V2','000{i}','P{i}',"
                                f"'02:00:00:00:00:0{i}','{'ASIGNADA' if i < 4 else 'DISPONIBLE'}','')") for i in range(1, 7)],
                 "INSERT INTO tarjetas_produccion(id,lote_id,id_tarjeta_num,pcb_r1_id,pcb_r2_id) VALUES(1,1,'0001',1,2)",
                 "INSERT INTO tarjetas_produccion(id,lote_id,id_tarjeta_num,pcb_r1_id) VALUES(2,1,'0002',3)",
                 "INSERT INTO usuarios(email,hash,activo,debe_cambiar,creado,rol,modulos) VALUES('a@x','h',1,0,'2026','general','')")
        shutil.copy(self.local, self.prod)
        fc.preparar(self.local, self.base)

    def sql(self, ruta, *ss):
        c = sqlite3.connect(ruta)
        for s in ss:
            c.execute(s)
        c.commit(); c.close()

    def uno(self, ruta, s):
        c = sqlite3.connect(ruta)
        r = c.execute(s).fetchall()
        c.close()
        return r

    def fusionar(self, vivo=True):
        paq = self.d / "cambios.db"
        fc.exportar(self.base, self.local, paq)
        antes = self.prod.read_bytes()
        rep = fc.aplicar(paq, self.prod, self.d / "sim")
        self.assertEqual(antes, self.prod.read_bytes(), "la simulación no debe cambiar la base")
        if vivo:
            real = fc.aplicar(paq, self.prod, self.d / "rep", True, self.d / "antes.db")
            self.assertEqual(rep["resumen"], real["resumen"])
            self.assertEqual(fc.verificar(paq, self.d / "antes.db", self.prod), [])
            self.assertEqual(real["incongruencias_nuevas"], 0)
        return rep

    # ------------------------------------------------------------------
    def test_todas_las_tablas_de_la_web_tienen_regla(self):
        c = sqlite3.connect(self.molde)
        t = set(fc.tablas(c)); c.close()
        self.assertEqual(t - set(fc.ORDEN) - fc.EXCLUIDAS, set())
        self.assertEqual(set(fc.ORDEN) & fc.EXCLUIDAS, set())
        for hija, refs in fc.REFS.items():
            for padre in refs.values():
                if padre in fc.ORDEN:
                    self.assertLess(fc.ORDEN.index(padre), fc.ORDEN.index(hija))

    def test_r3_impresas_sin_tabla_en_la_base_y_misma_fila_en_produccion(self):
        ins = "INSERT INTO dymo_r3_impresas(nombre,impresa_en,impresa_por,veces) VALUES"
        self.sql(self.base, "DROP TABLE dymo_r3_impresas")   # la foto base es anterior a la tabla
        self.sql(self.local, ins + "('TQT-R3-V30-0001','2026-12-29 10:00:00','local',1)",
                 ins + "('TQT-R3-V30-0002','2026-12-29 10:00:00','local',1)")
        self.sql(self.prod, ins + "('TQT-R3-V30-0002','2026-12-28 09:00:00','prod',3)")
        rep = self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT nombre,impresa_por,veces FROM dymo_r3_impresas ORDER BY nombre"),
                         [("TQT-R3-V30-0001", "local", 1), ("TQT-R3-V30-0002", "prod", 3)])   # gana producción
        self.assertTrue(rep["resumen"])

    def test_llaves_declaradas_estan_en_refs(self):
        c = sqlite3.connect(self.molde)
        for t in fc.ORDEN:
            for r in c.execute(f"PRAGMA foreign_key_list({t})"):
                self.assertEqual(fc.REFS.get(t, {}).get(r[3]), r[2], f"{t}.{r[3]}")
        c.close()

    def test_sin_cambios_no_hace_nada(self):
        self.assertEqual(self.fusionar()["resumen"], {})

    def test_agrega_lo_local_y_conserva_lo_de_produccion(self):
        self.sql(self.local, "INSERT INTO pcb_inventario(tipo,version,serie,nombre,mac,estado_ciclo) VALUES('R1','V2','0100','L','02:00:00:00:01:00','ASIGNADA')",
                 "INSERT INTO tarjetas_produccion(lote_id,id_tarjeta_num,pcb_r1_id) VALUES(1,'0100',5000001)",
                 "INSERT INTO escaneos(evento,detalle) VALUES('X','local')")
        self.sql(self.prod, "INSERT INTO pcb_inventario(tipo,version,serie,nombre,mac,estado_ciclo) VALUES('R1','V2','0200','P','02:00:00:00:02:00','ASIGNADA')",
                 "INSERT INTO tarjetas_produccion(lote_id,id_tarjeta_num,pcb_r1_id) VALUES(1,'0200',7)",
                 "INSERT INTO escaneos(evento,detalle) VALUES('X','prod')")
        self.assertEqual(self.fusionar()["por_revisar"], [])
        self.assertEqual(self.uno(self.prod, "SELECT id,id_tarjeta_num,pcb_r1_id FROM tarjetas_produccion ORDER BY id"),
                         [(1, "0001", 1), (2, "0002", 3), (3, "0200", 7), (5000001, "0100", 5000001)])
        self.assertEqual(self.uno(self.prod, "SELECT detalle FROM escaneos ORDER BY id"), [("prod",), ("local",)])
        self.sql(self.prod, "INSERT INTO escaneos(evento) VALUES('despues')")   # la numeración sigue sin repetirse
        self.assertGreater(self.uno(self.prod, "SELECT MAX(id) FROM escaneos")[0][0], 5000001)

    def test_editada_en_ambos_gana_produccion(self):
        self.sql(self.local, "UPDATE pcb_inventario SET nota='local' WHERE id=4", "UPDATE pcb_inventario SET nota='solo local' WHERE id=5",
                 "UPDATE pcb_inventario SET nota='local' WHERE id=6")
        self.sql(self.prod, "UPDATE pcb_inventario SET nota='prod' WHERE id=4", "UPDATE pcb_inventario SET firmware='4.4' WHERE id=6")
        rep = self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT nota,firmware FROM pcb_inventario WHERE id>3 ORDER BY id"),
                         [("prod", None), ("solo local", None), ("local", "4.4")])
        self.assertEqual([x["columnas"] for x in rep["por_revisar"]], [["nota"]])
        self.assertEqual(len(rep["combinadas"]), 1)

    def test_misma_placa_en_ambos_no_se_duplica_y_sus_hijos_la_siguen(self):
        for r in (self.local, self.prod):
            self.sql(r, "INSERT INTO pcb_inventario(tipo,version,serie,nombre,mac,estado_ciclo) VALUES('R1','V2','0300','N','02:00:00:00:03:00','DISPONIBLE')")
        self.sql(self.local, "INSERT INTO esp32_unit_keys(pcb,secret,created) VALUES(5000001,x'" + "00ff" * 16 + "',1)")
        self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT id FROM pcb_inventario WHERE serie='0300'"), [(7,)])
        self.assertEqual(self.uno(self.prod, "SELECT pcb,secret FROM esp32_unit_keys"), [(7, b"\x00\xff" * 16)])

    def test_mismo_numero_de_tarjeta_con_otras_placas_queda_por_revisar(self):
        self.sql(self.local, "UPDATE pcb_inventario SET estado_ciclo='ASIGNADA' WHERE id=4",
                 "INSERT INTO tarjetas_produccion(lote_id,id_tarjeta_num,pcb_r1_id) VALUES(1,'0050',4)",
                 "INSERT INTO pruebas_historial(tarjeta_id) VALUES(5000001)")
        self.sql(self.prod, "UPDATE pcb_inventario SET estado_ciclo='ASIGNADA' WHERE id=5",
                 "INSERT INTO tarjetas_produccion(lote_id,id_tarjeta_num,pcb_r1_id) VALUES(1,'0050',5)")
        rep = self.fusionar()
        self.assertEqual({x["tabla"] for x in rep["por_revisar"]}, {"tarjetas_produccion", "pruebas_historial", "pcb_inventario"})
        self.assertEqual(self.uno(self.prod, "SELECT pcb_r1_id FROM tarjetas_produccion WHERE id_tarjeta_num='0050'"), [(5,)])
        self.assertEqual(self.uno(self.prod, "SELECT estado_ciclo FROM pcb_inventario WHERE id=4"), [("DISPONIBLE",)])   # sin mitades

    def test_misma_placa_usada_en_tarjetas_distintas(self):
        for r, n in ((self.local, "0060"), (self.prod, "0061")):
            self.sql(r, "UPDATE pcb_inventario SET estado_ciclo='ASIGNADA' WHERE id=4",
                     f"INSERT INTO tarjetas_produccion(lote_id,id_tarjeta_num,pcb_r1_id) VALUES(1,'{n}',4)")
        self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT id_tarjeta_num FROM tarjetas_produccion WHERE pcb_r1_id=4"), [("0061",)])

    def test_desemparejar_y_volver_a_emparejar(self):
        self.sql(self.local, "DELETE FROM tarjetas_produccion WHERE id=2",
                 "INSERT INTO tarjetas_produccion(lote_id,id_tarjeta_num,pcb_r1_id) VALUES(1,'0070',3)")
        self.assertEqual(self.fusionar()["por_revisar"], [])
        self.assertEqual(self.uno(self.prod, "SELECT id_tarjeta_num FROM tarjetas_produccion WHERE pcb_r1_id=3"), [("0070",)])
        self.assertEqual(self.uno(self.prod, "SELECT COUNT(*) FROM tarjetas_produccion WHERE id=2"), [(0,)])

    def test_borrada_en_local_pero_modificada_o_usada_en_produccion_se_conserva(self):
        self.sql(self.local, "DELETE FROM tarjetas_produccion WHERE id=2", "UPDATE pcb_inventario SET estado_ciclo='DISPONIBLE' WHERE id=3")
        self.sql(self.prod, "UPDATE tarjetas_produccion SET fecha_real='2026-12-18' WHERE id=2")
        rep = self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT fecha_real FROM tarjetas_produccion WHERE id=2"), [("2026-12-18",)])
        self.assertEqual(self.uno(self.prod, "SELECT estado_ciclo FROM pcb_inventario WHERE id=3"), [("ASIGNADA",)])
        self.assertEqual(len(rep["por_revisar"]), 2)

    def test_borrada_con_hijo_nuevo_en_produccion_se_conserva(self):
        self.sql(self.local, "DELETE FROM tarjetas_produccion WHERE id=2", "UPDATE pcb_inventario SET estado_ciclo='DISPONIBLE' WHERE id=3")
        self.sql(self.prod, "INSERT INTO pruebas_historial(tarjeta_id) VALUES(2)")
        self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT COUNT(*) FROM tarjetas_produccion WHERE id=2"), [(1,)])

    def test_borrada_en_produccion_y_editada_en_local(self):
        self.sql(self.local, "UPDATE pcb_inventario SET nota='x' WHERE id=6")
        self.sql(self.prod, "DELETE FROM pcb_inventario WHERE id=6")
        self.assertIn("ya no existe", self.fusionar()["por_revisar"][0]["motivo"])

    def test_intercambio_de_valores_unicos(self):
        self.sql(self.local, "UPDATE tarjetas_produccion SET pcb_r1_id=NULL WHERE id=2", "UPDATE tarjetas_produccion SET pcb_r1_id=3 WHERE id=1",
                 "UPDATE pcb_inventario SET estado_ciclo='DISPONIBLE' WHERE id=1")
        self.assertEqual(self.fusionar()["por_revisar"], [])
        self.assertEqual(self.uno(self.prod, "SELECT pcb_r1_id FROM tarjetas_produccion ORDER BY id"), [(3,), (None,)])

    def test_caiquen_212_con_la_misma_serie_asignada_en_ambos(self):
        for r, en in ((self.local, "2026-12-22"), (self.prod, "2026-12-16")):
            self.sql(r, f"INSERT INTO caiquen_212_sueltos(serie,serie_origen,creado_en) VALUES('X00016','interna','{en}')")
        rep = self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT serie,creado_en FROM caiquen_212_sueltos"), [("X00016", "2026-12-16")])
        self.assertEqual(len(rep["por_revisar"]), 1)

    def test_caiquen_pareja_retenida_devuelve_el_212(self):
        for r in (self.local, self.prod, self.base):
            self.sql(r, "INSERT INTO caiquen_212_sueltos(id,serie,creado_en) VALUES(1,'00009','2026-12-01')",
                     "INSERT INTO caiquen_pcb(id,nombre,version,serie,codigo_qr,lote,estado,nota) VALUES(1,'CQ-V1-0001','V1','0001','q','','RECIBIDA','')")
        self.sql(self.local, "DELETE FROM caiquen_212_sueltos", "INSERT INTO caiquen_parejas(pcb_id,serie) VALUES(1,'00009')")
        self.sql(self.prod, "INSERT INTO caiquen_parejas(pcb_id,serie) VALUES(1,'00077')")
        self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT serie FROM caiquen_212_sueltos"), [("00009",)])
        self.assertEqual(self.uno(self.prod, "SELECT serie FROM caiquen_parejas"), [("00077",)])

    def test_pruebas_del_agente_local(self):
        self.sql(self.local, "INSERT INTO stm32_stations(id,name,token_hash,owner,last_seen) VALUES('est','Rasp','secreto','a@x',9)",
                 "INSERT INTO tqt_test_runs(id,station,tarjeta_id,operator,state,created,updated,inventory,cancel,origin) VALUES('r1','est',1,'a','finished',1,1,'{}',0,'web')",
                 "INSERT INTO tqt_test_runs(id,station,tarjeta_id,operator,state,created,updated,inventory,cancel,origin) VALUES('r2','est',1,'a','running',1,1,'{}',0,'web')",
                 "INSERT INTO tqt_test_events VALUES('r1',1,'{}')", "INSERT INTO tqt_test_events VALUES('r2',1,'{}')")
        rep = self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT id FROM tqt_test_runs"), [("r1",)])
        self.assertEqual(self.uno(self.prod, "SELECT run FROM tqt_test_events"), [("r1",)])
        e = self.uno(self.prod, "SELECT token_hash,revoked_at IS NOT NULL FROM stm32_stations WHERE id='est'")
        self.assertEqual(e, [("contingencia:est", 1)])   # el agente local no entra a producción
        self.assertNotIn("secreto", (self.d / "rep" / "reporte.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rep["por_revisar"]), 2)

    def test_clave_ota_en_conflicto_es_critica_y_no_se_muestra(self):
        for r, s in ((self.local, "SECRETO-L" + "x" * 23), (self.prod, "SECRETO-P" + "x" * 23)):
            self.sql(r, f"INSERT INTO esp32_unit_keys(pcb,secret,created) VALUES(4,CAST('{s}' AS BLOB),1)")
        rep = self.fusionar()
        self.assertTrue(rep["por_revisar"][0]["critico"])
        self.assertEqual(self.uno(self.prod, "SELECT secret FROM esp32_unit_keys"), [(b"SECRETO-P" + b"x" * 23,)])
        self.assertNotIn("SECRETO", json.dumps(rep))

    def test_cuentas_y_ajustes_no_viajan(self):
        self.sql(self.local, "INSERT INTO usuarios(email,hash,activo,debe_cambiar,creado,rol,modulos) VALUES('n@x','h',1,0,'2026','administrador','')",
                 "UPDATE usuarios SET rol='administrador' WHERE email='a@x'", "INSERT INTO ajustes(clave,valor) VALUES('user_secret','z')")
        rep = self.fusionar()
        self.assertEqual(self.uno(self.prod, "SELECT email,rol FROM usuarios"), [("a@x", "general")])
        self.assertEqual(rep["usuarios_nuevos_no_incluidos"], ["n@x"])
        self.assertEqual(self.uno(self.prod, "SELECT COUNT(*) FROM ajustes WHERE clave='user_secret'"), [(0,)])

    def test_no_se_aplica_dos_veces_y_exige_respaldo(self):
        self.sql(self.local, "INSERT INTO escaneos(evento) VALUES('X')")
        self.fusionar()
        with self.assertRaises(SystemExit):
            fc.aplicar(self.d / "cambios.db", self.prod, self.d / "r2", True, self.d / "antes2.db")
        with self.assertRaises(SystemExit):
            fc.aplicar(self.d / "cambios.db", self.base, self.d / "r3", True)
        self.assertEqual(self.uno(self.prod, "SELECT COUNT(*) FROM escaneos"), [(1,)])

    def test_destino_con_esquema_viejo_se_rechaza_y_disparadores_siguen(self):
        self.sql(self.local, "UPDATE pcb_inventario SET nota='z' WHERE id=4")
        disp = self.uno(self.prod, "SELECT name,sql FROM sqlite_master WHERE type='trigger' ORDER BY 1")
        self.fusionar()
        self.assertEqual(disp, self.uno(self.prod, "SELECT name,sql FROM sqlite_master WHERE type='trigger' ORDER BY 1"))
        self.sql(self.base, "ALTER TABLE pcb_inventario RENAME COLUMN nota TO vieja")
        with self.assertRaises(SystemExit):
            fc.aplicar(self.d / "cambios.db", self.base, self.d / "r4")

    def test_verificar_detecta_un_dato_pisado(self):
        self.sql(self.local, "UPDATE pcb_inventario SET nota='local' WHERE id=4")
        self.sql(self.prod, "UPDATE pcb_inventario SET nota='prod' WHERE id=4")
        self.fusionar()
        self.sql(self.prod, "UPDATE pcb_inventario SET nota='local' WHERE id=4", "DELETE FROM pcb_inventario WHERE id=6")
        f = fc.verificar(self.d / "cambios.db", self.d / "antes.db", self.prod)
        self.assertEqual(len(f), 2, f)


if __name__ == "__main__":
    unittest.main()
