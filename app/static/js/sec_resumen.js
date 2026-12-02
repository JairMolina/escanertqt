/**
 * sec_resumen.js - Resumen: KPIs de tarjetas y de PCB, avance por tipo (recibidas -> asignadas -> con MAC),
 * estado de tarjetas y placas (partes de un todo), tarjetas que necesitan atención y actividad en vivo.
 */
(function () {
    'use strict';
    const E = window.TQTEscritorio;
    E.registrar({
        id: 'resumen', titulo: 'Dashboard', icono: 'dash', grupo: 'operacion', orden: 10,
        montar(host, ctx) {
            const { T, h, icon, util } = ctx;
            let tars = null, pcbs = null, cargandoAhora = false, otra = false, error = '';
            const feedUl = h('ol', { class: 'esc-feed', 'aria-label': 'Actividad reciente', 'aria-live': 'polite' });
            const n = (v) => Number(v).toLocaleString('es-MX');
            const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);

            // Cada indicador abre una hoja con el detalle: det() -> { desc, filas:[{titulo, sub, extra, tarjeta?}], ver:{id, label, params} }
            const MAXF = 60;
            function hojaDetalle(label, valor, kind, det) {
                const d = det();
                const filas = d.filas || [];
                const cuerpo = !filas.length
                    ? T.empty('check', 'Nada en este grupo', 'Cuando haya elementos, aparecerán aquí.')
                    : h('ul', { class: 'esc-det', 'aria-label': `Detalle de ${label}` }, filas.slice(0, MAXF).map((f) => {
                        const inner = [h('b', { class: 'mono' }, f.titulo), f.sub ? h('span', { class: 'muted' }, f.sub) : h('span'), f.extra || h('span')];
                        return h('li', null, f.ir ? h('button', { type: 'button', class: 'esc-det-fila', 'aria-label': `Abrir ${f.titulo}`, onclick: () => { hoja.close(); ctx.ir(f.ir.id, f.ir.params); } }, inner, icon('chevron')) : h('div', { class: 'esc-det-fila' }, inner));
                    }));
                const resumen = h('div', { class: 'esc-det-res', dataset: { k: kind || '' } }, h('span', { class: 'v mono' }, n(valor)), h('span', { class: 'muted' }, d.desc || ''));
                const mas = filas.length > MAXF ? h('p', { class: 'muted' }, `Se muestran ${MAXF} de ${n(filas.length)}.`) : null;
                const acciones = [{ label: 'Cerrar', kind: 'ghost', onClick: () => true }];
                if (d.ver) acciones.unshift({ label: d.ver.label, kind: 'primary', onClick: () => { ctx.ir(d.ver.id, d.ver.params); return true; } });
                const hoja = T.sheet({ title: label, body: [resumen, cuerpo, mas], actions: acciones, focus: false });
            }
            function kpi(label, valor, kind, sub, det) {
                const kids = [h('span', { class: 'l' }, label), h('span', { class: 'v' }, n(valor)), sub ? h('span', { class: 's' }, sub) : null];
                if (!det) return h('div', { class: 'esc-kpi', dataset: { k: kind || '' } }, kids);
                return h('button', { type: 'button', class: 'esc-kpi esc-kpi-btn', dataset: { k: kind || '' }, 'aria-haspopup': 'dialog', 'aria-label': `${label}: ${valor}. Ver detalle`, onclick: () => hojaDetalle(label, valor, kind, det) },
                    kids, h('span', { class: 'go', 'aria-hidden': 'true' }, icon('chevron')));
            }
            function bloque(titulo, ...kids) {
                return h('section', { class: 'esc-blk' }, h('div', { class: 'esc-h' }, h('h2', null, titulo)), ...kids);
            }
            function fila(etq, valor, total, color, extra) {
                const w = total ? Math.max(valor ? 2 : 0, (valor / total) * 100) : 0;
                return h('li', null, h('span', { class: 'n' }, etq),
                    h('div', { class: 'esc-pista', role: 'img', 'aria-label': `${etq}: ${valor} de ${total}` }, h('i', { style: `width:${w.toFixed(1)}%;--c:${color}` })),
                    h('span', { class: 'v' }, n(valor), ' ', h('small', null, `${pct(valor, total)}%`)), extra || null);
            }
            function avanceTipo(tp, lista) {
                const all = lista.filter((p) => p.tipo === tp && p.estado_ciclo !== 'BAJA');
                const rec = all.length, asg = all.filter((p) => p.estado_ciclo === 'ASIGNADA').length;
                const mac = tp === 'R3' ? null : all.filter((p) => p.mac).length;
                const base = `var(--${tp.toLowerCase()})`;
                const mezcla = (p) => `color-mix(in srgb, ${base} ${p}%, var(--surface-2))`;
                const ul = h('ul', { class: 'esc-av' },
                    fila('Recibidas', rec, rec, mezcla(38)), fila('Asignadas', asg, rec, mezcla(68)),
                    tp === 'R3' ? [fila('Programadas (sin MAC)', all.filter((p) => T.r3Programada(p)).length, rec, mezcla(85)), fila('Aprobadas', all.filter((p) => p.aprobada).length, rec, mezcla(100))] : fila('Con MAC', mac, rec, mezcla(100)));
                return { rec, asg, mac, card: h('article', { class: 'esc-card', 'aria-label': `Avance de ${tp}` }, h('header', null, T.tipoChip(tp, { lg: true }), h('h3', null, `${rec} placa${rec === 1 ? '' : 's'}`)), ul) };
            }
            function partes(titulo, items, total, vacio) {
                const vis = items.filter((i) => i.v > 0);
                return h('article', { class: 'esc-card' }, h('header', null, h('h3', null, titulo), h('div', { class: 'grow' }), h('span', { class: 'muted mono' }, n(total))),
                    total ? h('div', { class: 'esc-seg-bar', role: 'img', 'aria-label': `${titulo}: ${items.map((i) => `${i.v} ${i.l.toLowerCase()}`).join(', ')}` },
                        vis.map((i) => h('i', { style: `flex:${i.v} 1 0;--c:var(--${i.c})`, title: `${i.l}: ${i.v}` }))) : h('span', { class: 'muted' }, vacio),
                    h('ul', { class: 'esc-leyenda' }, items.map((i) => h('li', null, h('i', { style: `--c:var(--${i.c})` }), h('b', null, n(i.v)), h('span', null, i.l)))));
            }
            function atencion() {
                const att = tars.filter((t) => !['completa', 'finalizada'].includes(T.estadoTarjeta(t).key));
                const sueltas = (pcbs || []).filter((p) => p.estado_ciclo === 'DISPONIBLE').length;
                const porEmparejar = sueltas ? h('a', { class: 'btn btn-primary', href: '#/tarjetas' }, `${sueltas} placa${sueltas === 1 ? '' : 's'} suelta${sueltas === 1 ? '' : 's'}: ir a emparejar`) : null;
                if (!tars.length) {
                    const e = T.empty('card', 'Todavía no hay tarjetas en este lote', sueltas ? 'Las placas recibidas siguen sueltas: empareja R1 + R2 (+ R3) para crear las tarjetas.' : 'Recibe y confirma placas con el celular; después se emparejan en tarjetas.');
                    if (porEmparejar) e.append(porEmparejar);
                    return e;
                }
                if (!att.length) {
                    const e = T.empty('check', 'Tarjetas al día', `Las ${tars.length} tarjetas del lote tienen R1, R2 y R3 y sus MAC capturadas.`);
                    if (porEmparejar) e.append(porEmparejar);
                    return e;
                }
                const cols = [
                    { id: 'n', titulo: 'Tarjeta', cel: (t) => h('span', { class: 'mono' }, t.id_tarjeta_num), valor: (t) => t.id_tarjeta_num },
                    { id: 'e', titulo: 'Estado', cel: (t) => T.tarjetaBadge(t), valor: (t) => T.estadoTarjeta(t).label },
                    { id: 'r1', titulo: 'R1', cel: (t) => util.placaCelda(t.r1, 'R1'), sortable: false },
                    { id: 'r2', titulo: 'R2', cel: (t) => util.placaCelda(t.r2, 'R2'), sortable: false },
                ];
                const wrap = h('div');
                util.pintarTabla(wrap, { cols, rows: att.slice(0, 8), key: (t) => t.id, onOpen: (t) => ctx.ir('tarjetas', { id: t.id }), label: (t) => `Tarjeta ${t.id_tarjeta_num}, ${T.estadoTarjeta(t).label}`, caption: 'Tarjetas que necesitan atención' });
                return h('div', { class: 'stack' }, wrap, att.length > 8 ? h('a', { class: 'btn', href: '#/tarjetas?estado=incompleta' }, `Ver las ${att.length} tarjetas con pendientes`) : null);
            }
            function pintarFeed(lista) {
                feedUl.replaceChildren();
                if (!lista.length) { feedUl.append(h('li', null, h('span'), h('span'), h('span', { class: 'muted' }, 'Sin actividad todavía'))); return; }
                const ic = { ok: 'check', warn: 'alert', bad: 'alert', info: 'info' };
                lista.slice(0, 40).forEach((f) => feedUl.append(h('li', { dataset: { k: f.kind } }, h('time', null, f.t), icon(ic[f.kind] || 'info'), h('span', null, f.text))));
            }

            const faltantes = (t) => ['R1', 'R2', 'R3'].filter((k) => !t[k.toLowerCase()]);
            const filaT = (t, sub, extra) => ({ titulo: `#${t.id_tarjeta_num}`, sub, extra, ir: { id: 'tarjetas', params: { id: t.id } } });
            const filaP = (p) => ({ titulo: p.nombre, sub: p.mac ? String(p.mac).toLowerCase() : (p.tipo === 'R3' ? '' : 'sin MAC'), extra: T.tipoChip(p.tipo) });
            const orden = (a, b) => String(a.id_tarjeta_num).localeCompare(String(b.id_tarjeta_num));

            function pintar() {
                host.replaceChildren();
                if (error && !tars) { host.append(util.errorBox(error, () => cargar(true))); return; }
                if (!tars || !pcbs) { host.append(util.cargando('Cargando el resumen…')); return; }
                const lote = ctx.lote();
                const g = (k) => tars.filter((t) => T.estadoTarjeta(t).key === k).length;
                const c = (s) => pcbs.filter((p) => p.estado_ciclo === s).length;
                const prog = tars.filter(T.tarjetaProgramada).length;
                const progR = tars.filter(T.r1r2Programadas).length;   // v1.3.79: avance sin esperar la R3
                const tot = tars.length, comp = g('completa') + g('finalizada'), finl = g('finalizada'), inc = g('incompleta'), sm = g('sin_mac'), nsv = g('no_sirve'), dev = g('devuelta');   // v1.4.113 / v1.4.114
                // Conteos independientes (una tarjeta puede estar a la vez sin R3 y con MAC al día)
                const conMacAl = tars.filter((t) => t.r1 && t.r2 && !(t.sin_mac || []).length).length;
                const sinMacAl = tars.filter((t) => (t.sin_mac || []).length).length;
                const sinPlaca = tars.filter((t) => !t.r1 || !t.r2 || !t.r3).length;
                const sinMac = pcbs.filter((p) => p.tipo !== 'R3' && !p.mac && ['RECIBIDA', 'ASIGNADA', 'DISPONIBLE'].includes(p.estado_ciclo)).length;   // misma regla que ?sin_mac=1 del servidor
                // Entrega y etiquetas DYMO (v1.3.19+): una etiqueta cuenta como impresa si su firma guardada sigue vigente (misma regla que dymo.js)
                const fin = tars.filter((t) => t.finalizada).length, ent = tars.filter((t) => t.entregada).length;   // v1.4.112: ENTREGADA = FINALIZADA + entrega a almacén
                const porEntregar = tars.filter((t) => t.finalizada && !t.entregada).length;
                const conEtq = tars.filter((t) => t.r1 && t.r2 && t.nombre_r1 && t.nombre_r2);
                const etqImp = conEtq.filter((t) => t.etiqueta_firma === `${(t.sin_mac || []).length ? 'IDENTIFICACION' : 'FINAL'}|${t.nombre_r1}|${t.nombre_r2}`).length;
                const etqPend = conEtq.length - etqImp;
                const r3Apr = pcbs.filter((p) => p.tipo === 'R3' && p.aprobada && p.estado_ciclo !== 'BAJA');
                const tqtApr = tars.filter((t) => t.aprobada);   // última prueba TQT aprobada (o con advertencias)
                const etapa = (k) => tars.filter((t) => (t.estado_general || 'PENDIENTE') === k).length;
                const av = ['R1', 'R2', 'R3'].map((tp) => avanceTipo(tp, pcbs));
                const tabla = h('details', { class: 'esc-tabvista' }, h('summary', null, 'Ver el avance como tabla'),
                    h('table', null, h('caption', { class: 'sr-only' }, 'Avance por tipo de placa'), h('thead', null, h('tr', null, ['Tipo', 'Recibidas', 'Asignadas', 'Con MAC'].map((x) => h('th', { scope: 'col' }, x)))),
                        h('tbody', null, ['R1', 'R2', 'R3'].map((tp, i) => h('tr', null, h('th', { scope: 'row' }, tp), h('td', null, av[i].rec), h('td', null, av[i].asg), h('td', null, av[i].mac === null ? 'no aplica' : av[i].mac))))));
                host.append(
                    bloque(`Tarjetas del lote ${T.loteNombre(lote)}`, h('div', { class: 'esc-kpis', dataset: { n: 6 } },
                        kpi('Tarjetas', tot, '', 'R1 + R2 + R3 por número', () => ({ desc: 'Todas las tarjetas del lote, por número.', filas: tars.slice().sort(orden).map((t) => filaT(t, T.estadoTarjeta(t).label)), ver: { id: 'tarjetas', label: 'Abrir Tarjetas' } })), kpi('Completas', comp, 'ok', `${pct(comp, tot)}% del lote`, () => ({ desc: 'Tienen R1, R2, R3 y las MAC capturadas.', filas: tars.filter((t) => ['completa', 'finalizada'].includes(T.estadoTarjeta(t).key)).sort(orden).map((t) => filaT(t, t.fecha_finalizado ? `Concluida ${t.fecha_finalizado}` : 'Concluida')), ver: { id: 'tarjetas', label: 'Abrir Tarjetas' } })),
                        kpi('R1 y R2 programadas', progR, 'ok', 'R1 y R2 con MAC y firmware (aunque falte la R3)', () => ({ desc: 'R1 y R2 con MAC y firmware; la R3 puede faltar todavía.', filas: tars.filter(T.r1r2Programadas).sort(orden).map((t) => filaT(t, T.estadoTarjeta(t).label)), ver: { id: 'tarjetas', label: 'Abrir Tarjetas', params: { estado: 'r1r2' } } })), kpi('Programadas', prog, 'ok', 'R1, R2 y R3 programadas', () => ({ desc: 'R1, R2 y R3 con su programación: R1/R2 con MAC y firmware, R3 con firmware.', filas: tars.filter(T.tarjetaProgramada).sort(orden).map((t) => filaT(t, 'Programada')), ver: { id: 'tarjetas', label: 'Abrir Tarjetas', params: { estado: 'programada' } } })), kpi('Con MAC', conMacAl, 'ok', 'R1 y R2 con MAC capturada', () => ({ desc: 'R1 y R2 ya tienen su MAC (la R3 no lleva).', filas: tars.filter((t) => t.r1 && t.r2 && !(t.sin_mac || []).length).sort(orden).map((t) => filaT(t, 'MAC de R1 y R2 al día')), ver: { id: 'macs', label: 'Abrir MAC y firmware' } })), kpi('Sin MAC', sinMacAl, 'info', 'falta la MAC de R1 o R2', () => ({ desc: 'Tarjetas a las que les falta la MAC de R1 o R2.', filas: tars.filter((t) => (t.sin_mac || []).length).sort(orden).map((t) => filaT(t, `Sin MAC: ${t.sin_mac.join(', ')}`)), ver: { id: 'macs', label: 'Abrir MAC y firmware' } })),
                        kpi('Falta placa', sinPlaca, 'warn', 'sin R1, R2 o R3', () => ({ desc: 'Les falta alguna placa: R1, R2 o R3.', filas: tars.filter((t) => faltantes(t).length).sort(orden).map((t) => filaT(t, `Falta ${faltantes(t).join(', ')}`)), ver: { id: 'tarjetas', label: 'Abrir Tarjetas', params: { estado: 'incompleta' } } })))),
                    bloque('Producción y entrega', h('div', { class: 'esc-kpis', dataset: { n: 6 } },
                        kpi('FINALIZADAS', finl, 'final', 'R1, R2 y R3 programadas + Skytec + prueba TQT', () => ({ desc: 'Tarjetas con las 3 placas programadas, Skytec y prueba TQT aprobada (la R3 aprobada no es requisito), más las primeras tarjetas de la plataforma confirmadas a mano.', filas: tars.filter((t) => t.finalizada).sort(orden).map((t) => filaT(t, 'FINALIZADA')), ver: { id: 'tarjetas', label: 'Abrir Tarjetas', params: { estado: 'finalizada' } } })), kpi('Concluidas', fin, 'ok', 'R1, R2, R3 y MAC al día', () => ({ desc: 'Tarjetas concluidas con fecha de finalizado.', filas: tars.filter((t) => t.fecha_finalizado).sort(orden).map((t) => filaT(t, t.fecha_finalizado)) })), kpi('Entregadas', ent, 'ok', 'FINALIZADAS entregadas a almacén', () => ({ desc: 'FINALIZADAS con fecha de entrega a almacén.', filas: tars.filter((t) => t.entregada).sort(orden).map((t) => filaT(t, t.fecha_real, t.gabinete ? h('span', { class: 'muted' }, t.gabinete) : null)) })),
                        kpi('Prueba TQT aprobada', tqtApr.length, 'ok', 'última prueba aprobada', () => ({ desc: 'Tarjetas cuya última prueba TQT salió aprobada o aprobada con advertencias.', filas: tqtApr.slice().sort(orden).map((t) => filaT(t, T.estadoTarjeta(t).label)), ver: { id: 'tarjetas', label: 'Abrir Tarjetas' } })), kpi('Por entregar', porEntregar, 'warn', 'finalizadas sin fecha de entrega', () => ({ desc: 'Finalizadas que aún no tienen fecha de entrega.', filas: tars.filter((t) => t.finalizada && !t.entregada).sort(orden).map((t) => filaT(t, `Concluida ${t.fecha_finalizado}`)) })), kpi('Etiquetas por imprimir', etqPend, 'info', 'DYMO: sin imprimir o cambiadas', () => ({ desc: 'Etiquetas DYMO sin imprimir o que cambiaron desde la última impresión.', filas: conEtq.filter((t) => t.etiqueta_firma !== `${(t.sin_mac || []).length ? 'IDENTIFICACION' : 'FINAL'}|${t.nombre_r1}|${t.nombre_r2}`).sort(orden).map((t) => filaT(t, t.etiqueta_firma ? 'Cambió desde la última impresión' : 'Sin imprimir', h('span', { class: 'muted' }, (t.sin_mac || []).length ? 'Identificación' : 'Final'))), ver: { id: 'etiquetas', label: 'Abrir Etiquetas DYMO' } })))),
                    h('div', { class: 'esc-2' },
                        partes('Avance de pruebas', [{ l: 'Liberadas', v: etapa('LIBERADO'), c: 'ok' }, { l: 'En proceso', v: etapa('EN PROCESO'), c: 'info' }, { l: 'Retrabajo', v: etapa('RETRABAJO'), c: 'warn' }, { l: 'Detenidas', v: etapa('DETENIDO'), c: 'bad' }, { l: 'Pendientes', v: etapa('PENDIENTE'), c: 'faint' }], tot, 'Todavía no hay tarjetas en este lote.'),
                        partes('Etiquetas DYMO', [{ l: 'Impresas', v: etqImp, c: 'info' }, { l: 'Por imprimir', v: etqPend, c: 'warn' }], conEtq.length, 'Aún no hay tarjetas con R1 y R2.')),
                    bloque('Inventario de PCB', h('div', { class: 'esc-kpis', dataset: { n: 7 } },
                        kpi('En inventario', pcbs.length, '', 'todas las recibidas', () => ({ desc: ['R1', 'R2', 'R3'].map((tp) => `${tp}: ${pcbs.filter((p) => p.tipo === tp).length}`).join(' · '), filas: pcbs.map((p) => Object.assign(filaP(p), { extra: T.tipoChip(p.tipo) })), ver: { id: 'inventario', label: 'Abrir Inventario de PCB' } })), kpi('Sin confirmar', c('RECIBIDA'), 'warn', 'recepción abierta', () => ({ desc: 'Recibidas con el celular que aún no se confirman.', filas: pcbs.filter((p) => p.estado_ciclo === 'RECIBIDA').map(filaP), ver: { id: 'inventario', label: 'Abrir Inventario de PCB' } })), kpi('Sueltas', c('DISPONIBLE'), 'info', 'listas para emparejar', () => ({ desc: 'Confirmadas y todavía sin tarjeta.', filas: pcbs.filter((p) => p.estado_ciclo === 'DISPONIBLE').map(filaP), ver: { id: 'inventario', label: 'Abrir Inventario de PCB' } })),
                        kpi('Asignadas', c('ASIGNADA'), 'ok', 'montadas en tarjetas', () => ({ desc: 'Placas ya montadas en una tarjeta.', filas: pcbs.filter((p) => p.estado_ciclo === 'ASIGNADA').map(filaP), ver: { id: 'inventario', label: 'Abrir Inventario de PCB' } })), kpi('En falla', c('FALLA'), 'bad', 'apartadas', () => ({ desc: 'Placas apartadas por falla.', filas: pcbs.filter((p) => p.estado_ciclo === 'FALLA').map(filaP), ver: { id: 'inventario', label: 'Abrir Inventario de PCB' } })), kpi('R3 aprobadas', r3Apr.length, 'ok', 'aprobadas con el celular', () => ({ desc: 'R3 aprobadas escaneándolas en el celular.', filas: r3Apr.map((p) => Object.assign(filaP(p), { sub: p.estado_ciclo === 'ASIGNADA' ? 'en tarjeta' : 'en stock' })), ver: { id: 'inventario', label: 'Abrir Inventario de PCB' } })), kpi('Sin MAC (R1/R2)', sinMac, 'warn', 'por capturar', () => ({ desc: 'R1 y R2 activas a las que falta capturar la MAC.', filas: pcbs.filter((p) => p.tipo !== 'R3' && !p.mac && ['RECIBIDA', 'ASIGNADA', 'DISPONIBLE'].includes(p.estado_ciclo)).map(filaP), ver: { id: 'macs', label: 'Abrir MAC y firmware' } })))),
                    bloque('Avance por tipo', h('div', { class: 'esc-3' }, av.map((a) => a.card)), tabla),
                    h('div', { class: 'esc-2' },
                        partes('Estado de las tarjetas', [{ l: 'Completas', v: comp, c: 'ok' }, { l: 'Sin MAC', v: sm, c: 'info' }, { l: 'Falta placa', v: inc, c: 'warn' }, { l: 'Devueltas', v: dev, c: 'warn' }, { l: 'No sirve', v: nsv, c: 'bad' }], tot, 'Todavía no hay tarjetas en este lote.'),
                        partes('Estado de las placas', [{ l: 'Asignadas', v: c('ASIGNADA'), c: 'ok' }, { l: 'Sueltas', v: c('DISPONIBLE'), c: 'info' }, { l: 'Sin confirmar', v: c('RECIBIDA'), c: 'warn' }, { l: 'En falla', v: c('FALLA'), c: 'bad' }], pcbs.length, 'Todavía no hay placas recibidas.')),
                    h('div', { class: 'esc-2 esc-2-lado' },
                        bloque('Tarjetas que necesitan atención', atencion()),
                        bloque('Actividad en vivo', h('div', { class: 'esc-card' }, feedUl))));
                pintarFeed(ctx.feed());
            }

            async function cargar(mostrar) {
                if (cargandoAhora) { otra = true; return; }
                cargandoAhora = true;
                if (mostrar) { error = ''; tars = null; pintar(); }
                try { [tars, pcbs] = await Promise.all([ctx.tarjetas(), ctx.pcbs()]); error = ''; }
                catch (e) { error = e.message; }
                cargandoAhora = false;
                pintar();
                if (otra) { otra = false; cargar(false); }
            }
            ctx.alActividad(pintarFeed);
            cargar(true);
            return { actualizar() { cargar(false); }, desmontar() { /* los listeners los limpia el armazón */ } };
        },
    });
})();
