/**
 * dymo.js - Etiqueta DYMO 30334 (57 × 32 mm, apaisada, 300 dpi, térmica B/N).
 * La vista previa es a escala real; la impresión NO usa el navegador: se envía el XML a DYMO Connect
 * (TQTDymo, js/dymo_connect.js) o se descarga el archivo .dymo para abrirlo con la app.
 *
 * Trama (texto exacto, 4 líneas, sin línea final; MAC en MAYÚSCULAS):
 *     TQT-R1-V30-0021 / 70:4B:CA:5B:9F:6E / TQT-R2-V30-0010 / 70:4B:CA:5B:9C:A2
 * Es el texto impreso y el contenido del QR. Si falta una MAC, su línea queda vacía (nunca se inventa).
 * API: GET /api/tarjetas · GET /api/dymo/label/{id}/xml · GET /api/dymo/label/{id}/archivo
 */
document.addEventListener('DOMContentLoaded', () => {
    'use strict';
    const T = window.TQT;
    const D = window.TQTDymo;
    const R = window.TQTDymoRemoto;   // v1.4.2: DYMO compartida (Raspberry)
    const REMOTA = R ? R.VALOR : null;
    const { h, api, toast } = T;
    const $ = (id) => document.getElementById(id);
    T.hydrateIcons();

    const MODULE_MM = 25.4 / 300 * 6;     // 6 puntos por módulo a 300 dpi (igual que el servidor)
    const QUIET = 2;
    const NS = 'http://www.w3.org/2000/svg';
    const state = { tarjetas: [], cur: null, zoom: 3, dymo: { estado: 'buscando', printers: [], preferred: null }, busy: false, remota: { disponible: false, agentes: [], en_cola: 0 } };
    const ESC = { tarjetas: new Map(), r3: [], token: null, id: null, moviles: 0, est: null, ultN: 0 };   // v1.3.45: lote escaneado
    let r3Modal = null;   // v1.4.149: ventana de R3 abierta (o null)

    // ------------------------------------------------------------------ trama y modo
    const pcbDe = (t, s) => t[s] || (t[`nombre_${s}`] ? { nombre: t[`nombre_${s}`], mac: t[`mac_${s}`], estado_pcb: t[`estado_pcb_${s}`] } : null);
    function lineas(t) {
        const r1 = pcbDe(t, 'r1'), r2 = pcbDe(t, 'r2');
        const mac = (p) => (p && p.mac ? String(p.mac).toUpperCase() : '');
        return [r1 ? r1.nombre : '', mac(r1), r2 ? r2.nombre : '', mac(r2)];
    }
    const trama = (t) => lineas(t).join('\n');
    function modo(t) {
        const r1 = pcbDe(t, 'r1'), r2 = pcbDe(t, 'r2');
        if (!r1 || !r2) return { k: 'NO', faltas: ['falta asignar R1 o R2'] };
        const faltas = [];
        if (!r1.mac) faltas.push('falta la MAC de R1');
        if (!r2.mac) faltas.push('falta la MAC de R2');
        return { k: faltas.length ? 'IDENTIFICACION' : 'FINAL', faltas };
    }

    // ------------------------------------------------------------------ vista previa (QR vectorial)
    function qrSvg(text) {
        const qr = window.qrcode(0, 'M'); qr.addData(text); qr.make();
        const n = qr.getModuleCount(), total = n + 2 * QUIET;
        let d = '';
        for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (qr.isDark(r, c)) d += `M${c + QUIET} ${r + QUIET}h1v1h-1z`;
        const svg = document.createElementNS(NS, 'svg');
        svg.setAttribute('viewBox', `0 0 ${total} ${total}`);
        svg.setAttribute('width', `${(total * MODULE_MM).toFixed(2)}mm`); svg.setAttribute('height', `${(total * MODULE_MM).toFixed(2)}mm`);
        svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', 'Código QR de la etiqueta');
        const bg = document.createElementNS(NS, 'rect'); bg.setAttribute('width', total); bg.setAttribute('height', total); bg.setAttribute('fill', '#fff');
        const p = document.createElementNS(NS, 'path'); p.setAttribute('d', d); p.setAttribute('fill', '#000');
        svg.append(bg, p);
        return svg;
    }
    function buildLabel(t, aprobada) {
        const [n1, m1, n2, m2] = lineas(t);
        return h('div', { class: 'dymo-label', role: 'img', 'aria-label': `Etiqueta de la tarjeta ${t.id_tarjeta_num}` },
            h('div', { class: 'dymo-qr' }, qrSvg(trama(t))),
            h('div', { class: 'dymo-trama' },
                h('div', { class: 'dymo-par' }, h('span', { class: 'dymo-l n' }, n1), h('span', { class: 'dymo-l m' }, m1)),
                h('div', { class: 'dymo-par' }, h('span', { class: 'dymo-l n' }, n2), h('span', { class: 'dymo-l m' }, m2)),
                aprobada ? h('div', { class: 'dymo-par' }, h('span', { class: 'dymo-l n' }, 'Aprobada')) : null));
    }
    function aplicarZoom() {
        const z = state.zoom; const host = $('zoomHost');
        host.style.transform = `scale(${z})`; host.style.width = '57mm'; host.style.height = '32mm';
        const wrap = $('unico'); wrap.style.width = `calc(57mm * ${z})`; wrap.style.height = `calc(32mm * ${z})`;
    }
    function medir() {
        const el = document.querySelector('#dymoLabelContainer .dymo-label'); const out = [];
        if (!el) { $('medidas').textContent = ''; return out; }
        el.querySelectorAll('.dymo-l').forEach((l) => { const pt = parseFloat(getComputedStyle(l).fontSize) * 72 / 96; if (pt < 7) out.push(`texto de ${pt.toFixed(1)} pt (mínimo 7 pt)`); });
        const cont = el.querySelector('.dymo-trama').getBoundingClientRect();
        el.querySelectorAll('.dymo-l').forEach((l) => { if (l.scrollWidth > l.clientWidth + 1 || l.getBoundingClientRect().right > cont.right + 1) out.push(`"${l.textContent}" no cabe en la zona segura`); });
        const q = el.querySelector('.dymo-qr svg'); $('medidas').textContent = `QR ${(q ? parseFloat(q.getAttribute('width')) : 0).toFixed(1)} mm · texto 9.5 pt`;
        return out;
    }

    // ------------------------------------------------------------------ conexión con DYMO Connect
    function setPill(k, txt) { $('pill').dataset.k = k; $('pillTxt').textContent = txt; }

    // v1.4.2: la opción «DYMO compartida» del selector manda la etiqueta a la Raspberry (cualquier PC o celular)
    const remota = () => Boolean(REMOTA) && $('selPrinter').value === REMOTA;
    function textoRemota() {
        const r = state.remota, a = r.agentes[0];
        return `DYMO compartida${a ? ' · ' + a.nombre : ''} (${r.disponible ? 'lista' : a && a.en_linea ? 'impresora no lista' : 'fuera de línea'})`;
    }
    function pillRemota() {
        const r = state.remota;
        setPill(r.disponible ? 'ok' : 'bad', r.disponible ? `DYMO compartida lista${r.en_cola ? ` · ${r.en_cola} en cola` : ''}` : 'DYMO compartida fuera de línea o sin impresora');
    }
    async function remotaEstado() {
        if (!R) return;
        state.remota = await R.estado();
        const op = [...$('selPrinter').options].find((o) => o.value === REMOTA);
        if (op) op.textContent = textoRemota();
        if (remota()) { pillRemota(); refrescarBotones(); }
    }
    setInterval(() => { if (!document.hidden && !state.busy) remotaEstado(); }, 15000);

    function ayuda() {
        const box = $('ayuda'); box.replaceChildren();
        if (remota()) return;
        const e = state.dymo.estado;
        if (e === 'listo') {
            const p = impresora();
            if (p && !p.isConnected) box.append(T.banner('warn', 'alert', h('b', null, `${p.name} aparece desconectada. `), 'Enciéndela, revisa el cable USB y pulsa Actualizar. Si tienes otra LabelWriter conectada, elígela en la lista.'));
            // v1.3.89: sin el consejo de abrir https://localhost:8443/dymo: esa dirección solo existe en el servidor, no en las laptops
            return;
        }
        if (e === 'buscando') return;
        if (e === 'movil') {
            box.append(T.banner('warn', 'info', h('b', null, 'Desde el celular no se imprime directo. '), 'Usa "Abrir en DYMO" para bajar el archivo, o entra a esta pantalla desde la PC que tiene la DYMO conectada.'));
            return;
        }
        // v1.3.91: sin texto largo; un botón instala DYMO Connect (winget) y mientras tanto «Imprimir» usa el cuadro de Chrome
        const msg = e === 'sin_impresoras' ? 'DYMO Connect no ve la impresora: conéctala por USB y pulsa Actualizar.'
            : state.dymo.redLocal === 'denied' ? 'Chrome bloqueó el acceso: candado junto a la dirección → Acceso a la red local → Permitir.'
                : e === 'sin_framework' ? 'No se cargó el módulo de DYMO: recarga con Ctrl+F5.'
                    : 'Esta PC no tiene DYMO Connect. Instálalo y pulsa Actualizar; mientras, «Imprimir» usa el cuadro de impresión de Chrome.';
        box.append(h('div', { class: 'row wrap', style: 'gap:8px;align-items:center' },
            h('span', { class: 'hint', style: 'flex:1 1 260px' }, msg),
            e === 'no_servicio' ? h('a', { class: 'btn btn-primary btn-sm', href: '/static/descargas/Instalar_DYMO_TQT.cmd', download: 'Instalar_DYMO_TQT.cmd' }, 'Instalar DYMO en esta PC') : null));
    }

    async function conectar(force) {
        setPill('', 'Buscando DYMO Connect…'); state.dymo = { estado: 'buscando', printers: [], preferred: null };
        const sel = $('selPrinter'); sel.disabled = true; refrescarBotones();
        const [d, rem] = await Promise.all([D.detect(force), R ? R.estado() : null]); state.dymo = d;
        if (rem) state.remota = rem;
        sel.replaceChildren();
        if (d.estado === 'listo') {
            d.printers.forEach((p) => sel.append(h('option', { value: p.name, selected: p.name === d.preferred ? '' : null }, `${p.name}${p.isConnected ? '' : ' (desconectada)'}`)));
            const saved = T.store.get('tqt.dymo.impresora'); if (saved && d.printers.some((p) => p.name === saved)) sel.value = saved;
            sel.disabled = false; pillListo();
        } else {
            sel.append(h('option', null, d.estado === 'movil' ? 'No disponible en celulares' : 'Sin impresora'));
            setPill(d.estado === 'movil' ? 'warn' : 'bad', { no_servicio: 'Sin DYMO Connect · se imprime con el navegador', sin_impresoras: 'Impresora no encontrada', sin_framework: 'Módulo DYMO no cargado', movil: 'Celular: solo descarga' }[d.estado] || 'Sin conexión');
        }
        if (REMOTA && state.remota.agentes.length) {
            sel.append(h('option', { value: REMOTA }, textoRemota()));
            sel.disabled = false;
            if (T.store.get('tqt.dymo.impresora') === REMOTA) sel.value = REMOTA;
            if (remota()) pillRemota();
        }
        ayuda(); refrescarBotones();
    }
    /** La impresora elegida en el selector (objeto del diagnóstico) o null. */
    const impresora = () => state.dymo.printers.find((p) => p.name === $('selPrinter').value) || null;
    function pillListo() {
        if (remota()) { pillRemota(); return; }
        const p = impresora(); const n = state.dymo.printers.length;
        if (p && !p.isConnected) setPill('warn', 'DYMO Connect detectado · impresora desconectada');
        else setPill('ok', `DYMO Connect detectado · ${n} impresora${n === 1 ? '' : 's'}`);
        ayuda();
    }
    $('selPrinter').addEventListener('change', () => {
        T.store.set('tqt.dymo.impresora', $('selPrinter').value);
        if (remota() || state.dymo.estado === 'listo') { pillListo(); ayuda(); refrescarBotones(); } else conectar(false);
    });
    $('btnRefresh').addEventListener('click', () => conectar(true));

    // ------------------------------------------------------------------ estado de botones y avisos
    function refrescarBotones() {
        const t = state.cur; const ok = Boolean(t) && modo(t).k !== 'NO';
        const dym = hayDymo();
        $('btnPrint').disabled = state.busy || !ok || !dym;
        $('btnPrintAprob').disabled = state.busy || !ok || !dym;
        $('btnOpen').disabled = state.busy || !t;
        $('btnPrintAll').disabled = state.busy || !dym || !state.tarjetas.some((x) => modo(x).k !== 'NO');
        $('btnDownAll').disabled = state.busy || !state.tarjetas.some((x) => modo(x).k !== 'NO');
        $('btnPrint').title = dym ? '' : remota() ? 'La DYMO compartida no está en línea' : 'Requiere DYMO Connect y una impresora conectada en esta PC';
        $('btnEscPrint').disabled = state.busy || !dym || !(ESC.tarjetas.size + ESC.r3.length);
        if (r3Modal) r3Modal.actualizar();   // v1.4.149: la ventana sigue el estado de la impresora
    }
    function hayDymo() {
        if (remota()) return state.remota.disponible;
        const pr = state.dymo.estado === 'listo' ? impresora() : null;
        return Boolean(pr && pr.isConnected) || navegador();   // v1.3.90: sin DYMO Connect se imprime con el navegador
    }
    function motivoSinDymo() {
        if (hayDymo()) return '';
        if (remota()) return 'La DYMO compartida no está en línea o no tiene impresora lista.';
        if (state.dymo.estado === 'buscando') return 'Buscando la impresora…';
        if (state.dymo.estado === 'movil') return 'Desde el celular solo se imprime con la DYMO compartida.';
        return 'La impresora elegida está desconectada: enciéndela y pulsa Actualizar, o elige otra.';
    }
    async function refresh() {
        const t = state.cur; const box = $('dymoLabelContainer'); box.replaceChildren();
        const aviso = $('aviso'); aviso.replaceChildren();
        refrescarBotones();
        if (!t) { box.append(T.empty('printer', 'No hay tarjetas', 'Empareja placas en Emparejar para poder etiquetarlas.')); return; }
        box.append(buildLabel(t)); aplicarZoom();
        const m = modo(t);
        if (m.k === 'NO') aviso.append(T.banner('bad', 'alert', h('b', null, 'No se puede etiquetar: '), m.faltas.join(', ')));
        else if (m.k === 'IDENTIFICACION') aviso.append(T.banner('warn', 'alert', h('b', null, 'Etiqueta de identificación. '), `Pendiente: ${m.faltas.join(', ')}. Se puede imprimir; la línea de una MAC que falte sale vacía.`));
        else aviso.append(T.banner('ok', 'check', h('b', null, 'Etiqueta final. '), 'R1 y R2 tienen MAC.'));
        const prob = medir();
        if (prob.length) aviso.append(T.banner('bad', 'alert', h('b', null, 'Revisa la etiqueta: '), prob.join('; ')));
    }

    // ------------------------------------------------------------------ servidor: XML y archivo .dymo
    async function xmlDe(t, tipo, aprobada) {
        let res;
        try { res = await fetch(`/api/dymo/label/${t.id}/xml?tipo=${tipo || 'label'}${aprobada ? '&aprobada=true' : ''}`, { cache: 'no-store' }); } catch (e) { throw new Error('Sin conexión con el servidor.'); }
        if (!res.ok && aprobada) { let d = ''; try { d = (await res.json()).detail || ''; } catch (e) { /* nada */ } throw new Error(d || `El servidor respondió ${res.status}.`); }
        if (!res.ok) throw new Error(res.status === 404 ? 'El servidor no tiene todavía el XML de la etiqueta (actualiza el servidor).' : `El servidor respondió ${res.status}.`);
        let txt = await res.text();
        if (txt.trim().startsWith('{')) { try { const j = JSON.parse(txt); txt = j.xml || j.dymo_xml || ''; } catch (e) { txt = ''; } }
        if (!D.esXmlEtiqueta(txt)) throw new Error('El servidor no devolvió un XML de etiqueta válido.');
        return txt;
    }
    /** Imprime una tarjeta. Prueba primero el XML de DYMO Label v8 (servicio DLS, el de las LabelWriter 450/4xx) y, si el
     *  servicio lo rechaza, el de DYMO Connect (.dymo). El framework solo devuelve "Error: 400", sin detalle, por eso se
     *  prueban ambos formatos en vez de adivinar cuál software tiene instalado la PC. */
    // Etiquetas ya impresas: se guardan en la base (tarjeta.etiqueta_firma). La firma incluye estado de MAC y pareja:
    // si la tarjeta cambia después de imprimir, vuelve a figurar pendiente.
    const firma = (t) => `${modo(t).k}|${t.nombre_r1 || ''}|${t.nombre_r2 || ''}`;
    const yaImpresa = (t) => !!t.etiqueta_firma && t.etiqueta_firma === firma(t);
    // v1.4.149: fila de las ventanas de selección; azul = ya impresa (igual en tarjetas y en R3)
    const estiloFila = (ya) => (ya ? 'border:1px solid var(--info,#4C8DFF);background:color-mix(in srgb, var(--info,#4C8DFF) 16%, transparent)' : 'border:1px solid var(--line);background:var(--surface-2,transparent)');
    /** Marca la tarjeta como impresa. Se espera la respuesta: el servidor devuelve la firma que guardó (calculada con el estado
     *  actual de la base) y se aplica a TODAS las copias locales (lista del lote, escaneo) para que la vista cambie al instante. */
    async function marcarImpresa(t) {
        const local = firma(t); let guardada = local;
        let r = await api('/api/dymo/impresas', { method: 'POST', body: { marcas: [{ id: t.id, firma: local }] } });
        if (!r.ok) r = await api('/api/dymo/impresas', { method: 'POST', body: { marcas: [{ id: t.id, firma: local }] } });   // un reintento
        if (r.ok && r.data && r.data.firmas && r.data.firmas[t.id]) guardada = r.data.firmas[t.id];
        else if (!r.ok) toast(`La etiqueta de la tarjeta ${t.id_tarjeta_num} salió, pero no se pudo registrar como impresa (${r.error || 'sin conexión'}).`, { kind: 'warn', ms: 6000 });
        t.etiqueta_firma = guardada;
        const g = state.tarjetas.find((x) => x.id === t.id); if (g && g !== t) g.etiqueta_firma = guardada;
        const e = ESC.tarjetas.get(t.id); if (e && e !== t) e.etiqueta_firma = guardada;
        const op = [...$('selTarjeta').options].find((o) => o.value === String(t.id));
        if (op) op.textContent = `#${t.id_tarjeta_num} · ${modo(t).k === 'FINAL' ? 'final' : 'identificación'} · impresa`;
    }
    // ------------------------------------------------------------------ v1.3.90: impresión con el navegador (sin DYMO Connect)
    // Si la PC no tiene DYMO Connect (o Chrome no deja hablar con él), las etiquetas se arman igual que la vista previa y se
    // imprimen con el cuadro de impresión de Chrome a 57 × 32 mm. Solo necesita el driver de la LabelWriter en Windows.
    const NAV = { nodos: [], alFinal: [], t: 0 };
    const navegador = () => !['listo', 'buscando', 'movil'].includes(state.dymo.estado);
    function encolar(nodo, c, despues) {
        for (let i = 0; i < c; i++) NAV.nodos.push(i ? nodo.cloneNode(true) : nodo);
        if (despues) NAV.alFinal.push(despues);
        clearTimeout(NAV.t); NAV.t = setTimeout(imprimirNavegador, 60);   // toda la tanda sale en un solo cuadro de impresión
    }
    function imprimirNavegador() {
        const nodos = NAV.nodos.splice(0), alFinal = NAV.alFinal.splice(0);
        if (!nodos.length) return;
        const fr = h('iframe', { title: 'Impresión de etiquetas', 'aria-hidden': 'true', style: 'position:fixed;right:0;bottom:0;width:0;height:0;border:0' });
        document.body.append(fr);
        const doc = fr.contentDocument;
        const estilos = [...document.querySelectorAll('style')].map((x) => x.textContent).join('\n');
        doc.open();
        doc.write(`<!doctype html><html><head><meta charset="utf-8"><title>Etiquetas TQT</title><style>${estilos}
@page { size: 57mm 32mm; margin: 0; }
html, body { margin: 0; padding: 0; background: #fff; }
.dymo-label { outline: none !important; box-shadow: none !important; border-radius: 0 !important; break-after: page; page-break-after: always; }
.dymo-label:last-child { break-after: auto; page-break-after: auto; }
.dymo-label::after { display: none !important; }
.r3m + .r3m::before { border-top: 0.5mm dashed #000 !important; }   /* v1.4.102: la línea horizontal entre mitades SÍ se imprime */
.cable-linea { border-left: 0.5mm dashed #000 !important; }
</style></head><body></body></html>`);
        doc.close();
        doc.body.append(...nodos.map((n) => doc.importNode(n, true)));
        const fin = () => { fr.remove(); alFinal.forEach((f) => { try { f(); } catch (e) { /* nada */ } }); };
        toast(`Se abrió el cuadro de impresión (${nodos.length} etiqueta${nodos.length === 1 ? '' : 's'}): elige la DYMO LabelWriter, papel 30334 (57 × 32 mm) y escala 100 %.`, { ms: 8000 });
        setTimeout(() => { try { fr.contentWindow.focus(); fr.contentWindow.print(); } finally { setTimeout(fin, 1000); } }, 150);
    }
    async function imprimirTarjeta(printer, t, c, aprobada) {
        if (printer === REMOTA) { await R.imprimir({ tipo: aprobada ? 'aprobada' : 'tarjeta', tarjeta_id: t.id, copias: c }); await marcarImpresa(t); return; }
        if (navegador()) { encolar(buildLabel(t, aprobada), c, () => marcarImpresa(t)); return; }
        let primero = null;
        for (const tipo of ['label', 'dymo']) {
            try { await D.print(printer, await xmlDe(t, tipo, aprobada), c); await marcarImpresa(t); return; }
            catch (e) { if (aprobada || /no respondi|no encuentra|Elige|cargó|Sin conexión/i.test(e.message)) throw e; if (!primero) primero = e; }
        }
        throw primero;
    }
    function bajar(url, nombre) {
        const a = h('a', { href: url, download: nombre || '', style: 'display:none' }); document.body.append(a); a.click(); setTimeout(() => a.remove(), 500);
    }
    const copias = () => Math.max(1, Math.min(99, parseInt($('inCopias').value || '1', 10) || 1));
    $('inCopias').addEventListener('input', (e) => { e.target.value = e.target.value.replace(/\D/g, ''); });

    function progreso(n, total, txt) {
        $('prog').hidden = false; $('progBar').style.width = `${total ? Math.round(n / total * 100) : 0}%`; $('progTxt').textContent = txt;
    }
    function ocultarProg(ms) { setTimeout(() => { $('prog').hidden = true; }, ms); }

    // ------------------------------------------------------------------ acciones
    $('btnPrint').addEventListener('click', async () => {
        const t = state.cur; if (!t) return;
        state.busy = true; refrescarBotones(); progreso(0, 1, 'Preparando etiqueta…');
        try {
            progreso(0.5, 1, `Enviando a ${remota() ? 'la DYMO compartida' : $('selPrinter').value}…`);
            await imprimirTarjeta($('selPrinter').value, t, copias());
            progreso(1, 1, `Etiqueta de la tarjeta ${t.id_tarjeta_num} enviada a la impresora.`); toast('Enviada a la DYMO', { kind: 'ok' }); ocultarProg(2500);
        } catch (e) {
            progreso(0, 1, ''); $('prog').hidden = true;
            $('aviso').prepend(T.banner('bad', 'alert', h('b', null, 'No se pudo imprimir. '), e.message));
            if (/DYMO Connect|servicio|respond/i.test(e.message)) conectar(true);
        } finally { state.busy = false; refrescarBotones(); }
    });

    $('btnPrintAprob').addEventListener('click', async () => {
        const t = state.cur; if (!t) return;
        state.busy = true; refrescarBotones(); progreso(0, 1, 'Preparando etiqueta…');
        try {
            progreso(0.5, 1, `Enviando a ${remota() ? 'la DYMO compartida' : $('selPrinter').value}…`);
            await imprimirTarjeta($('selPrinter').value, t, copias(), true);
            progreso(1, 1, `Etiqueta APROBADA de la tarjeta ${t.id_tarjeta_num} enviada a la impresora.`); toast('Etiqueta «Aprobada» enviada a la DYMO', { kind: 'ok' }); ocultarProg(2500);
        } catch (e) {
            progreso(0, 1, ''); $('prog').hidden = true;
            $('aviso').prepend(T.banner('bad', 'alert', h('b', null, 'No se pudo imprimir como aprobada. '), e.message));
            if (/DYMO Connect|servicio|respond/i.test(e.message)) conectar(true);
        } finally { state.busy = false; refrescarBotones(); }
    });

    $('btnOpen').addEventListener('click', () => {
        const t = state.cur; if (!t) return;
        bajar(`/api/dymo/label/${t.id}/archivo?tipo=label`, `Etiqueta_TQT_${t.id_tarjeta_num}.label`);
        toast('Archivo .label descargado. Ábrelo con DYMO Label (o DYMO Connect).', { ms: 4000 });
    });

    function lista() {
        const solo = $('selLoteModo').value === 'final';
        return state.tarjetas.filter((t) => (solo ? modo(t).k === 'FINAL' : modo(t).k !== 'NO'));
    }

    /** Imprime las tarjetas indicadas, una por una, con barra de progreso y resumen de fallos. */
    async function imprimirSeleccion(list) {
        state.busy = true; refrescarBotones(); const printer = $('selPrinter').value; const c = copias(); let hechas = 0; const fallos = [];
        for (const t of list) {
            progreso(hechas, list.length, `Imprimiendo ${hechas + 1} de ${list.length}: tarjeta ${t.id_tarjeta_num}…`);
            try { await imprimirTarjeta(printer, t, c); hechas++; }
            catch (e) { fallos.push(`${t.id_tarjeta_num}: ${e.message}`); if (/no respondió|DYMO Connect|servicio|compartida/i.test(e.message)) break; }
        }
        progreso(hechas, list.length, `${hechas} de ${list.length} etiquetas enviadas.`);
        if (fallos.length) $('aviso').prepend(T.banner('bad', 'alert', h('b', null, `${fallos.length} sin imprimir. `), fallos.slice(0, 4).join(' · ')));
        else toast(`${hechas} etiqueta${hechas === 1 ? '' : 's'} enviada${hechas === 1 ? '' : 's'} a la DYMO`, { kind: 'ok' });
        ocultarProg(4000); state.busy = false; refrescarBotones();
    }

    /** Ventana para elegir qué tarjetas imprimir: una casilla por tarjeta (las de etiqueta final vienen marcadas). */
    $('btnPrintAll').addEventListener('click', () => {
        const todas = state.tarjetas.filter((t) => modo(t).k !== 'NO').slice().sort((a, b) => (parseInt(a.id_tarjeta_num, 10) || 0) - (parseInt(b.id_tarjeta_num, 10) || 0));
        if (!todas.length) { toast('No hay tarjetas con R1 y R2', { kind: 'bad' }); return; }
        const soloFinal = $('selLoteModo').value === 'final';
        const marcadas = new Set(todas.filter((t) => !soloFinal || modo(t).k === 'FINAL').map((t) => t.id));
        const cajas = new Map();   // id -> checkbox
        const cuenta = h('b', { 'aria-live': 'polite' });
        const filtro = h('input', { class: 'input mono', type: 'search', inputmode: 'numeric', placeholder: 'Buscar pareja (ej. 21)', 'aria-label': 'Buscar pareja', autocomplete: 'off', maxlength: '4' });
        const lista = h('div', { role: 'group', 'aria-label': 'Tarjetas a imprimir', style: 'display:flex;flex-direction:column;gap:6px;max-height:min(52vh,420px);overflow:auto;padding:2px' });

        const visibles = () => { const f = filtro.value.replace(/\D/g, '').replace(/^0+/, ''); return todas.filter((t) => !f || String(t.id_tarjeta_num).replace(/^0+/, '').includes(f)); };
        const actualizarCuenta = () => {
            const n = [...marcadas].length, ya = todas.filter(yaImpresa).length;
            cuenta.textContent = `${n} de ${todas.length} seleccionada${n === 1 ? '' : 's'}` + (ya ? ` · ${ya} ya impresa${ya === 1 ? '' : 's'}` : '');
            if (btnImp) btnImp.disabled = !n;
        };
        let btnImp = null;
        function pintarLista() {
            lista.replaceChildren(); cajas.clear();
            const v = visibles();
            if (!v.length) { lista.append(h('p', { class: 'muted' }, 'Ninguna tarjeta coincide.')); return; }
            v.forEach((t) => {
                const m = modo(t);
                const cb = h('input', { type: 'checkbox', checked: marcadas.has(t.id) ? '' : null, style: 'width:22px;height:22px;flex:none;accent-color:var(--accent,#D9A441)',
                    onchange: (e) => { if (e.target.checked) marcadas.add(t.id); else marcadas.delete(t.id); actualizarCuenta(); } });
                cajas.set(t.id, cb);
                const ya = yaImpresa(t);
                const estilo = estiloFila(ya);
                lista.append(h('label', { title: ya ? 'Ya impresa' : '', style: `display:flex;align-items:center;gap:12px;padding:10px 12px;border-radius:8px;cursor:pointer;${estilo}` },
                    cb, h('b', { class: 'mono', style: 'min-width:54px' }, `#${t.id_tarjeta_num}`),
                    h('span', { class: 'mono muted grow', style: 'font-size:12px' }, `${t.nombre_r1 || ''} · ${t.nombre_r2 || ''}`),
                    ya ? T.badge('Impresa', 'info') : null,
                    T.badge(m.k === 'FINAL' ? 'Con MAC' : 'Sin MAC', m.k === 'FINAL' ? 'ok' : 'warn')));
            });
        }
        const marcarVisibles = (on) => { visibles().forEach((t) => { if (on) marcadas.add(t.id); else marcadas.delete(t.id); const cb = cajas.get(t.id); if (cb) cb.checked = on; }); actualizarCuenta(); };
        filtro.addEventListener('input', pintarLista);

        const cuerpo = h('div', { class: 'stack', style: 'display:flex;flex-direction:column;gap:12px' },
            h('p', { class: 'muted' }, `Marca las tarjetas que quieres imprimir (${copias()} copia${copias() === 1 ? '' : 's'} de cada una).`),
            h('div', { class: 'row wrap', style: 'display:flex;gap:8px;align-items:center;flex-wrap:wrap' }, filtro,
                h('button', { class: 'btn btn-sm', type: 'button', onclick: () => marcarVisibles(true) }, 'Marcar todas'),
                h('button', { class: 'btn btn-sm', type: 'button', onclick: () => marcarVisibles(false) }, 'Quitar todas'),
                h('button', { class: 'btn btn-sm', type: 'button', onclick: () => { todas.forEach((t) => { if (modo(t).k === 'FINAL') marcadas.add(t.id); else marcadas.delete(t.id); }); pintarLista(); actualizarCuenta(); } }, 'Solo con MAC')),
            cuenta, lista);
        pintarLista();
        const hoja = T.sheet({
            title: 'Imprimir lote en DYMO', body: cuerpo,
            actions: [
                { label: 'Cancelar', onClick: () => true },
                { label: 'Imprimir seleccionadas', kind: 'primary', icon: 'layers', onClick: () => {
                    const elegidas = todas.filter((t) => marcadas.has(t.id));
                    if (!elegidas.length) return false;
                    imprimirSeleccion(elegidas);   // sigue con la barra de progreso de la página
                    return true;
                } },
            ],
        });
        btnImp = hoja.el.querySelector('.actions .btn-primary');
        actualizarCuenta();
    });

    $('btnDownAll').addEventListener('click', async () => {
        const list = lista(); if (!list.length) { toast('No hay etiquetas para descargar', { kind: 'bad' }); return; }
        const ids = list.map((t) => t.id).join(',');
        // Un solo ZIP con un .dymo por tarjeta (el navegador no pide permiso para "varias descargas").
        if (list.length > 1) { bajar(`/api/dymo/lote/archivo?tipo=label&ids=${ids}`, 'Etiquetas_TQT_lote.zip'); toast(`ZIP con ${list.length} etiquetas descargado. Ábrelas con DYMO Label o DYMO Connect.`, { ms: 4000 }); return; }
        state.busy = true; refrescarBotones();
        for (let i = 0; i < list.length; i++) { progreso(i, list.length, `Descargando ${i + 1} de ${list.length}…`); bajar(`/api/dymo/label/${list[i].id}/archivo?tipo=label`, `Etiqueta_TQT_${list[i].id_tarjeta_num}.label`); await new Promise((r) => setTimeout(r, 450)); }
        progreso(list.length, list.length, `${list.length} archivos descargados. Si el navegador pidió permiso para varias descargas, acéptalo.`); ocultarProg(5000);
        state.busy = false; refrescarBotones();
    });

    // ------------------------------------------------------------------ carga
    async function load() {
        const p = new URLSearchParams(location.search);
        const [st, rl] = await Promise.all([api('/api/status'), api('/api/lotes')]);
        const vista = rl.ok ? T.loteVista(rl.data) : null;   // v1.4.42: el lote elegido en la consola, no siempre el activo
        const lote = vista?.todos ? '' : p.get('lote_id') || (vista ? vista.id : '') || (st.ok && st.data && st.data.active_lote ? st.data.active_lote.id : '');
        const r = await api(`/api/tarjetas?limit=500${lote ? `&lote_id=${encodeURIComponent(lote)}` : ''}`);
        if (!r.ok) { $('aviso').append(T.banner('bad', 'alert', 'No se pudieron cargar las tarjetas: ', r.error)); return; }
        state.tarjetas = (r.data && r.data.items) || [];
        state.tarjetas.forEach((t) => cr3Recibir(t, false));
        state.tarjetas.sort((a, b) => (parseInt(a.id_tarjeta_num, 10) || 0) - (parseInt(b.id_tarjeta_num, 10) || 0));
        state.cur = state.tarjetas.find((t) => String(t.id) === p.get('tarjeta_id')) || state.tarjetas.find((t) => modo(t).k !== 'NO') || state.tarjetas[0] || null;
        llenarTarjetas();
        refresh();
    }
    /** Rellena el menú de tarjetas (de menor a mayor) con las que coinciden con el filtro tecleado. */
    function llenarTarjetas() {
        const sel = $('selTarjeta'); const f = ($('inFiltro').value || '').replace(/\D/g, '');
        const lista = state.tarjetas.filter((t) => !f || String(t.id_tarjeta_num).replace(/^0+/, '').includes(f.replace(/^0+/, '') || '0'));
        sel.replaceChildren();
        lista.forEach((t) => { const k = modo(t).k; sel.append(h('option', { value: String(t.id) }, `#${t.id_tarjeta_num} · ${T.loteEtiqueta(t)} · ${k === 'FINAL' ? 'final' : k === 'NO' ? 'incompleta' : 'identificación'}${yaImpresa(t) ? ' · impresa' : ''}`)); });
        $('filtroInfo').textContent = f ? `${lista.length} de ${state.tarjetas.length}` : '';
        if (!lista.length) { sel.append(h('option', { value: '' }, 'Sin coincidencias')); return; }
        const actual = lista.find((t) => state.cur && t.id === state.cur.id) || lista[0];
        sel.value = String(actual.id);
        if (!state.cur || state.cur.id !== actual.id) { state.cur = actual; if (state.listo) refresh(); }
    }
    $('inFiltro').addEventListener('input', llenarTarjetas);
    $('inFiltro').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); $('selTarjeta').focus(); } });
    $('selTarjeta').addEventListener('change', () => { state.cur = state.tarjetas.find((t) => String(t.id) === $('selTarjeta').value) || null; refresh(); });
    $('selZoom').addEventListener('change', () => { state.zoom = +$('selZoom').value; aplicarZoom(); });

    // En pantallas estrechas 3x (171 mm) no cabe: se empieza a 2x/1x según el ancho útil para ver la etiqueta entera.
    const ancho = Math.min(window.innerWidth, 1100) - 72;
    const zFit = Math.max(1, Math.min(3, Math.floor(ancho / (57 * 96 / 25.4))));
    state.zoom = zFit; $('selZoom').value = String(zFit);
    // ------------------------------------------------------------------ etiquetas R3 (v1.4.89): UNA R3 arriba + «R3 nnnn» dos veces abajo
    // La R3 es muy pequeña: la mitad de arriba lleva el QR y el nombre de la R3; la de abajo «R3» + número girado, repetido a izquierda y derecha.
    // Origen: las R3 de las tarjetas de un lote (como el lote de R1/R2) o un rango de series.
    const soloDig = (e) => { e.target.value = e.target.value.replace(/\D/g, ''); };
    const r3Serie = (v) => { const n = parseInt(v, 10); return Number.isFinite(n) && n >= 0 && n <= 9999 ? n : null; };
    const r3st = { lote: [], cargando: false, error: '', aprob: new Set(), marcas: new Map() };   // v1.4.94: aprob = nombres de R3 aprobadas (celular) · v1.4.149: marcas = impresas
    const r3Aprob = (nombre) => r3st.aprob.has(nombre);
    const esLote = () => $('r3Origen').value === 'lote';
    function r3Nombres() {
        const ver = ($('r3Ver').value || '').replace(/\D/g, '') || '30';
        if (esLote()) return { ver, lista: r3st.lote.map((x) => ({ nombre: x.nombre, aprobada: r3Aprob(x.nombre) })), error: r3st.error || (r3st.cargando ? 'Cargando las R3 del lote…' : (!r3st.lote.length && $('r3Lote').value ? 'No hay R3 en las tarjetas del lote ni R3 sueltas.' : '')) };
        const d = r3Serie($('r3Desde').value); if (d === null) return { ver, lista: [] };
        const hRaw = $('r3Hasta').value.trim(); const hh = hRaw ? r3Serie(hRaw) : d;
        if (hh === null || hh < d) return { ver, lista: [], error: '"Serie hasta" debe ser mayor o igual que "desde".' };
        if (hh - d >= 1000) return { ver, lista: [], error: 'Máximo 1000 R3 (1000 etiquetas) por tanda.' };
        const lista = []; for (let n = d; n <= hh; n++) { const nombre = `TQT-R3-V${ver}-${String(n).padStart(4, '0')}`; lista.push({ nombre, aprobada: r3Aprob(nombre) }); }
        return { ver, lista };
    }
    function mitad(nombre, aprobada) {
        const svg = qrSvg(nombre);
        const total = +svg.getAttribute('viewBox').split(' ')[2];
        let ppm = 6; while (ppm > 3 && total * ppm / 11.811 > 13) ppm--;   // igual que calcular_diseno_r3 del servidor (tira de 16 mm)
        const mm = (total * ppm / 11.811).toFixed(2) + 'mm'; svg.setAttribute('width', mm); svg.setAttribute('height', mm);
        return h('div', { class: 'r3m' }, h('div', { class: 'dymo-qr' }, svg), aprobada ? h('span', { class: 'dymo-l n', style: 'display:flex;flex-direction:column;line-height:1.15' }, nombre, h('span', { class: 'r3-aprobada' }, 'Aprobada')) : h('span', { class: 'dymo-l n' }, nombre));
    }
    // v1.4.92: abajo «R3» + 4 dígitos GIRADO, pegado a la izquierda y repetido pegado a la derecha, con línea punteada al centro
    const numR3 = (nombre) => h('div', { class: 'cable-num r3-cable-num' }, h('span', { class: 'cable-tqt' }, 'R3'), h('span', null, nombre.slice(-4)));
    const mitadCable = (nombre) => h('div', { class: 'r3m r3cable' }, numR3(nombre), h('i', { class: 'cable-linea', 'aria-hidden': 'true' }), numR3(nombre));
    const nodoR3 = (it, aprobada) => h('div', { class: 'dymo-label r3doble' }, mitad(it.nombre, aprobada), mitadCable(it.nombre));
    function r3Vista() {
        document.querySelectorAll('.r3-serie').forEach((e) => { e.hidden = esLote(); });
        document.querySelectorAll('.r3-lote').forEach((e) => { e.hidden = !esLote(); });
        const { ver, lista, error } = r3Nombres();
        const it = lista.length ? lista[0] : { nombre: `TQT-R3-V${ver}-0000` };
        $('r3Ejemplo').textContent = it.nombre;
        const nodo = nodoR3(it); nodo.setAttribute('role', 'img'); nodo.setAttribute('aria-label', `Etiqueta R3: ${it.nombre}`);
        $('r3Label').replaceChildren(nodo);
        $('r3ZoomHost').style.transform = `scale(${state.zoom})`;
        const lbl = $('r3Label').firstChild; $('r3ZoomHost').style.width = `${lbl.offsetWidth * state.zoom}px`; $('r3ZoomHost').style.height = `${lbl.offsetHeight * state.zoom}px`;
        const n = lista.length;
        $('r3Info').textContent = error || (n ? `${n} R3 → ${n} etiqueta${n === 1 ? '' : 's'} (${lista[0].nombre} … ${lista[n - 1].nombre})` : 'Vista previa · 57 × 32 mm: R3 arriba, R3 repetido abajo');
        $('btnR3Print').disabled = $('btnR3Open').disabled = !lista.length || state.busy;
        // v1.4.94: «Imprimir como aprobada»: solo si la(s) R3 elegida(s) están aprobadas (se aprueban escaneándolas en el celular)
        const nAp = lista.filter((x) => x.aprobada).length;
        const pa = $('btnR3PrintAprob');
        pa.disabled = state.busy || !nAp || (!esLote() && nAp !== lista.length);
        pa.title = !lista.length ? 'Elige una R3' : (!nAp ? 'La R3 no está aprobada; apruébala escaneándola en el celular' : (!esLote() && nAp !== lista.length ? `${lista.length - nAp} R3 del rango no están aprobadas; apruébalas en el celular` : 'Imprime la etiqueta con la leyenda «Aprobada»'));
        $('btnR3Print').lastChild.textContent = esLote() ? ' Imprimir lote R3 en DYMO…' : ' Imprimir R3 en DYMO';
    }
    async function cargarLotesR3() {
        const [rl, st] = await Promise.all([api('/api/lotes'), api('/api/status')]);
        const sel = $('r3Lote');
        if (!rl.ok) { sel.replaceChildren(h('option', { value: '' }, 'No se pudieron cargar los lotes')); return; }
        const lotes = T.ordenarLotes ? T.ordenarLotes(rl.data || []) : (rl.data || []);
        const vista = T.loteVista(lotes);
        const activo = vista ? vista.id : (st.ok && st.data && st.data.active_lote ? st.data.active_lote.id : null);
        sel.replaceChildren(h('option', {value:'0', selected: vista?.todos ? '' : null}, 'Todos los lotes'),
            ...lotes.map((l) => h('option', { value: String(l.id), selected: l.id === activo ? '' : null }, T.loteNombre(l) + (l.activo ? ' (activo)' : ''))));
        if (!lotes.length) sel.replaceChildren(h('option', { value: '' }, 'Todavía no hay lotes'));
        r3st.loteId = sel.value;
        await cargarR3Lote();
    }
    async function cargarR3Lote() {
        const id = $('r3Lote').value; r3st.lote = []; r3st.error = '';
        if (!id) {
            const rq = await api('/api/pcb?tipo=R3&limit=5000', { timeout: 20000 });
            if (rq.ok && rq.data && rq.data.items) r3st.aprob = new Set(rq.data.items.filter((p) => p.aprobada).map((p) => p.nombre));
            r3Vista(); return;
        }
        r3st.cargando = true; r3Vista();
        // v1.3.44: las R3 de las tarjetas del lote y TODAS las R3 sueltas (registradas pero sin emparejar)
        const [r, rp] = await Promise.all([api(`/api/tarjetas?lote_id=${encodeURIComponent(id)}&limit=500`), api('/api/pcb?tipo=R3&limit=5000', { timeout: 20000 })]);
        if (id !== $('r3Lote').value) return;
        r3st.cargando = false;
        if (rp.ok && rp.data && rp.data.items) r3st.aprob = new Set(rp.data.items.filter((p) => p.aprobada).map((p) => p.nombre));
        if (!r.ok) r3st.error = r.error || 'No se pudieron cargar las tarjetas del lote.';
        else {
            const vistos = new Set();
            r3st.lote = (r.data.items || []).map((t) => ({ nombre: (t.r3 && t.r3.nombre) || t.nombre_r3, num: t.id_tarjeta_num, prog: !!(t.r3 && t.r3.firmware) }))
                .filter((x) => /^TQT-R3-V\d{1,3}-\d{4}$/.test(x.nombre || '') && !vistos.has(x.nombre) && vistos.add(x.nombre))
                .sort((a, b) => a.nombre.localeCompare(b.nombre, 'es', { numeric: true }));
            const sueltas = (rp.ok && rp.data && rp.data.items ? rp.data.items : [])
                .filter((p) => p.tipo === 'R3' && !p.tarjeta_id && !['BAJA', 'FALLA'].includes(p.estado_ciclo) && !vistos.has(p.nombre) && vistos.add(p.nombre))
                .map((p) => ({ nombre: p.nombre, num: null, suelta: true, prog: !!p.firmware }))
                .sort((a, b) => a.nombre.localeCompare(b.nombre, 'es', { numeric: true }));
            r3st.lote = r3st.lote.concat(sueltas);
        }
        r3Vista();
    }
    $('r3Origen').addEventListener('change', r3Vista);
    $('r3Lote').addEventListener('change', () => {
        if (state.busy) { $('r3Lote').value=r3st.loteId; toast('Termina la impresión antes de cambiar de lote.',{kind:'warn'}); return; }
        T.guardarLoteVista($('r3Lote').value);
        const url=new URL(location.href); url.searchParams.delete('lote_id'); url.searchParams.delete('tarjeta_id');
        location.href=url.href; // clears card, cable and scanned-label selections together
    });
    ['r3Ver', 'r3Desde', 'r3Hasta', 'r3Copias'].forEach((id) => $(id).addEventListener('input', (e) => { soloDig(e); r3Vista(); }));
    $('selZoom').addEventListener('change', r3Vista);
    const qsR3 = (it) => `nombre=${encodeURIComponent(it.nombre)}`;
    // v1.4.149: registro de R3 impresas. las marcas no se filtran por lote.
    async function apiR3(path, body) {
        const ctrl = new AbortController(); const timer = setTimeout(() => ctrl.abort(), 20000);
        try {
            const res = await fetch(path, { method: body ? 'POST' : 'GET', cache: 'no-store', signal: ctrl.signal,
                headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
            const data = await res.json().catch(() => null);
            const error = res.ok ? '' : res.status === 401 ? 'La sesión venció; vuelve a iniciar sesión.' : (data && typeof data.detail === 'string' && data.detail) || `El servidor respondió ${res.status}.`;
            return { ok: res.ok, status: res.status, data, error };
        } catch (e) { return { ok: false, status: 0, data: null, error: 'Sin conexión con el servidor.' }; }
        finally { clearTimeout(timer); }
    }
    function aplicarMarcas(marcas) {
        Object.entries(marcas).forEach(([nombre, m]) => r3st.marcas.set(nombre, m));
        if (r3Modal) r3Modal.marcar(marcas);
    }
    async function pedirMarcas() {
        const r = await apiR3('/api/dymo/r3/impresas');
        if (r.ok && !(r.data && r.data.marcas)) return { ok: false, error: 'El servidor no devolvió las marcas de impresión.' };
        if (r.ok) r3st.marcas = new Map(Object.entries(r.data.marcas).filter(([, m]) => m.impresa));
        return r;
    }
    async function pedirAprob() {
        const r = await api('/api/pcb?tipo=R3&limit=5000', { timeout: 20000 });
        if (!r.ok || !(r.data && r.data.items)) return { ok: false, error: r.status === 401 ? 'La sesión venció; vuelve a iniciar sesión.' : r.error || 'El servidor no devolvió las R3.' };
        r3st.aprob = new Set(r.data.items.filter((p) => p.aprobada).map((p) => p.nombre));
        return r;
    }
    const pendMarcas = {};   // las R3 que salen juntas (un solo cuadro del navegador) van en una sola petición
    function marcarR3(nombre, aprobada) {
        if (!/^TQT-R3-/.test(nombre)) return Promise.resolve();   // las R1/R2 sueltas no se registran
        const k = aprobada ? 'aprobada' : 'normal';
        if (!pendMarcas[k]) {
            const nombres = [];
            pendMarcas[k] = { nombres, fin: Promise.resolve().then(() => { delete pendMarcas[k]; return enviarMarcas(nombres, Boolean(aprobada)); }) };
        }
        pendMarcas[k].nombres.push(nombre);
        return pendMarcas[k].fin;
    }
    async function enviarMarcas(nombres, aprobada) {
        for (let i = 0; i < nombres.length; i += 500) {
            const body = { nombres: nombres.slice(i, i + 500), aprobada };
            let r = await apiR3('/api/dymo/r3/impresas', body);
            if (!r.ok) r = await apiR3('/api/dymo/r3/impresas', body);   // un reintento
            if (r.ok) { if (r.data && r.data.marcas) aplicarMarcas(r.data.marcas); continue; }
            $('aviso').prepend(T.banner('warn', 'alert', h('b', null, 'La etiqueta salió, pero no se pudo registrar como impresa. '), `${body.nombres.slice(0, 6).join(', ')}${body.nombres.length > 6 ? '…' : ''} (${r.error})`));
            toast('No se pudo registrar la impresión de la R3; revisa el aviso de la página.', { kind: 'warn', ms: 6000 });
        }
    }
    // v1.4.149: el navegador no dice si se canceló el cuadro de impresión: se pregunta una vez por tanda antes de registrar
    let porConfirmar = null;
    function confirmarR3(nombre, aprobada) {
        if (!/^TQT-R3-/.test(nombre)) return;
        if (porConfirmar) { porConfirmar.push([nombre, aprobada]); return; }
        porConfirmar = [[nombre, aprobada]];
        Promise.resolve().then(() => {
            const tanda = porConfirmar; porConfirmar = null; const n = tanda.length;
            T.sheet({
                title: n === 1 ? '¿Salió la etiqueta R3?' : `¿Salieron las ${n} etiquetas R3?`,
                body: h('p', { class: 'muted', style: 'margin:0' }, 'Si cancelaste el cuadro de impresión, elige «No»: seguirán como pendientes.'),
                actions: [
                    { label: 'No, dejar pendientes', onClick: () => true },
                    { label: 'Sí, marcar como impresas', kind: 'primary', icon: 'check', onClick: () => { tanda.forEach(([x, a]) => marcarR3(x, a)); return true; } },
                ],
            });
        });
    }
    async function xmlR3(it, tipo, aprobada) {
        let res;
        try { res = await fetch(`/api/dymo/r3/xml?${qsR3(it)}&tipo=${tipo}${aprobada ? '&aprobada=true' : ''}`, { cache: 'no-store' }); } catch (e) { throw new Error('Sin conexión con el servidor.'); }
        if (res.status === 401) throw new Error('La sesión venció; vuelve a iniciar sesión.');
        if (res.status === 403) throw new Error('La R3 no está aprobada; apruébala escaneándola en el celular.');
        if (!res.ok) throw new Error(`El servidor respondió ${res.status}.`);
        const txt = await res.text();
        if (!D.esXmlEtiqueta(txt)) throw new Error('El servidor no devolvió un XML de etiqueta válido.');
        return txt;
    }
    async function imprimirR3(printer, it, c, aprobada) {
        if (printer === REMOTA) { await R.imprimir({ tipo: aprobada ? 'r3_aprobada' : 'r3', nombres: [it.nombre], copias: c }); await marcarR3(it.nombre, aprobada); return; }
        if (navegador()) { encolar(nodoR3(it, aprobada), c, () => confirmarR3(it.nombre, aprobada)); return; }
        let primero = null;
        for (const tipo of ['label', 'dymo']) {
            try { await D.print(printer, await xmlR3(it, tipo, aprobada), c); await marcarR3(it.nombre, aprobada); return; }
            catch (e) { if (/no respondi|no encuentra|Elige|cargó|Sin conexión/i.test(e.message)) throw e; if (!primero) primero = e; }
        }
        throw primero;
    }
    async function imprimirParesR3(lista, aprobada) {
        if (state.busy) return;   // v1.4.149: nunca dos tandas a la vez (cada etiqueta cuesta)
        const etiquetas = lista; const tq = lista.every((x) => /-R3-/.test(x.nombre)) ? 'R3' : 'individual';
        const printer = $('selPrinter').value; const c = Math.max(1, Math.min(99, parseInt($('r3Copias').value || '1', 10) || 1));
        state.busy = true; refrescarBotones(); r3Vista(); let hechas = 0; const fallos = [];
        const porNavegador = printer !== REMOTA && navegador();
        let vigentes = null, sinRevisar = '';
        if (aprobada && porNavegador) {   // v1.4.149: con el navegador no hay 403 del servidor: se vuelve a consultar antes de imprimir
            progreso(0, etiquetas.length, 'Comprobando que sigan aprobadas…');
            const r = await pedirAprob();
            if (r.ok) vigentes = r3st.aprob; else sinRevisar = r.error;
        }
        for (const it of etiquetas) {
            progreso(hechas, etiquetas.length, `Imprimiendo ${hechas + 1} de ${etiquetas.length}: ${it.nombre}…`);
            if (sinRevisar) { fallos.push(`${it.nombre}: no se pudo comprobar la aprobación (${sinRevisar})`); continue; }
            if (vigentes && !vigentes.has(it.nombre)) { fallos.push(`${it.nombre}: ya no está aprobada`); continue; }
            try { await imprimirR3(printer, it, c, aprobada); hechas++; }
            catch (e) { fallos.push(`${it.nombre}: ${e.message}`); if (/no respondió|DYMO Connect|servicio|compartida|sesión venció/i.test(e.message)) break; }
        }
        if (porNavegador) await new Promise((r) => setTimeout(r, 800));   // v1.4.149: un doble clic no abre un segundo cuadro
        progreso(hechas, etiquetas.length, `${hechas} de ${etiquetas.length} etiquetas ${tq} enviadas.`);
        const faltan = etiquetas.length - hechas;   // v1.4.149: también las que ya no se intentaron porque la tanda se detuvo
        if (faltan) {
            const texto = `${faltan} etiqueta${faltan === 1 ? '' : 's'} ${tq} sin imprimir`;
            $('aviso').prepend(T.banner('bad', 'alert', h('b', null, `${texto}. `), fallos.slice(0, 4).join(' · ') + (faltan > fallos.length ? ` · La tanda se detuvo: ${faltan - fallos.length} más sin enviar.` : '')));
            toast(`${texto}: ${fallos[0]}`, { kind: 'bad', ms: 9000 });   // el aviso queda arriba de la página y puede no verse
        } else toast(`${hechas} etiqueta${hechas === 1 ? '' : 's'} ${tq} enviada${hechas === 1 ? '' : 's'} a la DYMO.${tq === 'R3' ? '' : ' Las etiquetas R1/R2 sueltas no quedan registradas como impresas.'}`, { kind: 'ok', ms: 5000 });
        ocultarProg(4000); state.busy = false; refrescarBotones(); r3Vista();
    }
    // v1.4.149: piezas de la ventana de lote de R3
    const sinCeros = (v) => String(v || '').replace(/^0+/, '');
    const coincideR3 = (nombre, num, texto) => { const f = sinCeros(texto.replace(/\D/g, '')); return !f || sinCeros(nombre.slice(-4)).includes(f) || sinCeros(num).includes(f); };
    const listaR3 = () => h('div', { role: 'group', 'aria-label': 'R3 a imprimir', style: 'display:flex;flex-direction:column;gap:6px;max-height:min(52vh,420px);overflow-y:auto;overflow-x:hidden;padding:2px' });
    const fechaHora = (v) => { const m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}:\d{2})/.exec(v || ''); return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}` : ''; };
    function insigniaImpresa(m) { const f = fechaHora(m && m.impresa_en); return m ? T.badge(f ? `Impresa ${f}` : 'Impresa', 'info') : null; }
    function detalleImpresa(m) {
        if (!m) return '';
        const n = m.veces || 1;
        return `Impresa ${n} ${n === 1 ? 'vez' : 'veces'}; la última por ${m.impresa_por || 'usuario desconocido'}${m.impresa_en ? ` el ${fechaHora(m.impresa_en)}` : ''}${m.impresa_aprobada ? ', con la leyenda «Aprobada»' : ', sin la leyenda «Aprobada»'}`;
    }
    /** Fila con casilla. {nombre, num, suelta, marca, marcada, extra, alCambiar} -> {fila, cb} */
    function filaR3(o) {
        const cb = h('input', { type: 'checkbox', checked: o.marcada ? '' : null, style: 'width:22px;height:22px;flex:none;accent-color:var(--accent,#D9A441)', onchange: (e) => o.alCambiar(e.target.checked) });
        const fila = h('label', { title: detalleImpresa(o.marca), style: `display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;min-height:44px;flex:none;padding:10px 12px;border-radius:8px;cursor:pointer;${estiloFila(Boolean(o.marca))}` },
            cb, o.num ? h('b', { class: 'mono', style: 'min-width:54px' }, `#${o.num}`) : o.suelta ? T.badge('Suelta', 'info') : h('b', { class: 'mono', style: 'min-width:54px' }, '—'),
            h('span', { class: 'mono grow', style: 'flex:1 1 170px;min-width:0;overflow-wrap:anywhere' }, o.nombre),
            insigniaImpresa(o.marca), o.extra || null);
        return { fila, cb };
    }

    // Lote: hoja con TODAS las R3 del lote para marcar cuáles imprimir (igual que "Imprimir lote en DYMO…" de R1/R2)
    // v1.4.149: al abrir pide marcas y aprobaciones frescas; azul = ya impresa; vienen marcadas las aprobadas sin imprimir.
    function hojaLoteR3(aprobada) {
        if (r3Modal) return;
        if (!r3st.lote.length) { toast('No hay R3 en el lote ni sueltas', { kind: 'bad' }); return; }
        let todas = [], estado = 'cargando', vista = 'todas', errorMarcas = '', errorAprob = '', btnImp = null, cerrada = false;
        const marcadas = new Set(), cajas = new Map();
        const cuenta = h('b', { id: 'r3Cuenta', role: 'status', 'aria-live': 'polite' });
        const motivo = h('p', { id: 'r3Motivo', class: 'hint', role: 'status', style: 'margin:0' });
        const avisoCarga = h('div', { id: 'r3ErrorCarga' });
        const filtro = h('input', { id: 'r3Buscar', class: 'input mono', type: 'search', inputmode: 'numeric', placeholder: 'Buscar (ej. 21)', 'aria-label': 'Buscar R3 o tarjeta', autocomplete: 'off', maxlength: '4' });
        const lista = listaR3();
        const esAprobada = (x) => r3Aprob(x.nombre), esImpresa = (x) => r3st.marcas.has(x.nombre);
        const pendienteAprobada = (x) => esAprobada(x) && !esImpresa(x);
        const VISTAS = { todas: () => true, aprobadas: esAprobada, pendientes: pendienteAprobada, impresas: esImpresa };
        const sinDatos = (k) => (k !== 'todas' && errorAprob && k !== 'impresas') || (errorMarcas && (k === 'pendientes' || k === 'impresas'));
        const botonesVista = [['todas', 'Todas'], ['aprobadas', 'Aprobadas'], ['pendientes', 'Aprobadas pendientes'], ['impresas', 'Ya impresas']].map(([k, texto]) =>
            h('button', { type: 'button', 'aria-pressed': String(k === vista), style: 'min-height:44px;padding:4px 8px;white-space:normal', dataset: { vista: k, texto }, onclick: () => { vista = k; pintarLista(); } }, texto));
        const visibles = () => todas.filter((x) => VISTAS[vista](x) && coincideR3(x.nombre, x.num, filtro.value));
        function actualizarCuenta() {
            const listo = estado === 'lista';
            const n = marcadas.size, ocultas = n - visibles().filter((x) => marcadas.has(x.nombre)).length, ya = todas.filter(esImpresa).length;
            const texto = !listo ? '' : `${n} de ${todas.length} seleccionada${n === 1 ? '' : 's'}` + (errorMarcas ? ' · ya impresas: sin datos' : ` · ${ya} ya impresa${ya === 1 ? '' : 's'}`)
                + (ocultas ? ` · ojo: ${ocultas} seleccionada${ocultas === 1 ? '' : 's'} no se ve${ocultas === 1 ? '' : 'n'} con este filtro y también se imprime${ocultas === 1 ? '' : 'n'}` : '');
            if (cuenta.textContent !== texto) cuenta.textContent = texto;
            const porque = state.busy ? 'Hay una impresión en curso; espera a que termine.' : motivoSinDymo();
            if (motivo.textContent !== porque) motivo.textContent = porque;
            botonesVista.forEach((b) => {
                const k = b.dataset.vista;
                b.textContent = !listo ? b.dataset.texto : `${b.dataset.texto} (${sinDatos(k) ? '?' : todas.filter(VISTAS[k]).length})`;
                b.disabled = !listo || Boolean(sinDatos(k)); b.setAttribute('aria-pressed', String(k === vista));
            });
            rapidos.forEach((b) => { b.disabled = !listo || (b.dataset.pendientes === '1' && Boolean(errorMarcas || errorAprob)); });
            if (btnImp) btnImp.disabled = state.busy || !hayDymo() || !listo || !n;
        }
        function pintarLista() {
            const scroll = lista.scrollTop;
            lista.replaceChildren(); cajas.clear();
            const v = visibles();
            if (estado === 'cargando') lista.append(h('p', { class: 'muted', role: 'status' }, 'Cargando las R3…'));
            else if (!todas.length) lista.append(h('p', { class: 'muted' }, errorAprob ? 'No se pudo comprobar cuáles están aprobadas.' : 'Ninguna R3 del lote está aprobada; apruébalas escaneándolas en el celular.'));
            else if (!v.length) lista.append(h('p', { class: 'muted' }, 'Ninguna R3 coincide con el filtro y la búsqueda.'));
            else v.forEach((x) => {
                const { fila, cb } = filaR3({ nombre: x.nombre, num: x.num, suelta: x.suelta, marca: r3st.marcas.get(x.nombre), marcada: marcadas.has(x.nombre),
                    extra: [esAprobada(x) ? T.badge('Aprobada', 'ok') : null, T.badge(x.prog ? 'Programada' : 'Sin programar', x.prog ? 'ok' : 'warn')],
                    alCambiar: (on) => { if (on) marcadas.add(x.nombre); else marcadas.delete(x.nombre); actualizarCuenta(); } });
                cajas.set(x.nombre, cb);
                lista.append(fila);
            });
            lista.scrollTop = scroll;
            actualizarCuenta();
        }
        const marcarVisibles = (on) => { visibles().forEach((x) => { if (on) marcadas.add(x.nombre); else marcadas.delete(x.nombre); const cb = cajas.get(x.nombre); if (cb) cb.checked = on; }); actualizarCuenta(); };
        const soloLas = (fn) => { marcadas.clear(); todas.filter(fn).forEach((x) => marcadas.add(x.nombre)); pintarLista(); };
        const boton = (texto, onclick, extra) => h('button', Object.assign({ class: 'btn btn-sm', type: 'button', onclick }, extra), texto);
        const rapidos = [
            boton('Solo aprobadas sin imprimir', () => soloLas(pendienteAprobada), { dataset: { pendientes: '1' } }),
            boton('Marcar todas', () => marcarVisibles(true)),
            boton('Quitar todas', () => marcarVisibles(false)),
            boton('Solo programadas', () => soloLas((x) => x.prog)),
            boton('Solo de tarjetas', () => soloLas((x) => !x.suelta)),
            boton('Solo sueltas', () => soloLas((x) => x.suelta)),
        ];
        filtro.addEventListener('input', pintarLista);
        async function cargar() {
            estado = 'cargando'; todas = []; marcadas.clear(); avisoCarga.replaceChildren(); pintarLista();
            const [rm, ra] = await Promise.all([pedirMarcas(), pedirAprob()]);
            if (cerrada) return;
            if (!rm.ok) r3st.marcas = new Map();   // sin datos frescos no se muestran insignias viejas
            errorMarcas = rm.ok ? '' : rm.error; errorAprob = ra.ok ? '' : ra.error;
            estado = 'lista'; vista = 'todas';
            todas = r3st.lote.filter((x) => !aprobada || esAprobada(x));   // v1.4.94: con «aprobada» solo las R3 aprobadas
            if (errorMarcas || errorAprob) {
                const sesion = /sesión/i.test(errorMarcas + errorAprob);
                avisoCarga.append(T.banner('bad', 'alert', h('b', null, errorMarcas ? 'No se pudo saber cuáles ya se imprimieron. ' : 'No se pudo comprobar cuáles están aprobadas. '),
                    `${errorMarcas || errorAprob} No se marcó ninguna.`), boton(sesion ? 'Iniciar sesión' : 'Reintentar', () => (sesion ? location.reload() : cargar())));
            } else todas.filter(pendienteAprobada).forEach((x) => marcadas.add(x.nombre));
            pintarLista();
        }
        const c = Math.max(1, Math.min(99, parseInt($('r3Copias').value || '1', 10) || 1));
        const nomLote = $('r3Lote').selectedOptions[0] ? $('r3Lote').selectedOptions[0].textContent : '';
        const cuerpo = h('div', { class: 'stack', style: 'display:flex;flex-direction:column;gap:12px;min-width:0' },
            h('p', { class: 'muted', style: 'margin:0' }, `Lote ${nomLote}. Aparecen las R3 de sus tarjetas y las R3 sueltas (sin emparejar). Vienen marcadas las aprobadas sin imprimir; en azul, las ya impresas (${c} copia${c === 1 ? '' : 's'} de cada etiqueta).`),
            avisoCarga,
            h('div', { class: 'seg', role: 'group', 'aria-label': 'Filtrar la lista', style: 'grid-auto-flow:row;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));flex:none' }, ...botonesVista),
            filtro,
            h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap' }, ...rapidos),
            cuenta, lista, motivo);
        r3Modal = {
            actualizar: actualizarCuenta,
            marcar(marcas) { Object.keys(marcas).forEach((nombre) => marcadas.delete(nombre)); if (estado === 'lista') pintarLista(); },
        };
        const hoja = T.sheet({
            title: aprobada ? 'Imprimir lote de R3 como aprobadas' : 'Imprimir lote de R3 en DYMO', body: cuerpo, focus: false,
            onClose: () => { cerrada = true; r3Modal = null; },
            actions: [
                { label: 'Cancelar', onClick: () => true },
                { label: 'Imprimir seleccionadas', kind: 'primary', icon: 'layers', onClick: () => {
                    const elegidas = todas.filter((x) => marcadas.has(x.nombre)).map((x) => ({ nombre: x.nombre }));
                    if (!elegidas.length || state.busy || !hayDymo()) { actualizarCuenta(); return false; }
                    imprimirParesR3(elegidas, aprobada);   // pone state.busy antes de cerrar: un doble clic no repite
                    return true;
                } },
            ],
        });
        btnImp = hoja.el.querySelector('.actions .btn-primary');
        btnImp.setAttribute('aria-describedby', 'r3Motivo');
        btnImp.parentElement.style.cssText = 'position:sticky;bottom:-20px;z-index:1;margin-bottom:-20px;padding:10px 0 20px;background:var(--surface)';   // siempre a la vista
        const cancelar = hoja.el.querySelector('.actions .btn');
        cancelar.focus();
        cargar().then(() => { if (!cerrada && document.activeElement === cancelar) botonesVista[0].focus(); });
    }
    $('btnR3Print').addEventListener('click', () => {
        if (esLote()) { hojaLoteR3(); return; }
        const { lista } = r3Nombres(); if (lista.length) imprimirParesR3(lista);
    });
    $('btnR3PrintAprob').addEventListener('click', () => {
        if (esLote()) { hojaLoteR3(true); return; }
        const { lista } = r3Nombres();
        if (!lista.length || lista.some((x) => !x.aprobada)) { toast('La R3 no está aprobada; apruébala escaneándola en el celular', { kind: 'warn' }); return; }
        imprimirParesR3(lista, true);
    });
    $('btnR3Open').addEventListener('click', () => {
        const { lista } = r3Nombres(); if (!lista.length) return;
        const etiquetas = lista;
        etiquetas.slice(0, 20).forEach((it, i) => setTimeout(() => bajar(`/api/dymo/r3/archivo?${qsR3(it)}&tipo=label`, `TQT_R3_${it.nombre.slice(-4)}.label`), i * 300));
        toast(etiquetas.length > 20 ? 'Se descargaron las primeras 20. Para más, imprime directo en DYMO.' : 'Archivo .label descargado. Ábrelo con DYMO Label (o DYMO Connect).', { ms: 4000 });
    });
    r3Vista();
    cargarLotesR3();

    // ------------------------------------------------------------------ etiquetas de cable (v1.3.83): una por número
    const cableDoble = () => $('cableBarra').getAttribute('aria-pressed') === 'true';   // v1.3.92: «0000/0000» (R1/R2)
    function cableNumeros() {
        const d = $('cableDesde').value.trim(), hs = $('cableHasta').value.trim() || d;
        if (!d) return { lista: [], error: '' };
        if (cableDoble()) {
            const r2 = $('cableR2').value.trim();
            if (!/^\d{1,4}$/.test(d) || !/^\d{1,4}$/.test(r2)) return { lista: [], error: r2 ? 'Escribe números de 1 a 4 dígitos.' : 'Escribe también el número de la R2.' };
            return { lista: [`${d.padStart(4, '0')}/${r2.padStart(4, '0')}`], error: '' };
        }
        if (!/^\d{1,4}$/.test(d) || !/^\d{1,4}$/.test(hs)) return { lista: [], error: 'Escribe números de 1 a 4 dígitos.' };
        const a = +d, b = +hs;
        if (b < a) return { lista: [], error: '«Hasta» debe ser mayor o igual que «Desde».' };
        if (b - a >= 500) return { lista: [], error: 'Máximo 500 etiquetas por tanda.' };
        const lista = []; for (let n = a; n <= b; n++) lista.push(String(n).padStart(4, '0'));
        return { lista, error: '' };
    }
    const nodoCable = (num) => h('div', { class: 'dymo-label cable', role: 'img', 'aria-label': `Etiqueta de cable: ${num}` },
        h('div', { class: num.includes('/') ? 'cable-num doble' : 'cable-num' }, h('span', { class: 'cable-tqt' }, 'TQT'), h('span', null, num)), h('div', { class: 'cable-vacia', 'aria-hidden': 'true' }), h('i', { class: 'cable-linea', 'aria-hidden': 'true' }));
    function cableVista() {
        const { lista, error } = cableNumeros(); const num = lista[0] || (cableDoble() ? '0000/0000' : '0000');
        $('cableLabel').replaceChildren(nodoCable(num));
        $('cableZoomHost').style.transform = `scale(${state.zoom})`;
        const lbl = $('cableLabel').firstChild; $('cableZoomHost').style.width = `${lbl.offsetWidth * state.zoom}px`; $('cableZoomHost').style.height = `${lbl.offsetHeight * state.zoom}px`;
        $('cableInfo').textContent = error || (lista.length ? `${lista.length} etiqueta${lista.length === 1 ? '' : 's'} (${lista[0]}${lista.length > 1 ? ' … ' + lista[lista.length - 1] : ''})` : 'Vista previa · 57 × 32 mm, número en la mitad izquierda');
        $('btnCablePrint').disabled = $('btnCableOpen').disabled = !lista.length || state.busy;
    }
    async function xmlCable(num, tipo, r3) {
        let res;
        try { res = await fetch(`/api/dymo/cable/xml?numero=${encodeURIComponent(num)}&tipo=${tipo}${r3 ? `&r3=${encodeURIComponent(r3)}` : ''}`, { cache: 'no-store' }); } catch (e) { throw new Error('Sin conexión con el servidor.'); }
        if (!res.ok) throw new Error(`El servidor respondió ${res.status}.`);
        const txt = await res.text();
        if (!D.esXmlEtiqueta(txt)) throw new Error('El servidor no devolvió un XML de etiqueta válido.');
        return txt;
    }
    async function imprimirCable(printer, num, c, r3) {
        if (printer === REMOTA) { await R.imprimir(r3 ? { tipo: 'cable', numero: num, r3, copias: c } : { tipo: 'cable', numero: num, copias: c }); return; }
        if (navegador()) { encolar(r3 ? nodoCableR3(num, r3) : nodoCable(num), c); return; }
        let primero = null;
        for (const tipo of ['label', 'dymo']) {
            try { await D.print(printer, await xmlCable(num, tipo, r3), c); return; }
            catch (e) { if (/no respondi|no encuentra|Elige|cargó|Sin conexión/i.test(e.message)) throw e; if (!primero) primero = e; }
        }
        throw primero;
    }
    $('btnCablePrint').addEventListener('click', async () => {
        const { lista } = cableNumeros(); if (!lista.length) return;
        const printer = $('selPrinter').value; const c = Math.max(1, Math.min(99, parseInt($('cableCopias').value || '1', 10) || 1));
        state.busy = true; refrescarBotones(); cableVista(); let hechas = 0; const fallos = [];
        for (const num of lista) {
            progreso(hechas, lista.length, `Imprimiendo ${hechas + 1} de ${lista.length}: cable ${num}…`);
            try { await imprimirCable(printer, num, c); hechas++; }
            catch (e) { fallos.push(`${num}: ${e.message}`); if (/no respondió|DYMO Connect|servicio|compartida/i.test(e.message)) break; }
        }
        progreso(hechas, lista.length, `${hechas} de ${lista.length} etiquetas de cable enviadas.`);
        if (fallos.length) $('aviso').prepend(T.banner('bad', 'alert', h('b', null, `${fallos.length} etiqueta${fallos.length === 1 ? '' : 's'} de cable sin imprimir. `), fallos.slice(0, 4).join(' · ')));
        else toast(`${hechas} etiqueta${hechas === 1 ? '' : 's'} de cable enviada${hechas === 1 ? '' : 's'} a la DYMO.`, { kind: 'ok', ms: 4000 });
        ocultarProg(4000); state.busy = false; refrescarBotones(); cableVista();
    });
    $('btnCableOpen').addEventListener('click', () => {
        const { lista } = cableNumeros();
        lista.slice(0, 20).forEach((num, i) => setTimeout(() => bajar(`/api/dymo/cable/archivo?numero=${encodeURIComponent(num)}&tipo=label`, `TQT_cable_${num.replace('/', '-')}.label`), i * 250));
    });
    ['cableDesde', 'cableHasta', 'cableR2'].forEach((id) => $(id).addEventListener('input', cableVista));
    $('cableBarra').addEventListener('click', () => {
        const on = !cableDoble(); $('cableBarra').setAttribute('aria-pressed', String(on)); $('cableBarra').classList.toggle('btn-primary', on);
        $('cableR2Box').hidden = !on; $('cableHastaBox').hidden = on; $('cableDesdeLbl').textContent = on ? 'Número R1' : 'Número desde';
        cableVista(); if (on) $('cableR2').focus();
    });
    $('selZoom').addEventListener('change', cableVista);
    cableVista();

    // ------------------------------------------------------------------ v1.4.5: «Cable R3» (TQT: 0000 arriba, R3: 0000 abajo)
    // Al emparejar una R3 con su R1/R2 (evento WS), la tarjeta y su R3 se cargan solas en esta zona.
    const CR3 = new Map();   // id -> tarjeta con R3 (lote cargado + las que llegan por WebSocket)
    const num4 = (v) => String(v || '').padStart(4, '0');
    const r3De = (t) => { const m = String((t && ((t.r3 && t.r3.nombre) || t.nombre_r3)) || '').match(/(\d{4})$/); return m ? m[1] : ''; };
    const nodoCableR3 = (tqt, r3) => h('div', { class: 'dymo-label cable', role: 'img', 'aria-label': `Etiqueta de cable R3: TQT ${tqt}, R3 ${r3}` },
        h('div', { class: 'cable-num doble' }, h('span', null, `TQT: ${tqt}`), h('span', null, `R3: ${r3}`)), h('div', { class: 'cable-vacia', 'aria-hidden': 'true' }), h('i', { class: 'cable-linea', 'aria-hidden': 'true' }));
    function cr3Datos() {
        const a = $('cr3Tqt').value.trim(), b = $('cr3R3').value.trim();
        if (!a && !b) return { ok: false, error: '' };
        if (!/^\d{1,4}$/.test(a) || !/^\d{1,4}$/.test(b)) return { ok: false, error: !b ? 'Esa tarjeta no tiene R3 emparejada: escribe el número de la R3.' : 'Escribe números de 1 a 4 dígitos.' };
        return { ok: true, tqt: num4(a), r3: num4(b) };
    }
    function cr3Vista() {
        const d = cr3Datos();
        $('cr3Label').replaceChildren(nodoCableR3(d.ok ? d.tqt : '0000', d.ok ? d.r3 : '0000'));
        $('cr3ZoomHost').style.transform = `scale(${state.zoom})`;
        const lbl = $('cr3Label').firstChild; $('cr3ZoomHost').style.width = `${lbl.offsetWidth * state.zoom}px`; $('cr3ZoomHost').style.height = `${lbl.offsetHeight * state.zoom}px`;
        $('cr3Info').textContent = d.error || (d.ok ? `Etiqueta: TQT ${d.tqt} · R3 ${d.r3}` : 'Vista previa · 57 × 32 mm. Elige una tarjeta o empareja una R3.');
        $('btnCr3Print').disabled = $('btnCr3Open').disabled = !d.ok || state.busy;
    }
    function cr3Lista() {
        const sel = $('cr3Sel'), actual = sel.value;
        const items = [...CR3.values()].sort((a, b) => (parseInt(b.id_tarjeta_num, 10) || 0) - (parseInt(a.id_tarjeta_num, 10) || 0));
        sel.replaceChildren(h('option', { value: '' }, items.length ? `— ${items.length} tarjeta${items.length === 1 ? '' : 's'} con R3 —` : 'Ninguna tarjeta con R3 en el lote'),
            ...items.map((t) => h('option', { value: String(t.id) }, `TQT ${num4(t.id_tarjeta_num)} · R3 ${r3De(t)}`)));
        sel.value = CR3.has(+actual) ? actual : '';
    }
    function cr3Cargar(t) {
        $('cr3Tqt').value = num4(t.id_tarjeta_num); $('cr3R3').value = r3De(t);
        $('cr3Sel').value = CR3.has(t.id) ? String(t.id) : ''; cr3Vista();
    }
    function cr3Recibir(t, avisar) {
        if (!t || !t.id) return;
        const antes = CR3.get(t.id);
        if (!r3De(t)) { if (antes) { CR3.delete(t.id); cr3Lista(); } return; }
        CR3.set(t.id, t); cr3Lista();
        if (avisar && (!antes || r3De(antes) !== r3De(t))) {   // R3 recién emparejada: se carga sola
            cr3Cargar(t); toast(`Cable R3 listo: TQT ${num4(t.id_tarjeta_num)} · R3 ${r3De(t)}`, { kind: 'ok', ms: 4000 });
        }
    }
    $('cr3Sel').addEventListener('change', () => { const t = CR3.get(+$('cr3Sel').value); if (t) cr3Cargar(t); else cr3Vista(); });
    $('cr3Tqt').addEventListener('input', () => {   // al escribir la tarjeta, la R3 emparejada se llena sola
        const n = parseInt($('cr3Tqt').value, 10); const t = [...CR3.values()].find((x) => parseInt(x.id_tarjeta_num, 10) === n);
        if (t) { $('cr3R3').value = r3De(t); $('cr3Sel').value = String(t.id); } else $('cr3Sel').value = '';
        cr3Vista();
    });
    $('cr3R3').addEventListener('input', cr3Vista);
    $('selZoom').addEventListener('change', cr3Vista);
    $('btnCr3Print').addEventListener('click', async () => {
        const d = cr3Datos(); if (!d.ok) return;
        const c = Math.max(1, Math.min(99, parseInt($('cr3Copias').value || '1', 10) || 1));
        state.busy = true; refrescarBotones(); cr3Vista();
        try { await imprimirCable($('selPrinter').value, d.tqt, c, d.r3); toast(`Etiqueta de cable R3 (TQT ${d.tqt} · R3 ${d.r3}) enviada a la DYMO.`, { kind: 'ok', ms: 4000 }); }
        catch (e) { $('aviso').prepend(T.banner('bad', 'alert', h('b', null, 'Etiqueta de cable R3 sin imprimir. '), e.message || String(e))); }
        state.busy = false; refrescarBotones(); cr3Vista();
    });
    $('btnCr3Open').addEventListener('click', () => {
        const d = cr3Datos(); if (!d.ok) return;
        bajar(`/api/dymo/cable/archivo?numero=${d.tqt}&r3=${d.r3}&tipo=label`, `TQT_cable_${d.tqt}_R3_${d.r3}.label`);
    });
    cr3Lista(); cr3Vista();

    // ------------------------------------------------------------------ v1.3.45: escanear un lote pequeño para imprimir
    // R1/R2 → la etiqueta de su tarjeta (R1 + R2); R3 → etiqueta R3 doble, de dos en dos (si queda una sola, la otra mitad va vacía).
    // El celular se vincula como en la consola (misma vinculación guardada en la pestaña) o se usa un lector USB en el campo.
    const ESC_KEY = 'tqt.escaner.sesion';
    const primera = (c) => String(c || '').split(/\r?\n/).map((x) => x.trim()).filter(Boolean)[0] || '';
    function escGuardar() { try { if (ESC.token) sessionStorage.setItem(ESC_KEY, JSON.stringify({ token: ESC.token, id: ESC.id })); else sessionStorage.removeItem(ESC_KEY); } catch (e) { /* nada */ } }
    function escOlvidar() { ESC.token = null; ESC.id = null; ESC.moviles = 0; escGuardar(); escBoton(); }
    function escBoton() {
        const on = Boolean(ESC.token && ESC.moviles);
        $('btnEscVinc').dataset.on = on ? '1' : '';
        $('escVincTxt').textContent = on ? 'Celular vinculado' : 'Botón de escaneo (celular)';
        if (ESC.est) ESC.est.textContent = on ? 'Celular vinculado: lo que escanees se agrega a la lista.' : 'Esperando al celular…';
    }
    function escAvisar() {
        if (ESC.token) api(`/api/escaner/${ESC.token}/seccion`, { method: 'POST', body: { seccion: 'dymo', titulo: 'Etiquetas DYMO' } }).then((r) => { if (!r.ok && r.status === 404) escOlvidar(); });
    }
    async function escRestaurar() {
        let g = null; try { g = JSON.parse(sessionStorage.getItem(ESC_KEY) || 'null'); } catch (e) { g = null; }
        if (!g || !g.token) return;
        const r = await api(`/api/escaner/${g.token}`);
        if (r.ok && r.data) { ESC.token = g.token; ESC.id = r.data.id; ESC.moviles = r.data.moviles || 0; ESC.ultN = r.data.n || 0; escBoton(); escAvisar(); } else escOlvidar();
    }
    async function escVincular() {
        if (!window.qrcode) { toast('No se pudo cargar el generador de QR. Recarga la página.', { kind: 'bad' }); return; }
        if (!ESC.token) {
            const r = await api('/api/escaner/sesion', { method: 'POST', body: { seccion: 'dymo', titulo: 'Etiquetas DYMO' } });
            if (!r.ok) { toast(r.error || 'No se pudo crear la vinculación', { kind: 'bad' }); return; }
            ESC.token = r.data.token; ESC.id = r.data.id; ESC.moviles = 0; ESC.ultN = 0; escGuardar();
        }
        const url = `${location.origin}/escaner?s=${encodeURIComponent(ESC.token)}`;
        const q = window.qrcode(0, 'M'); q.addData(url); q.make();
        const qr = h('div', { style: 'background:#fff;padding:10px;border-radius:8px;width:220px;max-width:100%', role: 'img', 'aria-label': 'Código QR para vincular el celular' });
        qr.innerHTML = q.createSvgTag({ cellSize: 6, margin: 2, scalable: true });
        ESC.est = h('p', { role: 'status', 'aria-live': 'polite', style: 'font-weight:600;margin:0' });
        const partes = [qr, h('p', { class: 'hint', style: 'margin:0' }, 'Escanea este QR con el celular (o en la app: Más opciones › Escáner para la consola). Después escanea las placas o etiquetas que quieres imprimir.')];
        if (/^(localhost|127\.|\[::1\])/i.test(location.hostname)) partes.push(T.banner('warn', 'alert', 'Abriste la página como "localhost": el celular no llega a esa dirección. Ábrela con la IP de esta PC y vuelve a generar el QR.'));
        partes.push(ESC.est);
        escBoton();
        T.sheet({
            title: 'Botón de escaneo · vincular celular', focus: false, body: h('div', { class: 'stack', style: 'align-items:center;gap:12px' }, ...partes),
            onClose: () => { ESC.est = null; },
            actions: [
                { label: 'Desvincular', kind: 'ghost', onClick: async () => { const tk = ESC.token; escOlvidar(); if (tk) await api(`/api/escaner/${tk}`, { method: 'DELETE' }); toast('Celular desvinculado', { kind: 'ok' }); return true; } },
                { label: 'Listo', kind: 'primary', onClick: () => true },
            ],
        });
    }
    async function escAgregar(codigo) {
        const txt = primera(codigo); if (!txt) return null;
        const r = await api(`/api/consulta?codigo=${encodeURIComponent(String(codigo).trim())}`);
        if (!r.ok) return { ok: false, texto: r.network ? 'Sin conexión con el servidor.' : (r.error || `"${txt}" no se encontró`) };
        const d = r.data || {}; const p = d.pcb; const t = d.tarjeta;
        if (p && p.tipo === 'R3') {
            if (ESC.r3.includes(p.nombre)) return { ok: true, texto: `${p.nombre} ya estaba en la lista` };
            ESC.r3.push(p.nombre); escPintar();
            return { ok: true, texto: `${p.nombre} agregada (etiqueta R3)` };
        }
        // v1.3.53: R1/R2 sin tarjeta con R1 + R2 se imprimen sueltas, en la misma tira doble que las R3
        const suelta = () => {
            if (ESC.r3.includes(p.nombre)) return { ok: true, texto: `${p.nombre} ya estaba en la lista` };
            ESC.r3.push(p.nombre); escPintar();
            return { ok: true, texto: `${p.nombre} agregada (etiqueta individual ${p.tipo})` };
        };
        if (!t) return p && /^R[12]$/.test(p.tipo) ? suelta() : { ok: false, texto: `"${txt}" no es una placa ni una tarjeta.` };
        // La ficha de /api/consulta es la más reciente: se vuelca sobre la copia del lote (MAC nuevas, firma guardada) para que
        // la firma de impresión y la marca "Impresa" de la lista usen los mismos datos.
        const prev = state.tarjetas.find((x) => x.id === t.id); if (prev) Object.assign(prev, t);
        const tj = prev || t;
        if (modo(tj).k === 'NO') return p && /^R[12]$/.test(p.tipo) ? suelta() : { ok: false, texto: `Tarjeta ${tj.id_tarjeta_num}: falta R1 o R2, no se puede etiquetar.` };
        if (ESC.tarjetas.has(tj.id)) return { ok: true, texto: `Tarjeta ${tj.id_tarjeta_num} ya estaba en la lista` };
        ESC.tarjetas.set(tj.id, tj); escPintar();
        return { ok: true, texto: `Tarjeta ${tj.id_tarjeta_num} agregada (R1 + R2)` };
    }
    function escPintar() {
        const tj = [...ESC.tarjetas.values()];
        const quitar = (fn, lbl) => h('button', { class: 'btn btn-sm btn-ghost', type: 'button', 'aria-label': lbl, title: lbl, onclick: () => { fn(); escPintar(); } }, T.icon('x'));
        const fila = (...c) => h('div', { class: 'row', style: 'gap:8px;align-items:center;flex-wrap:nowrap;min-width:0' }, ...c);
        const filas = tj.map((t) => {
            const l = lineas(t); const fin = modo(t).k === 'FINAL';
            return fila(T.tipoChip('R1'), h('span', { class: 'mono grow', style: 'min-width:0;overflow-wrap:anywhere' }, `Tarjeta ${t.id_tarjeta_num} · ${l[0]} + ${l[2]}`),
                h('span', { class: 'hint' }, fin ? 'final' : 'identificación'), quitar(() => ESC.tarjetas.delete(t.id), `Quitar tarjeta ${t.id_tarjeta_num}`));
        });
        ESC.r3.forEach((n, i) => {
            const m = /-R([123])-/.exec(n);
            filas.push(fila(T.tipoChip(m ? 'R' + m[1] : 'R3'), h('span', { class: 'mono grow', style: 'min-width:0;overflow-wrap:anywhere' }, `Etiqueta individual ${i + 1} · ${n}`),
                quitar(() => { ESC.r3 = ESC.r3.filter((x) => x !== n); }, `Quitar ${n}`)));
        });
        const nR3 = ESC.r3.length;
        $('escLista').replaceChildren(...(filas.length ? filas : [h('p', { class: 'muted', style: 'margin:0' }, 'Todavía no has escaneado nada.')]));
        $('escCuenta').hidden = !filas.length; $('escCuenta').textContent = String(tj.length + nR3);
        $('escResumen').textContent = filas.length ? `${tj.length} tarjeta${tj.length === 1 ? '' : 's'} (R1 + R2) · ${ESC.r3.length} placa${ESC.r3.length === 1 ? '' : 's'} individual${ESC.r3.length === 1 ? '' : 'es'} → ${tj.length + nR3} etiqueta${tj.length + nR3 === 1 ? '' : 's'} en total` : '';
        refrescarBotones();
    }
    $('btnEscVinc').addEventListener('click', escVincular);
    $('btnEscVaciar').addEventListener('click', () => { ESC.tarjetas.clear(); ESC.r3 = []; escPintar(); });
    $('escIn').addEventListener('keydown', async (e) => {
        if (e.key !== 'Enter') return;
        e.preventDefault();
        const v = e.target.value.trim(); e.target.value = '';
        if (!v) return;
        const res = await escAgregar(v);
        if (res) toast(res.texto, { kind: res.ok ? 'ok' : 'warn' });
    });
    $('btnEscPrint').addEventListener('click', async () => {
        const tj = [...ESC.tarjetas.values()]; const r3 = ESC.r3.slice();
        if (tj.length) await imprimirSeleccion(tj);
        if (r3.length) await imprimirParesR3(r3.map((nombre) => ({ nombre })));
    });
    const wsc = T.ws && T.ws('monitor');
    if (wsc && wsc.on) {
        wsc.on('ESCANER_VINCULADO', (d) => { if (d && d.id === ESC.id) { ESC.moviles = d.moviles || ESC.moviles + 1; escBoton(); toast('Celular vinculado: ya puedes escanear', { kind: 'ok' }); } });
        wsc.on('ESCANER_CERRADO', (d) => { if (d && d.id === ESC.id) { escOlvidar(); toast('Se cerró la vinculación con el celular', { kind: 'warn' }); } });
        wsc.on('ESCANEO_REMOTO', (d) => escRemoto(d));
        ['TARJETA_EMPAREJADA', 'TARJETA_ACTUALIZADA'].forEach((ev) => wsc.on(ev, (d) => cr3Recibir(d && d.tarjeta, true)));   // v1.4.5
    }
    async function escRemoto(d) {
            if (!d || d.id !== ESC.id || !d.codigo) return;
            if (d.n) { if (d.n <= ESC.ultN) return; ESC.ultN = d.n; }
            let res; try { res = await escAgregar(d.codigo); } catch (e) { res = null; }
            res = res || { ok: false, texto: 'No se pudo procesar el código.' };
            toast(res.texto, { kind: res.ok ? 'ok' : 'warn' });
            if (res.ok && zonaActual() !== 'esc') mostrarZona('esc', false);   // lo escaneado con el celular se ve en su lista
            if (ESC.token) api(`/api/escaner/${ESC.token}/resultado`, { method: 'POST', body: { n: d.n || 0, ok: res.ok, texto: String(res.texto).slice(0, 300) } });
    }
    setInterval(async () => {   // respaldo por HTTP si el WebSocket se cayó
        if (!ESC.token || document.hidden) return;
        const r = await api(`/api/escaner/${ESC.token}/codigos?desde=${ESC.ultN}`);
        if (!r.ok) { if (r.status === 404) escOlvidar(); return; }
        if (r.data.moviles !== ESC.moviles) { ESC.moviles = r.data.moviles || 0; escBoton(); }
        for (const c of r.data.items || []) await escRemoto({ id: ESC.id, n: c.n, codigo: c.codigo });
    }, 2500);
    escPintar(); escRestaurar();

    // ------------------------------------------------------------------ v1.3.94: zonas con botones (la hoja era muy larga)
    // Solo se ve la zona elegida: tarjetas, escanear, R3, cable o cable R3. Se recuerda la última en este navegador.
    const ZONA_KEY = 'tqt.dymo.zona';
    const zonaActual = () => { const b = document.querySelector('#zonas [aria-pressed="true"]'); return b ? b.dataset.zona : 'tarj'; };
    function mostrarZona(z, enfocar) {
        const btns = [...document.querySelectorAll('#zonas [data-zona]')];
        if (!btns.some((b) => b.dataset.zona === z)) z = 'tarj';
        btns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.zona === z)));
        document.querySelectorAll('main [data-zona]:not(button)').forEach((el) => { el.hidden = el.dataset.zona !== z; });
        try { localStorage.setItem(ZONA_KEY, z); } catch (e) { /* nada */ }
        // Las vistas previas miden la etiqueta y oculta mide 0: se recalculan al mostrarse
        aplicarZoom(); r3Vista(); cableVista(); cr3Vista();
        if (enfocar && z === 'esc') $('escIn').focus();   // listo para el lector USB
    }
    document.querySelectorAll('#zonas [data-zona]').forEach((b) => b.addEventListener('click', () => mostrarZona(b.dataset.zona, true)));
    let zonaIni = 'tarj'; try { zonaIni = localStorage.getItem(ZONA_KEY) || 'tarj'; } catch (e) { /* nada */ }
    mostrarZona(zonaIni, false);

    load().then(() => { state.listo = true; }); conectar(false);
});
