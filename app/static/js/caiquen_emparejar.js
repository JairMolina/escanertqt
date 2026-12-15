/* caiquen_emparejar.js - Emparejar (v1.4.124): una tarjeta ECUMATICS (placa de Caiquén) + un «Caiquén 212» de B-Electronics
 * (solo se teclea su número de serie de 5 dígitos). Al emparejar se imprime una etiqueta DYMO con QR.
 * API: GET/POST /api/caiquen/parejas · DELETE /parejas/{id} · GET /parejas/{id}/etiqueta.svg · POST /parejas/{id}/imprimir
 *      · PUT /parejas/{id}/fw (v1.4.129, firmware del Caiquén 212) · POST /parejas/lote (Pegar lote, caiquen_lote.js) · GET /api/caiquen/etiquetas/estado */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon, api } = T;
    const $ = (id) => document.getElementById(id);
    let sec = null, datos = null, sel = null, busca = '', viejo = false, seq = 0, enviando = false;

    const fin = (t) => String(t).replace(/[.\s]+$/, '') + '.';
    const impresa = (p) => (p.impresa_en ? P.fecha(p.impresa_en) : 'No');

    /** Texto leído, tecleado o elegido → tarjeta lista para emparejar. */
    function leer(texto) {
        const c = String(texto || '').replace(/[\r\n\t]+/g, ' ').trim().slice(0, 300);
        if (!c) return null;
        const bajo = c.toLowerCase();
        const suelta = ((datos && datos.sin_pareja) || []).find((x) => String(x.nombre).toLowerCase() === bajo || String(x.etiqueta || '').toLowerCase() === bajo);
        const par = !suelta && datos && datos.parejas.find((x) => x.pcb && (String(x.pcb.nombre).toLowerCase() === bajo || String(x.pcb.etiqueta || '').toLowerCase() === bajo));
        if (par) { const t = `${P.ecu(par.pcb)} ya está con el Caiquén 212 ${par.serie}. Deshaz esa pareja primero.`; $('cqEpMsg').textContent = t; P.sonar.dup(); return { ok: false, texto: t }; }
        const cod = P.normal(c);   // serie suelta → versión elegida; CQ legado se ve como ECUMATICS
        sel = suelta ? { pcb: '#' + suelta.id, nombre: P.ecu(suelta) } : { pcb: cod, nombre: P.ecumatics(cod) };
        $('cqEpMsg').textContent = '';
        P.sonar.ok(); pintaSel();
        $('cqEpSerie').focus();
        return { ok: true, texto: `${sel.nombre} lista` };
    }

    function pintaSel() {
        $('cqEpSel').replaceChildren(sel
            ? h('span', { class: 'cqep-chip-sel' }, h('b', { class: 'mono' }, sel.nombre),
                h('button', { class: 'cqep-x', type: 'button', 'aria-label': `Quitar ${sel.nombre}`, onclick: () => { sel = null; pintaSel(); $('cqEpCod').focus(); } }, icon('x')))
            : h('span', { class: 'cqep-vacia' }, 'Aún no hay tarjeta elegida'));
        $('cqEpLista').value = '';
        valida();
    }

    const FW_RE = /^[0-9A-Za-z][0-9A-Za-z._+\- ]{0,39}$/;
    const fwOk = (v) => !v.trim() || FW_RE.test(v.trim().replace(/\s+/g, ' '));

    /** v1.4.129: poner, cambiar o quitar el FW del Caiquén 212 de una pareja. */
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
                    if (!r.ok) { ay.textContent = fin(r.error || 'No se pudo guardar el firmware'); return false; }
                    T.toast(r.data.fw ? `Caiquén ${p.serie}: FW ${r.data.fw}` : `Caiquén ${p.serie}: firmware quitado`, { kind: 'ok' });
                    P.cambio(); cargar();
                    return true;
                } },
            ],
        });
        setTimeout(() => inp.focus(), 50);
    }

    function serieOk() { return /^\d{5}$/.test($('cqEpSerie').value.trim()); }
    function valida(mostrar) {
        const s = $('cqEpSerie'), mal = s.value.trim() !== '' && !serieOk();
        if (mostrar || !mal) { if (mostrar && !serieOk()) s.setAttribute('aria-invalid', 'true'); else s.removeAttribute('aria-invalid'); }
        $('cqEpSerieAy').textContent = (mostrar && !serieOk()) ? 'El número de serie son exactamente 5 dígitos (por ejemplo 00123).' : 'Los 5 dígitos del número de serie impreso en el Caiquén 212.';
        const fw = $('cqEpFw'), fwMal = !fwOk(fw.value);
        if (fwMal) fw.setAttribute('aria-invalid', 'true'); else fw.removeAttribute('aria-invalid');
        $('cqEpFwAy').textContent = fwMal ? 'Usa letras, números, punto, guion o + (hasta 40).' : 'Versión que trae el Caiquén (por ejemplo 2.1.0). Puedes ponerla o cambiarla después.';
        $('cqEpOk').disabled = P.soloLectura() || enviando || !sel;
    }

    async function emparejar() {
        if (enviando || P.soloLectura()) return;
        if (!sel) { $('cqEpMsg').textContent = 'Escanea o elige primero la tarjeta ECUMATICS.'; $('cqEpCod').focus(); return; }
        if (!serieOk()) { valida(true); $('cqEpSerie').focus(); return; }
        if (!fwOk($('cqEpFw').value)) { valida(); $('cqEpFw').focus(); return; }
        enviando = true; valida();
        const imprimir = $('cqEpImp').checked;
        const r = await api('/api/caiquen/parejas', { method: 'POST', body: { pcb: sel.pcb, serie: $('cqEpSerie').value.trim(), fw: $('cqEpFw').value.trim() || null, imprimir } });
        enviando = false;
        if (!r.ok) { $('cqEpMsg').textContent = fin(r.error || 'No se pudo emparejar'); valida(); return; }
        const d = r.data, im = d.impresion;
        const txt = imprimir ? (im && im.ok ? 'Etiqueta impresa' : 'Etiqueta sin imprimir: ' + ((im && im.mensaje) || 'DYMO no disponible')) : 'Sin imprimir etiqueta';
        T.toast(`Caiquén 212 ${d.serie} + ${sel.nombre}. ${fin(txt)}`, { kind: imprimir && !(im && im.ok) ? 'warn' : 'ok' });
        sel = null; $('cqEpSerie').value = ''; $('cqEpFw').value = ''; $('cqEpMsg').textContent = '';
        pintaSel(); P.cambio(); cargar();
        $('cqEpCod').focus();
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
        if (!r.ok) { T.toast(fin(r.error || 'No se pudo imprimir; la DYMO no está disponible'), { kind: 'bad' }); return; }
        T.toast(`Etiqueta de ${p.serie} enviada a la DYMO`, { kind: 'ok' });
        cargar();
    }

    function deshacer(p) {
        if (P.soloLectura()) return;
        T.sheet({
            title: `Deshacer la pareja ${p.serie}`,
            body: [h('p', null, `${P.ecu(p.pcb)} y el Caiquén 212 ${p.serie} quedan sin pareja. La etiqueta ya impresa no se borra.`)],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: 'Deshacer pareja', kind: 'danger', icon: 'unlink', onClick: async () => {
                    const r = await api('/api/caiquen/parejas/' + p.id, { method: 'DELETE' });
                    if (!r.ok) { T.toast((r.error || 'No se pudo deshacer la pareja') + '. Inténtalo otra vez.', { kind: 'bad' }); return false; }
                    T.toast(`Pareja ${p.serie} deshecha`, { kind: 'ok' });
                    P.cambio(); cargar();
                    return true;
                } },
            ],
        });
    }

    /** v1.4.136: Caiquén 212 recibidos sin tarjeta (rango de Recibir); se quitan aquí al emparejarlos. */
    async function quitarSuelto(x) {
        const r = await api('/api/caiquen/212/sueltos/' + x.id, { method: 'DELETE' });
        if (!r.ok) { T.toast((r.error || 'No se pudo quitar el Caiquén') + '. Inténtalo otra vez.', { kind: 'bad' }); return; }
        T.toast(`Caiquén ${x.serie} quitado de la lista sin tarjeta`, { kind: 'ok' });
        P.cambio(); cargar();
    }
    function pintaSueltos() {
        const ro = P.soloLectura(), su = (datos && datos.sueltos_212) || [];
        $('cqEpSueN').textContent = su.length ? `(${su.length})` : '';
        $('cqEpSueltos').replaceChildren(su.length
            ? h('ul', { class: 'cqep-lista' }, su.map((x) => h('li', { class: 'cqep-par' },
                h('span', { class: 'cqep-serie mono', title: 'Número de serie del Caiquén 212' }, x.serie),
                h('span', { class: 'cqep-fw mono' }, 'FW ' + (x.fw || 'sin dato')),
                h('span', { class: 'cqep-meta' }, `${x.lote || 'sin lote'} · ${P.fecha(x.creado_en)}`),
                ro ? null : h('span', { class: 'cqep-btns' },
                    h('button', { class: 'btn btn-sm btn-ghost', type: 'button', onclick: () => quitarSuelto(x), 'aria-label': `Quitar el Caiquén ${x.serie} de la lista sin tarjeta` }, icon('unlink'), 'Quitar')))))
            : h('p', { class: 'cqep-nada' }, 'Ninguno: todos los Caiquén recibidos tienen tarjeta.'));
    }

    function pintar() {
        if (!datos) return;
        pintaSueltos();
        const ro = P.soloLectura();
        const q = busca.trim().toLowerCase();
        const lista = datos.parejas.filter((p) => !q || `${p.serie} ${p.fw || ''} ${p.pcb.nombre} ${p.pcb.etiqueta || ''} ${p.creado_por || ''}`.toLowerCase().includes(q));
        $('cqEpCuenta').textContent = `${datos.parejas.length} ${datos.parejas.length === 1 ? 'pareja' : 'parejas'} · ${datos.sin_pareja.length} sin pareja`;
        const dl = $('cqEpLista');
        const v = dl.value;
        dl.replaceChildren(h('option', { value: '' }, `Elegir de la lista sin pareja (${datos.sin_pareja.length})`),
            ...datos.sin_pareja.map((x) => h('option', { value: String(x.id) }, P.ecu(x))));
        dl.value = v;
        $('cqEpCod').disabled = ro; $('cqEpSerie').disabled = ro; $('cqEpFw').disabled = ro; $('cqEpImp').disabled = ro; dl.disabled = ro;
        valida();
        $('cqEpPar').replaceChildren(lista.length
            ? h('ul', { class: 'cqep-lista' }, lista.map((p) => h('li', { class: 'cqep-par' },
                h('span', { class: 'cqep-serie mono', title: 'Número de serie del Caiquén 212' }, p.serie),
                h('b', { class: 'mono cqep-tarj' }, P.ecu(p.pcb)),
                h('span', { class: 'cqep-fw mono', title: 'Firmware del Caiquén 212' }, 'FW ' + (p.fw || 'sin dato')),
                h('span', { class: 'cqep-meta' }, `${P.fecha(p.creado_en)} · ${p.creado_por || '—'}`),
                h('span', { class: 'cqep-imp' }, 'Impresa: ' + impresa(p)),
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
        if (!r.ok) { $('cqEpError').replaceChildren(P.error((r.error || 'No se pudieron cargar las parejas') + '. Revisa la conexión con el servidor.', cargar)); return; }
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
            $('cqEpLista').addEventListener('change', (e) => {
                const x = datos && datos.sin_pareja.find((p) => String(p.id) === e.target.value);
                if (x) { sel = { pcb: '#' + x.id, nombre: P.ecu(x) }; $('cqEpMsg').textContent = ''; pintaSel(); $('cqEpSerie').focus(); }
            });
            const s = $('cqEpSerie');
            s.addEventListener('input', () => { s.value = s.value.replace(/\D/g, '').slice(0, 5); s.removeAttribute('aria-invalid'); valida(); });
            s.addEventListener('blur', () => { if (s.value.trim() !== '') valida(true); });
            s.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); emparejar(); } });
            $('cqEpFw').addEventListener('input', () => valida());
            $('cqEpFw').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); emparejar(); } });
            $('cqEpOk').addEventListener('click', emparejar);
            $('cqEpBusca').addEventListener('input', (e) => { busca = e.target.value; pintar(); });
            document.addEventListener('caiquen:cambio', () => { if (sec.hidden) viejo = true; });
            // Pegar lote de parejas (caiquen_lote.js): se monta al abrir el desplegable
            const det = sec.querySelector('.cqep-pegar');
            det.addEventListener('toggle', () => { if (det.open && !$('cqEpLote').firstChild) $('cqEpLote').appendChild(P.lote.crear({ tipo: 'parejas' }).el); });
            document.addEventListener('caiquen:cambio', () => { if (!sec.hidden) cargar(); });
            pintaSel(); cargar();
        },
        entrar() {
            P.cam.unir(sec.querySelector('.cam-slot'), { pista: 'Escanea el QR de la tarjeta ECUMATICS.', onCode: (t) => leer(t), onManual: () => $('cqEpCod').focus() });
            estadoDymo();
            if (viejo) { viejo = false; cargar(); }
        },
        escaneo(texto) { return leer(texto); },
    });
})();
