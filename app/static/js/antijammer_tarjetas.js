/* antijammer_tarjetas.js - Tarjetas (consola Skudo AntiJammer): una fila por pareja RX+TX con su estado manual
 * Emparejada -> Aprobada -> Entregada. Las pruebas son manuales: el usuario cambia el estado a mano.
 * API: GET /api/antijammer/parejas?mes=AAAA-MM · PUT /api/antijammer/parejas/{id}/estado {estado, fecha_entrega?, notas?} */
(function () {
    'use strict';
    const T = window.TQT, P = window.AJ;
    const { h, api } = T;
    const $ = (id) => document.getElementById(id);
    const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
    const nomMes = (m) => { const [a, n] = String(m).split('-'); return `${MESES[(+n || 1) - 1]} ${a}`; };
    const ETQ = { EMPAREJADA: 'Emparejada', APROBADA: 'Aprobada', ENTREGADA: 'Entregada' };
    const FILTROS = [['', 'Todas'], ['EMPAREJADA', 'Emparejadas'], ['APROBADA', 'Aprobadas'], ['ENTREGADA', 'Entregadas']];
    let sec = null, datos = null, mes = null, filtro = '', texto = '', viejo = false, seq = 0;
    const marcadas = new Set();

    const hoy = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
    const nombres = (p) => [p.rx && p.rx.nombre, p.tx && p.tx.nombre].filter(Boolean).join(' ');
    const fechaTxt = (f) => { if (!f) return '—'; const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(f)); return m ? `${m[3]}/${m[2]}/${m[1]}` : P.fecha(f, false); };
    const ro = () => P.soloLectura();

    function visibles() {
        const q = texto.trim().toLowerCase();
        return (datos ? datos.parejas : []).filter((p) => (!filtro || p.estado === filtro)
            && (!q || ('skudo ' + p.numero + ' ' + nombres(p)).toLowerCase().includes(q)));
    }

    /** PUT del estado; devuelve {ok, error}. */
    async function poner(par, estado, extra) {
        const r = await api('/api/antijammer/parejas/' + par.id + '/estado', { method: 'PUT', body: Object.assign({ estado }, extra || {}) });
        return r.ok ? { ok: true } : { ok: false, error: r.error || 'No se pudo cambiar el estado' };
    }

    /** Al aprobar: manda a la DYMO compartida las etiquetas de cada pareja (RX y TX; el servidor expande la pareja desde una placa). */
    async function imprimir(lista) {
        const codigos = lista.map((p) => (p.rx || p.tx || {}).nombre).filter(Boolean);
        if (!codigos.length) return;
        const quien = lista.length === 1 ? `SKUDO ${lista[0].numero}` : `${lista.length} parejas`;
        const r = await api('/api/antijammer/etiquetas/imprimir', { method: 'POST', body: { codigos, copias: 1 }, timeout: 120000 });
        const errores = r.ok ? (r.data && r.data.errores) || [] : [];
        if (r.ok && !errores.length) { T.toast(`Etiquetas de ${quien} enviadas a la DYMO (${(r.data && r.data.encolados) || 0})`, { kind: 'ok' }); return; }
        T.sheet({
            title: `Aprobada, pero las etiquetas de ${quien} no se imprimieron`,
            body: [h('p', null, r.ok ? errores.map((e) => `${e.codigo}: ${e.detail}`).join(' · ') : (r.error || 'No se pudo enviar a la DYMO.')),
                h('p', { class: 'muted' }, 'Puedes imprimirlas después con el botón «Etiquetas» de la pareja.')],
            actions: [{ label: 'Abrir Etiquetas DYMO', kind: 'ghost', onClick: () => { P.abrir('etiquetas', codigos[0]); return true; } },
                { label: 'Entendido', kind: 'primary', onClick: () => true }],
        });
    }

    async function cambiar(par, estado) {
        const r = await poner(par, estado);
        if (!r.ok) { T.toast(`SKUDO ${par.numero}: ${r.error}.`, { kind: 'bad' }); return; }
        T.toast(`SKUDO ${par.numero}: ${ETQ[estado].toLowerCase()}`, { kind: 'ok' });
        P.cambio(); cargar();
        if (estado === 'APROBADA' && par.estado === 'EMPAREJADA') imprimir([par]);   // solo al aprobar, no al regresar desde Entregada
    }

    /** Hoja con fecha (hoy por omisión) y notas; entrega una o varias parejas. */
    function entregar(lista) {
        if (ro() || !lista.length) return;
        const fecha = h('input', { class: 'input', id: 'tjFecha', type: 'date', value: hoy(), 'data-escribe': '' });
        const notas = h('textarea', { class: 'input', id: 'tjNotas', rows: '2', maxlength: '300', 'data-escribe': '' });
        const err = h('p', { class: 'ayuda', 'aria-live': 'polite' });
        const quien = lista.length === 1 ? `SKUDO ${lista[0].numero}` : `${lista.length} parejas`;
        T.sheet({
            title: `Entregar ${quien}`,
            body: [h('p', null, lista.length === 1 ? nombres(lista[0]) : lista.map((p) => 'SKUDO ' + p.numero).join(', ')),
                h('div', { class: 'field' }, h('label', { for: 'tjFecha' }, 'Fecha de entrega'), fecha),
                h('div', { class: 'field' }, h('label', { for: 'tjNotas' }, 'Notas (opcional)'), notas), err],
            actions: [
                { label: 'Cancelar', kind: 'ghost', onClick: () => true },
                { label: 'Entregar', kind: 'primary', icon: 'check', onClick: async () => {
                    if (!fecha.value) { err.textContent = 'Elige la fecha de entrega.'; fecha.focus(); return false; }
                    const extra = { fecha_entrega: fecha.value };
                    if (notas.value.trim()) extra.notas = notas.value.trim();
                    await masivo(lista, 'ENTREGADA', extra);
                    return true;
                } },
            ],
        });
    }

    /** Aplica un estado a varias parejas (una llamada por cada una) y resume OK/errores. */
    async function masivo(lista, estado, extra) {
        let ok = 0; const fallos = [], hechas = [];
        for (const p of lista) {
            const r = await poner(p, estado, extra);
            if (r.ok) { ok++; hechas.push(p); marcadas.delete(p.id); } else fallos.push(`SKUDO ${p.numero}: ${r.error}`);
        }
        if (estado === 'APROBADA' && hechas.length) imprimir(hechas);
        if (ok) P.cambio();
        if (!fallos.length) T.toast(`${ok} ${ok === 1 ? 'pareja' : 'parejas'}: ${ETQ[estado].toLowerCase()}`, { kind: 'ok' });
        else T.sheet({ title: `${ok} bien, ${fallos.length} con error`, body: [h('ul', null, fallos.map((f) => h('li', null, f)))],
            actions: [{ label: 'Entendido', kind: 'primary', onClick: () => true }] });
        cargar();
    }

    function acciones(par) {
        if (ro()) return null;
        const b = (label, fn, o) => h('button', Object.assign({ class: 'btn btn-sm' + (o && o.ghost ? ' btn-ghost' : ''), type: 'button', onclick: fn,
            'aria-label': `${label} SKUDO ${par.numero}` }, o && o.attrs), label);
        if (par.estado === 'EMPAREJADA') return b('Aprobar', () => cambiar(par, 'APROBADA'),
            par.completa ? null : { attrs: { disabled: true, title: 'Falta la placa RX o TX: completa la pareja en Emparejar para aprobarla.' } });
        const etq = b('Etiquetas', () => P.abrir('etiquetas', (par.rx || par.tx).nombre), { ghost: true });   // reimprimir
        if (par.estado === 'APROBADA') return [b('Entregar', () => entregar([par])), etq, b('Regresar', () => cambiar(par, 'EMPAREJADA'), { ghost: true })];
        return [etq, b('Regresar a aprobada', () => cambiar(par, 'APROBADA'), { ghost: true })];
    }

    function pintar() {
        if (!datos) return;
        const todas = datos.parejas;
        const cuenta = (e) => todas.filter((p) => !e || p.estado === e).length;
        $('tjChips').replaceChildren(...FILTROS.map(([k, t]) => h('button', { class: 'tj-chip', type: 'button', 'aria-pressed': String(filtro === k),
            onclick: () => { filtro = k; pintar(); } }, `${t} · ${cuenta(k)}`)));
        $('tjCuenta').textContent = `${todas.length} ${todas.length === 1 ? 'pareja' : 'parejas'}`;
        const lista = visibles();
        const ids = new Set(todas.map((p) => p.id));
        [...marcadas].forEach((i) => { if (!ids.has(i)) marcadas.delete(i); });
        const sel = todas.filter((p) => marcadas.has(p.id));
        const aprobables = sel.filter((p) => p.estado === 'EMPAREJADA' && p.completa), entregables = sel.filter((p) => p.estado === 'APROBADA');
        $('tjAcc').hidden = ro() || !sel.length;
        $('tjSelN').textContent = `${sel.length} seleccionada${sel.length === 1 ? '' : 's'}`;
        $('tjAprobarSel').disabled = !aprobables.length;
        $('tjAprobarSel').textContent = `Aprobar seleccionadas (${aprobables.length})`;
        $('tjEntregarSel').disabled = !entregables.length;
        $('tjEntregarSel').textContent = `Entregar seleccionadas (${entregables.length})`;
        if (!lista.length) { $('tjCuerpo').replaceChildren(h('p', { class: 'tj-nada' }, todas.length ? 'Ninguna tarjeta coincide con el filtro.' : 'Aún no hay parejas en este periodo.')); return; }
        const todasMarc = lista.every((p) => marcadas.has(p.id));
        const chk = (par) => h('input', { type: 'checkbox', checked: marcadas.has(par.id), 'aria-label': `Seleccionar SKUDO ${par.numero}`,
            onchange: (e) => { if (e.target.checked) marcadas.add(par.id); else marcadas.delete(par.id); pintar(); } });
        const nom = (l) => l ? h('span', { class: 'mono' }, l.nombre) : h('span', { class: 'ep-falta' }, 'Falta');
        $('tjCuerpo').replaceChildren(h('div', { class: 'tj-tabla' }, h('table', null,
            h('thead', null, h('tr', null,
                h('th', null, ro() ? null : h('input', { type: 'checkbox', checked: todasMarc, 'aria-label': 'Seleccionar todas las visibles',
                    onchange: (e) => { lista.forEach((p) => { if (e.target.checked) marcadas.add(p.id); else marcadas.delete(p.id); }); pintar(); } })),
                ...['Skudo', 'RX', 'TX', 'Estado', 'Fecha de entrega', 'Acciones'].map((t) => h('th', { scope: 'col' }, t)))),
            h('tbody', null, lista.map((par) => h('tr', null,
                h('td', null, ro() ? null : chk(par)),
                h('td', null, h('b', { class: 'mono' }, 'SKUDO ' + par.numero)),
                h('td', null, nom(par.rx)), h('td', null, nom(par.tx)),
                h('td', null, h('span', { class: 'tj-est tj-est-' + par.estado.toLowerCase() }, ETQ[par.estado] || par.estado)),
                h('td', null, fechaTxt(par.fecha_entrega)),
                h('td', null, h('span', { class: 'tj-btns' }, acciones(par)))))))));
    }

    async function cargar() {
        const k = ++seq;
        const q = mes ? '?mes=' + encodeURIComponent(mes) : '';
        $('tjCuerpo').setAttribute('aria-busy', 'true');
        const r = await api('/api/antijammer/parejas' + q);
        if (k !== seq) return;
        $('tjCuerpo').removeAttribute('aria-busy');
        $('tjError').replaceChildren();
        if (!r.ok) { $('tjError').replaceChildren(P.error((r.error || 'No se pudieron cargar las tarjetas') + '. Revisa la conexión con el servidor.', cargar)); return; }
        datos = r.data;
        if (mes === null) { mes = datos.meses[0] || ''; if (mes) return cargar(); }
        const s = $('tjMes');
        s.replaceChildren(h('option', { value: '' }, 'Todos los meses'), ...datos.meses.map((m) => h('option', { value: m }, nomMes(m))));
        s.value = mes || '';
        pintar();
    }

    P.registrar('tarjetas', {
        montar(el) {
            sec = el;
            $('tjMes').addEventListener('change', (e) => { mes = e.target.value; marcadas.clear(); cargar(); });
            $('tjBusca').addEventListener('input', (e) => { texto = e.target.value; pintar(); });
            $('tjAprobarSel').addEventListener('click', () => masivo(datos.parejas.filter((p) => marcadas.has(p.id) && p.estado === 'EMPAREJADA' && p.completa), 'APROBADA'));
            $('tjEntregarSel').addEventListener('click', () => entregar(datos.parejas.filter((p) => marcadas.has(p.id) && p.estado === 'APROBADA')));
            document.addEventListener('antijammer:cambio', () => { if (sec.hidden) viejo = true; });
            cargar();
        },
        entrar() { if (viejo) { viejo = false; cargar(); } },
    });
})();
