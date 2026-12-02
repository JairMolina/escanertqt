/**
 * sec_inventario.js - Inventario de PCB: filtros (tipo, estado, hardware, sin MAC, búsqueda), orden, selección múltiple,
 * edición de una placa, cambio de versión de hardware en masa, mover a lote (v1.4.25) y eliminación con confirmación.
 * API: GET /api/pcb · PATCH/DELETE /api/pcb/{id} · PUT /api/pcb/{id}/mac|firmware · POST /api/pcb/version · POST /api/pcb/mover-lote · GET /api/firmware
 */
(function () {
    'use strict';
    const E = window.TQTEscritorio;
    E.registrar({
        id: 'inventario', titulo: 'Inventario de PCB', icono: 'box', grupo: 'gestion', orden: 52,
        montar(host, ctx) {
            const { T, api, h, icon, toast, sheet, util } = ctx;
            const P = ctx.params();
            const st = { pcbs: null, error: '', tipo: ['R1', 'R2', 'R3'].includes(P.get('tipo')) ? P.get('tipo') : '', ciclo: P.get('estado') || '', ver: '', sinMac: P.get('sin_mac') === '1', q: P.get('q') || '', sort: { id: 'nombre', dir: 'asc' }, limit: 200, sel: new Set(), lote: '' };
            const CICLOS = [['RECIBIDA', 'Sin confirmar'], ['DISPONIBLE', 'Sueltas'], ['PROGRAMADA', 'Programadas'], ['ASIGNADA', 'Asignadas'], ['FALLA', 'Falla'], ['BAJA', 'Baja']];

            const q = h('input', { class: 'input', type: 'search', id: 'invQ', placeholder: 'Serie, nombre o MAC', 'aria-label': 'Buscar placa por serie, nombre o MAC', 'data-buscar': '1', value: st.q, autocomplete: 'off' });
            const segBtns = [['', 'Todas'], ['R1', 'R1'], ['R2', 'R2'], ['R3', 'R3']].map(([v, l]) => h('button', { type: 'button', 'aria-pressed': String(st.tipo === v), dataset: { v }, onclick: () => { st.tipo = v; st.limit = 200; segBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === v))); lista(); } }, l));
            const selCiclo = h('select', { class: 'input', id: 'invCiclo', 'aria-label': 'Estado de la placa', onchange: (e) => { st.ciclo = e.target.value; st.limit = 200; lista(); } },
                h('option', { value: '' }, 'Todos los estados'), CICLOS.map(([v, l]) => h('option', { value: v, selected: st.ciclo === v ? '' : null }, l)));
            const selVer = h('select', { class: 'input', id: 'invVer', 'aria-label': 'Versión de hardware', onchange: (e) => { st.ver = e.target.value; st.limit = 200; lista(); } }, h('option', { value: '' }, 'Todas las versiones de hardware'));
            // v1.4.25: lote en el que se recibió cada placa (recibida_lote_id; vacío = recibida antes de v1.4.24)
            const loteNom = (id) => { const l = id && ctx.lotes().find((x) => x.id === id); return l ? T.loteNombre(l) : ''; };
            const selLote = h('select', { class: 'input', id: 'invLote', 'aria-label': 'Lote de recepción', onchange: (e) => { st.lote = e.target.value; st.limit = 200; lista(); } });
            // v1.4.26: replaceChildren no acepta arreglos (los volvía texto «[object HTMLOptionElement]»): opciones con spread y conteo
            const cuenta = (fn) => { const m = new Map(); st.pcbs.forEach((p) => { const k = fn(p); m.set(k, (m.get(k) || 0) + 1); }); return m; };
            function opcionesLote() {
                const cur = st.lote; const n = cuenta((p) => (p.recibida_lote_id ? String(p.recibida_lote_id) : 'sin'));
                const lotes = ctx.lotes().filter((l) => n.has(String(l.id)) || String(l.id) === cur);   // solo lotes con placas
                selLote.replaceChildren(h('option', { value: '' }, 'Todos los lotes'),
                    h('option', { value: 'sin', selected: cur === 'sin' ? '' : null }, `Sin lote · ${n.get('sin') || 0}`),
                    ...lotes.map((l) => h('option', { value: String(l.id), selected: String(l.id) === cur ? '' : null }, `${T.loteNombre(l)} · ${n.get(String(l.id)) || 0}`)));
            }
            const chkMac = h('input', { type: 'checkbox', id: 'invSinMac', checked: st.sinMac ? '' : null, onchange: (e) => { st.sinMac = e.target.checked; st.limit = 200; lista(); } });
            const info = h('span', { class: 'info', role: 'status', 'aria-live': 'polite' });
            const btnVer = h('button', { class: 'btn', type: 'button', 'data-escribe': true, onclick: versionMasa }, icon('edit'), 'Cambiar hardware');
            const btnLote = h('button', { class: 'btn', type: 'button', 'data-escribe': true, onclick: moverMasa }, icon('box'), 'Mover a lote');
            const btnDel = h('button', { class: 'btn btn-danger', type: 'button', 'data-escribe': true, onclick: eliminarMasa }, icon('trash'), 'Eliminar');
            const btnLimpiar = h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => { st.sel.clear(); lista(); } }, 'Quitar selección');
            const barSel = h('div', { class: 'esc-sel', hidden: true }, h('b', { class: 'cnt' }), h('div', { class: 'grow' }), btnVer, btnLote, btnDel, btnLimpiar);
            const tw = h('div');
            q.addEventListener('input', T.debounce(() => { st.q = q.value; st.limit = 200; lista(); }, 180));

            const norm = (s) => String(s || '').toLowerCase();
            function filtradas() {
                const txt = norm(st.q).trim(); const hex = txt.replace(/[^0-9a-f]/g, '');
                return st.pcbs.filter((p) => (!st.tipo || p.tipo === st.tipo) && (!st.ciclo || (st.ciclo === 'PROGRAMADA' ? T.programada(p) && ['RECIBIDA', 'DISPONIBLE'].includes(p.estado_ciclo) : p.estado_ciclo === st.ciclo)) && (!st.ver || p.version === st.ver)
                    && (!st.lote || (st.lote === 'sin' ? !p.recibida_lote_id : String(p.recibida_lote_id) === st.lote))
                    && (!st.sinMac || (p.tipo !== 'R3' && !p.mac && ['RECIBIDA', 'DISPONIBLE', 'ASIGNADA'].includes(p.estado_ciclo)))
                    && (!txt || norm(p.nombre).includes(txt) || String(p.serie).includes(txt) || (hex.length >= 2 && norm(p.mac).replace(/:/g, '').includes(hex))));
            }
            const COLS = [
                { id: 'tipo', titulo: 'Tipo', cel: (p) => T.tipoChip(p.tipo), valor: (p) => p.tipo },
                { id: 'nombre', titulo: 'Nombre', cel: (p) => h('span', { class: 'mono' }, p.nombre), sort: (a, b) => util.cmp(a.serie, b.serie) || util.cmp(a.tipo, b.tipo) },
                { id: 'version', titulo: 'Hardware', cel: (p) => h('span', { class: 'mono' }, 'V' + p.version), sort: (a, b) => (+a.version) - (+b.version) },
                { id: 'firmware', titulo: 'Firmware', cel: (p) => (p.tipo === 'R3' ? (p.firmware ? h('span', null, 'Programada') : h('span', { class: 'muted' }, 'sin programar')) : p.firmware ? h('span', { class: 'mono' }, p.firmware) : h('span', { class: 'muted' }, 'sin firmware')), valor: (p) => p.firmware || '' },
                { id: 'mac', titulo: 'MAC', cel: (p) => (p.tipo === 'R3' ? h('span', { class: 'muted' }, 'no aplica') : p.mac ? h('span', { class: 'mono' }, String(p.mac).toUpperCase()) : h('span', { class: 'muted' }, 'sin MAC')), valor: (p) => (p.tipo === 'R3' ? '' : p.mac) },
                { id: 'estado_ciclo', titulo: 'Estado', cel: (p) => (p.no_sirve ? h('span', { class: 'row', style: 'gap:6px;flex-wrap:wrap', title: `Su tarjeta ${p.id_tarjeta_num || ''} está marcada «No sirve» por esta placa; al desemparejar queda en FALLA` }, T.cicloBadge(p.estado_ciclo, p), h('span', { class: 'badge', dataset: { k: 'bad' } }, 'No sirve')) : p.tipo === 'R3' && p.aprobada ? h('span', { class: 'row', style: 'gap:6px;flex-wrap:wrap' }, T.cicloBadge(p.estado_ciclo, p), h('span', { class: 'badge', dataset: { k: 'ok' } }, 'Aprobada')) : p.tipo === 'R3' && p.estado_ciclo === 'ASIGNADA' && T.r3Programada(p) ? h('span', { class: 'row', style: 'gap:6px;flex-wrap:wrap' }, T.cicloBadge(p.estado_ciclo, p), h('span', { class: 'badge' }, 'Sin aprobar')) : T.cicloBadge(p.estado_ciclo, p)) },
                { id: 'tarjeta', titulo: 'Tarjeta', cls: 'c-3', cel: (p) => (p.id_tarjeta_num ? h('a', { class: 'mono', href: `#/tarjetas?id=${p.tarjeta_id}` }, p.id_tarjeta_num) : h('span', { class: 'muted' }, '—')), valor: (p) => p.id_tarjeta_num },
                { id: 'lote', titulo: 'Lote', cls: 'c-2', cel: (p) => (p.lote_id ? h('span', null, loteNom(p.lote_id)) : h('span', { class: 'muted' }, 'Sin lote')), valor: (p) => loteNom(p.lote_id) },
                { id: 'recibida_en', titulo: 'Recibida', cls: 'c-2', cel: (p) => h('span', { class: 'mono' }, util.fecha(p.recibida_en)), valor: (p) => p.recibida_en },
                { id: 'acc', titulo: '', sr: 'Acciones', sortable: false, cls: 'act', cel: (p) => h('span', { class: 'row', style: 'gap:6px;justify-content:flex-end' }, accionesPlaca(p),
                    h('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'data-escribe': true, 'aria-label': `Editar ${p.nombre}`, onclick: () => editar(p) }, icon('edit'), 'Editar')) },
            ];
            function pintarInfo(n) {
                const s = st.sel.size;
                info.textContent = s ? `${s} seleccionada${s === 1 ? '' : 's'} de ${n}` : `${n} placa${n === 1 ? '' : 's'}${st.pcbs && n !== st.pcbs.length ? ` de ${st.pcbs.length}` : ''}`;
                barSel.hidden = !s; barSel.querySelector('.cnt').textContent = `${s} seleccionada${s === 1 ? '' : 's'}`;
            }
            function lista() {
                if (!st.pcbs) return;
                const rows = filtradas();
                if (st.sel.size) { const vis = new Set(rows.map((p) => p.id)); [...st.sel].forEach((i) => { if (!vis.has(i)) st.sel.delete(i); }); }   // las acciones en masa solo tocan lo que se ve
                pintarInfo(rows.length);
                util.pintarTabla(tw, { cols: COLS, rows, key: (p) => p.id, sel: st.sel, onSel: () => pintarInfo(rows.length), sort: st.sort, onSort: (id) => { st.sort = util.alternarOrden(st.sort, id); lista(); },
                    onOpen: editar, label: (p) => p.nombre, limit: st.limit, onMas: () => { st.limit += 200; lista(); }, caption: 'Inventario de placas',
                    vacio: { icono: 'box', titulo: st.pcbs.length ? 'Ninguna placa coincide con los filtros' : 'Todavía no hay placas', texto: st.pcbs.length ? 'Cambia el tipo, el estado o la búsqueda.' : 'Aparecen aquí cuando se reciben con el celular.' } });
            }
            function opcionesVersion() {
                const cur = st.ver; const n = cuenta((p) => p.version); const vs = [...n.keys()].sort((a, b) => a - b);
                selVer.replaceChildren(h('option', { value: '' }, 'Todas las versiones de hardware'),
                    ...vs.map((v) => h('option', { value: v, selected: v === cur ? '' : null }, `Hardware V${v} · ${n.get(v)}`)));
                if (cur && !vs.includes(cur)) { st.ver = ''; selVer.value = ''; }
            }

            // ---- editar una placa
            async function editar(p) {
                if (T.acceso.rol === 'consultor') { T.avisoAcceso('accion', 'Tu cuenta es de consulta: puede ver el inventario, pero no editar ni eliminar placas.'); return; }   // v1.3.44
                let tipo = p.tipo; let armado = false;
                const cat = await api('/api/firmware');   // la R3 también lleva firmware (no MAC)
                const opciones = cat && cat.ok && cat.data ? (cat.data[p.tipo] || []) : [];
                const inVer = h('input', { class: 'input mono', id: 'eVer', inputmode: 'numeric', maxlength: 3, value: p.version });
                const inSer = h('input', { class: 'input mono', id: 'eSer', inputmode: 'numeric', maxlength: 4, value: p.serie });
                const err = h('div', { class: 'hint err', role: 'alert' });
                const prev = h('div', { class: 'mono', style: 'font-weight:600;font-size:17px' });
                const montada = p.estado_ciclo === 'ASIGNADA';
                const aviso = h('p', { class: 'hint', hidden: true }, `Al guardar, ${p.nombre} sale de la tarjeta ${p.id_tarjeta_num} y queda suelta con su nuevo tipo; vuelve a emparejarla después.`);
                const upd = () => { prev.textContent = T.nombreDe(tipo, inVer.value || '?', inSer.value || '?'); aviso.hidden = !(montada && tipo !== p.tipo); };
                const segB = ['R1', 'R2', 'R3'].map((t) => h('button', { type: 'button', 'aria-pressed': String(t === tipo), onclick: () => { tipo = t; segB.forEach((b, i) => b.setAttribute('aria-pressed', String(['R1', 'R2', 'R3'][i] === t))); upd(); } }, t));
                [inVer, inSer].forEach((i) => i.addEventListener('input', () => { i.value = i.value.replace(/\D/g, ''); upd(); }));
                upd();
                const macIn = p.tipo === 'R3' ? null : h('input', { class: 'input mono', id: 'eMac', maxlength: 17, placeholder: 'sin MAC', value: p.mac ? String(p.mac).toUpperCase() : '' });
                if (macIn) macIn.addEventListener('input', () => { macIn.value = T.formatMacProgress(macIn.value); });
                const fwSel = h('select', { class: 'input', id: 'eFw' }, h('option', { value: '' }, 'Sin firmware'),
                    [...new Set([...opciones, ...(p.firmware ? [p.firmware] : [])])].map((v) => h('option', { value: v, selected: v === p.firmware ? '' : null }, v)),
                    h('option', { value: '__otra' }, 'Otra versión…'));
                // v1.3.44: si el catálogo no tiene la versión (p. ej. R3 sin catálogo), se escribe a mano
                const fwOtra = h('input', { class: 'input mono', id: 'eFwOtra', maxlength: 40, placeholder: 'Versión de firmware, ej. 2.1', hidden: true, autocomplete: 'off', 'aria-label': 'Otra versión de firmware' });
                fwSel.addEventListener('change', () => { fwOtra.hidden = fwSel.value !== '__otra'; if (!fwOtra.hidden) fwOtra.focus(); });
                const fwValor = () => (fwSel.value === '__otra' ? fwOtra.value.trim() : fwSel.value);
                const s = sheet({
                    title: `Editar ${p.nombre}`,
                    body: [
                        h('div', { class: 'field' }, h('span', { class: 'lbl' }, 'Tipo'), h('div', { class: 'seg', role: 'group', 'aria-label': 'Tipo de placa' }, segB)),
                        h('div', { class: 'row' }, h('div', { class: 'field grow' }, h('label', { for: 'eVer' }, 'Hardware (V)'), inVer), h('div', { class: 'field grow' }, h('label', { for: 'eSer' }, 'Serie'), inSer)),
                        macIn ? h('div', { class: 'field' }, h('label', { for: 'eMac' }, 'MAC'), macIn) : null,
                        h('div', { class: 'field' }, h('label', { for: 'eFw' }, 'Firmware'), fwSel, fwOtra),
                        macIn ? null : h('p', { class: 'hint' }, 'La R3 no lleva MAC.'),
                        h('div', { class: 'field' }, h('span', { class: 'lbl' }, 'Quedará como'), prev),
                                montada ? h('p', { class: 'hint' }, `Está en la tarjeta ${p.id_tarjeta_num}: el cambio se refleja allí y en el Excel.`) : null, aviso,
                        h('div', { class: 'row', style: 'gap:6px' }, accionesPlaca(p, () => s.close())), err,
                    ],
                    actions: [
                        { label: 'Eliminar', kind: 'danger', icon: 'trash', keepOpen: 'always', onClick: async (btn) => {
                            if (!armado) {
                                armado = true; err.textContent = `Se eliminará ${p.nombre}. No se puede deshacer. Pulsa otra vez para confirmar.`; btn.lastChild.textContent = 'Confirmar y eliminar';
                                setTimeout(() => { armado = false; if (btn.isConnected) { btn.lastChild.textContent = 'Eliminar'; err.textContent = ''; } }, 6000);
                                return false;
                            }
                            const r = await api(`/api/pcb/${p.id}`, { method: 'DELETE' });
                            if (!r.ok && r.status !== 204) { err.textContent = r.status === 409 ? `${p.nombre} está montada en una tarjeta. Sácala de la tarjeta antes de eliminarla.` : r.error; return false; }
                            toast(`${p.nombre} eliminada`, { kind: 'ok' }); st.sel.delete(p.id); ctx.actualizar(); s.close(); return false;
                        } },
                        { label: 'Guardar', kind: 'primary', keepOpen: true, onClick: async () => {
                            err.textContent = ''; const body = {};
                            if (tipo !== p.tipo) { body.tipo = tipo; if (montada) body.liberar = true; }
                            if (inVer.value !== p.version) body.version = inVer.value;
                            if (inSer.value !== p.serie) body.serie = inSer.value.padStart(4, '0');
                            if (Object.keys(body).length) { const r = await api(`/api/pcb/${p.id}`, { method: 'PATCH', body }); if (!r.ok) { err.textContent = r.error; return false; } }
                            if (macIn && (macIn.value || '').toLowerCase() !== (p.mac || '').toLowerCase()) {
                                const m = macIn.value ? T.parseMac(macIn.value) : null;
                                if (macIn.value && !m) { err.textContent = 'La MAC está incompleta: son 12 dígitos (0-9, A-F).'; return false; }
                                const r = await api(`/api/pcb/${p.id}/mac`, { method: 'PUT', body: { mac: m } }); if (!r.ok) { err.textContent = r.error; return false; }
                            }
                            if (fwSel.value === '__otra' && !fwValor()) { err.textContent = 'Escribe la versión de firmware.'; fwOtra.focus(); return false; }
                            if (fwSel && (fwValor() || '') !== (p.firmware || '')) { const r = await api(`/api/pcb/${p.id}/firmware`, { method: 'PUT', body: { firmware: fwValor() || null } }); if (!r.ok) { err.textContent = r.error; return false; } }
                            toast('Cambios guardados', { kind: 'ok' }); ctx.actualizar(); return true;
                        } },
                    ],
                });
            }

            // ---- Cambiar / Falla (mismos endpoints y reglas que Emparejar del celular)
            function accionesPlaca(p, antes) {
                const lectura = () => { if (T.acceso.rol === 'consultor') { T.avisoAcceso('accion', 'Tu cuenta es de consulta: puede ver el inventario, pero no cambiar placas ni marcar fallas.'); return true; } return false; };
                const out = [];
                if (p.estado_ciclo === 'ASIGNADA' && p.tarjeta_id) {
                    out.push(h('button', { class: 'btn btn-sm', type: 'button', 'data-escribe': true, 'aria-label': `Cambiar ${p.nombre}`, onclick: () => { if (lectura()) return; antes && antes(); cambiarPlaca(p); } }, 'Cambiar'));
                }
                if (!['FALLA', 'BAJA'].includes(p.estado_ciclo)) {
                    out.push(h('button', { class: 'btn btn-sm btn-danger', type: 'button', 'data-escribe': true, 'aria-label': `Marcar falla en ${p.nombre}`, onclick: () => { if (lectura()) return; antes && antes(); fallaPlaca(p); } }, 'Falla'));
                }
                return out;
            }
            /** Elige una placa DISPONIBLE del mismo tipo (las que ya trae el inventario). */
            function elegirSuelta({ p, title, onPick }) {
                let q = '';
                const search = h('input', { class: 'input', type: 'search', inputmode: 'numeric', placeholder: 'Buscar serie', 'aria-label': 'Buscar placa', autocomplete: 'off' });
                const list = h('div', { class: 'list', style: 'max-height:38dvh;overflow:auto' });
                let sh;
                const draw = () => {
                    list.replaceChildren();
                    const rows = (st.pcbs || []).filter((x) => x.tipo === p.tipo && x.estado_ciclo === 'DISPONIBLE' && x.id !== p.id && (!q || x.nombre.toLowerCase().includes(q)));
                    if (!rows.length) { list.className = 'empty'; list.append(icon('box'), h('b', null, 'No hay placas sueltas'), h('span', null, `No queda ninguna ${p.tipo} disponible${q ? ' con esa búsqueda' : ''}.`)); return; }
                    list.className = 'list';
                    rows.forEach((x) => list.appendChild(h('button', { class: 'item', type: 'button', 'aria-label': `Elegir ${x.nombre}`, onclick: () => { sh.close(); onPick(x); } },
                        T.tipoChip(x.tipo), h('div', null, h('div', { class: 't1' }, x.nombre), h('div', { class: 't2' }, `Recibida ${util.fecha(x.recibida_en)}`)), icon('chevron'))));
                };
                search.addEventListener('input', () => { search.value = search.value.replace(/[^0-9a-zA-Z-]/g, ''); q = search.value.toLowerCase(); draw(); });
                sh = sheet({ title, body: [search, list], actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }] });
                draw();
                return sh;
            }
            function cambiarPlaca(p) {
                elegirSuelta({ p, title: `Reemplazar ${p.nombre}`, onPick: async (np) => {
                    const u = await api(`/api/tarjetas/${p.tarjeta_id}/asignar`, { method: 'PUT', body: { ranura: p.tipo, pcb_id: np.id } });
                    if (!u.ok) { toast(u.error, { kind: 'bad' }); return; }
                    toast(`${p.tipo} reemplazada: ${np.nombre} en lugar de ${p.nombre}`, { kind: 'ok' }); st.sel.delete(p.id); ctx.actualizar();
                } });
            }
            function fallaPlaca(p) {
                let repl = null;
                const montada = p.estado_ciclo === 'ASIGNADA' && p.tarjeta_id;
                const motivo = h('input', { class: 'input', id: 'fMot', maxlength: 120, placeholder: 'Motivo (opcional)', 'aria-label': 'Motivo de la falla' });
                const replInfo = h('div', { class: 'mono', style: 'font-weight:600' }, 'Sin reemplazo por ahora');
                const ferr = h('div', { class: 'hint err', role: 'alert' });
                sheet({
                    title: `Falla en ${p.nombre}`,
                    body: [
                        h('p', { class: 'muted' }, montada ? 'La placa sale de la tarjeta y queda marcada como FALLA. Puedes poner otra suelta en su lugar ahora o después.' : 'La placa queda marcada como FALLA.'),
                        h('div', { class: 'field' }, h('label', { for: 'fMot' }, 'Motivo'), motivo),
                        montada ? h('div', { class: 'field' }, h('span', { class: 'lbl' }, 'Reemplazo'), replInfo,
                            h('button', { class: 'btn btn-sm', type: 'button', onclick: () => elegirSuelta({ p, title: `Reemplazo para ${p.tipo}`, onPick: (np) => { repl = np; replInfo.textContent = np.nombre; } }) }, 'Elegir reemplazo')) : null,
                        ferr,
                    ],
                    actions: [
                        { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                        { label: 'Marcar falla', kind: 'danger', keepOpen: true, onClick: async () => {
                            const u = await api(`/api/pcb/${p.id}/falla`, { method: 'POST', body: { motivo: motivo.value || undefined, reemplazo_id: repl ? repl.id : undefined } });
                            if (!u.ok) { ferr.textContent = u.error; return false; }
                            toast(`${p.nombre} marcada en falla${repl ? ` · reemplazo ${repl.nombre}` : ''}`, { kind: 'ok' }); st.sel.delete(p.id); ctx.actualizar(); return true;
                        } },
                    ],
                });
            }

            // ---- acciones en masa
            function versionMasa() {
                const ids = [...st.sel]; const inp = h('input', { class: 'input mono', id: 'mVer', inputmode: 'numeric', maxlength: 3, placeholder: '30' }); const err = h('div', { class: 'hint err', role: 'alert' });
                inp.addEventListener('input', () => { inp.value = inp.value.replace(/\D/g, ''); });
                sheet({ title: `Cambiar el hardware de ${ids.length} placa${ids.length === 1 ? '' : 's'}`, body: [h('div', { class: 'field' }, h('label', { for: 'mVer' }, 'Nueva versión de hardware (V)'), inp), h('p', { class: 'hint' }, 'Se cambia el V de los nombres (por ejemplo TQT-R1-V30-0021 pasa a V31). Si una choca con otra placa, no se cambia ninguna.'), err],
                    actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }, { label: 'Aplicar', kind: 'primary', keepOpen: true, onClick: async () => {
                        if (!inp.value) { err.textContent = 'Escribe la versión de hardware, por ejemplo 30.'; return false; }
                        const r = await api('/api/pcb/version', { method: 'POST', body: { ids, version: inp.value } });
                        if (!r.ok) { err.textContent = r.error; return false; }
                        st.sel.clear(); toast(`Hardware V${inp.value} aplicado a ${ids.length}`, { kind: 'ok' }); ctx.actualizar(); return true;
                    } }] });
            }
            function moverMasa() {
                const ids = [...st.sel]; const items = st.pcbs.filter((p) => st.sel.has(p.id)); const err = h('div', { class: 'hint err', role: 'alert' });
                const lotes = ctx.lotes(); const actual = ctx.lote && ctx.lote();
                const sel = h('select', { class: 'input', id: 'mLote' }, lotes.map((l) => h('option', { value: String(l.id), selected: actual && actual.id === l.id ? '' : null }, T.loteNombre(l))));
                const chk = h('input', { type: 'checkbox', id: 'mLoteTarj' });
                const avisoTarj = h('div');
                const pintarAviso = () => {   // placas montadas en tarjetas de OTRO lote: solo se mueven junto con su tarjeta
                    const dest = Number(sel.value);
                    const nums = [...new Set(items.filter((p) => p.tarjeta_id && p.tarjeta_lote_id !== dest).map((p) => p.id_tarjeta_num))].sort();
                    avisoTarj.replaceChildren(nums.length ? h('div', { class: 'stack' }, T.banner('warn', 'alert', `${nums.length === 1 ? 'Una placa está montada en la tarjeta' : 'Hay placas montadas en las tarjetas'} ${nums.slice(0, 10).join(', ')}${nums.length > 10 ? '…' : ''} de otro lote.`),
                        h('label', { class: 'esc-chk', for: 'mLoteTarj' }, chk, 'Mover también esas tarjetas completas (sus 3 placas y sus pruebas)')) : '');
                    chk.checked = false;
                };
                sel.addEventListener('change', pintarAviso); pintarAviso();
                sheet({ title: `Mover ${ids.length} placa${ids.length === 1 ? '' : 's'} a otro lote`, body: [
                    h('div', { class: 'field' }, h('label', { for: 'mLote' }, 'Lote destino'), sel),
                    h('p', { class: 'hint' }, 'Cambia el lote en el que quedaron registradas. Si una tarjeta del mismo número ya existe en el lote destino, no se mueve nada.'),
                    avisoTarj,
                    h('p', { class: 'mono muted', style: 'max-height:96px;overflow:auto' }, items.slice(0, 12).map((p) => p.nombre).join(', ') + (items.length > 12 ? ` y ${items.length - 12} más` : '')), err],
                    actions: [{ label: 'Cancelar', kind: 'ghost', onClick: () => true }, { label: 'Mover', kind: 'primary', keepOpen: true, onClick: async () => {
                        if (!sel.value) { err.textContent = 'Elige el lote destino.'; return false; }
                        const r = await api('/api/pcb/mover-lote', { method: 'POST', body: { ids, lote_id: Number(sel.value), con_tarjetas: chk.checked } });
                        if (!r.ok) { err.textContent = r.error; return false; }
                        const d = r.data || {}; st.sel.clear();
                        toast(`${d.movidas} placa${d.movidas === 1 ? '' : 's'} en ${loteNom(Number(sel.value))}${d.tarjetas && d.tarjetas.length ? ` · tarjetas ${d.tarjetas.join(', ')}` : ''}`, { kind: 'ok' });
                        ctx.invalidar && ctx.invalidar(); ctx.recargarLotes && ctx.recargarLotes(); ctx.actualizar(); return true;   // v1.4.27: el conteo de placas del lote se refresca
                    } }] });
            }
            function eliminarMasa() {
                const ids = [...st.sel]; const items = st.pcbs.filter((p) => st.sel.has(p.id)); const err = h('div', { class: 'hint err', role: 'alert' });
                const asignadas = items.filter((p) => p.estado_ciclo === 'ASIGNADA').length;
                sheet({ title: `¿Eliminar ${ids.length} placa${ids.length === 1 ? '' : 's'}?`, body: [
                    h('p', null, 'Se quitan del inventario y no se pueden recuperar.'),
                    asignadas ? T.banner('warn', 'alert', `${asignadas} está${asignadas === 1 ? '' : 'n'} montada${asignadas === 1 ? '' : 's'} en una tarjeta y no se ${asignadas === 1 ? 'eliminará' : 'eliminarán'}: primero sácala${asignadas === 1 ? '' : 's'} de la tarjeta.`) : null,
                    h('p', { class: 'mono muted', style: 'max-height:96px;overflow:auto' }, items.slice(0, 12).map((p) => p.nombre).join(', ') + (items.length > 12 ? ` y ${items.length - 12} más` : '')), err],
                    actions: [{ label: 'Conservar', kind: 'ghost', onClick: () => true }, { label: `Eliminar ${ids.length}`, kind: 'danger', keepOpen: true, onClick: async () => {
                        let ok = 0, fail = 0;
                        for (const id of ids) { const r = await api(`/api/pcb/${id}`, { method: 'DELETE' }); if (r.ok || r.status === 204) { ok++; st.sel.delete(id); } else fail++; }
                        toast(`${ok} eliminada${ok === 1 ? '' : 's'}${fail ? `; ${fail} no se pudieron eliminar (montadas en una tarjeta)` : ''}`, { kind: fail ? 'bad' : 'ok' }); ctx.actualizar(); return true;
                    } }] });
            }

            async function cargar(mostrar) {
                if (mostrar && !st.pcbs) tw.replaceChildren(util.cargando('Cargando el inventario…'));
                try { st.pcbs = await ctx.pcbs(); st.error = ''; } catch (e) { st.error = e.message; }
                if (st.error && !st.pcbs) { tw.replaceChildren(util.errorBox(st.error, () => cargar(true))); return; }
                const ids = new Set(st.pcbs.map((p) => p.id)); [...st.sel].forEach((i) => { if (!ids.has(i)) st.sel.delete(i); });
                opcionesVersion(); opcionesLote(); lista();
            }

            host.append(
                h('div', { class: 'esc-bar' },
                    h('div', { class: 'esc-buscar' }, icon('search'), q),
                    h('div', { class: 'esc-seg', role: 'group', 'aria-label': 'Tipo de placa' }, segBtns), selCiclo, selVer, selLote,
                    h('label', { class: 'esc-chk', for: 'invSinMac' }, chkMac, 'Solo sin MAC'), h('div', { class: 'grow' }), info),
                barSel, tw);
            cargar(true);
            return {
                actualizar() { cargar(false); },
                parametros(p) { st.tipo = p.get('tipo') || ''; st.ciclo = p.get('estado') || ''; st.sinMac = p.get('sin_mac') === '1'; st.q = p.get('q') || ''; q.value = st.q; selCiclo.value = st.ciclo; chkMac.checked = st.sinMac; segBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === st.tipo))); lista(); },
            };
        },
    });
})();
