/**
 * sec_tarjetas.js - Tarjetas del lote: búsqueda, estado (incompleta / sin MAC / programada / completa), detalle en panel lateral
 * con las placas R1/R2/R3 (Hardware, Firmware y MAC), etiqueta DYMO y ficha.
 * Emparejar (todas las completas) y desemparejar (una, varias o todas).
 * API: GET /api/tarjetas?lote_id= · POST /api/emparejar/auto · POST /api/tarjetas/disolver
 */
(function () {
    'use strict';
    const E = window.TQTEscritorio;
    E.registrar({
        id: 'tarjetas', titulo: 'Tarjetas', icono: 'card', grupo: 'operacion', orden: 20,
        montar(host, ctx) {
            const { T, api, h, icon, toast, sheet, util } = ctx;
            const P = ctx.params();
            const st = { tars: null, error: '', estado: ['completa', 'incompleta', 'sin_mac', 'r1r2', 'programada', 'validada', 'finalizada', 'entregada', 'devuelta', 'no_sirve'].includes(P.get('estado')) ? P.get('estado') : '', q: P.get('q') || '', sort: { id: 'num', dir: 'asc' }, sug: null, limit: 200, abierta: P.get('id') ? +P.get('id') : null, sel: new Set(), fwOld: { r1: {}, r2: {} } };
            const conFw = T.conFw;   // v1.4.8: helper común

            const q = h('input', { class: 'input', type: 'search', id: 'tarQ', placeholder: 'Número, serie, MAC o gabinete', 'aria-label': 'Buscar tarjeta por número, nombre de placa o MAC', 'data-buscar': '1', value: st.q, autocomplete: 'off' });
            const opts = [['', 'Todas'], ...T.TARJETA_ESTADOS.map((g) => [g.key, g.label])];
            const segBtns = opts.map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(st.estado === v), dataset: { v }, onclick: () => { st.estado = v; st.limit = 200; segBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === v))); lista(); } }, l));
            // v1.4.112: filtro por gabinete y contador de tarjetas totales (del lote o de todos los lotes)
            st.gab = ['Quintalock', 'Translock', 'sin'].includes(P.get('gabinete')) ? P.get('gabinete') : '';
            const selGab = h('select', { class: 'input', id: 'tarGab', 'aria-label': 'Filtrar por gabinete', title: 'Filtrar por gabinete',
                onchange: (e) => { st.gab = e.target.value; st.limit = 200; lista(); } },
                h('option', { value: '' }, 'Todos los gabinetes'), h('option', { value: 'Quintalock' }, 'Quintalock'),
                h('option', { value: 'Translock' }, 'Translock'), h('option', { value: 'sin' }, 'Sin gabinete'));
            selGab.value = st.gab;
            const totalN = h('b', { class: 'mono', style: 'font-size:18px' }, '—');
            const totalDet = h('small', { class: 'muted' });
            const contador = h('div', { class: 'esc-total', role: 'status', 'aria-live': 'polite', 'aria-label': 'Tarjetas totales',
                style: 'display:flex;align-items:baseline;gap:6px;padding:4px 10px;border:1px solid var(--line, rgba(128,128,128,.35));border-radius:8px;white-space:nowrap' },
                h('span', { class: 'muted' }, 'Total'), totalN, totalDet);
            const pintarTotal = () => {
                if (!st.tars) return;
                const n = (g) => st.tars.filter((t) => (g === 'sin' ? !t.gabinete : t.gabinete === g)).length;
                totalN.textContent = String(st.tars.length);
                totalDet.textContent = `Quintalock ${n('Quintalock')} · Translock ${n('Translock')} · sin gabinete ${n('sin')}`;
            };
            const sugBox = h('section', { class: 'esc-blk', 'aria-labelledby': 'sugT' }); const tw = h('div');
            // v1.4.112: contador de tarjetas totales y seleccionadas (filtro actual), en medio de la fila de «Por emparejar»
            const conteoTar = h('div', { class: 'esc-tconteo', role: 'status', 'aria-live': 'polite', 'aria-label': 'Tarjetas totales y seleccionadas' }); const split = h('div', { class: 'esc-split' }, tw);
            let panel = null;
            // v1.4.78: automático por defecto (como R1/R2). Clave nueva: el «manual» guardado antes ya no aplica.
            const r3Guardado = () => { try { return localStorage.getItem('tqt.r3modo.v2') === 'manual' ? 'manual' : 'auto'; } catch (e) { return 'auto'; } };
            const selR3 = h('select', { class: 'input', id: 'tarR3', 'aria-label': 'Cómo emparejar las R3', title: 'Manual: la R3 se asigna a mano en cada tarjeta. Automática: par e impar por número.',
                onchange: (e) => { try { localStorage.setItem('tqt.r3modo.v2', e.target.value); } catch (er) { /* sin almacenamiento */ } cargarSug(); } },
                h('option', { value: 'manual' }, 'R3 manual'), h('option', { value: 'auto' }, 'R3 automática (par e impar)'));
            selR3.value = r3Guardado();
            const btnEmp = h('button', { class: 'btn btn-primary', type: 'button', 'data-escribe': true, onclick: emparejarTodas }, icon('link'), 'Emparejar completas');
            const btnTodas = h('button', { class: 'btn btn-danger', type: 'button', 'data-escribe': true, onclick: () => desemparejar(null) }, icon('unlink'), 'Desemparejar todas');
            q.addEventListener('input', T.debounce(() => { st.q = q.value; st.limit = 200; lista(); }, 180));

            const norm = (s) => String(s || '').toLowerCase();
            function filtradas() {
                // v1.4.112: número con o sin ceros (105 = 0105), nombre de placa, gabinete y MAC (solo con ≥4 hex o con «:»/«-»,
                // para que «10» no traiga tarjetas por coincidencias sueltas en la MAC)
                const txt = norm(st.q).trim(); const hex = txt.replace(/[^0-9a-f]/g, '');
                const porMac = hex.length >= 4 || (/[:-]/.test(txt) && hex.length >= 2);
                const numTxt = /^\d+$/.test(txt) ? String(+txt) : null;
                return st.tars.filter((t) => (!st.dia || st.dia.has(t.id)) && T.cumpleEstado(t, st.estado)
                    && (!st.gab || (st.gab === 'sin' ? !t.gabinete : t.gabinete === st.gab))
                    && (!txt || String(t.id_tarjeta_num).includes(txt) || (numTxt !== null && String(+t.id_tarjeta_num).includes(numTxt))
                        || [t.nombre_r1, t.nombre_r2, t.nombre_r3, t.gabinete].some((n) => norm(n).includes(txt))
                        || (porMac && [t.mac_r1, t.mac_r2].some((m) => norm(m).replace(/[:-]/g, '').includes(hex)))));
            }
            const COLS = [
                { id: 'num', titulo: 'Tarjeta', cel: (t) => h('span', { class: 'mono', style: 'font-size:15px;font-weight:600' }, t.id_tarjeta_num,
                    ctx.lote()?.todos ? h('small', { class: 'dim', style: 'display:block' }, T.loteEtiqueta(t)) : null), sort: (a, b) => util.cmp(a.id_tarjeta_num, b.id_tarjeta_num) },
                { id: 'r1', titulo: 'R1', cel: (t) => util.placaCelda(conFw(t, 'r1'), 'R1', t.r1 && st.fwOld.r1[t.r1.id]), valor: (t) => t.nombre_r1 },
                { id: 'r2', titulo: 'R2', cel: (t) => util.placaCelda(conFw(t, 'r2'), 'R2', t.r2 && st.fwOld.r2[t.r2.id]), valor: (t) => t.nombre_r2 },
                { id: 'r3', titulo: 'R3', cls: 'c-2', cel: (t) => util.placaCelda(conFw(t, 'r3'), 'R3'), valor: (t) => t.nombre_r3 },
                // v1.4.112: Entrega = fecha en que quedó ENTREGADA (FINALIZADA + entregada a almacén); una fecha sin FINALIZADA no se muestra
                { id: 'entrega', titulo: 'Entrega', cls: 'c-3', cel: (t) => (t.entregada ? h('span', { class: 'mono' }, t.fecha_real) : h('span', { class: 'muted' }, '—')), valor: (t) => (t.entregada ? t.fecha_real : '') },
                { id: 'gab', titulo: 'Gabinete', cls: 'c-3', cel: (t) => (t.gabinete ? T.badge(t.gabinete, 'info') : h('span', { class: 'muted' }, '—')), valor: (t) => t.gabinete || '' },
                { id: 'estado', titulo: 'Estado', cel: (t) => T.tarjetaBadge(t), valor: (t) => T.estadoTarjeta(t).label },
                { id: 'acc', titulo: '', sr: 'Acciones', sortable: false, cls: 'act c-3', cel: (t) => h('span', null,
                    h('a', { class: 'btn btn-sm btn-ghost', href: `/dymo?tarjeta_id=${t.id}`, 'aria-label': `Etiqueta DYMO de la tarjeta ${t.id_tarjeta_num}` }, icon('printer'), 'Etiqueta'),
                    h('a', { class: 'btn btn-sm btn-ghost', href: `#/consultar?codigo=${encodeURIComponent((t.r1 || t.r2 || t.r3 || {}).nombre || String(t.id_tarjeta_num))}`, 'aria-label': `Ficha de la tarjeta ${t.id_tarjeta_num}` }, icon('consultar'), 'Ficha')) },
            ];
            function lista() {
                if (!st.tars) return;
                const rows = filtradas();
                pintarTotal();
                const pintarInfo = () => { const ns = rows.filter((t) => st.sel.has(t.id)).length;
                    conteoTar.replaceChildren(h('span', null, h('b', null, String(rows.length)), ` tarjeta${rows.length === 1 ? '' : 's'} en total`), h('span', { class: 'sel', dataset: { on: ns ? '1' : '' } }, h('b', null, String(ns)), ` seleccionada${ns === 1 ? '' : 's'}`)); };
                pintarInfo(); btnTodas.disabled = !st.tars.length;
                util.pintarTabla(tw, { cols: COLS, rows, key: (t) => t.id, sel: st.sel, onSel: pintarInfo, sort: st.sort, onSort: (id) => { st.sort = util.alternarOrden(st.sort, id); lista(); },
                    onOpen: (t) => abrir(t.id, true), abierta: st.abierta, label: (t) => `Tarjeta ${t.id_tarjeta_num}, ${T.estadoTarjeta(t).label}`, limit: st.limit, onMas: () => { st.limit += 200; lista(); }, caption: 'Tarjetas del lote',
                    vacio: { icono: 'card', titulo: st.tars.length ? 'Ninguna tarjeta coincide' : 'Este lote todavía no tiene tarjetas', texto: st.tars.length ? 'Cambia el estado, el gabinete o la búsqueda.' : 'Las placas por emparejar están arriba, en «Por emparejar». Pulsa «Emparejar completas» o arma una a mano.' } });
            }
            /** Fechas de llegada / finalizado / entrega y gabinete (Quintalock o Translock) de la tarjeta; se guardan en la base y salen al Excel. */
            function bloqueEntrega(t) {
                if (T.acceso.rol === 'consultor') return h('p', { class: 'hint' }, icon('lock'), ' Las fechas y la entrega las registra una cuenta General o Administrador.');   // v1.3.44: solo lectura
                const hoy = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
                const fecha = (id, etq, v) => h('div', { class: 'field' }, h('label', { for: id }, etq), h('input', { class: 'input mono', type: 'date', id, value: v || '' }));
                const iLle = fecha('entLle', 'Llegada', t.fecha_llegada), iFin = fecha('entFin', 'Finalizado', t.fecha_finalizado), iEnt = fecha('entEnt', 'Entregada (almacén)', t.fecha_real);
                // v1.4.112: la entrega a almacén solo se registra con la tarjeta FINALIZADA
                // v1.4.150: tampoco la de finalizado (el servidor la borraba y aun así decía «Entrega guardada»)
                if (!t.finalizada) [iFin, iEnt].forEach((f) => { const ie = f.querySelector('input'); ie.disabled = true; ie.title = 'Se habilita cuando la tarjeta queda FINALIZADA'; });
                const gab = h('select', { class: 'input', id: 'entGab', 'aria-label': 'Gabinete' }, h('option', { value: '' }, 'Sin definir'),
                    ['Quintalock', 'Translock'].map((g) => h('option', { value: g, selected: t.gabinete === g ? '' : null }, g)));
                async function guardar(extra) {
                    const val = (el) => el.querySelector('input').value;
                    const body = Object.assign({ fecha_llegada: val(iLle), gabinete: gab.value }, t.finalizada ? { fecha_finalizado: val(iFin), fecha_real: val(iEnt) } : {}, extra || {});
                    const r = await api(`/api/tarjetas/${t.id}`, { method: 'PATCH', body });
                    if (!r.ok) { toast(r.error, { kind: 'bad' }); return; }
                    toast(t.finalizada ? 'Fechas y entrega guardadas' : 'Llegada y gabinete guardados', { kind: 'ok' }); ctx.actualizar();
                }
                return h('section', { class: 'esc-entrega', 'aria-label': 'Fechas y entrega', style: 'display:flex;flex-direction:column;gap:10px;margin:12px 0' },
                    h('div', { class: 'silk' }, 'Fechas y entrega'),
                    h('div', { style: 'display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px' }, iLle, iFin, iEnt),
                    h('div', { class: 'field' }, h('label', { for: 'entGab' }, 'Se entrega como'), gab),
                    h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' },
                        h('button', { class: 'btn btn-primary btn-sm', type: 'button', onclick: () => guardar() }, icon('check'), 'Guardar'),
                        t.finalizada ? null : h('p', { class: 'hint' }, 'Todavía no se puede finalizar ni entregar. ' + T.faltaFinalizar(t).join(' · ') + '.'),
                        h('button', { class: 'btn btn-sm', type: 'button', disabled: t.finalizada ? null : '', onclick: () => { if (!gab.value) { toast('Elige Quintalock o Translock antes de marcar la entrega', { kind: 'bad' }); gab.focus(); return; } guardar({ fecha_real: hoy() }); } }, icon('box'), t.entregada ? 'Entregada: cambiar a hoy' : 'Marcar ENTREGADA hoy')));
            }
            // v1.4.61: el candado solo necesita R1 y R2 programadas (con MAC y firmware); no espera la R3.
            // v1.4.62: compara las tarjetas con la lista de Skytec y marca cuáles ya tienen sus candados (no crea nada).
            const syncOut = h('p', { class: 'hint', 'aria-live': 'polite' });
            function botonSync() {
                const b = h('button', { class: 'btn', type: 'button', 'data-escribe': true, title: 'Ver qué tarjetas ya tienen sus candados en Skytec', onclick: async () => {
                    b.disabled = true; syncOut.className = 'hint'; syncOut.textContent = 'Leyendo los candados de Skytec y comparando con las tarjetas…';
                    const r = await api('/api/tarjetas/skytec/sincronizar', { method: 'POST', body: {}, timeout: 120000 });
                    b.disabled = false;
                    if (!r.ok) { syncOut.className = 'hint bad'; syncOut.textContent = 'No se pudo sincronizar con Skytec: ' + (r.network ? 'tardó demasiado o se perdió la conexión; reintenta.' : r.error); return; }
                    const d = r.data, f = d.faltan || [];
                    syncOut.className = 'hint ok';
                    syncOut.textContent = `Skytec sincronizado: ${d.con_candados} de ${d.tarjetas} tarjetas con R1 y R2 tienen sus candados` + (d.parciales ? ` · ${d.parciales} con solo uno` : '')
                        + ` · ${d.sin_candados} sin candado.` + (f.length ? ` Faltan: ${f.slice(0, 30).join(', ')}${f.length > 30 ? '…' : ''}.` : '');
                    toast('Skytec sincronizado', { kind: 'ok' }); ctx.actualizar();
                } }, icon('refresh'), 'Sincronizar Skytec');
                return b;
            }
            // Texto para el ticket de entrega a almacén (función pura: recibe tarjetas, devuelve texto).
            // v1.4.112: el tipo de equipo sale del gabinete de cada tarjeta (antes «Quintalock» fijo: la 0105 Translock salió como Quintalock)
            const ticketFijo = (eq) => `Actividad realizada:
Se realiza el proceso de fabricación y ensamble de dispositivos ${eq}, utilizando las tarjetas TQT R1, TQT R2 y TQT R3.
Como parte de la preparación del material, se cortan cables en longitudes de 10 cm y 50 cm, de acuerdo con las necesidades de conexión de cada una de las tarjetas.
Posteriormente, se realiza la soldadura de los cables y componentes correspondientes sobre las PCB de las tarjetas TQT R1, TQT R2 y TQT R3.
Una vez terminado el proceso de soldadura, las tarjetas son limpiadas utilizando alcohol isopropílico, con el objetivo de eliminar residuos generados durante el proceso de ensamble.
Después de la limpieza, se realiza la programación del firmware correspondiente en las tarjetas electrónicas y posteriormente se lleva a cabo su ensamble inicial.
En los motores se instalan sensores magnéticos, cuya función es detectar las posiciones de apertura y cierre del mecanismo.
Una vez preparados los motores, sensores y tarjetas TQT, se realiza el ensamble completo del sistema para efectuar las primeras pruebas de funcionamiento en conjunto.
Después de validar el funcionamiento inicial, las tarjetas TQT R1 y TQT R2 se colocan dentro de sus respectivos moldes y se aplica caucho de silicón como material de protección y encapsulado.
Se preparan y ensamblan los moldes necesarios para realizar correctamente el proceso de encapsulado de las tarjetas R1 y R2.
Las tarjetas permanecen en los moldes hasta el día siguiente para permitir el correcto curado del caucho de silicón.
Una vez finalizado el proceso de curado, las tarjetas son retiradas de los moldes, se realiza nuevamente el ensamble completo del ${eq} y se ejecuta una prueba final de funcionamiento.
Finalmente, se colocan las etiquetas de identificación correspondientes y los dispositivos terminados son entregados a almacén, junto con el registro de información de cada una de las tarjetas utilizadas.
Pruebas realizadas:
Se verifica individualmente la correcta programación y funcionamiento de las tarjetas TQT R1, TQT R2 y TQT R3 antes de realizar el ensamble completo.
Se comprueba el funcionamiento de los sensores magnéticos instalados en los motores, verificando la detección de las posiciones de apertura y cierre.
Se realiza una primera prueba funcional con las tres tarjetas TQT, motor y sensores ensamblados, para confirmar el correcto funcionamiento del sistema antes del proceso de encapsulado.
Después del encapsulado de las tarjetas R1 y R2 con caucho de silicón y su posterior curado, se realiza nuevamente el ensamble completo de cada ${eq}.
Se efectúa una prueba final de funcionamiento para verificar que el proceso de encapsulado, desmolde y reensamble no haya afectado el funcionamiento eléctrico, electrónico o mecánico del dispositivo.
Una vez aprobada la prueba final, se colocan las etiquetas correspondientes y se registran los identificadores de las tarjetas instaladas en cada equipo.
Resultado de las pruebas:
Se completa satisfactoriamente el proceso de preparación, soldadura, limpieza, programación, ensamble, encapsulado y prueba de los dispositivos ${eq}.
Las tarjetas TQT R1, TQT R2 y TQT R3 utilizadas en los equipos quedan correctamente programadas e integradas.
Se valida el funcionamiento de los sensores magnéticos encargados de identificar las posiciones de apertura y cierre del motor.
Después del proceso de encapsulado con caucho de silicón, los dispositivos continúan funcionando correctamente durante las pruebas finales.
Las tarjetas R1 y R2 quedan protegidas mediante el encapsulado de silicón, proporcionando mayor protección física a la electrónica.
Los equipos terminados son identificados mediante sus respectivas etiquetas y registrados con la información de las tarjetas utilizadas.
Finalmente, los ${eq} aprobados son entregados a almacén como unidades completas y funcionales.
Equipos fabricados y registrados:
`;
            function ticketTexto(tarjetas, hoyIso) {
                const v = (x) => (x ? String(x) : '—');
                const nombre = (t, k) => (t['nombre_' + k] || (t[k] && t[k].nombre));
                const mac = (t, k) => (t['mac_' + k] || (t[k] && t[k].mac));
                const lista = [...tarjetas].sort((a, b) => String(a.id_tarjeta_num).localeCompare(String(b.id_tarjeta_num), undefined, { numeric: true }));
                const gabs = [...new Set(lista.map((t) => t.gabinete).filter(Boolean))].sort((a, b) => (a === 'Quintalock' ? -1 : b === 'Quintalock' ? 1 : a.localeCompare(b)));
                const eq = gabs.length ? gabs.join(' y ') : 'Quintalock';
                const bloques = lista.map((t) => `${t.gabinete || eq} ${String(t.id_tarjeta_num).padStart(4, '0')}\n`
                    + `TQT R1: ${v(nombre(t, 'r1'))} | MAC: ${v(mac(t, 'r1'))} |\n`
                    + `TQT R2: ${v(nombre(t, 'r2'))} | MAC: ${v(mac(t, 'r2'))} |\n`
                    + `TQT R3: ${v(nombre(t, 'r3'))} |\n`).join('');
                const fechas = lista.map((t) => t.fecha_real).filter(Boolean).sort();
                const iso = fechas.length ? fechas[fechas.length - 1] : hoyIso;
                const [y, m, d] = String(iso).slice(0, 10).split('-');
                return `${ticketFijo(eq)}${bloques}Fecha de publicación a productivo:\n`
                    + `Los dispositivos fueron finalizados, registrados y entregados a almacén el día ${d}-${m}-${y}.\n`
                    + 'Al tratarse de un proceso de fabricación y ensamble de hardware, no existe una publicación de software a productivo; la liberación corresponde a la entrega física de los equipos terminados y aprobados a almacén.\n';
            }
            async function copiarTexto(txt, area) {
                try { await navigator.clipboard.writeText(txt); return true; } catch (e) { /* respaldo */ }
                try { area.focus(); area.select(); return document.execCommand('copy'); } catch (e) { return false; }
            }
            function botonTicket() {
                return h('button', { class: 'btn', type: 'button', title: 'Texto para Ticket', style: 'background:#F2B33D;border-color:#F2B33D;color:#1b1300', onclick: () => {
                    const todas = (st.tars || []).slice().sort((a, b) => util.cmp(a.id_tarjeta_num, b.id_tarjeta_num));
                    const marcas = new Map();
                    const lista = h('div', { class: 'stack', style: 'max-height:40vh;overflow:auto' }, todas.length ? todas.map((t) => {
                        const cb = h('input', { type: 'checkbox', id: 'tk' + t.id }); cb.checked = st.sel.has(t.id); marcas.set(t, cb);
                        return h('label', { class: 'row', for: 'tk' + t.id, style: 'gap:8px' }, cb, h('span', { class: 'mono' }, String(t.id_tarjeta_num).padStart(4, '0')),
                            t.gabinete ? T.badge(t.gabinete, 'info') : h('span', { class: 'badge warn' }, 'Sin gabinete'),
                            h('small', { class: 'dim' }, [t.nombre_r1, t.nombre_r2, t.nombre_r3].filter(Boolean).join(' · ')));
                    }) : h('p', { class: 'muted' }, 'No hay tarjetas cargadas.'));
                    const area = h('textarea', { class: 'input mono', readonly: true, rows: 6, hidden: true, 'aria-label': 'Texto para Ticket' });
                    const body = [h('p', null, 'Selecciona las TQT a entregar'), lista, area];
                    sheet({ title: 'Texto para Ticket', body, actions: [{ label: 'Cerrar', kind: 'ghost', onClick: () => true }, { label: 'Generar y copiar',keepOpen: 'always', onClick: async () => {
                        const sel = todas.filter((t) => marcas.get(t).checked);
                        if (!sel.length) { toast('Marca al menos una tarjeta', { kind: 'bad' }); return false; }
                        // v1.4.112: sin gabinete no se sabe si es Quintalock o Translock: no se inventa
                        const sinGab = sel.filter((t) => !t.gabinete).map((t) => String(t.id_tarjeta_num).padStart(4, '0'));
                        if (sinGab.length) { toast(`Define el gabinete (Quintalock o Translock) de: ${sinGab.join(', ')}`, { kind: 'bad' }); return false; }
                        const d = new Date(), hoyIso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
                        const txt = ticketTexto(sel, hoyIso);
                        area.value = txt; area.hidden = false;
                        const ok = await copiarTexto(txt, area);
                        toast(ok ? `Texto copiado (${sel.length} tarjeta${sel.length === 1 ? '' : 's'})` : 'No se pudo copiar solo: selecciona el texto y cópialo', { kind: ok ? 'ok' : 'bad' });
                        return false;
                    } }] });
                } }, icon('box'), 'Ticket');
            }
            function botonSkytec(t) {
                if (!T.r1r2Programadas(t) || t.skytec) return null;
                const out = h('p', { class: 'hint', 'aria-live': 'polite' });
                const b = h('button', { class: 'btn btn-primary', type: 'button', onclick: async () => {
                    // v1.4.62: Skytec tarda (sesión + lista + 2 altas); se espera hasta 2 min y se informa el avance, sin error falso.
                    b.disabled = true; b.lastChild.textContent = 'Creando candados…'; out.className = 'hint';
                    out.textContent = 'Creando los candados de R1 y R2 en Skytec… puede tardar hasta un minuto; no cierres el panel.';
                    const espera = setTimeout(() => { out.textContent = 'Skytec sigue procesando; esperando su confirmación…'; }, 15000);
                    const r = await api(`/api/tarjetas/${t.id}/skytec`, { method: 'POST', body: {}, timeout: 120000 });
                    clearTimeout(espera); b.disabled = false; b.lastChild.textContent = 'Crear candados en Skytec';
                    if (!r.ok) {
                        out.className = 'hint bad';
                        out.textContent = (r.network ? 'No llegó la confirmación de Skytec (tardó demasiado o se perdió la conexión). Puede que sí se hayan creado: pulsa «Sincronizar Skytec» o vuelve a intentar; no se duplican.' : 'Skytec: no se crearon los candados. ' + (r.error || 'Sin detalle'));
                        return;
                    }
                    const txt = { creado: 'creado ✓', ya_existia: 'ya existía ✓', error: 'no se creó' };
                    out.className = r.data.ok ? 'hint ok' : 'hint bad';
                    out.textContent = (r.data.ok ? 'Candados listos en Skytec. ' : 'Skytec con errores. ') + r.data.items.map((i) => `${i.slot} ${i.nombre}: ${txt[i.estado]}` + (i.estado === 'error' ? ' — ' + i.detalle : '')).join(' · ');
                    toast(r.data.ok ? `Tarjeta ${t.id_tarjeta_num}: candados de Skytec listos` : `Tarjeta ${t.id_tarjeta_num}: Skytec con errores; puedes reintentar`, { kind: r.data.ok ? 'ok' : 'bad' });
                    if (r.data.ok) ctx.actualizar();
                } }, icon('lock'), h('span', null, 'Crear candados en Skytec'));
                return h('div', { 'data-escribe': true, style: 'display:flex;flex-direction:column;gap:4px' }, b, out);
            }
            function pintarPanel(enfocar) {
                const t = st.abierta && st.tars ? st.tars.find((x) => x.id === st.abierta) : null;
                const panelTop = panel && panel.dataset.t === String(st.abierta) ? panel.scrollTop : 0;   // v1.4.132: mismo detalle -> conserva su scroll
                if (panel) { panel.remove(); panel = null; }
                split.dataset.panel = t ? '1' : '';
                if (!t) return;
                const num = h('span', { class: 'num' }, t.id_tarjeta_num);
                const cerrar = h('button', { class: 'iconbtn', type: 'button', 'aria-label': 'Cerrar el detalle (Esc)', title: 'Cerrar (Esc)', onclick: () => cerrarPanel(true) }, icon('x'));
                panel = h('section', { class: 'esc-panel', 'aria-labelledby': 'tarPanelT', tabindex: '-1' },
                    h('header', null, h('div', null, h('div', { class: 'silk', style: 'margin-bottom:3px' }, 'Tarjeta'), h('span', { id: 'tarPanelT', class: 'sr-only' }, `Detalle de la tarjeta ${t.id_tarjeta_num}`), num), h('div', { class: 'grow' }), T.tarjetaBadge(t), cerrar),
                    h('div', { class: 'cuerpo' },
                        h('a', { class: 'btn', href: '/monitor#/validacion?tarjeta=' + t.id }, 'Pruebas e historial de esta tarjeta'),
                        // v1.4.94: qué le falta para quedar FINALIZADA
                        // v1.4.98: lista por placa de lo que falta (la R3 solo necesita estar programada; su aprobación no es requisito)
                        (() => {
                            const fl = T.faltantesFinalizar(t);
                            if (!fl.length) return h('p', { class: 'hint' }, T.badge('FINALIZADA', 'final', 'check'), ' R1, R2 y R3 programadas, Skytec y prueba TQT aprobada.');
                            return h('section', { class: 'esc-falta', role: 'status', 'aria-label': 'Para finalizar' }, h('div', { class: 'silk' }, 'Para finalizar'),
                                h('ul', null, fl.map((i) => h('li', null, ['R1', 'R2', 'R3'].includes(i.placa) ? T.tipoChip(i.placa, {}) : h('span', { class: 'esc-falta-ambito' }, i.placa === 'TARJETA' ? 'Tarjeta' : i.placa), h('span', null, i.texto)))),
                                t.r3 && !t.r3.aprobada ? h('p', { class: 'hint' }, 'La R3 sin aprobar no impide finalizar.') : null);
                        })(),
                        botonSkytec(t),
                        h('div', { class: 'esc-placas' }, ['R1', 'R2', 'R3'].map((sl) => h('div', { class: 'esc-placa-w' },
                            util.placaCard(sl, conFw(t, sl.toLowerCase())),
                            // v1.3.67: Cambiar/Quitar junto a su placa (antes al final del panel)
                            h('div', { class: 'row esc-slot-acts', 'data-escribe': true },
                                h('button', { class: 'btn btn-sm', type: 'button', onclick: () => elegirPlaca(sl, `${t[sl.toLowerCase()] ? 'Cambiar' : 'Asignar'} ${sl} de la tarjeta ${t.id_tarjeta_num}`, async (np) => {
                                    const r = await api(`/api/tarjetas/${t.id}/asignar`, { method: 'PUT', body: { ranura: sl, pcb_id: np.id } });
                                    if (!r.ok) { toast(r.error, { kind: 'bad' }); return; } toast(`${sl} ${t[sl.toLowerCase()] ? 'cambiada' : 'asignada'}: ${np.nombre}`, { kind: 'ok' }); ctx.actualizar();
                                }) }, icon('link'), t[sl.toLowerCase()] ? 'Cambiar' : 'Asignar'),
                                t[sl.toLowerCase()] ? h('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'aria-label': `Quitar la ${sl} de la tarjeta ${t.id_tarjeta_num}`, onclick: async () => {
                                    const r = await api(`/api/tarjetas/${t.id}/asignar`, { method: 'PUT', body: { ranura: sl, pcb_id: null } });
                                    if (!r.ok) { toast(r.error, { kind: 'bad' }); return; } toast(`${sl} quitada: quedó suelta`, { kind: 'ok' }); ctx.actualizar();
                                } }, icon('unlink'), 'Quitar') : null)))),
                        bloqueEntrega(t),
                        window.TQTMateriales ? window.TQTMateriales.bloque(t.id, ctx) : null,
                        h('div', { class: 'esc-acc esc-acc-prim' },
                            h('a', { class: 'btn btn-primary', href: `/dymo?tarjeta_id=${t.id}` }, icon('printer'), 'Etiqueta DYMO'),
                            h('a', { class: 'btn', href: `#/consultar?codigo=${encodeURIComponent((t.r1 || t.r2 || t.r3 || {}).nombre || String(t.id_tarjeta_num))}` }, icon('consultar'), 'Ver ficha'),
                            h('button', { class: 'btn', type: 'button', onclick: () => util.copiar(util.resumenTarjeta(Object.assign({}, t, { r1: conFw(t, 'r1'), r2: conFw(t, 'r2'), r3: conFw(t, 'r3') })), 'Datos copiados') }, icon('paste'), 'Copiar datos')),
                        t.no_sirve ? h('div', { class: 'esc-nosirve', role: 'note' }, icon('alert'), h('div', null, h('b', null, `No sirve: ${t.no_sirve.nombre || t.no_sirve.placa || 'placa'}`),
                            h('span', null, `${t.no_sirve.motivo || ''} Al desemparejar, solo esa placa queda en FALLA; las demás vuelven sueltas.`))) : null,
                        h('div', { class: 'esc-acc esc-acc-peligro', 'data-escribe': true },
                            h('button', { class: 'btn', type: 'button', onclick: () => noSirve(t) }, icon('alert'), t.no_sirve ? 'Quitar «No sirve»' : 'No sirve…'),
                            h('button', { class: 'btn btn-danger', type: 'button', onclick: () => desemparejar([t.id]) }, icon('unlink'), 'Desemparejar'))));
                panel.dataset.t = String(t.id);
                split.append(panel);
                if (panelTop) panel.scrollTop = panelTop;
                if (enfocar) panel.focus({ preventScroll: true });
            }
            function abrir(id, enfocar) {
                st.abierta = id; lista(); pintarPanel(enfocar);
                const url = `#/tarjetas?id=${id}`; if (location.hash !== url) history.replaceState(null, '', url);
            }
            function cerrarPanel(volver) {
                const id = st.abierta; st.abierta = null; lista(); pintarPanel(false);
                if (location.hash.startsWith('#/tarjetas?id=')) history.replaceState(null, '', '#/tarjetas');
                if (volver && id !== null) { const tr = [...tw.querySelectorAll('tr[data-k]')].find((x) => x.dataset.k === String(id)); if (tr) tr.focus(); }
            }
            const onEsc = (e) => { if (e.key === 'Escape' && st.abierta && !document.querySelector('.sheet') && panel && (panel.contains(document.activeElement) || tw.contains(document.activeElement) || document.activeElement === document.body)) { e.preventDefault(); cerrarPanel(true); } };
            document.addEventListener('keydown', onEsc);

            // ---- por emparejar (vista previa de lo que hará «Emparejar completas») y armado a mano
            async function cargarSug() {
                const r = await api(`/api/emparejar/sugerencias?r3=${selR3.value}${loteId() ? `&lote_id=${loteId()}` : ''}`);
                st.sug = r.ok ? r.data : null; pintarSug(r.ok ? '' : r.error);
            }
            function pintarSug(error) {
                const g = st.sug;
                if (!g) { sugBox.replaceChildren(h('div', { class: 'esc-h' }, h('h2', { id: 'sugT' }, 'Por emparejar')), error ? util.errorBox(error, cargarSug) : util.cargando('Leyendo las placas sueltas…')); return; }
                const sueltas = ['R1', 'R2', 'R3'].map((tp) => (g.sueltas[tp] || []).length);
                const imp = g.impares || [];
                const filas = [...g.completas.map((x) => Object.assign({ tipo: 'Pareja' }, x)), ...imp.map((x) => Object.assign({ tipo: 'Impar' }, x))];
                const cols = [
                    { id: 'n', titulo: 'Tarjeta', cel: (x) => h('span', { class: 'mono', style: 'font-weight:600' }, x.id_tarjeta_num), sort: (a, b) => util.cmp(a.id_tarjeta_num, b.id_tarjeta_num) },
                    { id: 't', titulo: 'Tipo', cel: (x) => T.badge(x.tipo, x.tipo === 'Pareja' ? 'ok' : 'info'), valor: (x) => x.tipo },
                    { id: 'r1', titulo: 'R1', cel: (x) => util.placaCelda(x.r1, 'R1'), sortable: false },
                    { id: 'r2', titulo: 'R2', cel: (x) => util.placaCelda(x.r2, 'R2'), sortable: false },
                    { id: 'r3', titulo: 'R3', cls: 'c-2', cel: (x) => (x.r3 ? util.placaCelda(x.r3, 'R3') : h('span', { class: 'muted' }, selR3.value === 'auto' ? 'sin R3' : 'a mano')), sortable: false },
                    { id: 'acc', titulo: '', sr: 'Acciones', sortable: false, cls: 'act', cel: (x) => (x.tipo === 'Pareja' ? h('button', { class: 'btn btn-sm', type: 'button', 'data-escribe': true, 'aria-label': `Unir la tarjeta ${x.id_tarjeta_num}`, onclick: () => unir(x.serie) }, icon('link'), 'Unir') : null) },
                ];
                const tabla = h('div');
                const pl = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
                sugBox.replaceChildren(
                    h('div', { class: 'esc-h' }, h('h2', { id: 'sugT' }, 'Por emparejar')),
                    h('p', { class: 'muted' }, `Placas sueltas: ${sueltas[0]} R1 · ${sueltas[1]} R2 · ${sueltas[2]} R3. Se crearán ${pl(g.completas.length, 'pareja', 'parejas')} y ${pl(imp.length, 'impar', 'impares')}`
                        + (g.r3_pendientes && g.r3_pendientes.length ? `, y se montarán ${g.r3_pendientes.length} R3 en tarjetas existentes` : '') + '. '
                        + (selR3.value === 'manual' ? 'La R3 se asigna a mano en cada tarjeta.' : '')),
                    filas.length ? tabla : h('p', { class: 'muted' }, sueltas[0] + sueltas[1] + sueltas[2] ? 'No hay R1 y R2 por emparejar; las sueltas se pueden armar a mano.' : 'No hay placas sueltas: recíbelas y confírmalas con el celular.'),
                    h('div', { class: 'row wrap' }, h('button', { class: 'btn', type: 'button', 'data-escribe': true, onclick: armarMano }, icon('plus'), 'Armar a mano (impar)'),
                        h('div', { class: 'grow' }), conteoTar, h('div', { class: 'grow' }), botonTicket(), botonSync()),
                    syncOut);
                if (filas.length) util.pintarTabla(tabla, { cols, rows: filas, key: (x) => x.id_tarjeta_num, sort: { id: 'n', dir: 'asc' }, onSort: () => {}, label: (x) => `Tarjeta ${x.id_tarjeta_num}`, limit: 50, onMas: () => {}, caption: 'Tarjetas que se crearán al emparejar' });
            }
            async function unir(serie) {
                const r = await api('/api/emparejar/auto', { method: 'POST', body: { lote_id: loteId(), series: [serie], r3: selR3.value } });
                if (!r.ok) { toast(r.error || 'No se pudo unir', { kind: 'bad' }); return; }
                const n = (r.data.creadas || []).length; toast(n ? `Tarjeta ${serie} creada` : `No se pudo unir ${serie}: ${(r.data.omitidas[0] || {}).motivo || ''}`, { kind: n ? 'ok' : 'bad' }); ctx.actualizar();
            }
            /** Elige una placa DISPONIBLE del tipo dado (lista con búsqueda). */
            function elegirPlaca(tipo, titulo, onPick) {
                const busca = h('input', { class: 'input', type: 'search', placeholder: 'Buscar por número', 'aria-label': 'Buscar placa', autocomplete: 'off' });
                const lst = h('div', { class: 'stack', style: 'max-height:42vh;overflow:auto;gap:4px' });
                let items = []; let sh = null;
                const pinta = () => {
                    const q2 = busca.value.trim().toLowerCase();
                    const rows = items.filter((p) => !q2 || p.nombre.toLowerCase().includes(q2));
                    lst.replaceChildren(...(rows.length ? rows.map((p) => h('button', { class: 'btn btn-ghost', type: 'button', style: 'justify-content:flex-start', onclick: () => { sh.close(); onPick(p); } }, T.tipoChip(p.tipo), h('span', { class: 'mono' }, p.nombre)))
                        : [h('p', { class: 'muted' }, `No hay ${tipo} sueltas${q2 ? ' con esa búsqueda' : ''}.`)]));
                };
                busca.addEventListener('input', pinta);
                sh = sheet({ title: titulo, body: [busca, lst], actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }] });
                api(`/api/pcb?tipo=${tipo}&estado_ciclo=DISPONIBLE&limit=1000`).then((r) => { items = (r.ok && r.data && r.data.items) || []; pinta(); });
            }
            function armarMano() {
                const pick = { R1: null, R2: null, R3: null }; const err = h('div', { class: 'hint err', role: 'alert' });
                const num = h('input', { class: 'input mono', id: 'amNum', inputmode: 'numeric', maxlength: 4, placeholder: 'Igual al de la R1', 'aria-label': 'Número de tarjeta' });
                num.addEventListener('input', () => { num.value = num.value.replace(/\D/g, ''); num.dataset.tocado = '1'; });
                const fila = (sl) => {
                    const nm = h('span', { class: 'mono' }, 'Sin elegir');
                    return h('div', { class: 'row', style: 'gap:10px' }, T.tipoChip(sl, { empty: true }), nm, h('div', { class: 'grow' }),
                        h('button', { class: 'btn btn-sm', type: 'button', onclick: () => elegirPlaca(sl, `Elegir ${sl}`, (p) => { pick[sl] = p; nm.textContent = p.nombre; if (sl === 'R1' && !num.dataset.tocado) num.value = p.serie; }) }, 'Elegir'));
                };
                sheet({ title: 'Armar tarjeta a mano', body: [h('p', { class: 'hint' }, 'Sirve para tarjetas impares: cualquier R1, R2 y R3 sueltas, aunque tengan números distintos.'), fila('R1'), fila('R2'), fila('R3'),
                    h('div', { class: 'field' }, h('label', { for: 'amNum' }, 'Número de tarjeta'), num), err],
                actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }, { label: 'Crear tarjeta', kind: 'primary', keepOpen: true, onClick: async () => {
                    err.textContent = ''; if (!pick.R1 && !pick.R2 && !pick.R3) { err.textContent = 'Elige al menos una placa.'; return false; }
                    const body = { lote_id: loteId(), r1_id: pick.R1 && pick.R1.id, r2_id: pick.R2 && pick.R2.id, r3_id: pick.R3 && pick.R3.id };
                    if (num.value) body.id_tarjeta_num = num.value.padStart(4, '0');
                    const r = await api('/api/tarjetas', { method: 'POST', body }); if (!r.ok) { err.textContent = r.error; return false; }
                    toast(`Tarjeta ${r.data.id_tarjeta_num} creada`, { kind: 'ok' }); ctx.actualizar(); return true;
                } }] });
            }

            // ---- emparejar / desemparejar
            const loteId = () => (ctx.lote() ? ctx.lote().id : undefined);
            async function emparejarTodas() {
                btnEmp.disabled = true;
                try {
                    const r = await api('/api/emparejar/auto', { method: 'POST', body: { lote_id: loteId(), r3: selR3.value } });
                    if (!r.ok) { toast(r.error || 'No se pudo emparejar', { kind: 'bad' }); return; }
                    const n = ((r.data && r.data.creadas) || []).length; const n3 = ((r.data && r.data.r3_asignadas) || []).length; const om = (r.data && r.data.omitidas) || [];
                    toast(n || n3 ? [n ? `${n} tarjeta${n === 1 ? '' : 's'} creada${n === 1 ? '' : 's'}` : '', n3 ? `${n3} R3 montada${n3 === 1 ? '' : 's'}` : ''].filter(Boolean).join(' · ') : 'No hay nada por emparejar (R1 + R2 confirmadas)', { kind: n || n3 ? 'ok' : 'bad' });
                    if (om.length) toast(`${om.length} omitida${om.length === 1 ? '' : 's'}: ${om.slice(0, 3).map((o) => `${o.serie} (${o.motivo})`).join(', ')}`, { ms: 5000 });
                    ctx.actualizar();
                } finally { btnEmp.disabled = false; }
            }
            /** ids = lista de tarjetas; null = todas las del lote. */
            /** v1.4.113: marca la tarjeta completa como «no sirve» por una placa (o quita la marca). */
            function noSirve(t) {
                const err = h('div', { class: 'hint err', role: 'alert' });
                if (t.no_sirve) {
                    sheet({ title: `¿Quitar «No sirve» de la tarjeta ${t.id_tarjeta_num}?`, body: [h('p', null, 'La tarjeta vuelve a su estado normal.'), err],
                        actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }, { label: 'Quitar marca', kind: 'primary', keepOpen: true, onClick: async () => {
                            const r = await api(`/api/tarjetas/${t.id}/no-sirve`, { method: 'PUT', body: { ranura: null } });
                            if (!r.ok) { err.textContent = r.error; return false; } toast(`Tarjeta ${t.id_tarjeta_num}: marca «No sirve» quitada`, { kind: 'ok' }); ctx.actualizar(); return true;
                        } }] });
                    return;
                }
                const ops = ['R1', 'R2', 'R3'].filter((sl) => t[sl.toLowerCase()]);
                const radios = ops.map((sl, i) => h('label', { class: 'esc-chk des-op' }, h('input', { type: 'radio', name: 'nsPlaca', value: sl, checked: i === 0 }), `${sl} · ${t[sl.toLowerCase()].nombre}`));
                const motivo = h('input', { class: 'input', id: 'nsMotivo', maxlength: 300, placeholder: 'p. ej. no enciende' });
                sheet({ title: `Tarjeta ${t.id_tarjeta_num}: no sirve`, body: [
                    h('p', null, 'Toda la tarjeta queda marcada «No sirve». Al desemparejarla, solo la placa elegida queda en FALLA y las demás vuelven sueltas, sin pareja.'),
                    h('fieldset', { class: 'des-que' }, h('legend', null, '¿Qué placa falló?'), ...radios),
                    h('label', { class: 'lbl', for: 'nsMotivo' }, 'Motivo (opcional)'), motivo, err],
                actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }, { label: 'Marcar «No sirve»', kind: 'danger', keepOpen: true, onClick: async () => {
                    const sel = radios.find((l) => l.firstChild.checked);
                    const r = await api(`/api/tarjetas/${t.id}/no-sirve`, { method: 'PUT', body: { ranura: sel ? sel.firstChild.value : null, motivo: motivo.value.trim() || null } });
                    if (!r.ok) { err.textContent = r.error; return false; } toast(`Tarjeta ${t.id_tarjeta_num} marcada «No sirve»`, { kind: 'ok' }); ctx.actualizar(); return true;
                } }] });
            }
            function desemparejar(ids) {
                const items = ids ? st.tars.filter((t) => ids.includes(t.id)) : st.tars;
                if (!items.length) return;
                const forzar = h('input', { type: 'checkbox', id: 'desForzar' });
                const err = h('div', { class: 'hint err', role: 'alert' });
                const nums = items.slice(0, 12).map((t) => t.id_tarjeta_num).join(', ') + (items.length > 12 ? ` y ${items.length - 12} más` : '');
                const n = items.length;
                // v1.3.56: con UNA tarjeta se elige qué desemparejar: toda, o solo su R1, R2 o R3 (las demás siguen emparejadas)
                const uno = n === 1 ? items[0] : null;
                const opciones = uno ? [['todo', 'Toda la tarjeta (R1, R2 y R3)'], ...['R1', 'R2', 'R3'].filter((sl) => uno[sl.toLowerCase()])
                    .map((sl) => [sl, `Solo la ${sl} · ${uno[sl.toLowerCase()].nombre}`])] : [];
                const radios = opciones.map(([v, txt], i) => h('label', { class: 'esc-chk des-op' },
                    h('input', { type: 'radio', name: 'desQue', value: v, checked: i === 0, onchange: () => { chkForzar.hidden = v !== 'todo'; boton(); } }), txt));
                const que = () => (radios.find((l) => l.firstChild.checked) || { firstChild: { value: 'todo' } }).firstChild.value;
                const chkForzar = h('label', { class: 'esc-chk', for: 'desForzar' }, forzar, 'Incluir las que ya tienen pruebas registradas');
                let btnOk = null;
                const boton = () => { if (!btnOk) btnOk = [...document.querySelectorAll('.sheet .actions .btn-danger')].pop(); if (btnOk) btnOk.textContent = que() === 'todo' ? `Desemparejar ${n}` : `Quitar ${que()}`; };
                sheet({ title: ids ? `¿Desemparejar ${n} tarjeta${n === 1 ? '' : 's'}?` : `¿Desemparejar TODAS las tarjetas (${n})?`, body: [
                    h('p', null, 'Las placas R1/R2/R3 vuelven al inventario como sueltas y se pueden emparejar otra vez. Las placas y sus MAC no se borran.'
                        + (items.some((t) => t.no_sirve) ? ' En las tarjetas marcadas «No sirve», la placa que falló queda en FALLA.' : '')),
                    h('p', { class: 'mono muted', style: 'max-height:96px;overflow:auto' }, nums),
                    radios.length > 1 ? h('fieldset', { class: 'des-que' }, h('legend', null, '¿Qué quieres desemparejar?'), ...radios) : null,
                    chkForzar, err],
                actions: [{ label: 'Conservar', kind: 'ghost', onClick: () => true }, { label: `Desemparejar ${n}`, kind: 'danger', keepOpen: true, onClick: async () => {
                    const q = que();
                    if (uno && q !== 'todo') {
                        const r = await api(`/api/tarjetas/${uno.id}/asignar`, { method: 'PUT', body: { ranura: q, pcb_id: null } });
                        if (!r.ok) { err.textContent = r.error; return false; }
                        toast(`${q} quitada de la tarjeta ${uno.id_tarjeta_num}: ${uno[q.toLowerCase()].nombre} quedó suelta`, { kind: 'ok' });
                        ctx.actualizar(); return true;
                    }
                    const body = ids ? { ids, forzar: forzar.checked } : { todas: true, lote_id: loteId(), forzar: forzar.checked };
                    const r = await api('/api/tarjetas/disolver', { method: 'POST', body });
                    if (!r.ok) { err.textContent = r.error; return false; }
                    const d = r.data.disueltas.length; const om = r.data.omitidas.length;
                    st.sel.clear(); if (st.abierta && r.data.disueltas.some((x) => x.id === st.abierta)) st.abierta = null;
                    toast(`${d} tarjeta${d === 1 ? '' : 's'} desemparejada${d === 1 ? '' : 's'}: ${r.data.liberadas} placa${r.data.liberadas === 1 ? '' : 's'} quedaron sueltas${r.data.fallas ? ` y ${r.data.fallas} en FALLA` : ''}${om ? `; ${om} omitida${om === 1 ? '' : 's'} (tienen pruebas)` : ''}`, { kind: om && !d ? 'bad' : 'ok' });
                    ctx.actualizar(); return true;
                } }] });
            }

            async function cargar(mostrar) {
                if (mostrar && !st.tars) tw.replaceChildren(util.cargando('Cargando las tarjetas…'));
                // v1.4.131: FW desactualizado (R1/R2 en proceso) para el punto naranja; si falla, la tabla sale igual sin marcas
                const fwReq = api('/api/stm32/fw-desactualizadas').then((r) => { if (r.ok) st.fwOld = { r1: r.data.r1 || {}, r2: r.data.r2 || {} }; }).catch(() => {});
                try { st.tars = await ctx.tarjetas(); st.error = ''; } catch (e) { st.error = e.message; }
                await fwReq;
                if (st.error && !st.tars) { tw.replaceChildren(util.errorBox(st.error, () => cargar(true))); return; }
                if (st.abierta && !st.tars.find((t) => t.id === st.abierta)) st.abierta = null;
                lista(); pintarPanel(false); cargarSug(); if (desdeIn.value) reporteDia();
            }
            // ---- reporte por fecha (v1.3.35) o rango de fechas (v1.3.41): completadas (fecha de finalizado) y entregadas (fecha real), de todos los lotes
            const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
            const hoy = iso(new Date());
            const desdeIn = h('input', { class: 'input', type: 'date', id: 'tarDia', value: P.get('desde') || P.get('fecha') || '', max: hoy, 'aria-label': 'Desde' });
            const hastaIn = h('input', { class: 'input', type: 'date', id: 'tarDiaHasta', value: P.get('hasta') || '', max: hoy, 'aria-label': 'Hasta (opcional)' });
            const diaRes = h('div', { class: 'esc-dia-res', role: 'status', 'aria-live': 'polite' });
            const btnXls = h('a', { class: 'btn btn-primary', hidden: true, download: '' }, icon('download'), 'Exportar Excel');
            const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
            const corta = (s) => { const [a, m, d] = s.split('-').map(Number); return `${d} ${MES[m - 1]} ${a}`; };
            /** Rango elegido: { a, b, uno, txt } o null. Sin "hasta" (o igual a "desde") = un solo día. */
            function rango() {
                let a = desdeIn.value, b = hastaIn.value || a;
                if (!a && b) a = b;
                if (!a) return null;
                if (b < a) [a, b] = [b, a];
                return { a, b, uno: a === b, txt: a === b ? corta(a) : `${corta(a)} al ${corta(b)}` };
            }
            const btnMailDia = T.botonCorreo(() => { const r = rango(); return r ? { tipo: 'reporte_dia', desde: r.a, hasta: r.b, titulo: `Reporte de tarjetas del ${r.txt}` } : null; });
            const btnQuitarDia = h('button', { class: 'btn btn-ghost', type: 'button', hidden: true, onclick: () => { desdeIn.value = hastaIn.value = ''; marcarAtajo(); reporteDia(); } }, 'Quitar fechas');
            const kpiDia = (n, t, cls) => h('div', { class: 'esc-dia-kpi ' + cls }, h('b', {}, String(n)), h('span', {}, t));
            // atajos de rango
            const dias = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return iso(d); };
            const lunes = () => { const d = new Date(); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return iso(d); };
            const ATAJOS = [
                ['Hoy', () => [hoy, hoy]], ['Ayer', () => [dias(-1), dias(-1)]], ['Esta semana', () => [lunes(), hoy]],
                ['Últimos 7 días', () => [dias(-6), hoy]], ['Este mes', () => [hoy.slice(0, 8) + '01', hoy]],
                ['Mes pasado', () => { const d = new Date(); const p = new Date(d.getFullYear(), d.getMonth() - 1, 1); const u = new Date(d.getFullYear(), d.getMonth(), 0); return [iso(p), iso(u)]; }],
            ];
            const atajoBtns = ATAJOS.map(([t, f]) => h('button', { class: 'btn btn-sm btn-ghost esc-dia-atajo', type: 'button', 'aria-pressed': 'false', onclick: () => { const [a, b] = f(); desdeIn.value = a; hastaIn.value = b === a ? '' : b; reporteDia(); } }, t));
            function marcarAtajo() {
                const r = rango();
                ATAJOS.forEach(([, f], i) => { const [a, b] = f(); atajoBtns[i].setAttribute('aria-pressed', String(!!r && r.a === a && r.b === b)); });
            }
            async function reporteDia() {
                const r = rango(); st.dia = null; btnXls.hidden = btnQuitarDia.hidden = btnMailDia.hidden = !r; marcarAtajo();
                if (!r) { diaRes.replaceChildren(h('span', { class: 'muted' }, 'Elige un día o un rango (desde – hasta) para ver qué tarjetas se programaron, completaron o entregaron.')); lista(); return; }
                diaRes.replaceChildren(h('span', { class: 'muted' }, 'Consultando…'));
                const res = await api(`/api/reporte-dia?desde=${r.a}&hasta=${r.b}`);
                if (!res.ok) { diaRes.replaceChildren(h('span', { class: 'hint err' }, res.error)); lista(); return; }
                const d = res.data; st.dia = new Set(d.items.map((t) => t.id));
                const enLote = st.tars ? st.tars.filter((t) => st.dia.has(t.id)).length : 0;
                const q = r.uno ? `fecha=${r.a}` : `desde=${r.a}&hasta=${r.b}`;
                btnXls.href = T.loteUrl(`/api/reporte-dia/excel?${q}`); btnXls.setAttribute('download', r.uno ? `Tarjetas_${r.a}.xlsx` : `Tarjetas_${r.a}_a_${r.b}.xlsx`);
                diaRes.replaceChildren(kpiDia(d.programadas || 0, 'con programación', 'ok'), kpiDia(d.completadas, 'completadas', 'ok'), kpiDia(d.finalizadas || 0, 'finalizadas', 'ok'), kpiDia(d.entregadas, 'entregadas', 'info'),
                    h('span', { class: 'muted' }, (r.uno ? '' : `${d.dias} días · `) + (d.items.length ? `${enLote} de ${d.items.length} en este lote · la tabla muestra solo esas` : `Sin movimientos ${r.uno ? 'ese día' : 'en ese rango'}`)));
                lista();
            }
            desdeIn.addEventListener('change', () => { if (hastaIn.value && hastaIn.value < desdeIn.value) hastaIn.value = ''; hastaIn.min = desdeIn.value; reporteDia(); });
            hastaIn.addEventListener('change', reporteDia);
            hastaIn.min = desdeIn.value;
            // v1.3.57: desplegable; se recuerda abierto/cerrado y se abre solo si ya hay fechas elegidas
            let diaAbierto = false; try { diaAbierto = localStorage.getItem('tqt.tar.reporte') === '1'; } catch (e) { /* nada */ }
            const diaBox = h('details', { class: 'esc-blk esc-dia', open: diaAbierto || !!desdeIn.value },
                h('summary', { class: 'esc-dia-sum' }, h('span', { class: 'esc-dia-lbl' }, icon('clock'), 'Reporte por fecha'),
                    h('span', { class: 'muted esc-dia-sum-h' }, 'Tarjetas programadas, completadas o entregadas por día o rango')),
                h('div', { class: 'esc-dia-bar' },
                    h('label', { class: 'esc-dia-campo' }, h('span', { class: 'muted' }, 'Desde'), desdeIn),
                    h('label', { class: 'esc-dia-campo' }, h('span', { class: 'muted' }, 'Hasta'), hastaIn),
                    h('div', { class: 'esc-dia-atajos', role: 'group', 'aria-label': 'Rangos rápidos' }, atajoBtns),
                    h('div', { class: 'grow' }), btnQuitarDia, btnXls, btnMailDia),
                diaRes);
            diaBox.addEventListener('toggle', () => { try { localStorage.setItem('tqt.tar.reporte', diaBox.open ? '1' : '0'); } catch (e) { /* nada */ } });
            host.append(h('div', { class: 'esc-bar' }, contador, h('div', { class: 'esc-buscar' }, icon('search'), q), selGab, h('div', { class: 'esc-seg', role: 'group', 'aria-label': 'Estado de la tarjeta' }, segBtns), h('div', { class: 'grow' }), selR3, btnEmp, btnTodas), diaBox, sugBox, split);
            reporteDia();
            cargar(true);
            return {
                actualizar() { cargar(false); },
                parametros(p) { const id = +p.get('id') || null; if (id !== st.abierta) { st.abierta = id; lista(); pintarPanel(false); } if (p.get('q') !== null && p.get('q') !== st.q) { st.q = p.get('q'); q.value = st.q; lista(); }
                    if (p.get('estado') !== null) { st.estado = opts.some(([v]) => v === p.get('estado')) ? p.get('estado') : ''; segBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === st.estado))); lista(); } },
                desmontar() { document.removeEventListener('keydown', onEsc); },
            };
        },
    });
})();
