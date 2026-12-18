/* speedlocker_etiquetas.js - Etiquetas DYMO de SpeedLocker (consola SpeedLocker): cada etiqueta 57x32 mm lleva «SpeedLocker», el
 * número de 4 dígitos de la placa y (v1.4.144) un QR que abre su ficha, donde se ve el firmware actual. Se elige por número/código, rango o lote; vista previa e impresión por DYMO compartida
 * (cola de la Raspberry, con seguimiento), DYMO Connect local o diálogo del navegador.
 * API: GET /api/speedlocker/etiquetas/estado · /vista?numeros= · /{numero}/xml · /trabajos?ids= · POST /imprimir {numeros, copias}
 *      GET /api/speedlocker/pcb?q=&lote=&limit= (sugerencias y lote) */
(function () {
    'use strict';
    const T = window.TQT, P = window.SL;
    const { h, icon, api } = T;
    const $ = (id) => document.getElementById(id);
    const MAX = 100, MAX_COP = 20, PLAZO_MS = 90000, SONDEO_MS = 1500;
    const enc = encodeURIComponent;
    const esMovil = matchMedia('(pointer: coarse) and (max-width: 900px)').matches;
    const sel = [];            // números de 4 dígitos ('0024'), sin repetir
    const svgs = new Map();    // número -> svg (vista previa)
    const sinVista = new Set();// números que el servidor no pudo dibujar
    let ui = {}, seq = 0, ocupado = false, fallaRed = false;
    const nTxt = (n, s, p) => `${n} ${n === 1 ? s : p}`;
    const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));
    const pad = (n) => String(n).padStart(4, '0');
    const cargados = {};
    function cargaScript(src) {
        if (!cargados[src]) {
            cargados[src] = new Promise((ok, ko) => {
                const s = document.createElement('script'); s.src = src; s.onload = ok;
                s.onerror = () => { delete cargados[src]; ko(new Error('No se pudo cargar ' + src.split('?')[0])); };
                document.head.appendChild(s);
            });
        }
        return cargados[src];
    }

    function msg(k, texto) {
        ui.msg.hidden = !texto; ui.msg.dataset.k = k || ''; ui.msg.textContent = texto || '';
    }

    // ------------------------------------------------------------------ números
    /** Texto → número de 4 dígitos. «24», «0024», «SL-0024», «SL-V2-0024». */
    function numeroDe(texto) {
        let t = String(texto || '').replace(/[\r\n\t]+/g, ' ').trim().slice(0, 300);
        if (T.pcbSpeedlocker) t = T.pcbSpeedlocker(t);   // QR de otra etiqueta
        if (!t) return { error: 'Escribe o escanea un número.' };
        if (/^[0-9]+$/.test(t)) {
            if (t.length > 4) return { error: `${t} tiene más de 4 dígitos.` };
            if (Number(t) < 1) return { error: 'El 0000 no existe: la numeración empieza en 0001.' };
            return { n: pad(t) };
        }
        const aj = P.ajeno(t);
        if (aj) return { error: aj };
        const m = /(\d{1,4})\s*$/.exec(t);
        if (!(T.esSpeedlocker && T.esSpeedlocker(t)) || !m || Number(m[1]) < 1) return { error: `${t} no es un código de SpeedLocker.` };
        return { n: pad(m[1]) };
    }
    /** Placa del servidor → número (serie o final del nombre). */
    function numeroDePcb(p) {
        const s = String(p.serie == null ? '' : p.serie).trim();
        if (/^[0-9]{1,4}$/.test(s) && Number(s) > 0) return pad(s);
        const m = /(\d{1,4})\s*$/.exec(String(p.nombre || ''));
        return m && Number(m[1]) > 0 ? pad(m[1]) : null;
    }

    // ------------------------------------------------------------------ selección
    /** Agrega números nuevos; si no caben todos, no agrega ninguno que pase del máximo. Devuelve cuántos entraron. */
    function agrega(nums) {
        let nuevos = 0, lleno = false;
        nums.forEach((n) => {
            if (!n || sel.includes(n)) return;
            if (sel.length >= MAX) { lleno = true; return; }
            sel.push(n); nuevos++;
        });
        if (lleno) msg('warn', `Se alcanzó el máximo de ${MAX} etiquetas por tanda.`);
        else if (nuevos) msg('', '');
        pintaSel();
        return nuevos;
    }
    function quita(n) { const i = sel.indexOf(n); if (i >= 0) sel.splice(i, 1); sinVista.delete(n); pintaSel(); }

    async function agregaTexto(texto) {
        const r = numeroDe(texto);
        if (r.error) { P.sonar.mal(); msg('bad', r.error); return { ok: false, texto: r.error }; }
        const nuevo = agrega([r.n]);
        (nuevo ? P.sonar.ok : P.sonar.dup)();
        if (!nuevo && sel.includes(r.n)) msg('info', `${r.n} ya estaba en la lista.`);
        return { ok: true, texto: nuevo ? `${r.n} agregada a las etiquetas` : `${r.n} ya estaba en la lista` };
    }

    function agregaRango() {
        const d = parseInt(ui.desde.value, 10), a = parseInt(ui.hasta.value, 10);
        if (!(d >= 1 && d <= 9999) || !(a >= 1 && a <= 9999)) { msg('bad', 'Escribe números entre 1 y 9999 en «Desde» y «Hasta».'); return; }
        if (d > a) { msg('bad', '«Desde» no puede ser mayor que «Hasta».'); return; }
        const nums = [];
        for (let i = d; i <= a; i++) nums.push(pad(i));
        const nuevos = nums.filter((n) => !sel.includes(n)).length;
        if (sel.length + nuevos > MAX) {
            msg('bad', `El rango suma ${nTxt(nuevos, 'etiqueta nueva', 'etiquetas nuevas')} y la lista ya tiene ${sel.length}: el máximo es ${MAX}. Reduce el rango.`);
            return;
        }
        if (!nuevos) { msg('info', 'Esas etiquetas ya estaban en la lista.'); return; }
        agrega(nums);
        msg('ok', `${nTxt(nuevos, 'etiqueta agregada', 'etiquetas agregadas')} (${pad(d)} a ${pad(a)}).`);
    }

    const sugiere = T.debounce(async () => {
        const q = ui.q.value.trim();
        if (q.length < 2) { ui.sug.replaceChildren(); ui.sug.hidden = true; return; }
        const r = await api('/api/speedlocker/pcb?limit=8&q=' + enc(q));
        if (ui.q.value.trim() !== q) return;   // respuesta vieja
        const items = (r.ok ? (r.data.items || []) : []).map((p) => ({ p, n: numeroDePcb(p) })).filter((x) => x.n);
        ui.sug.hidden = !items.length;
        ui.sug.replaceChildren(...items.map(({ p, n }) => h('button', { class: 'et-sug-op', type: 'button', onclick: () => { agrega([n]); ui.q.value = ''; ui.sug.hidden = true; ui.q.focus(); } },
            h('b', { class: 'mono' }, n), h('small', null, [p.lote ? 'Lote ' + p.lote : '', P.fecha(p.recibida_en, false)].filter(Boolean).join(' · ')))));
    }, 250);

    async function agregaLote() {
        const lote = ui.lote.value;
        if (!lote) return;
        const r = await api('/api/speedlocker/pcb?limit=' + MAX + '&lote=' + enc(lote));
        if (!r.ok) { msg('bad', r.error || 'No se pudo leer el lote.'); return; }
        const nums = [...new Set((r.data.items || []).map(numeroDePcb).filter(Boolean))].sort();
        const nuevos = agrega(nums);
        if (r.data.total > MAX) msg('warn', `El lote tiene ${r.data.total} placas; se tomaron las ${MAX} más recientes.`);
        else if (!nuevos) msg('info', 'Esas etiquetas ya estaban en la lista.');
    }

    async function cargaLotes() {
        const d = await P.resumen();
        const lotes = ((d && d.lotes) || []).filter((x) => x.lote);
        ui.lote.replaceChildren(h('option', { value: '' }, lotes.length ? 'Elige un lote' : 'Sin lotes'), ...lotes.map((x) => h('option', { value: x.lote }, `${x.lote} (${x.n})`)));
        ui.lote.disabled = ui.bLote.disabled = !lotes.length;
    }

    // ------------------------------------------------------------------ vista previa
    function pintaSel() { render(); vista(); }
    function render() {
        const n = sel.length;
        ui.cuenta.textContent = n ? nTxt(n, 'etiqueta', 'etiquetas') + ' en la lista' : 'Aún no hay etiquetas elegidas';
        ui.vacio.hidden = n > 0;
        ui.bImp.disabled = ocupado || !n; ui.bVaciar.disabled = ocupado || !n;
        ui.reint.hidden = !fallaRed;
        ui.grilla.replaceChildren(...sel.map((num) => {
            const caja = h('div', { class: 'et-lamina', 'data-numero': num });
            const s = svgs.get(num);
            if (s) caja.innerHTML = s;   // SVG generado por el servidor con el texto escapado
            else caja.appendChild(h('span', { class: 'et-carga' }, sinVista.has(num) || fallaRed ? 'Sin vista previa' : 'Cargando…'));
            return h('figure', { class: 'et-item' }, caja,
                h('figcaption', null, h('span', { class: 'mono' }, num),
                    h('button', { class: 'iconbtn et-quita', type: 'button', 'aria-label': 'Quitar la etiqueta ' + num, title: 'Quitar', disabled: ocupado, onclick: () => quita(num) }, icon('x'))));
        }));
    }
    async function vista() {
        const faltan = sel.filter((x) => !svgs.has(x) && !sinVista.has(x));
        if (!faltan.length) return;
        const k = ++seq;
        const r = await api('/api/speedlocker/etiquetas/vista?numeros=' + enc(faltan.join(',')));
        if (k !== seq) return;   // llegó otra petición más nueva: esta respuesta ya no vale
        if (!r.ok) {
            fallaRed = true; msg('bad', (r.error || 'No se pudo generar la vista previa.') + ' La lista se conserva.');
            render(); return;
        }
        fallaRed = false;
        (r.data.items || []).forEach((it) => svgs.set(it.numero, it.svg));
        const er = r.data.errores || [];
        er.forEach((e) => { if (faltan.includes(e.codigo)) sinVista.add(e.codigo); });
        faltan.forEach((x) => { if (!svgs.has(x)) sinVista.add(x); });
        if (er.length) msg('warn', er.slice(0, 3).map((e) => e.detail).join(' ') + (er.length > 3 ? ` Y ${er.length - 3} más.` : ''));
        render();
    }
    function reintentaVista() { fallaRed = false; msg('', ''); sinVista.clear(); pintaSel(); }

    // ------------------------------------------------------------------ impresión
    function bloquea(v) {
        ocupado = v; ui.via.disabled = ui.copias.disabled = v; render();
    }
    const copias = () => Math.min(MAX_COP, Math.max(1, parseInt(ui.copias.value, 10) || 1));

    /** Sondea los trabajos cada 1.5 s (sin encimar sondeos) hasta que terminen o pasen 90 s sin avance. */
    async function sigue(trabajos, copiasPedidas) {
        const ids = trabajos.map((t) => t.trabajo);
        let ultimo = Date.now(), previo = -1, d = null;
        for (;;) {
            const r = await api('/api/speedlocker/etiquetas/trabajos?ids=' + enc(ids.join(',')));
            if (r.ok && r.data) {
                d = r.data;
                const lista = d.trabajos || [];
                const hechas = lista.reduce((s, t) => s + (t.hechas || 0), 0);
                const total = lista.reduce((s, t) => s + (t.copias || 0), 0) || trabajos.length * copiasPedidas;
                if (hechas !== previo) { previo = hechas; ultimo = Date.now(); }
                if (d.terminado) return { fin: true, d };
                msg('info', `Imprimiendo: ${hechas} de ${nTxt(total, 'etiqueta', 'etiquetas')}…`);
            }
            if (Date.now() - ultimo > PLAZO_MS) return { fin: false, d };
            await espera(SONDEO_MS);
        }
    }

    async function imprimeCompartida(lista, c) {
        msg('info', 'Enviando a la DYMO compartida…');
        const r = await api('/api/speedlocker/etiquetas/imprimir', { method: 'POST', body: { numeros: lista, copias: c }, timeout: 120000 });
        if (!r.ok) { msg('bad', r.error || 'No se pudo enviar a imprimir.'); return; }
        const er = r.data.errores || [], trabajos = r.data.trabajos || [];
        const detEr = er.slice(0, 4).map((e) => `${e.codigo}: ${e.detail}`).join(' · ') + (er.length > 4 ? ` · y ${er.length - 4} más` : '');
        if (!trabajos.length) { msg('bad', 'No se encolaron etiquetas.' + (detEr ? ' ' + detEr : '')); return; }
        msg('info', `Imprimiendo: 0 de ${nTxt(trabajos.length * c, 'etiqueta', 'etiquetas')}…`);
        const res = await sigue(trabajos, c);
        const lt = (res.d && res.d.trabajos) || [];
        const hechas = lt.reduce((s, t) => s + (t.hechas || 0), 0);
        const total = lt.reduce((s, t) => s + (t.copias || 0), 0) || trabajos.length * c;
        if (!res.fin) {
            msg('warn', `La impresora aún no confirma. Revísala antes de volver a enviar. Confirmadas: ${hechas} de ${total}.`);
            return;
        }
        const num = new Map(trabajos.map((t) => [t.trabajo, t.numero]));
        const malos = lt.filter((t) => (t.hechas || 0) < (t.copias || 0));
        if (malos.length || er.length) {
            const nom = malos.map((t) => `${num.get(t.trabajo) || t.trabajo}${t.detalle ? ' (' + t.detalle + ')' : ''}`);
            msg('warn', `Se confirmaron ${hechas} de ${nTxt(total, 'etiqueta', 'etiquetas')}.` + (nom.length ? ` Fallaron: ${nom.slice(0, 5).join(', ')}${nom.length > 5 ? ` y ${nom.length - 5} más` : ''}.` : '') + (detEr ? ` Sin encolar: ${detEr}` : ''));
        } else {
            msg('ok', `${nTxt(hechas, 'etiqueta impresa', 'etiquetas impresas')} en la DYMO compartida.`);
            T.toast(nTxt(hechas, 'etiqueta impresa', 'etiquetas impresas'), { kind: 'ok' });
        }
    }

    async function imprimeConnect(lista, c) {
        msg('info', 'Buscando DYMO Connect en este equipo…');
        await cargaScript('/static/js/vendor/dymo.connect.framework.js?v=1316'); await cargaScript('/static/js/dymo_connect.js?v=1389');
        const d = await window.TQTDymo.detect();
        if (d.estado !== 'listo') {
            msg('bad', { movil: 'Desde un celular no se puede imprimir directo en la DYMO.', sin_framework: 'No se pudo cargar el componente de DYMO Connect.',
                no_servicio: 'No se encontró DYMO Connect en este equipo. Ábrelo (o instálalo) y vuelve a intentar.', sin_impresoras: 'DYMO Connect no ve ninguna LabelWriter. Conéctala y enciéndela.' }[d.estado] || d.detalle);
            return;
        }
        let hechas = 0;
        for (const num of lista) {
            const rx = await fetch(`/api/speedlocker/etiquetas/${enc(num)}/xml`, { cache: 'no-store' });
            if (!rx.ok) { let det = ''; try { det = (await rx.json()).detail; } catch (e) { /* nada */ } msg('bad', `${num}: ${det || 'el servidor respondió ' + rx.status}`); return; }
            msg('info', `Imprimiendo ${num} en ${d.preferred} (${hechas + 1} de ${lista.length})…`);
            await window.TQTDymo.print(d.preferred, await rx.text(), c);
            hechas++;
        }
        msg('ok', `${nTxt(hechas, 'etiqueta enviada', 'etiquetas enviadas')} a ${d.preferred}.`);
        T.toast(nTxt(hechas, 'etiqueta enviada', 'etiquetas enviadas'), { kind: 'ok' });
    }

    async function imprimeNavegador(lista, c) {
        msg('info', 'Preparando las etiquetas…');
        sinVista.clear();
        if (lista.some((x) => !svgs.has(x))) await vista();
        const ok = lista.filter((x) => svgs.has(x));
        if (!ok.length) { msg('bad', 'No hay vista previa para imprimir. Pulsa «Reintentar vista previa».'); return; }
        const hojas = ok.flatMap((x) => Array(c).fill(svgs.get(x)));
        const fr = h('iframe', { style: 'position:fixed;right:0;bottom:0;width:0;height:0;border:0', 'aria-hidden': 'true', tabindex: '-1', title: 'Impresión' });
        document.body.appendChild(fr);
        const doc = fr.contentWindow.document; doc.open();
        doc.write('<!doctype html><html><head><meta charset="utf-8"><title>Etiquetas SpeedLocker</title><style>@page{size:57mm 32mm;margin:0}html,body{margin:0;background:#fff}'
            + '.p{width:57mm;height:32mm;overflow:hidden;page-break-after:always;break-after:page}svg{display:block}</style></head><body>'
            + hojas.map((s) => `<div class="p">${s}</div>`).join('') + '</body></html>');
        doc.close();
        fr.contentWindow.focus(); fr.contentWindow.print();
        setTimeout(() => fr.remove(), 2000);
        const sin = lista.filter((x) => !ok.includes(x));
        msg(sin.length ? 'warn' : 'info', 'Se abrió el diálogo de impresión del navegador (tamaño 57 x 32 mm, sin márgenes).' + (sin.length ? ` No se incluyeron por falta de vista previa: ${sin.slice(0, 5).join(', ')}${sin.length > 5 ? ` y ${sin.length - 5} más` : ''}.` : ''));
    }

    async function imprime() {
        if (ocupado || !sel.length || P.soloLectura()) return;
        const via = ui.via.value, lista = sel.slice(), c = copias();
        ui.copias.value = String(c);
        bloquea(true);
        try {
            if (via === 'compartida') await imprimeCompartida(lista, c);
            else if (via === 'connect') await imprimeConnect(lista, c);
            else await imprimeNavegador(lista, c);
        } catch (e) {
            msg('bad', (e && e.message) || 'No se pudo imprimir.');
        } finally {
            bloquea(false);
        }
    }

    async function estado() {
        const r = await api('/api/speedlocker/etiquetas/estado');
        const d = r.ok ? r.data : null;
        ui.estado.textContent = !d ? 'No se pudo consultar la DYMO compartida.'
            : d.disponible ? 'DYMO compartida en línea y lista.' : 'DYMO compartida no disponible ahora (puedes usar DYMO Connect o el navegador).';
        ui.estado.dataset.k = !d ? '' : d.disponible ? 'ok' : 'warn';
    }

    function aplicaRol() { ui.imp.hidden = ui.estado.hidden = P.soloLectura(); }

    P.registrar('etiquetas', {
        montar() {
            ui.q = h('input', { class: 'input', id: 'etQ', type: 'search', autocomplete: 'off', spellcheck: 'false', maxlength: '40', inputmode: 'text', placeholder: '24, 0024 o SL-0024' });
            ui.q.addEventListener('input', sugiere);
            ui.q.addEventListener('keydown', async (e) => {
                if (e.key !== 'Enter') return;
                e.preventDefault();
                const t = ui.q.value; ui.q.value = ''; ui.sug.hidden = true;
                await agregaTexto(t);
            });
            ui.sug = h('div', { class: 'et-sug', hidden: true });
            ui.bAgregar = h('button', { class: 'btn', type: 'button', onclick: async () => { const t = ui.q.value; ui.q.value = ''; ui.sug.hidden = true; await agregaTexto(t); ui.q.focus(); } }, icon('plus'), 'Agregar');
            ui.desde = h('input', { class: 'input', id: 'etDesde', type: 'number', min: '1', max: '9999', inputmode: 'numeric', placeholder: '1' });
            ui.hasta = h('input', { class: 'input', id: 'etHasta', type: 'number', min: '1', max: '9999', inputmode: 'numeric', placeholder: '50' });
            ui.bRango = h('button', { class: 'btn', type: 'button', onclick: agregaRango }, 'Agregar rango');
            ui.lote = h('select', { class: 'input', id: 'etLote' });
            ui.bLote = h('button', { class: 'btn', type: 'button', onclick: agregaLote }, icon('layers'), 'Agregar lote');
            ui.cuenta = h('p', { class: 'et-cuenta', role: 'status', 'aria-live': 'polite' });
            ui.vacio = h('p', { class: 'et-vacio' }, 'Escribe un número y pulsa Enter, agrega un rango o un lote completo, o escanea la placa. Cada etiqueta lleva «SpeedLocker», su número y un QR.');
            ui.grilla = h('div', { class: 'et-grilla' });
            ui.reint = h('button', { class: 'btn', type: 'button', hidden: true, onclick: reintentaVista }, icon('refresh'), 'Reintentar vista previa');
            ui.via = h('select', { class: 'input', id: 'etVia' },
                h('option', { value: 'compartida' }, 'DYMO compartida'),
                esMovil ? null : h('option', { value: 'connect' }, 'DYMO Connect (este equipo)'),
                h('option', { value: 'navegador' }, 'Navegador (diálogo del sistema)'));
            ui.copias = h('input', { class: 'input', id: 'etCop', type: 'number', min: '1', max: String(MAX_COP), value: '1', inputmode: 'numeric' });
            ui.estado = h('p', { class: 'et-estado', role: 'status' });
            ui.msg = h('p', { class: 'et-msg', role: 'status', 'aria-live': 'polite', hidden: true });
            ui.bImp = h('button', { class: 'btn btn-primary', type: 'button', onclick: imprime, disabled: true }, icon('printer'), 'Imprimir etiquetas');
            ui.bVaciar = h('button', { class: 'btn', type: 'button', disabled: true, onclick: () => { if (ocupado) return; sel.length = 0; sinVista.clear(); fallaRed = false; pintaSel(); msg('', ''); } }, 'Vaciar lista');
            ui.imp = h('div', { class: 'et-imp' },
                h('div', { class: 'field' }, h('label', { for: 'etVia' }, 'Imprimir en'), ui.via),
                h('div', { class: 'field et-f-cop' }, h('label', { for: 'etCop' }, 'Copias (1 a ' + MAX_COP + ')'), ui.copias),
                ui.bImp);
            $('etCuerpo').replaceChildren(h('div', { class: 'et-caja' },
                h('p', { class: 'x-intro' }, 'Etiqueta DYMO 30334 (57 x 32 mm): «SpeedLocker», el número de la placa y un QR que abre su ficha con el firmware que trae.'),
                h('div', { class: 'et-elige' },
                    h('div', { class: 'field et-f-q' }, h('label', { for: 'etQ' }, 'Número o código'), h('div', { class: 'et-fila' }, h('div', { class: 'et-q' }, ui.q, ui.sug), ui.bAgregar)),
                    h('div', { class: 'field' }, h('span', { class: 'et-lbl' }, 'Rango de números'),
                        h('div', { class: 'et-rango' },
                            h('div', { class: 'et-mini' }, h('label', { for: 'etDesde' }, 'Desde'), ui.desde),
                            h('div', { class: 'et-mini' }, h('label', { for: 'etHasta' }, 'Hasta'), ui.hasta),
                            ui.bRango)),
                    h('div', { class: 'field' }, h('label', { for: 'etLote' }, 'O un lote completo'), h('div', { class: 'et-lote' }, ui.lote, ui.bLote))),
                h('div', { class: 'et-barra' }, ui.cuenta, h('div', { class: 'et-acc' }, ui.reint, ui.bVaciar)),
                ui.imp, ui.estado, ui.msg,   // antes de la lista: con muchas etiquetas, los avisos quedarían fuera de la pantalla
                ui.vacio, ui.grilla));
            aplicaRol();
            P.yo.then(aplicaRol);
            render();
        },
        entrar() { aplicaRol(); cargaLotes(); estado(); },
        /** Lectura del celular vinculado (botón de escaneo): agrega el número a la lista. */
        escaneo(texto) { return agregaTexto(texto); },
        /** Desde otra vista: agregar un número o código. */
        recibirDato(dato) { if (dato) agregaTexto(dato); },
    });
})();
