/* caiquen_inventario.js - Pestaña Inventario: filtros (búsqueda, estado, hardware, firmware, lote con conteo), tabla que en
 * móvil se vuelve lista, selección múltiple acotada a lo filtrado, acciones en masa (firmware, hardware, lote, estado,
 * eliminar con confirmación nombrada), edición de una placa y alta manual. El consultor solo ve.
 * API: GET /api/caiquen/pcb · POST /api/caiquen/pcb/masa · PATCH|DELETE /api/caiquen/pcb/{id} · PUT /api/caiquen/pcb/{id}/firmware
 *      POST /api/caiquen/pcb/manual · GET /api/caiquen/resumen (conteos de los filtros) */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon, api } = T;
    const $ = (id) => document.getElementById(id);
    const LIMITE = 1000, SIN = '__sin';
    const st = { f: { q: '', estado: '', version: '', firmware: '', lote: '' }, items: [], total: 0, sel: new Set(), seq: 0, estado: 'carga', error: '',
        vista: 'ecu', sub212: '', items212: [], res212: {} };   // vista: 'ecu' (tarjetas ECUMATICS) | '212' (Caiquén 212)
    let sec = null, ui = {};
    const plural = (n, s, p) => `${n} ${n === 1 ? s : (p || (s.endsWith('S') ? s : s + 's'))}`;
    const hayFiltros = () => Object.values(st.f).some((v) => v !== '');
    // El servidor manda `etiqueta`: el QR impreso (ECUMATICS_V11_0001) si aún corresponde a la placa, o el
    // nombre interno de la placa (altas manuales y registros antiguos). La ficha se abre siempre por `nombre`.
    const nombreVisible = (p) => P.ecu(p);

    // ------------------------------------------------------------------ filtros
    function opcion(valor, texto, n) { return h('option', { value: valor }, n == null ? texto : `${texto} (${n})`); }
    function selectFiltro(id, etiqueta, clave) {
        const s = h('select', { class: 'input', id, onchange: () => { st.f[clave] = s.value; cargar(); } });
        return { s, campo: h('div', { class: 'field' }, h('label', { for: id }, etiqueta), s) };
    }
    async function pintaOpciones() {
        const d = await P.resumen();
        // el valor deseado es el del filtro (puede venir de otra sección antes de que haya opciones)
        const pon = (sel, base, ops, clave) => {
            const v = st.f[clave];
            if (v && !ops.some((o) => o.value === v)) ops.push(opcion(v, v === SIN ? 'Sin firmware' : v));
            sel.replaceChildren(base, ...ops); sel.value = v;
        };
        const pe = (d && d.por_estado) || {};
        pon(ui.fEstado.s, opcion('', 'Todos'), Object.keys(P.ESTADOS).map((k) => opcion(k, P.ESTADOS[k].txt, d ? pe[k] || 0 : null)), 'estado');
        pon(ui.fVer.s, opcion('', 'Todos'), ((d && d.versiones) || []).map((x) => opcion(String(x.version), P.hw(x.version), x.n)), 'version');
        const fws = (d && d.firmwares) || [], sinFw = fws.find((x) => !x.firmware);
        pon(ui.fFw.s, opcion('', 'Todos'), [opcion(SIN, 'Sin firmware', sinFw ? sinFw.n : null)].concat(fws.filter((x) => x.firmware).map((x) => opcion(x.firmware, x.firmware, x.n))), 'firmware');
        pon(ui.fLote.s, opcion('', 'Todos'), ((d && d.lotes) || []).filter((x) => x.lote).map((x) => opcion(x.lote, x.lote, x.n)), 'lote');
    }
    function limpiar() {
        st.f = { q: '', estado: '', version: '', firmware: '', lote: '' };
        ui.q.value = ''; [ui.fEstado, ui.fVer, ui.fFw, ui.fLote].forEach((x) => { x.s.value = ''; });
        cargar();
    }

    // ------------------------------------------------------------------ datos
    async function cargar() {
        const n = ++st.seq;
        if (st.vista === '212') return cargar212(n);
        st.estado = 'carga'; pinta();
        const q = new URLSearchParams({ limit: String(LIMITE) });
        Object.entries(st.f).forEach(([k, v]) => { if (v !== '') q.set(k, v); });
        const r = await api('/api/caiquen/pcb?' + q.toString(), { timeout: 15000 });
        if (n !== st.seq) return;   // llegó otra consulta
        if (!r.ok) { st.estado = 'error'; st.error = r.error || 'No se pudo cargar el inventario'; pinta(); return; }
        st.items = (r.data && r.data.items) || [];
        st.total = (r.data && typeof r.data.total === 'number') ? r.data.total : st.items.length;
        const visibles = new Set(st.items.map((p) => p.id));
        [...st.sel].forEach((id) => { if (!visibles.has(id)) st.sel.delete(id); });   // la selección no sale de lo filtrado
        st.estado = 'ok'; pinta();
    }

    // ------------------------------------------------------------------ pintado
    function pinta() {
        if (st.vista === '212') return pinta212();
        ui.limpiar.hidden = !hayFiltros();
        const ro = P.soloLectura();
        if (st.estado === 'carga') {
            ui.cuenta.textContent = 'Cargando…';
            ui.zona.setAttribute('aria-busy', 'true');
            ui.zona.replaceChildren(h('div', { class: 'i-skel', 'aria-hidden': 'true' }, [1, 2, 3, 4, 5].map(() => h('span'))), h('p', { class: 'sr-only' }, 'Cargando ECUMATICS'));
            pintaMasa(); return;
        }
        ui.zona.removeAttribute('aria-busy');
        if (st.estado === 'error') {
            ui.cuenta.textContent = '';
            ui.zona.replaceChildren(P.error(st.error + '. Revisa la conexión con el servidor.', cargar));
            pintaMasa(); return;
        }
        const n = st.items.length;
        ui.cuenta.textContent = st.total > n ? `Mostrando ${n} de ${st.total} ECUMATICS` : plural(n, 'ECUMATICS');
        if (!n) {
            ui.zona.replaceChildren(hayFiltros()
                ? h('div', { class: 'c-vacio' }, icon('search'), h('b', null, 'Ninguna ECUMATICS coincide'), h('span', null, 'Prueba con otra búsqueda o quita los filtros.'),
                    h('button', { class: 'btn', type: 'button', onclick: limpiar }, icon('x'), 'Quitar filtros'))
                : h('div', { class: 'c-vacio' }, icon('box'), h('b', null, 'Aún no hay ECUMATICS'), h('span', null, 'Las ECUMATICS aparecen aquí cuando se reciben por QR o se dan de alta a mano.'),
                    ro ? null : h('div', { class: 'ban-acc' },
                        h('button', { class: 'btn btn-primary', type: 'button', onclick: alta }, icon('plus'), 'Dar de alta'),
                        h('button', { class: 'btn', type: 'button', onclick: () => P.abrir('recibir') }, icon('recibir'), 'Ir a Recibir ECUMATICS'))));
            pintaMasa(); return;
        }
        const todas = !ro && st.items.every((p) => st.sel.has(p.id));
        const chkTodas = ro ? null : h('input', { type: 'checkbox', class: 'i-chk', 'aria-label': `Seleccionar las ${n} ECUMATICS mostradas`, onchange: (e) => {
            st.items.forEach((p) => { if (e.target.checked) st.sel.add(p.id); else st.sel.delete(p.id); }); pinta();
        } });
        if (chkTodas) { chkTodas.checked = todas; chkTodas.indeterminate = !todas && st.items.some((p) => st.sel.has(p.id)); }
        const filas = st.items.map((p) => {
            const sel = st.sel.has(p.id);
            return h('tr', { dataset: { sel: sel ? '1' : '0' } },
                ro ? null : h('td', { class: 'i-c-chk' }, h('input', { type: 'checkbox', class: 'i-chk', checked: sel, 'aria-label': 'Seleccionar ' + nombreVisible(p), onchange: (e) => {
                    if (e.target.checked) st.sel.add(p.id); else st.sel.delete(p.id); pinta();
                } })),
                h('th', { scope: 'row', class: 'i-c-nom' }, h('button', { class: 'i-nom mono', type: 'button', title: 'Ver ficha e historial', onclick: () => P.abrir('consultar', p.nombre) }, nombreVisible(p))),
                h('td', { class: 'mono', 'data-l': 'Hardware' }, P.hw(p.version)),
                h('td', { class: 'mono', 'data-l': 'Firmware' }, p.firmware || h('span', { class: 'i-nada' }, 'Sin firmware')),
                h('td', { class: 'mono', 'data-l': 'Caiquén 212', title: p.serie_212 ? 'Caiquén 212 emparejado' : '' },
                    p.serie_212 ? h('span', null, p.serie_212, p.fw_212 ? h('small', { class: 'i-fw' }, ' FW ' + p.fw_212) : null) : h('span', { class: 'i-nada' }, 'Sin 212')),
                h('td', { class: 'i-c-est', 'data-l': 'Estado' }, P.estadoBadge(p.estado)),
                h('td', { 'data-l': 'Lote' }, p.lote || h('span', { class: 'i-nada' }, '—')),
                h('td', { 'data-l': 'Recibida' }, P.fecha(p.recibida_en, false)),
                ro ? null : h('td', { class: 'i-c-acc' }, h('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'aria-label': 'Editar ' + nombreVisible(p), onclick: () => editar(p) }, icon('edit'), h('span', null, 'Editar'))));
        });
        ui.zona.replaceChildren(h('div', { class: 'i-tabla' }, h('table', { class: 'grid' },
            h('caption', { class: 'sr-only' }, 'ECUMATICS' + (hayFiltros() ? ' filtradas' : '')),
            h('thead', null, h('tr', null,
                ro ? null : h('th', { class: 'i-c-chk', scope: 'col' }, chkTodas),
                h('th', { scope: 'col' }, 'ECUMATICS'), h('th', { scope: 'col' }, 'Hardware'), h('th', { scope: 'col' }, 'Firmware'), h('th', { scope: 'col' }, 'Caiquén 212'),
                h('th', { scope: 'col' }, 'Estado'), h('th', { scope: 'col' }, 'Lote'), h('th', { scope: 'col' }, 'Recibida'),
                ro ? null : h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Acciones')))),
            h('tbody', null, filas))));
        pintaMasa();
    }

    // ------------------------------------------------------------------ Caiquén 212 (v1.4.137)
    // Emparejados (con su tarjeta) y sin tarjeta (recibidos por rango). Solo lectura salvo «Emparejar».
    async function cargar212(n) {
        st.estado = 'carga'; pinta();
        const r = await api('/api/caiquen/212/inventario', { timeout: 15000 });
        if (n !== st.seq) return;
        if (!r.ok) { st.estado = 'error'; st.error = r.error || 'No se pudo cargar los Caiquén 212'; pinta(); return; }
        st.items212 = (r.data && r.data.items) || [];
        st.res212 = (r.data && r.data.resumen) || {};
        st.estado = 'ok'; pinta();
    }
    function pinta212() {
        ui.masa.hidden = true;
        ui.limpiar.hidden = !(st.f.q || st.sub212);
        if (st.estado === 'carga') {
            ui.cuenta.textContent = 'Cargando…';
            ui.zona.setAttribute('aria-busy', 'true');
            ui.zona.replaceChildren(h('div', { class: 'i-skel', 'aria-hidden': 'true' }, [1, 2, 3, 4, 5].map(() => h('span'))), h('p', { class: 'sr-only' }, 'Cargando Caiquén 212'));
            return;
        }
        ui.zona.removeAttribute('aria-busy');
        if (st.estado === 'error') {
            ui.cuenta.textContent = '';
            ui.zona.replaceChildren(P.error(st.error + '. Revisa la conexión con el servidor.', cargar));
            return;
        }
        const q = (st.f.q || '').trim().toLowerCase();
        const lista = st.items212.filter((x) => (st.sub212 === 'sin' ? x.tipo === 'suelto' : st.sub212 === 'con' ? x.tipo === 'pareja' : true)
            && (!q || `${x.serie} ${x.fw || ''} ${x.etiqueta || ''} ${x.lote || ''}`.toLowerCase().includes(q)));
        const emp = st.res212.emparejados || 0, sin = st.res212.sin_tarjeta || 0, tot = st.res212.total || 0;
        ui.cuenta.textContent = `${lista.length} de ${tot} Caiquén 212 · ${emp} con ECUMATICS · ${sin} sin tarjeta`;
        if (!lista.length) {
            const filtrado = !!(q || st.sub212);
            ui.zona.replaceChildren(filtrado
                ? h('div', { class: 'c-vacio' }, icon('search'), h('b', null, 'Ningún Caiquén 212 coincide'), h('span', null, 'Prueba con otra búsqueda o quita los filtros.'),
                    h('button', { class: 'btn', type: 'button', onclick: () => { st.f.q = ''; ui.q.value = ''; st.sub212 = ''; pintaVista(); pinta(); } }, icon('x'), 'Quitar filtros'))
                : h('div', { class: 'c-vacio' }, icon('box'), h('b', null, 'Aún no hay Caiquén 212 registrados'), h('span', null, 'Aparecen aquí al recibirlos (por cantidad o pegando una lista) o al emparejarlos con su ECUMATICS.'),
                    P.soloLectura() ? null : h('button', { class: 'btn btn-primary', type: 'button', onclick: () => P.abrir('recibir212') }, icon('recibir'), 'Ir a Recibir Caiquén 212')));
            return;
        }
        const ro = P.soloLectura();
        ui.zona.replaceChildren(h('div', { class: 'i-tabla' }, h('table', { class: 'grid' },
            h('caption', { class: 'sr-only' }, 'Caiquén 212' + (q || st.sub212 ? ' filtrados' : '')),
            h('thead', null, h('tr', null,
                h('th', { scope: 'col' }, 'Serie'), h('th', { scope: 'col' }, 'Firmware'), h('th', { scope: 'col' }, 'ECUMATICS'),
                h('th', { scope: 'col' }, 'Estado'), h('th', { scope: 'col' }, 'Origen'), h('th', { scope: 'col' }, 'Lote'), h('th', { scope: 'col' }, 'Recibido'),
                h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Acciones')))),
            h('tbody', null, lista.map((x) => {
                const conTarjeta = x.tipo === 'pareja';
                return h('tr', { dataset: { sel: '0' } },
                    h('th', { scope: 'row', class: 'i-c-nom' }, h('span', { class: 'mono' }, x.serie)),
                    h('td', { class: 'mono', 'data-l': 'Firmware' }, x.fw || h('span', { class: 'i-nada' }, 'Sin firmware')),
                    h('td', { 'data-l': 'ECUMATICS' }, conTarjeta
                        ? h('button', { class: 'i-nom mono', type: 'button', title: 'Ver ficha e historial', onclick: () => P.abrir('consultar', x.nombre) }, x.etiqueta)
                        : h('span', { class: 'i-nada' }, 'Sin tarjeta')),
                    h('td', { 'data-l': 'Estado' }, conTarjeta ? P.estadoBadge(x.estado) : h('span', { class: 'lt-est', 'data-k': 'warn' }, 'Pendiente de emparejar')),
                    h('td', { 'data-l': 'Origen' }, x.serie_origen === 'interna' ? 'Asignada por TQT' : 'De fábrica'),
                    h('td', { 'data-l': 'Lote' }, x.lote || h('span', { class: 'i-nada' }, '—')),
                    h('td', { 'data-l': 'Recibido' }, P.fecha(x.recibido, false)),
                    h('td', { class: 'i-c-acc' }, !conTarjeta && !ro
                        ? h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => P.abrir('emparejar') }, icon('link'), h('span', null, 'Emparejar'))
                        : null));
            })))));
    }

    /** Muestra u oculta los controles de cada vista y marca el conmutador. */
    function pintaVista() {
        const es212 = st.vista === '212';
        ui.bEcu.setAttribute('aria-pressed', String(!es212));
        ui.b212.setAttribute('aria-pressed', String(es212));
        [ui.fEstado, ui.fVer, ui.fFw, ui.fLote].forEach((x) => { x.campo.hidden = es212; });
        ui.campo212.hidden = !es212;
        ui.sub212.value = st.sub212;
        $('bAlta').hidden = es212;
        ui.q.placeholder = es212 ? 'Serie, firmware, ECUMATICS o lote' : 'ECUMATICS, nombre, serie, firmware o nota';
        ui.limpiar.hidden = es212 ? !(st.f.q || st.sub212) : !hayFiltros();
    }
    function cambiaVista(v, sub) {
        if (v === st.vista && (sub === undefined || sub === st.sub212)) return;
        st.vista = v; if (sub !== undefined) st.sub212 = sub;
        st.sel.clear(); pintaVista();
        if (v === 'ecu') pintaOpciones();
        cargar();
    }

    function pintaMasa() {
        const n = st.sel.size;
        ui.masa.hidden = n === 0 || P.soloLectura();
        ui.masaN.textContent = plural(n, 'seleccionada');
    }

    // ------------------------------------------------------------------ acciones en masa
    const seleccionadas = () => st.items.filter((p) => st.sel.has(p.id));
    async function masa(accion, valor, err) {
        const ids = [...st.sel];
        const body = { ids, accion };
        if (accion !== 'eliminar') body.valor = valor;
        const r = await api('/api/caiquen/pcb/masa', { method: 'POST', body, timeout: 20000 });
        if (!r.ok) { err.textContent = (r.error || 'No se aplicó el cambio.') + ' No se modificó ninguna ECUMATICS; inténtalo otra vez.'; return false; }
        const a = (r.data && r.data.afectadas) != null ? r.data.afectadas : ids.length;
        T.toast(accion === 'eliminar' ? `${plural(a, 'ECUMATICS eliminada', 'ECUMATICS eliminadas')}` : `${plural(a, 'ECUMATICS actualizada', 'ECUMATICS actualizadas')}`, { kind: 'ok' });
        st.sel.clear(); P.cambio(); cargar();
        return true;
    }
    function hojaMasa(titulo, campo, accion, leerValor, ayuda) {
        const n = st.sel.size, err = h('p', { class: 'hoja-err', role: 'alert' });
        T.sheet({
            title: titulo,
            body: [h('p', null, `Se aplicará a ${plural(n, 'ECUMATICS seleccionada', 'ECUMATICS seleccionadas')}.`), campo, ayuda ? h('p', { class: 'ayuda' }, ayuda) : null, err],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: `Aplicar a ${plural(n, 'ECUMATICS')}`, kind: 'primary', icon: 'check', onClick: () => {
                    const v = leerValor(err); if (v === undefined) return false;
                    return masa(accion, v, err);
                } },
            ],
        });
    }
    function campoTexto(id, etiqueta, valor, extra) {
        const i = h('input', Object.assign({ class: 'input', id, type: 'text', autocomplete: 'off', value: valor || '' }, extra || {}));
        return { i, f: h('div', { class: 'field' }, h('label', { for: id }, etiqueta), i) };
    }
    function campoEstado(id, valor) {
        const s = h('select', { class: 'input', id }, Object.keys(P.ESTADOS).map((k) => h('option', { value: k }, P.ESTADOS[k].txt)));
        s.value = valor || 'RECIBIDA';
        return { s, f: h('div', { class: 'field' }, h('label', { for: id }, 'Estado'), s) };
    }
    const masaFw = () => { const c = campoTexto('mFw', 'Firmware', '', { list: 'dlFirmwares', class: 'input mono', maxlength: '80' }); hojaMasa('Cambiar firmware', c.f, 'firmware', () => c.i.value.trim() || null, 'Déjalo vacío para quitar el firmware. Las recibidas con firmware pasan a programadas.'); };
    const masaVer = () => {
        const c = campoTexto('mVer', 'Hardware (versión)', '', { inputmode: 'numeric', class: 'input mono', maxlength: '3' });
        hojaMasa('Cambiar hardware', c.f, 'version', (err) => {
            const v = c.i.value.trim().replace(/^v/i, '');
            if (!/^[0-9]{1,2}$/.test(v) || !Number(v)) { c.i.setAttribute('aria-invalid', 'true'); err.textContent = 'Escribe la versión de hardware como número, por ejemplo 1.'; return undefined; }
            return v;
        }, 'Cambia la versión de las ECUMATICS (ECUMATICS_V1_0004 → ECUMATICS_V2_0004). Si ya existe una con ese nombre no se cambia ninguna.');
    };
    const masaLote = () => { const c = campoTexto('mLote', 'Lote', '', { list: 'dlLotes', maxlength: '60' }); hojaMasa('Mover a lote', c.f, 'lote', () => c.i.value.trim(), 'Déjalo vacío para dejarlas sin lote.'); };
    const masaEstado = () => { const c = campoEstado('mEst', 'RECIBIDA'); hojaMasa('Cambiar estado', c.f, 'estado', () => c.s.value); };
    function masaEliminar() {
        const ps = seleccionadas(), n = ps.length, err = h('p', { class: 'hoja-err', role: 'alert' });
        const nombres = ps.slice(0, 10).map((p) => h('li', { class: 'mono' }, nombreVisible(p)));
        T.sheet({
            title: `Eliminar ${plural(n, 'ECUMATICS')}`,
            body: [
                h('p', null, 'Se borrarán del inventario junto con su firmware y su lote. No se puede deshacer.'),
                h('ul', { class: 'hoja-lista' }, nombres, n > 10 ? h('li', null, `y ${n - 10} más`) : null),
                err,
            ],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: `Eliminar ${plural(n, 'ECUMATICS')}`, kind: 'danger', icon: 'trash', onClick: () => masa('eliminar', null, err) },
            ],
        });
    }

    // ------------------------------------------------------------------ editar una placa
    function editar(p) {
        const cVer = campoTexto('eVer', 'Hardware (versión)', p.version, { inputmode: 'numeric', class: 'input mono', maxlength: '3' });
        const cSer = campoTexto('eSer', 'Serie', p.serie, { inputmode: 'numeric', class: 'input mono', maxlength: '4' });
        const cFw = campoTexto('eFw', 'Firmware', p.firmware || '', { list: 'dlFirmwares', class: 'input mono', maxlength: '80' });
        const cLote = campoTexto('eLote', 'Lote', p.lote || '', { list: 'dlLotes', maxlength: '60' });
        const cEst = campoEstado('eEst', p.estado);
        const nota = h('textarea', { class: 'input', id: 'eNota', rows: '2', maxlength: '300' }); nota.value = p.nota || '';
        const err = h('p', { class: 'hoja-err', role: 'alert' });
        let armado = false;
        T.sheet({
            title: 'Editar ' + nombreVisible(p),
            body: [
                h('div', { class: 'hoja-dos' }, cVer.f, cSer.f),
                cFw.f, h('div', { class: 'hoja-dos' }, cEst.f, cLote.f),
                h('div', { class: 'field' }, h('label', { for: 'eNota' }, 'Nota'), nota),
                err,
            ],
            actions: [
                { label: `Eliminar ${nombreVisible(p)}`, kind: 'danger', icon: 'trash', onClick: async (btn) => {
                    if (!armado) { armado = true; err.textContent = `Se eliminará ${nombreVisible(p)}. No se puede deshacer. Pulsa otra vez para confirmar.`; btn.lastChild.textContent = `Confirmar: eliminar ${p.nombre}`; return false; }
                    const r = await api(`/api/caiquen/pcb/${p.id}`, { method: 'DELETE' });
                    if (!r.ok) { err.textContent = (r.error || 'No se pudo eliminar.') + ' Inténtalo otra vez.'; return false; }
                    T.toast(`${nombreVisible(p)} eliminada`, { kind: 'ok' }); st.sel.delete(p.id); P.cambio(); cargar();
                    return true;
                } },
                { label: 'Guardar cambios', kind: 'primary', icon: 'check', onClick: async () => {
                    err.textContent = '';
                    const ver = cVer.i.value.trim().replace(/^v/i, ''), ser = cSer.i.value.trim();
                    if (!/^[0-9]{1,2}$/.test(ver) || !Number(ver)) { cVer.i.setAttribute('aria-invalid', 'true'); err.textContent = 'La versión de hardware es un número, por ejemplo 1.'; cVer.i.focus(); return false; }
                    if (!/^[0-9]{1,4}$/.test(ser) || !Number(ser)) { cSer.i.setAttribute('aria-invalid', 'true'); err.textContent = 'La serie son de 1 a 4 dígitos, por ejemplo 0004.'; cSer.i.focus(); return false; }
                    const fw = cFw.i.value.trim() || null;
                    if ((fw || null) !== (p.firmware || null)) {
                        const r = await api(`/api/caiquen/pcb/${p.id}/firmware`, { method: 'PUT', body: { firmware: fw } });
                        if (!r.ok) { err.textContent = (r.error || 'No se guardó el firmware.') + ' Inténtalo otra vez.'; return false; }
                        if (r.data && r.data.pcb) p = r.data.pcb;
                    }
                    const body = {};
                    if (ver !== String(p.version)) body.version = ver;
                    if (Number(ser) !== Number(p.serie)) body.serie = ser;
                    if (cLote.i.value.trim() !== (p.lote || '')) body.lote = cLote.i.value.trim();
                    if (cEst.s.value !== p.estado) body.estado = cEst.s.value;
                    if (nota.value.trim() !== (p.nota || '')) body.nota = nota.value.trim();
                    if (Object.keys(body).length) {
                        const r = await api(`/api/caiquen/pcb/${p.id}`, { method: 'PATCH', body });
                        if (!r.ok) { err.textContent = r.status === 409 ? 'Ya existe otra ECUMATICS con ese hardware y serie. Cambia uno de los dos.' : (r.error || 'No se guardaron los cambios.') + ' Inténtalo otra vez.'; return false; }
                    }
                    T.toast('Cambios guardados', { kind: 'ok' }); P.cambio(); cargar();
                    return true;
                } },
            ],
        });
    }

    // ------------------------------------------------------------------ alta manual
    function alta() {
        let loteDisp = ''; try { loteDisp = localStorage.getItem('tqt.caiquen.lote') || ''; } catch (e) { /* nada */ }
        const cVer = campoTexto('aVer', 'Hardware (versión)', '1', { inputmode: 'numeric', class: 'input mono', maxlength: '3' });
        const cSer = campoTexto('aSer', 'Serie', '', { inputmode: 'numeric', class: 'input mono', maxlength: '4', 'aria-describedby': 'aSerAy' });
        const cLote = campoTexto('aLote', 'Lote', loteDisp, { list: 'dlLotes', maxlength: '60' });
        const err = h('div', { class: 'hoja-err', role: 'alert' });
        T.sheet({
            title: 'Dar de alta una ECUMATICS',
            body: [
                h('p', null, 'Para ECUMATICS cuyo QR no se puede leer. La ECUMATICS queda como recibida.'),
                h('div', { class: 'hoja-dos' }, cVer.f, h('div', null, cSer.f, h('p', { class: 'ayuda', id: 'aSerAy' }, 'La impresa en la ECUMATICS, ej. 0004.'))),
                cLote.f, err,
            ],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: 'Dar de alta', kind: 'primary', icon: 'plus', onClick: async () => {
                    const ver = cVer.i.value.trim().replace(/^v/i, ''), ser = cSer.i.value.trim();
                    if (!/^[0-9]{1,2}$/.test(ver) || !Number(ver)) { cVer.i.setAttribute('aria-invalid', 'true'); err.textContent = 'La versión de hardware es un número, por ejemplo 1.'; cVer.i.focus(); return false; }
                    if (!/^[0-9]{1,4}$/.test(ser) || !Number(ser)) { cSer.i.setAttribute('aria-invalid', 'true'); err.textContent = 'Escribe la serie de 1 a 4 dígitos, por ejemplo 0004.'; cSer.i.focus(); return false; }
                    const r = await api('/api/caiquen/pcb/manual', { method: 'POST', body: { version: ver, serie: ser, lote: cLote.i.value.trim() } });
                    if (r.status === 409) {
                        const nom = `CQ-V${Number(ver)}-${ser.padStart(4, '0')}`;
                        err.replaceChildren(h('span', null, `${P.ecumatics(nom)} ya está registrada. `),
                            h('button', { class: 'btn btn-sm', type: 'button', onclick: () => { document.querySelector('.scrim')?.click(); P.abrir('consultar', nom); } }, 'Ver su ficha'));
                        return false;
                    }
                    if (!r.ok) { err.textContent = (r.error || 'No se pudo dar de alta.') + ' Revisa los datos e inténtalo otra vez.'; return false; }
                    const pcb = (r.data && r.data.pcb) || {};
                    T.toast(`${P.ecu(pcb) || 'ECUMATICS'} dada de alta`, { kind: 'ok' }); P.cambio(); cargar();
                    return true;
                } },
            ],
        });
    }

    // ------------------------------------------------------------------ montaje
    function montar(el) {
        sec = el;
        ui.cuenta = $('iCuenta');
        $('bAlta').addEventListener('click', alta);
        ui.bEcu = h('button', { class: 'btn btn-sm', type: 'button', onclick: () => cambiaVista('ecu') }, icon('box'), 'ECUMATICS');
        ui.b212 = h('button', { class: 'btn btn-sm', type: 'button', onclick: () => cambiaVista('212') }, icon('link'), 'Caiquén 212');
        ui.sub212 = h('select', { class: 'input', id: 'i212Sub', onchange: () => { st.sub212 = ui.sub212.value; pinta(); } },
            h('option', { value: '' }, 'Todos'), h('option', { value: 'con' }, 'Con ECUMATICS'), h('option', { value: 'sin' }, 'Sin tarjeta'));
        ui.campo212 = h('div', { class: 'field' }, h('label', { for: 'i212Sub' }, 'Mostrar'), ui.sub212);
        ui.q = h('input', { class: 'input', id: 'iQ', type: 'search', autocomplete: 'off', spellcheck: 'false', maxlength: '80', placeholder: 'ECUMATICS, nombre, serie, firmware o nota' });
        const buscar = T.debounce(() => { st.f.q = ui.q.value.trim(); cargar(); }, 300);
        ui.q.addEventListener('input', buscar);
        ui.fEstado = selectFiltro('iEst', 'Estado', 'estado');
        ui.fVer = selectFiltro('iVer', 'Hardware', 'version');
        ui.fFw = selectFiltro('iFw', 'Firmware', 'firmware');
        ui.fLote = selectFiltro('iLote', 'Lote de recepción', 'lote');
        ui.limpiar = h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => { if (st.vista === '212') { st.f.q = ''; ui.q.value = ''; st.sub212 = ''; pintaVista(); pinta(); } else limpiar(); }, hidden: true }, icon('x'), 'Quitar filtros');
        ui.zona = h('div', { class: 'i-zona', 'aria-live': 'polite' });
        ui.masaN = h('b', { 'aria-live': 'polite' });
        ui.masa = h('div', { class: 'i-masa', role: 'region', 'aria-label': 'Acciones con la selección', hidden: true },
            ui.masaN,
            h('div', { class: 'i-masa-acc' },
                h('button', { class: 'btn btn-sm', type: 'button', onclick: masaFw }, icon('programar'), 'Firmware'),
                h('button', { class: 'btn btn-sm', type: 'button', onclick: masaVer }, icon('edit'), 'Hardware'),
                h('button', { class: 'btn btn-sm', type: 'button', onclick: masaLote }, icon('box'), 'Lote'),
                h('button', { class: 'btn btn-sm', type: 'button', onclick: masaEstado }, icon('tag'), 'Estado'),
                h('button', { class: 'btn btn-sm btn-danger', type: 'button', onclick: masaEliminar }, icon('trash'), 'Eliminar'),
                h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => { st.sel.clear(); pinta(); } }, icon('x'), 'Quitar selección')));
        $('iCuerpo').replaceChildren(
            h('div', { class: 'i-vista', role: 'group', 'aria-label': 'Qué ver en el inventario' }, ui.bEcu, ui.b212),
            h('div', { class: 'i-filtros', role: 'search', 'aria-label': 'Filtrar ECUMATICS' },
                h('div', { class: 'field i-f-q' }, h('label', { for: 'iQ' }, 'Buscar'), ui.q),
                ui.fEstado.campo, ui.fVer.campo, ui.fFw.campo, ui.fLote.campo, ui.campo212,
                h('div', { class: 'i-f-limpiar' }, ui.limpiar)),
            ui.zona, ui.masa);
        pintaVista();
        document.addEventListener('caiquen:cambio', () => { pintaOpciones(); if (sec.hidden) st.viejo = true; });
        P.yo.then(() => { if (!sec.hidden) pinta(); });
        pintaOpciones();
        cargar();
    }

    /** Filtros actuales (los usa Excel para exportar lo mismo que se ve). */
    P.filtrosInventario = () => Object.assign({}, st.f);

    P.registrar('inventario', {
        montar,
        /** Abrir el inventario ya filtrado: {estado, version, firmware, lote, q}. */
        recibirDato(f) {
            if (!f || typeof f !== 'object') return;
            const { vista, sub, ...resto } = f;   // vista/sub eligen la pestaña; el resto son filtros de placas
            st.f = Object.assign({ q: '', estado: '', version: '', firmware: '', lote: '' }, resto);
            st.vista = vista === '212' ? '212' : 'ecu'; st.sub212 = sub === 'sin' || sub === 'con' ? sub : '';
            ui.q.value = st.f.q; st.sel.clear(); st.viejo = false;
            pintaVista(); pintaOpciones(); cargar();
        },
        entrar() { if (st.viejo) { st.viejo = false; cargar(); } },
    });
})();
