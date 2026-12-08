"""v1.4.131: placas R1 y R2 con firmware anterior al vigente, para marcarlas en la tabla de Tarjetas del monitor.

Misma regla que la pantalla de Programación:
- R1 (STM32): versión aprobada más alta cuyo HW (o lista de HW, «2.0,3.0,4.0») incluye el de la placa.
- R2 (ESP32): el estado `outdated` de `r2_programming.statuses()`.
Las tarjetas FINALIZADAS (selladas) no se marcan: ya no se les carga otra versión.
"""
from app.database import db
from app.services import r2_programming as r2p, stm32_firmware as sf


def _vnum(v):
    return [int(x) if x.isdigit() else 0 for x in str(v or '').split('.')]


def desactualizadas():
    with db.transaction() as c:
        sf.ensure(c)
        aprobados = [r for r in sf.rows(c, 'R1') if sf.public(r)['release_status'] == 'aprobado']
        fin = db.ids_finalizadas(c)
        w, a = db.clausula_lote(c, "COALESCE(t.lote_id,p.lote_id)")
        r1 = {}
        for p in c.execute("SELECT p.id,p.version,COALESCE(NULLIF(TRIM(p.firmware),''),t.firmware_r1) AS firmware,t.id AS tarjeta_id "
                           "FROM pcb_inventario p LEFT JOIN tarjetas_produccion t ON t.pcb_r1_id=p.id WHERE p.tipo='R1'" + w, a):
            fw = (p['firmware'] or '').strip()
            if not fw or p['tarjeta_id'] in fin:
                continue
            vig = next((r['fw'] for r in aprobados if sf.hw_match(r['hw'], str(p['version'] or ''))), None)   # rows() ya viene de mayor a menor
            if vig and _vnum(fw) < _vnum(vig):
                r1[p['id']] = vig
    r2 = {i['pcb_id']: i['latest_fw'] for i in r2p.statuses()['items'] if i['state'] == 'outdated'}
    return {'r1': r1, 'r2': r2}
