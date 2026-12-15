/* caiquen_emparejar.js - Emparejar guiado (paso 4 del flujo): una ECUMATICS + un Caiquén 212 (serie de 5 dígitos que se teclea, o «No trae serie»
 * y TQT asigna X00008…). Paso 1: ECUMATICS (escanear/escribir o elegir de la lista «sin pareja»). Paso 2: Caiquén 212 (teclear la serie,
 * «No trae serie» o elegir de «Caiquén 212 sin tarjeta» con «Emparejar» por fila). Al emparejar se imprime la etiqueta DYMO con QR.
 * API: GET/POST /api/caiquen/parejas ({pcb, serie | sin_serie, fw, imprimir, alta_tarjeta} → pareja + impresion + aviso) · DELETE /parejas/{id}
 *      · GET /parejas/{id}/etiqueta.svg · POST /parejas/{id}/imprimir · PUT /parejas/{id}/fw · POST /parejas/lote (Pegar lista, caiquen_lote.js)
 *      · GET /api/caiquen/212/siguiente-serie (si no existe, se omite) · DELETE /212/sueltos/{id} · GET /api/caiquen/etiquetas/estado */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon, api } = T;
    const $ = (id) => document.getElementById(id);
    const MAX_TARJS = 50;
    let sec = null, datos = null, sel = null, sinSerie = false, siguienteX = '', busca = '', buscaT = '', viejo = false, seq = 0, enviando = false, nueva = null;

    const fin = (t) => String(t).replace(/[.\s]+$/, '') + '.';
    const impresa = (p) => (p.impresa_en ? P.fecha(p.impresa_en) : 'No');
    const msg = (t) => { const e = $('cqEpMsg'); e.textContent = t || ''; if (t) e.setAttribute('role', 'alert'); else e.removeAttribute('role'); };   // aria-live educado; role=alert solo con un error
    const listo = (t, k) => { const e = $('cqEpListo'); e.hidden = !t; e.dataset.k = k || 'ok'; e.textContent = t || ''; };

    // ------------------------------------------------------------------ paso 1: ECUMATICS
    /** Texto leído, tecleado o elegido → ECUMATICS lista para emparejar. */
    function leer(texto) {
        const c = String(texto || '').replace(/[\r\n\t]+/g, ' ').trim().slice(0, 300);
        if (!c) return null;
        const otro = P.ajeno(P.normal(c));
        if (otro) { msg(otro); P.sonar.mal(); return { ok: false, texto: otro }; }
        const bajo = c.toLowerCase();
        const suelta = ((datos && datos.sin_pareja) || []).find((x) => String(x.nombre).toLowerCase() === bajo || String(x.etiqueta || '').toLowerCase() === bajo);
        const par = !suelta && datos && datos.parejas.find((x) => x.pcb && (String(x.pcb.nombre).toLowerCase() === bajo || String(x.pcb.etiqueta || '').toLowerCase() === bajo));
        if (par) { const t = `${P.ecu(par.pcb)} ya está con el Caiquén 212 ${par.serie}. Deshaz esa pareja primero.`; msg(t); P.sonar.dup(); return { ok: false, texto: t }; }
        const cod = P.normal(c);   // serie suelta → versión elegida; CQ legado se ve como ECUMATICS
        if (!suelta && !(T.esCaiquen && T.esCaiquen(cod))) {   // misma regla que el servidor (parse_caiquen): QR ECUMATICS o serie con versión
            const t = `'${c.slice(0, 40)}' no es un QR de ECUMATICS (ej. ECUMATICS_V11_0001). Escanéalo, escribe la serie o elige una de la lista.`;
            msg(t); P.sonar.mal(); return { ok: false, texto: t };
        }
        elegir(suelta ? { pcb: '#' + suelta.id, nombre: P.ecu(suelta) } : { pcb: cod, nombre: P.ecumatics(cod) });
        return { ok: true, texto: `${sel.nombre} lista: falta el Caiquén 212` };
    }
    function elegir(x) {
        sel = x; msg(''); listo('');
        P.sonar.ok(); pintaSel(); pintaTarjetas();
        $('cqEpSerie').focus();
    }
    function pintaSel() {
        $('cqEpSel').replaceChildren(sel
            ? h('span', { class: 'cqep-chip-sel' }, h('b', { class: 'mono' }, sel.nombre),
                h('button', { class: 'cqep-x', type: 'button', 'aria-label': `Quitar ${sel.nombre}`, onclick: () => { sel = null; pintaSel(); pintaTarjetas(); $('cqEpCod').focus(); } }, icon('x')))
            : h('span', { class: 'cqep-vacia' }, 'Aún no hay ECUMATICS elegida'));
        valida();
    }
    function pintaTarjetas() {
        if (!datos) return;
        const q = buscaT.trim().toLowerCase(), todas = datos.sin_pareja || [];
        const lista = todas.filter((x) => !q || `${x.nombre} ${x.etiqueta || ''}`.toLowerCase().includes(q));
        $('cqEpTarjN').textContent = `${todas.length} sin pareja`;
        const ro = P.soloLectura();
        $('cqEpTarjs').replaceChildren(lista.length
            ? h('ul', { class: 'cqep-lista cqep-tarjs' }, lista.slice(0, MAX_TARJS).map((x) => {
                const elegida = sel && sel.pcb === '#' + x.id;
                return h('li', { class: 'cqep-tarj-fila', 'data-elegida': elegida ? '1' : null },
                    h('b', { class: 'mono cqep-tarj' }, P.ecu(x)),
                    h('span', { class: 'cqep-meta' }, x.firmware ? 'FW ' + x.firmware : 'sin firmware'),
                    ro ? null : h('button', { class: 'btn btn-sm', type: 'button', 'aria-pressed': String(!!elegida), 'aria-label': `Usar ${P.ecu(x)}`,
                        onclick: () => elegir({ pcb: '#' + x.id, nombre: P.ecu(x) }) }, elegida ? 'Elegida' : 'Usar'));
            }).concat(lista.length > MAX_TARJS ? [h('li', { class: 'cqep-mas' }, `Mostrando ${MAX_TARJS} de ${lista.length}. Usa la búsqueda para ver las demás.`)] : []))
            : h('p', { class: 'cqep-nada' }, todas.length ? 'Ninguna ECUMATICS coincide con la búsqueda.' : 'Todas las ECUMATICS ya tienen pareja.'));
    }

    // ------------------------------------------------------------------ paso 2: Caiquén 212
    const FW_RE = /^[0-9A-Za-z][0-9A-Za-z._+\- ]{0,39}$/;
    const fwOk = (v) => !v.trim() || FW_RE.test(v.trim().replace(/\s+/g, ' '));
    const serieOk = () => /^\d{5}$/.test($('cqEpSerie').value.trim());
    function pintaSin() {
        const b = $('cqEpSin'), s = $('cqEpSerie');
        b.setAttribute('aria-pressed', String(sinSerie));
        b.textContent = sinSerie ? 'Teclear la serie' : (siguienteX ? `No trae serie → ${siguienteX}` : 'No trae serie');
        s.disabled = sinSerie || P.soloLectura();
        if (sinSerie) { s.value = ''; s.removeAttribute('aria-invalid'); }
    }
    function valida(mostrar) {
        const s = $('cqEpSerie'), mal = !sinSerie && s.value.trim() !== '' && !serieOk();
        if (mostrar || !mal) { if (mostrar && !sinSerie && !serieOk()) s.setAttribute('aria-invalid', 'true'); else s.removeAttribute('aria-invalid'); }
        $('cqEpSerieAy').textContent = sinSerie
            ? `TQT le asignará ${siguienteX || 'la siguiente serie (X seguida de 5 dígitos)'} y la imprime en la etiqueta.`
            : (mostrar && !serieOk()) ? 'La serie son exactamente 5 dígitos (por ejemplo 12345). Si no trae serie, pulsa «No trae serie».' : 'Los 5 dígitos impresos en el Caiquén 212.';
        const fw = $('cqEpFw'), fwMal = !fwOk(fw.value);
        if (fwMal) fw.setAttribute('aria-invalid', 'true'); else fw.removeAttribute('aria-invalid');
        $('cqEpFwAy').textContent = fwMal ? 'Usa letras, números, punto, guion o + (hasta 40).' : 'Versión que trae el Caiquén 212 (por ejemplo 2.1.0). Puedes ponerla o cambiarla después.';
        $('cqEpOpcR').textContent = (fw.value.trim() ? 'FW ' + fw.value.trim() : 'Sin firmware') + ($('cqEpAlta').checked ? ' · registra nuevas' : '');
        $('cqEpOk').disabled = P.soloLectura() || enviando || !sel;
        $('cqEpOkT').textContent = $('cqEpImp').checked ? 'Emparejar e imprimir etiqueta' : 'Emparejar';
    }
    async function leeSiguiente() {
        const r = await api('/api/caiquen/212/siguiente-serie');
        siguienteX = r.ok && r.data && r.data.serie ? String(r.data.serie) : '';   // 404 en servidores sin el endpoint: se degrada
        pintaSin(); valida();
    }

    /** Empareja la ECUMATICS elegida con `o.serie` (tecleada o de la lista «sin tarjeta») o con una serie asignada por TQT. */
    async function emparejar(o) {
        o = o || {};
        if (enviando || P.soloLectura()) return;
        if (!sel) { msg('Elige primero la ECUMATICS (paso 1).'); $('cqEpCod').focus(); return; }
        const serie = o.serie || (sinSerie ? '' : $('cqEpSerie').value.trim()), sin = !o.serie && sinSerie;
        if (!sin && !(o.serie ? /^(?:\d{5}|X\d{5})$/ : /^\d{5}$/).test(serie)) { valida(true); msg('Teclea la serie de 5 dígitos del Caiquén 212, o pulsa «No trae serie».'); $('cqEpSerie').focus(); return; }
        if (!fwOk($('cqEpFw').value)) { valida(); P.despliega($('cqEpFw')); $('cqEpFw').focus(); return; }
        enviando = true; valida(); msg(''); listo('Emparejando…', 'info');
        const imprimir = $('cqEpImp').checked, alta = $('cqEpAlta').checked;
        const body = { pcb: sel.pcb, imprimir, alta_tarjeta: alta };
        if (sin) body.sin_serie = true; else body.serie = serie;
        const fw = $('cqEpFw').value.trim(); if (fw) body.fw = fw;
        const r = await api('/api/caiquen/parejas', { method: 'POST', body });
        enviando = false;
        if (!r.ok) {
            listo('');
            const pista = !alta && (r.status === 404 || /no existe|no est[aá] registrad|no encontr|no registrad/i.test(r.error || '')) ? ' Si es una ECUMATICS nueva, marca «Registrar la ECUMATICS si no existe».' : '';
            if (pista) P.despliega($('cqEpAlta'));
            msg(P.falla(r, 'No se pudo emparejar') + pista); P.sonar.mal(); valida(); return;
        }
        const d = r.data || {}, im = d.impresion;
        const impTxt = imprimir ? (im && im.ok ? 'Etiqueta enviada a la DYMO.' : 'Etiqueta sin imprimir: ' + fin((im && im.mensaje) || 'la DYMO no está disponible') + ' Reimprime desde la lista de parejas.') : 'Sin imprimir etiqueta.';
        const origen = d.serie_origen === 'interna' || sin ? ' (serie asignada por TQT: ponla en el Caiquén 212)' : '';
        const nombre = sel.nombre;
        listo(`Listo: ${nombre} ↔ ${d.serie || serie}${origen}. ${impTxt}${d.aviso ? ' Aviso: ' + fin(d.aviso) : ''} Escanea la siguiente.`, (imprimir && !(im && im.ok)) || d.aviso ? 'warn' : 'ok');
        nueva = d.id || null;
        sel = null; sinSerie = false; $('cqEpSerie').value = ''; $('cqEpFw').value = ''; $('cqEpCod').value = '';
        pintaSin(); pintaSel(); P.sonar.ok(); P.cambio(); leeSiguiente();
        $('cqEpCod').focus();
    }

    // ------------------------------------------------------------------ parejas: FW, etiqueta, deshacer
    function editarFw(p) {
        if (P.soloLectura()) return;
        const inp = h('input', { class: 'input mono', id: 'cqEpFwEd', type: 'text', maxlength: '40', autocomplete: 'off', spellcheck: 'false', value: p.fw || '', 'aria-describedby': 'cqEpFwEdAy' });
        const ay = h('p', { class: 'ayuda', id: 'cqEpFwEdAy' }, 'Déjalo vacío para quitar el firmware.');
        const ayuda = ay.textContent;
        inp.addEventListener('input', () => { inp.removeAttribute('aria-invalid'); ay.textContent = ayuda; });
        inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); const b = inp.closest('[role="dialog"], dialog, .sheet'); const g = b && [...b.querySelectorAll('button')].find((x) => x.textContent.trim() === 'Guardar'); if (g) g.click(); } });
        T.sheet({
            title: `Firmware del Caiquén 212 ${p.serie}`,
            body: [h('div', { class: 'field' }, h('label', { for: 'cqEpFwEd' }, 'Firmware'), inp, ay)],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: 'Guardar', kind: 'primary', icon: 'check', onClick: async () => {
                    if (!fwOk(inp.value)) { inp.setAttribute('aria-invalid', 'true'); ay.textContent = 'Usa letras, números, punto, guion o + (hasta 40).'; inp.focus(); return false; }
                    const r = await api(`/api/caiquen/parejas/${p.id}/fw`, { method: 'PUT', body: { fw: inp.value.trim() } });
                    if (!r.ok) { ay.textContent = P.falla(r, 'No se pudo guardar el firmware'); return false; }
                    T.toast(r.data.fw ? `Caiquén 212 ${p.serie}: FW ${r.data.fw}` : `Caiquén 212 ${p.serie}: firmware quitado`, { kind: 'ok' });
                    P.cambio(); cargar();
                    return true;
                } },
            ],
        });
        setTimeout(() => inp.focus(), 50);
    }

    function vistaPrevia(p) {
        T.sheet({
            title: `Etiqueta · Caiquén 212 ${p.serie}`,
            body: [h('div', { class: 'cqep-prev' }, h('img', { src: `/api/caiquen/parejas/${p.id}/etiqueta.svg`, alt: `Etiqueta de ${P.ecu(p.pcb)} con el Caiquén 212 ${p.serie}` }))],
            actions: [{ label: 'Cerrar', kind: 'ghost', onClick: () => true }],
        });
    }

    async function reimprimir(p) {
        const r = await api(`/api/caiquen/parejas/${p.id}/imprimir`, { method: 'POST' });
        if (!r.ok) { T.toast(P.falla(r, 'No se pudo imprimir; la DYMO no está disponible'), { kind: 'bad' }); return; }
        T.toast(`Etiqueta de ${p.serie} enviada a la DYMO`, { kind: 'ok' });
        P.cambio(); cargar();
    }

    function deshacer(p) {
        if (P.soloLectura()) return;
        T.sheet({
            title: `Deshacer la pareja ${p.serie}`,
            body: [h('p', null, `${P.ecu(p.pcb)} y el Caiquén 212 ${p.serie} quedan sin pareja. El Caiquén 212 vuelve a la lista «Caiquén 212 sin tarjeta» con su serie. La etiqueta ya impresa no se borra.`)],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: 'Deshacer pareja', kind: 'danger', icon: 'unlink', onClick: async () => {
                    const r = await api('/api/caiquen/parejas/' + p.id, { method: 'DELETE' });
                    if (!r.ok) { T.toast(P.falla(r, 'No se pudo deshacer la pareja'), { kind: 'bad' }); return false; }
                    T.toast(`Pareja ${p.serie} deshecha`, { kind: 'ok' });
                    P.cambio(); cargar();
                    return true;
                } },
            ],
        });
    }

    // ------------------------------------------------------------------ Caiquén 212 sin tarjeta
    async function quitarSuelto(x) {
        const r = await api('/api/caiquen/212/sueltos/' + x.id, { method: 'DELETE' });
        if (!r.ok) { T.toast(P.falla(r, 'No se pudo quitar el Caiquén 212'), { kind: 'bad' }); return; }
        T.toast(`Caiquén 212 ${x.serie} quitado de la lista sin tarjeta`, { kind: 'ok' });
        P.cambio(); cargar();
    }
    function pintaSueltos() {
        const ro = P.soloLectura(), su = (datos && datos.sueltos_212) || [];
        $('cqEpSueN').textContent = String(su.length);
        $('cqEpSueltos').replaceChildren(su.length
            ? h('ul', { class: 'cqep-lista' }, su.map((x) => h('li', { class: 'cqep-par cqep-suelto' },
                h('span', { class: 'cqep-serie mono', title: 'Serie del Caiquén 212' }, x.serie),
                h('span', { class: 'cqep-fw mono' }, 'FW ' + (x.fw || 'sin dato')),
                h('span', { class: 'cqep-meta' }, `${x.lote || 'sin lote'} · ${P.fecha(x.creado_en)}`),
                ro ? null : h('span', { class: 'cqep-btns' },
                    h('button', { class: 'btn btn-sm btn-primary', type: 'button', onclick: () => emparejar({ serie: x.serie }), 'aria-label': `Emparejar el Caiquén 212 ${x.serie} con la ECUMATICS elegida` }, icon('link'), 'Emparejar'),
                    h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => quitarSuelto(x), 'aria-label': `Quitar el Caiquén 212 ${x.serie} de la lista sin tarjeta` }, icon('unlink'), 'Quitar')))))
            : h('p', { class: 'cqep-nada' }, 'Ninguno: todos los Caiquén 212 recibidos tienen ECUMATICS.'));
    }

    function pintar() {
        if (!datos) return;
        pintaSueltos(); pintaTarjetas();
        const ro = P.soloLectura();
        const q = busca.trim().toLowerCase();
        const lista = datos.parejas.filter((p) => !q || `${p.serie} ${p.fw || ''} ${p.pcb.nombre} ${p.pcb.etiqueta || ''} ${p.creado_por || ''}`.toLowerCase().includes(q));
        const ns = (datos.sueltos_212 || []).length;
        $('cqEpCuenta').textContent = `${datos.parejas.length} ${datos.parejas.length === 1 ? 'pareja' : 'parejas'} · ${datos.sin_pareja.length} ECUMATICS sin pareja · ${ns} Caiquén 212 sin tarjeta`;
        $('cqEpParN').textContent = String(datos.parejas.length);
        $('cqEpCod').disabled = ro; $('cqEpFw').disabled = ro; $('cqEpImp').disabled = ro; $('cqEpAlta').disabled = ro; $('cqEpBuscaT').disabled = ro; $('cqEpSin').disabled = ro;
        pintaSin(); valida();
        $('cqEpPar').replaceChildren(lista.length
            ? h('ul', { class: 'cqep-lista' }, lista.map((p) => h('li', { class: 'cqep-par', 'data-nueva': p.id === nueva ? '1' : null },
                h('span', { class: 'cqep-serie mono', title: 'Serie del Caiquén 212' }, p.serie),
                h('b', { class: 'mono cqep-tarj' }, P.ecu(p.pcb), p.id === nueva ? h('span', { class: 'cqep-nueva' }, 'Nueva pareja') : null),
                h('span', { class: 'cqep-fw mono', title: 'Firmware del Caiquén 212' }, 'FW ' + (p.fw || 'sin dato')),
                h('span', { class: 'cqep-meta' }, `${P.fecha(p.creado_en)} · ${p.creado_por || '—'}`),
                h('span', { class: 'cqep-imp' }, 'Etiqueta impresa: ' + impresa(p)),
                h('span', { class: 'cqep-btns' },
                    h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => vistaPrevia(p), 'aria-label': `Vista previa de la etiqueta ${p.serie}` }, icon('search'), 'Vista previa'),
                    ro ? null : h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => editarFw(p), 'aria-label': `Firmware del Caiquén 212 ${p.serie}` }, icon('programar'), 'FW'),
                    ro ? null : h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => reimprimir(p), 'aria-label': `Reimprimir la etiqueta ${p.serie}` }, icon('printer'), 'Reimprimir'),
                    ro ? null : h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => deshacer(p), 'aria-label': `Deshacer la pareja ${p.serie}` }, icon('unlink'), 'Deshacer')))))
            : h('p', { class: 'cqep-nada' }, datos.parejas.length ? 'Ninguna pareja coincide con la búsqueda.' : 'Aún no hay parejas.'));
    }

    async function cargar() {
        const k = ++seq;
        $('cqEpCuerpo').setAttribute('aria-busy', 'true');
        const r = await api('/api/caiquen/parejas');
        if (k !== seq) return;
        $('cqEpCuerpo').removeAttribute('aria-busy');
        $('cqEpError').replaceChildren();
        if (!r.ok) { $('cqEpError').replaceChildren(P.error(P.falla(r, 'No se pudieron cargar las parejas'), cargar)); return; }
        datos = r.data;
        pintar();
    }

    async function estadoDymo() {
        const r = await api('/api/caiquen/etiquetas/estado'), d = r.ok ? r.data : null, e = $('cqEpDymo');
        e.textContent = !d ? 'No se pudo consultar la DYMO compartida.' : d.disponible ? 'DYMO compartida en línea y lista.' : 'DYMO compartida no disponible ahora: se empareja igual y puedes reimprimir después.';
        e.dataset.k = !d ? '' : d.disponible ? 'ok' : 'warn';
    }

    P.registrar('emparejar', {
        montar(el) {
            sec = el;
            $('cqEpForm').addEventListener('submit', (e) => { e.preventDefault(); const i = $('cqEpCod'), t = i.value; i.value = ''; leer(t); });
            $('cqEpBuscaT').addEventListener('input', (e) => { buscaT = e.target.value; pintaTarjetas(); });
            const s = $('cqEpSerie');
            s.addEventListener('input', () => { s.value = s.value.replace(/\D/g, '').slice(0, 5); s.removeAttribute('aria-invalid'); msg(''); valida(); });
            s.addEventListener('blur', () => { if (s.value.trim() !== '') valida(true); });
            s.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); emparejar(); } });
            $('cqEpSin').addEventListener('click', () => { sinSerie = !sinSerie; msg(''); pintaSin(); valida(); (sinSerie ? $('cqEpOk') : s).focus(); });
            $('cqEpFw').addEventListener('input', () => valida());
            $('cqEpFw').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); emparejar(); } });
            $('cqEpImp').addEventListener('change', () => valida());
            $('cqEpAlta').addEventListener('change', () => valida());
            $('cqEpOk').addEventListener('click', () => emparejar());
            $('cqEpBusca').addEventListener('input', (e) => { busca = e.target.value; pintar(); });
            // un solo oyente: si la vista está oculta se marca vieja; si está abierta se recarga
            document.addEventListener('caiquen:cambio', () => { if (sec.hidden) viejo = true; else cargar(); });
            // Pegar lista de parejas (caiquen_lote.js): se monta al abrir el desplegable
            const det = sec.querySelector('.cqep-pegar');
            const montaLote = () => { if (det.open && !$('cqEpLote').firstChild) $('cqEpLote').appendChild(P.lote.crear({ tipo: 'parejas' }).el); };
            det.addEventListener('toggle', montaLote); montaLote();   // puede venir ya abierto (se recuerda)
            pintaSel(); pintaSin(); cargar(); leeSiguiente();
        },
        entrar() {
            P.cam.unir(sec.querySelector('.cam-slot'), { pista: 'Escanea el QR de la ECUMATICS.', onCode: (t) => leer(t), onManual: () => $('cqEpCod').focus() });
            estadoDymo(); leeSiguiente();
            if (viejo) { viejo = false; cargar(); }
        },
        escaneo(texto) { return leer(texto); },
    });
})();
