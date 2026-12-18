/**
 * impresora_etiquetas.js (v1.4.141) - Etiquetas libres (/impresora/etiquetas): medida, contenido, posición, guardar e imprimir.
 * El dibujo lo hace impresora_etiqueta_core.js (espejo del servidor). Medidas en mm; el borrador se recuerda en este dispositivo.
 */
(function () {
    'use strict';
    const T = window.TQT, E = window.TQTEtiqueta;
    const { h, api, icon } = T;
    const $ = (id) => document.getElementById(id);
    const API = '/api/etiquetas-libres', BORRADOR = 'tqt.impresora.etiqueta';
    const ROLLOS = { 30334: { ancho: 57, alto: 32 }, 30252: { ancho: 89, alto: 28 } };
    const LIM = { ancho: [15, 105], alto: [10, 105] }, SEGURO = 1.5, MIN = { texto: 3, qr: 8, marco: 2, linea: 0.2 };
    const NOMBRE = { texto: 'Texto', qr: 'QR', linea: 'Línea', marco: 'Marco' }, ICO = { texto: 'edit', qr: 'qr', linea: 'minus', marco: 'box' };
    const NS = 'http://www.w3.org/2000/svg';
    const r2 = (n) => Math.round(n * 100) / 100, tope = (v, a, b) => Math.max(a, Math.min(b, v)), copia = (o) => JSON.parse(JSON.stringify(o));

    (function () {
        let g = null; try { g = localStorage.getItem('tqt.tema'); } catch (e) { /* nada */ }
        T.applyTheme(g === 'light' || g === 'dark' ? g : (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'));
    })();
    T.hydrateIcons();
    const pintaTema = () => $('bTema').replaceChildren(icon(T.currentTheme() === 'light' ? 'moon' : 'sun'));
    $('bTema').addEventListener('click', () => { T.toggleTheme(); pintaTema(); }); pintaTema();

    // ------------------------------------------------------------------ estado
    const elemento = (tipo, o) => Object.assign({ tipo, x: 0, y: 0, w: 10, h: 10, texto: '', auto: true, pt: 12, negrita: true, alinea: 'centro', rotacion: 0, grosor: 0.5 }, o);
    const inicial = () => ({ ancho: 57, alto: 32, elementos: [elemento('texto', { x: 3, y: 6, w: 51, h: 20, texto: 'Escribe aquí' })] });
    const S = { d: inicial(), sel: 0, id: null, nombre: '', limpio: '', ro: false, atras: [], adelante: [], lista: [], otra: false, disponible: null, ocupado: false };
    const actual = () => S.d.elementos[S.sel] || null;
    const firma = () => JSON.stringify([S.nombre, S.d]);
    const sucio = () => firma() !== S.limpio;
    const aviso = (t) => T.toast(t, { kind: 'bad' });

    // QR: la matriz la da el servidor (la misma que se imprime); se pide una vez por contenido, al dejar de teclear
    const QR = new Map();
    let qrT = null;
    function qrDe(texto) {
        if (!texto.trim()) return null;
        const q = QR.get(texto);
        if (q) return q.filas || null;
        clearTimeout(qrT); qrT = setTimeout(pideQrs, 200);
        return null;
    }
    async function pideQrs() {
        const faltan = [...new Set(S.d.elementos.filter((e) => e.tipo === 'qr' && e.texto.trim() && !QR.has(e.texto)).map((e) => e.texto))];
        for (const texto of faltan) {
            const r = await api(API + '/qr', { method: 'POST', body: { texto } });
            QR.set(texto, r.ok ? { filas: r.data.filas } : { error: r.error || 'No se pudo generar el QR' });
            if (!r.ok && r.network) setTimeout(() => { QR.delete(texto); pinta(); }, 4000);   // sin conexión: se reintenta
        }
        if (faltan.length) pinta();
    }

    // ------------------------------------------------------------------ historial y borrador
    let marca = null;
    /** Llamar ANTES de cambiar el diseño. `grupo` junta los cambios seguidos del mismo campo en un solo paso. */
    function recuerda(grupo) {
        if (grupo && marca === grupo) return;
        marca = grupo || null;
        S.atras.push(JSON.stringify(S.d)); if (S.atras.length > 80) S.atras.shift();
        S.adelante = [];
    }
    function viaja(de, a) {
        if (!de.length) return;
        a.push(JSON.stringify(S.d)); S.d = JSON.parse(de.pop()); marca = null;
        S.sel = Math.min(S.sel, S.d.elementos.length - 1); pintaTodo();
    }
    $('bDeshacer').addEventListener('click', () => viaja(S.atras, S.adelante));
    $('bRehacer').addEventListener('click', () => viaja(S.adelante, S.atras));
    const escribeBorrador = () => { try { localStorage.setItem(BORRADOR, JSON.stringify({ d: S.d, id: S.id, nombre: S.nombre, limpio: S.limpio })); } catch (e) { /* sin almacenamiento */ } };
    const guardaBorrador = T.debounce(escribeBorrador, 250);
    let listo = false; addEventListener('pagehide', () => { if (listo && !S.ro) escribeBorrador(); });   // recargar o salir no pierde lo último

    // ------------------------------------------------------------------ dibujo
    const lienzo = $('lienzo');
    const nodo = (t, a) => { const n = document.createElementNS(NS, t); Object.entries(a).forEach(([k, v]) => n.setAttribute(k, v)); return n; };
    let guias = [], pxmm = 1;   // px por mm
    function medidaLienzo() {
        const cs = getComputedStyle($('mesa')), libre = $('mesa').clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
        const altoMax = Math.max(170, innerHeight * (innerWidth < 900 ? 0.42 : 0.6));
        pxmm = Math.max(1, Math.min(libre / S.d.ancho, altoMax / S.d.alto, 12));
        lienzo.setAttribute('viewBox', `0 0 ${S.d.ancho} ${S.d.alto}`); lienzo.style.width = pxmm * S.d.ancho + 'px'; lienzo.style.height = pxmm * S.d.alto + 'px';
    }
    function pinta() {
        medidaLienzo();
        const k = 1 / pxmm, capa = nodo('g', { fill: '#000', 'pointer-events': 'none' });
        capa.innerHTML = E.contenido(S.d, qrDe);   // el texto va escapado en el core
        const partes = [capa];
        if (!S.ro) {
            partes.push(nodo('rect', { class: 'segura', x: SEGURO, y: SEGURO, width: S.d.ancho - 2 * SEGURO, height: S.d.alto - 2 * SEGURO }));
            S.d.elementos.forEach((e, i) => {   // zona de toque con un mínimo cómodo (las líneas son muy delgadas)
                const ex = Math.max(0, 22 * k - e.w) / 2, ey = Math.max(0, 22 * k - e.h) / 2;
                const z = { class: 'golpe', 'data-i': i, x: e.x - ex, y: e.y - ey, width: e.w + 2 * ex, height: e.h + 2 * ey };
                if (e.tipo === 'marco' && i !== S.sel) z.class = 'golpe hueco';   // un marco no tapa lo que encierra
                partes.push(nodo('rect', z));
            });
            const e = actual();
            if (e) {
                partes.push(nodo('rect', { class: 'sel', x: e.x, y: e.y, width: e.w, height: e.h }));
                [['no', 0, 0], ['ne', 1, 0], ['so', 0, 1], ['se', 1, 1]].forEach(([n, a, b]) => {
                    const cx = e.x + a * e.w, cy = e.y + b * e.h, l = 10 * k, g = 30 * k;
                    partes.push(nodo('rect', { class: 'asa', x: cx - l / 2, y: cy - l / 2, width: l, height: l }));
                    const toca = nodo('rect', { class: 'asa-g', 'data-asa': n, x: cx - (a ? 8 * k : g - 8 * k), y: cy - (b ? 8 * k : g - 8 * k), width: g, height: g });
                    toca.style.cursor = n === 'no' || n === 'se' ? 'nwse-resize' : 'nesw-resize'; partes.push(toca);
                });
            }
            guias.forEach((g) => partes.push(nodo('line', Object.assign({ class: 'guia' }, g.x !== undefined ? { x1: g.x, x2: g.x, y1: 0, y2: S.d.alto } : { y1: g.y, y2: g.y, x1: 0, x2: S.d.ancho }))));
        }
        lienzo.replaceChildren(...partes);
        $('cota').textContent = `${S.d.ancho} × ${S.d.alto} mm`;
        $('bDeshacer').disabled = !S.atras.length; $('bRehacer').disabled = !S.adelante.length;
        pintaAvisos(); pintaGuardar(); if (!S.ro) guardaBorrador();
    }
    /** [{k:'bad'|'warn', t}]: «bad» impide imprimir y guardar. */
    function revisa() {
        const out = [];
        if (!S.d.elementos.length) out.push({ k: 'bad', t: 'La etiqueta está vacía: agrega un texto, un QR, una línea o un marco.' });
        S.d.elementos.forEach((e, i) => {
            const n = `${NOMBRE[e.tipo]} (${i + 1})`;
            if (e.tipo === 'texto') {
                if (!e.texto.trim()) out.push({ k: 'warn', t: `${n}: no tiene nada escrito.` });
                else if (!E.ajustar(e).ok) out.push({ k: 'warn', t: `${n}: no cabe en su cuadro. Hazlo más grande, baja la letra o acorta el texto.` });
            }
            if (e.tipo === 'qr') {
                const q = QR.get(e.texto);
                if (!e.texto.trim()) out.push({ k: 'bad', t: `${n}: escribe su contenido (un enlace, un número de serie…).` });
                else if (q && q.error) out.push({ k: 'bad', t: `${n}: ${q.error}` });
                else if (q && E.puntosQr(e, q.filas.length) < E.PUNTOS_QR_MIN) out.push({ k: 'bad', t: `${n}: es muy pequeño para leerse. Necesita al menos ${E.ladoMinQr(q.filas.length)} mm por lado.` });
            }
            if (e.x < SEGURO - 0.01 || e.y < SEGURO - 0.01 || e.x + e.w > S.d.ancho - SEGURO + 0.01 || e.y + e.h > S.d.alto - SEGURO + 0.01) out.push({ k: 'warn', t: `${n}: está muy cerca del borde y podría salir cortado.` });
        });
        return out;
    }
    let avisosT = null;
    function pintaAvisos() {
        const a = revisa(), txt = JSON.stringify(a);
        if (txt !== avisosT) { avisosT = txt; $('avisos').replaceChildren(...(S.ro ? [] : a).map((x) => h('li', { dataset: { k: x.k } }, x.t))); }
        $('bImprimir').disabled = S.ocupado || a.some((x) => x.k === 'bad') || !viaSirve($('via').value);
    }
    function pintaCapas() {
        $('capas').replaceChildren(...S.d.elementos.map((e, i) => h('li', null, h('button', { type: 'button', disabled: S.ro, 'aria-pressed': String(i === S.sel), onclick: () => elige(i) },
            icon(ICO[e.tipo]), h('span', null, e.texto.trim() && (e.tipo === 'texto' || e.tipo === 'qr') ? `${e.tipo === 'qr' ? 'QR: ' : ''}${e.texto.replace(/\s+/g, ' ')}` : NOMBRE[e.tipo])))));
    }
    const pon = (id, v) => { const el = $(id); if (document.activeElement !== el) el.value = v; };
    function pintaProp() {
        const e = actual(); $('prop').hidden = !e; $('sinSel').hidden = !!e; if (!e) return;
        const letra = e.tipo === 'texto';
        $('wTexto').hidden = !letra && e.tipo !== 'qr'; $('wLetra').hidden = !letra; $('wGrosor').hidden = e.tipo !== 'marco';
        $('lTexto').textContent = letra ? 'Texto' : 'Contenido del QR';
        pon('eTexto', e.texto); $('eAuto').checked = e.auto; $('eNegrita').checked = e.negrita; $('ePt').disabled = e.auto;
        pon('ePt', letra ? E.ajustar(e).pt : e.pt); pon('eGrosor', e.grosor);
        pon('eX', r2(e.x)); pon('eY', r2(e.y)); pon('eW', r2(e.w)); pon('eH', r2(e.h));
        $('eAlinea').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === e.alinea)));
        $('eRota').querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.v) === e.rotacion)));
    }
    function pintaMedida() {
        const v = `${S.d.ancho}x${S.d.alto}`, hay = [...$('medida').options].some((o) => o.value === v);
        $('medida').value = hay && !S.otra ? v : 'otra'; pon('ancho', S.d.ancho); pon('alto', S.d.alto);
        const m = $('medidaMsg'); m.dataset.k = '';
        if (E.cabeEnRollo(S.d, ROLLOS[30334])) m.textContent = S.d.ancho * S.d.alto < 57 * 32 ? 'Se imprime a su tamaño real, centrada en el rollo de 57 × 32 mm.' : '';
        else { m.dataset.k = 'warn'; m.textContent = E.cabeEnRollo(S.d, ROLLOS[30252]) ? 'No cabe en la DYMO compartida (rollo de 57 × 32 mm). Usa una DYMO por USB con rollo 30252 o el navegador.' : 'No cabe en la DYMO compartida (rollo de 57 × 32 mm). Solo se puede imprimir desde el navegador.'; }
        pintaVia();
    }
    function pintaTodo() { pinta(); pintaCapas(); pintaProp(); pintaMedida(); }
    function elige(i) { if (S.sel !== i) marca = null; S.sel = i; pinta(); pintaCapas(); pintaProp(); }

    // ------------------------------------------------------------------ 1. medida
    function dentro(e) {   // la caja siempre cabe en la etiqueta
        e.w = r2(tope(e.w, MIN[e.tipo], S.d.ancho)); e.h = r2(tope(e.h, MIN[e.tipo], S.d.alto));
        e.x = r2(tope(e.x, 0, S.d.ancho - e.w)); e.y = r2(tope(e.y, 0, S.d.alto - e.h));
    }
    function cambiaMedida(an, al) {
        if (an === S.d.ancho && al === S.d.alto) return;
        recuerda(); S.d.ancho = an; S.d.alto = al; S.d.elementos.forEach(dentro); pintaTodo();
    }
    $('medida').addEventListener('change', (ev) => {
        S.otra = ev.target.value === 'otra';
        if (S.otra) { pintaMedida(); $('ancho').focus(); $('ancho').select(); return; }
        const [a, b] = ev.target.value.split('x').map(Number); cambiaMedida(a, b);
    });
    ['ancho', 'alto'].forEach((k) => $(k).addEventListener('change', (ev) => {
        const n = parseFloat(ev.target.value), v = isFinite(n) ? r2(tope(n, LIM[k][0], LIM[k][1])) : S.d[k];
        if (isFinite(n) && v !== n) T.toast(`El ${k} va de ${LIM[k][0]} a ${LIM[k][1]} mm`, { kind: 'warn' });
        ev.target.value = v; S.otra = false; cambiaMedida(k === 'ancho' ? v : S.d.ancho, k === 'alto' ? v : S.d.alto); pintaMedida();
    }));

    // ------------------------------------------------------------------ 2. contenido
    function agrega(tipo) {
        if (S.d.elementos.length >= 30) { aviso('Una etiqueta admite hasta 30 elementos.'); return; }
        const { ancho: A, alto: B } = S.d, lado = Math.min(20, Math.min(A, B) - 2 * SEGURO), n = S.d.elementos.length % 4;
        const e = elemento(tipo, { texto: { w: Math.min(30, A - 4), h: Math.min(8, B - 4), texto: 'Texto' }, qr: { w: lado, h: lado, texto: 'TQT' },
            linea: { w: A - 6, h: 0.5 }, marco: { w: A - 2 * SEGURO, h: B - 2 * SEGURO } }[tipo]);
        const corre = tipo === 'marco' ? 0 : n * 1.5;
        e.x = (A - e.w) / 2 + corre; e.y = (B - e.h) / 2 + corre; dentro(e);
        recuerda(); S.d.elementos.push(e); S.sel = S.d.elementos.length - 1; pintaTodo();
        if (tipo === 'texto' || tipo === 'qr') { const t = $('eTexto'); t.value = e.texto; t.focus(); t.select(); }
    }
    document.querySelectorAll('[data-agrega]').forEach((b) => b.addEventListener('click', () => agrega(b.dataset.agrega)));

    // ------------------------------------------------------------------ 3. editar y colocar
    function cambia(grupo, fn) { const e = actual(); if (!e) return; recuerda(grupo && grupo + S.sel); fn(e); dentro(e); pinta(); pintaProp(); }
    $('eTexto').addEventListener('input', (ev) => { cambia('texto', (e) => { e.texto = ev.target.value; }); pintaCapas(); });
    $('eAuto').addEventListener('change', (ev) => cambia(null, (e) => { if (!ev.target.checked) e.pt = E.ajustar(e).pt; e.auto = ev.target.checked; }));
    $('eNegrita').addEventListener('change', (ev) => cambia(null, (e) => { e.negrita = ev.target.checked; }));
    $('eAlinea').addEventListener('click', (ev) => { const b = ev.target.closest('button'); if (b) cambia(null, (e) => { e.alinea = b.dataset.v; }); });
    $('eRota').addEventListener('click', (ev) => {
        const b = ev.target.closest('button'); if (!b) return;
        cambia(null, (e) => {
            const r = Number(b.dataset.v);
            if ((r % 180) !== (e.rotacion % 180)) {   // al girar un cuarto de vuelta, la caja gira sobre su centro
                const cx = e.x + e.w / 2, cy = e.y + e.h / 2, w = e.w; e.w = e.h; e.h = w; e.x = cx - e.w / 2; e.y = cy - e.h / 2;
            }
            e.rotacion = r;
        });
    });
    [['ePt', 'pt', 5, 144], ['eGrosor', 'grosor', 0.2, 5], ['eX', 'x', 0, 105], ['eY', 'y', 0, 105], ['eW', 'w', 0.2, 105], ['eH', 'h', 0.2, 105]].forEach(([id, k, a, b]) => {
        $(id).addEventListener('input', (ev) => {
            const n = parseFloat(ev.target.value); if (!isFinite(n) || n < a || n > b) return;
            if (k === 'w' || k === 'h') { const e = actual(); if (e && n < MIN[e.tipo]) return; }   // a medio teclear («1» de «12»)
            cambia(k, (e) => { e[k] = n; });
        });
        $(id).addEventListener('change', (ev) => { const e = actual(); marca = null; if (e) ev.target.value = r2(e[k]); });
    });
    const ACC = {
        centrarX: () => cambia(null, (e) => { e.x = (S.d.ancho - e.w) / 2; }), centrarY: () => cambia(null, (e) => { e.y = (S.d.alto - e.h) / 2; }),
        duplicar() {
            const e = actual(); if (!e) return;
            if (S.d.elementos.length >= 30) { aviso('Una etiqueta admite hasta 30 elementos.'); return; }
            recuerda(); const n = copia(e); n.x += 2; n.y += 2; dentro(n); S.d.elementos.push(n); S.sel = S.d.elementos.length - 1; pintaTodo();
        },
        quitar() { if (!actual()) return; recuerda(); S.d.elementos.splice(S.sel, 1); S.sel = Math.min(S.sel, S.d.elementos.length - 1); pintaTodo(); },
    };
    document.querySelectorAll('[data-acc]').forEach((b) => b.addEventListener('click', () => ACC[b.dataset.acc]()));

    // arrastre con ratón, dedo o lápiz
    let mueve = null;
    const IMAN = 6;   // px
    function iman(v, tam, total) {   // se pega al centro y a la zona segura; si no, a la rejilla de 0.5 mm
        for (const [obj, guia] of [[(total - tam) / 2, total / 2], [SEGURO, SEGURO], [total - SEGURO - tam, total - SEGURO]]) if (Math.abs(v - obj) * pxmm < IMAN) return [obj, guia];
        return [Math.round(v * 2) / 2, null];
    }
    lienzo.addEventListener('pointerdown', (ev) => {
        if (S.ro || ev.button > 0 || mueve) return;
        const asa = ev.target.dataset.asa, i = ev.target.dataset.i;
        lienzo.focus({ preventScroll: true });
        if (asa === undefined && i === undefined) { if (S.sel !== -1) elige(-1); return; }
        if (i !== undefined) elige(Number(i));
        mueve = { id: ev.pointerId, asa, x: ev.clientX, y: ev.clientY, o: copia(actual()), antes: JSON.stringify(S.d), movio: false };
        try { lienzo.setPointerCapture(ev.pointerId); } catch (e) { /* puntero ya liberado */ }
        ev.preventDefault();
    });
    lienzo.addEventListener('pointermove', (ev) => {
        if (!mueve || ev.pointerId !== mueve.id) return;
        const dx = (ev.clientX - mueve.x) / pxmm, dy = (ev.clientY - mueve.y) / pxmm;
        if (!mueve.movio) { if (Math.hypot(ev.clientX - mueve.x, ev.clientY - mueve.y) < 3) return; mueve.movio = true; S.atras.push(mueve.antes); S.adelante = []; marca = null; }
        const e = actual(), o = mueve.o; guias = [];
        if (mueve.asa === undefined) {
            const [x, gx] = iman(o.x + dx, o.w, S.d.ancho), [y, gy] = iman(o.y + dy, o.h, S.d.alto);
            e.x = x; e.y = y; if (gx !== null) guias.push({ x: gx }); if (gy !== null) guias.push({ y: gy });
        } else {
            const izq = mueve.asa[1] === 'o', arr = mueve.asa[0] === 'n', m = MIN[o.tipo];
            const red = (v) => (o.tipo === 'linea' && v < 2 ? Math.round(v * 10) / 10 : Math.round(v * 2) / 2);
            const maxW = izq ? o.x + o.w : S.d.ancho - o.x, maxH = arr ? o.y + o.h : S.d.alto - o.y;
            let w = tope(red(izq ? o.w - dx : o.w + dx), m, maxW), al = tope(red(arr ? o.h - dy : o.h + dy), m, maxH);
            if (o.tipo === 'qr') w = al = Math.min(Math.max(w, al), maxW, maxH);
            e.w = w; e.h = al; e.x = izq ? o.x + o.w - w : o.x; e.y = arr ? o.y + o.h - al : o.y;
        }
        dentro(e); pinta(); pintaProp();
    });
    const suelta = (ev) => { if (!mueve || ev.pointerId !== mueve.id) return; mueve = null; guias = []; pinta(); };
    lienzo.addEventListener('pointerup', suelta); lienzo.addEventListener('pointercancel', suelta);

    document.addEventListener('keydown', (ev) => {
        if (S.ro || document.querySelector('dialog[open]')) return;
        const escribe = /^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName), t = ev.key.toLowerCase();
        if (ev.ctrlKey || ev.metaKey) {
            if (escribe) return;
            if (t === 'z') { ev.preventDefault(); $(ev.shiftKey ? 'bRehacer' : 'bDeshacer').click(); } else if (t === 'y') { ev.preventDefault(); $('bRehacer').click(); } else if (t === 'd' && actual()) { ev.preventDefault(); ACC.duplicar(); }
            return;
        }
        if (document.activeElement !== lienzo || !actual()) return;
        const p = ev.shiftKey ? 2 : 0.5, d = { ArrowLeft: [-p, 0], ArrowRight: [p, 0], ArrowUp: [0, -p], ArrowDown: [0, p] }[ev.key];
        if (d) { ev.preventDefault(); cambia('flecha', (e) => { e.x += d[0]; e.y += d[1]; }); }
        else if (ev.key === 'Delete' || ev.key === 'Backspace') { ev.preventDefault(); ACC.quitar(); }
        else if (ev.key === 'Escape') elige(-1);
    });

    // ------------------------------------------------------------------ 4. guardar
    function confirma(tit, txt, si) {
        const d = $('dConf'); $('cfTit').textContent = tit; $('cfTxt').textContent = txt; $('cfSi').textContent = si;
        return new Promise((ok) => {
            let r = false; $('cfSi').onclick = () => { r = true; d.close(); }; $('cfNo').onclick = () => d.close();
            d.addEventListener('close', () => ok(r), { once: true }); d.showModal(); $('cfNo').focus();
        });
    }
    function pintaGuardar() {
        pon('nombre', S.nombre); $('bCopia').hidden = !S.id; $('bGuardar').firstChild.textContent = S.id ? 'Guardar cambios' : 'Guardar';
        const m = $('guardaMsg'), t = S.id ? (sucio() ? 'Tienes cambios sin guardar.' : 'Guardada.') : '';
        m.dataset.k = t === 'Guardada.' ? 'ok' : ''; if (m.textContent !== t) m.textContent = t;
    }
    $('nombre').addEventListener('input', (ev) => { S.nombre = ev.target.value; pintaGuardar(); guardaBorrador(); });
    async function guarda(nueva) {
        const nombre = S.nombre.trim(); if (!nombre) { aviso('Ponle un nombre a la etiqueta.'); $('nombre').focus(); return; }
        const malo = revisa().find((x) => x.k === 'bad'); if (malo) { aviso(malo.t); return; }
        const id = nueva ? null : S.id, enviado = copia(S.d); $('bGuardar').disabled = $('bCopia').disabled = true;
        const r = await api(id ? `${API}/${id}` : API, { method: id ? 'PUT' : 'POST', body: { nombre, diseno: enviado } });
        $('bGuardar').disabled = $('bCopia').disabled = false;
        if (!r.ok) { if (r.status === 404) S.id = null; aviso(r.error); pintaGuardar(); return; }
        S.id = r.data.id; if (S.nombre.trim() === nombre) S.nombre = nombre;
        S.limpio = JSON.stringify([nombre, enviado]);   // lo que se cambió mientras se guardaba sigue «sin guardar»
        pintaGuardar(); guardaBorrador(); T.toast('Etiqueta guardada', { kind: 'ok' }); cargaLista();
    }
    $('bGuardar').addEventListener('click', () => guarda(false)); $('bCopia').addEventListener('click', () => guarda(true));
    const puedeDejar = async () => S.ro || !sucio() || confirma('¿Descartar los cambios?', 'La etiqueta que estás editando tiene cambios sin guardar.', 'Descartar cambios');
    function abre(d, id, nombre) {
        Object.assign(S, { d: copia(d), id, nombre, sel: S.ro ? -1 : 0, atras: [], adelante: [], otra: false }); marca = null; S.limpio = firma();
        $('nombre').value = nombre; pintaTodo(); pintaLista(); msg('');
    }
    $('bNueva').addEventListener('click', async () => { if (await puedeDejar()) abre(inicial(), null, ''); });
    async function cargaLista() {
        const r = await api(API); if (!r.ok) { $('guardadas').replaceChildren(h('li', { class: 'vacia' }, r.error)); return; }
        S.lista = r.data.items; pintaLista();
    }
    async function abreGuardada(x) {
        if (!await puedeDejar()) return;
        const r = await api(`${API}/${x.id}`); if (!r.ok) { aviso(r.error); cargaLista(); return; }
        Object.entries(r.data.qr).forEach(([t, filas]) => QR.set(t, { filas }));
        abre(r.data.diseno, r.data.id, r.data.nombre); $('lienzoCol').scrollIntoView({ block: 'nearest' });
    }
    function pintaLista() {
        if (!S.lista.length) { $('guardadas').replaceChildren(h('li', { class: 'vacia' }, 'Aún no hay etiquetas guardadas.')); return; }
        $('guardadas').replaceChildren(...S.lista.map((x) => h('li', null,
            h('button', { class: 'abre', type: 'button', 'aria-current': x.id === S.id ? 'true' : null, onclick: () => abreGuardada(x) },
                h('img', { src: `${API}/${x.id}/etiqueta.svg?v=${encodeURIComponent(x.actualizado_en)}`, alt: '', loading: 'lazy' }),
                h('span', { class: 'datos' }, h('b', null, x.nombre), h('small', null, `${x.ancho} × ${x.alto} mm · ${x.impresiones} ${x.impresiones === 1 ? 'impresa' : 'impresas'}`))),
            S.ro ? null : h('button', { class: 'iconbtn', type: 'button', 'aria-label': `Eliminar ${x.nombre}`, title: 'Eliminar', onclick: () => borra(x) }, icon('trash')))));
    }
    async function borra(x) {
        if (!await confirma('¿Eliminar esta etiqueta?', `«${x.nombre}» se borra para todos. No se puede deshacer.`, 'Eliminar')) return;
        const r = await api(`${API}/${x.id}`, { method: 'DELETE' }); if (!r.ok && r.status !== 404) { aviso(r.error); return; }
        if (S.id === x.id) { S.id = null; S.limpio = ''; pintaGuardar(); guardaBorrador(); }
        T.toast('Etiqueta eliminada', { kind: 'ok' }); cargaLista();
    }

    // ------------------------------------------------------------------ 5. imprimir
    const rolloLocal = () => ['30334', '30252'].find((c) => E.cabeEnRollo(S.d, ROLLOS[c]));
    const viaSirve = (v) => v === 'navegador' || (v === 'compartida' ? E.cabeEnRollo(S.d, ROLLOS[30334]) : !!rolloLocal());
    function pintaVia() {
        const v = $('via').value;
        $('bImpSub').textContent = !viaSirve(v) ? 'Esta medida no cabe: elige otra impresora'
            : { compartida: S.disponible === false ? 'Sin conexión ahora' : 'Rollo de 57 × 32 mm', connect: `Pon el rollo ${rolloLocal()}`, navegador: 'A tamaño real (100 %)' }[v];
        pintaAvisos();
    }
    $('via').addEventListener('change', () => { msg(''); pintaVia(); });
    $('copias').addEventListener('change', (ev) => { ev.target.value = tope(Math.round(Number(ev.target.value)) || 1, 1, 20); });
    function msg(k, t) { const m = $('impMsg'); m.hidden = !t; m.dataset.k = k || ''; m.textContent = t || ''; }
    async function estadoImpresora() {
        const r = await api('/api/activos/impresora/estado'); S.disponible = r.ok ? !!r.data.disponible : null;
        $('bEstImp').dataset.e = S.disponible ? 'ok' : S.disponible === false ? 'off' : '?'; $('estImpT').textContent = S.disponible ? 'lista' : S.disponible === false ? 'sin conexión' : 'sin datos'; pintaVia();
    }
    $('bEstImp').addEventListener('click', () => { $('estImpT').textContent = 'comprobando…'; estadoImpresora(); });
    const cargados = {};
    function carga(src) {
        if (!cargados[src]) cargados[src] = new Promise((ok, ko) => {
            const s = h('script', { src }); s.onload = ok; s.onerror = () => { delete cargados[src]; ko(new Error('No se pudo cargar el componente de DYMO Connect.')); }; document.head.append(s);
        });
        return cargados[src];
    }
    async function envia(ruta, body) {   // respuestas que no son JSON (SVG y XML)
        let r; try { r = await fetch(API + ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); } catch (e) { throw new Error('Sin conexión con el servidor.'); }
        if (!r.ok) { const j = await r.json().catch(() => null); throw new Error((j && typeof j.detail === 'string' && j.detail) || `El servidor respondió ${r.status}.`); }
        return r.text();
    }
    async function pngDe(svg, r) {
        const img = new Image(), url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
        const c = document.createElement('canvas'); c.width = Math.round(r.ancho * 300 / 25.4); c.height = Math.round(r.alto * 300 / 25.4);
        try { img.src = url; await img.decode(); const x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height); } finally { URL.revokeObjectURL(url); }
        return c.toDataURL('image/png').split(',')[1];
    }
    const VIA = {
        async compartida(copias) {
            const r = await api(API + '/imprimir', { method: 'POST', timeout: 30000, body: { diseno: S.d, copias, nombre: S.nombre.trim(), id: S.id } });
            if (!r.ok) throw new Error(r.error);
            msg('info', 'Enviada. Esperando a la impresora…');
            for (let fin = Date.now() + 90000, hechas = 0; Date.now() < fin;) {
                await new Promise((ok) => setTimeout(ok, 1500));
                const q = await api('/api/activos/lote/estado?trabajos=' + r.data.trabajo_id), t = q.ok && q.data.trabajos[0];
                if (t && t.estado === 'error') throw new Error('No se confirmó la impresión: ' + t.detalle);
                if (t && t.hechas > hechas) { hechas = t.hechas; fin = Date.now() + 90000; if (hechas < copias) msg('info', `Imprimiendo: ${hechas} de ${copias} copias…`); }
                if (t && t.estado === 'impresa') { msg('ok', copias === 1 ? 'Etiqueta impresa.' : `${copias} etiquetas impresas.`); return; }
            }
            msg('warn', 'La impresora aún no confirma. Revísala antes de volver a enviar: la etiqueta puede haber salido.');
        },
        async connect(copias) {
            const rollo = rolloLocal(), d0 = copia(S.d), id = S.id;
            msg('info', 'Buscando DYMO Connect en este equipo…');
            await carga('/static/js/vendor/dymo.connect.framework.js?v=1316'); await carga('/static/js/dymo_connect.js?v=1389');
            const d = await window.TQTDymo.detect();
            if (d.estado !== 'listo') throw new Error({ movil: 'Desde un celular no se puede imprimir por USB.', no_servicio: 'No se encontró DYMO Connect en este equipo. Ábrelo y vuelve a intentar.', sin_impresoras: 'DYMO Connect no ve ninguna LabelWriter. Conéctala y enciéndela.' }[d.estado] || d.detalle);
            const png = await pngDe(await envia('/svg', { diseno: d0, rollo }), ROLLOS[rollo]);
            await window.TQTDymo.print(d.preferred, await envia('/xml', { rollo, png }), copias);
            if (id) await api(`${API}/${id}/impreso`, { method: 'POST', body: { copias } });
            msg('ok', `Enviada a ${d.preferred}.`);
        },
        async navegador(copias) {
            const { ancho, alto } = S.d, svg = await envia('/svg', { diseno: S.d });
            const fr = h('iframe', { style: 'position:fixed;right:0;bottom:0;width:0;height:0;border:0', 'aria-hidden': 'true', tabindex: '-1', title: 'Impresión' });
            document.body.append(fr); const doc = fr.contentDocument; doc.open();
            doc.write(`<!doctype html><meta charset="utf-8"><title>Etiqueta</title><style>@page{size:${ancho}mm ${alto}mm;margin:0}html,body{margin:0;background:#fff}svg{display:block;break-after:page}svg:last-child{break-after:auto}</style>` + svg.repeat(copias)); doc.close();
            fr.contentWindow.focus(); fr.contentWindow.print(); setTimeout(() => fr.remove(), 1500);
            msg('info', 'Se abrió el diálogo de impresión. Elige escala 100 % y sin márgenes.');
        },
    };
    $('bImprimir').addEventListener('click', async () => {
        if (S.ocupado) return; S.ocupado = true; pintaAvisos(); msg('info', 'Preparando la etiqueta…');
        const v = $('via').value, copias = tope(Math.round(Number($('copias').value)) || 1, 1, 20);
        try { await VIA[v](copias); } catch (e) { msg('bad', (e && e.message) || 'No se pudo imprimir.'); }
        S.ocupado = false; pintaVia(); if (S.id) cargaLista(); if (v === 'compartida') estadoImpresora();
    });

    // ------------------------------------------------------------------ arranque
    (async function () {
        const yo = await api('/api/auth/yo');
        if (yo.ok && yo.data && yo.data.rol === 'consultor') { S.ro = true; S.sel = -1; document.body.dataset.ro = '1'; }
        S.limpio = firma();
        if (!S.ro) try {
            const b = JSON.parse(localStorage.getItem(BORRADOR) || 'null');
            if (b && b.d && b.d.ancho > 0 && b.d.alto > 0 && Array.isArray(b.d.elementos)) { E.contenido(b.d, () => null); Object.assign(S, { d: b.d, id: b.id || null, nombre: b.nombre || '', limpio: b.limpio || '' }); }
        } catch (e) { /* borrador ilegible: se empieza con la etiqueta inicial */ }
        listo = true; $('nombre').value = S.nombre; pintaTodo(); cargaLista(); estadoImpresora();
        let ancho = 0;
        new ResizeObserver(() => { const w = $('mesa').clientWidth; if (w !== ancho && !mueve) { ancho = w; pinta(); } }).observe($('mesa'));
    })();
})();
