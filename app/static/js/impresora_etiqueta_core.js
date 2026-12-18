/**
 * impresora_etiqueta_core.js (v1.4.141) - Dibujo de las etiquetas libres, sin DOM: espejo de app/services/etiquetas_libres.py.
 * Lo que se ve en el editor es lo que se imprime; tests/test_etiquetas_libres.py compara ambos SVG. Si cambias uno, cambia el otro.
 */
(function (raiz) {
    'use strict';
    const PT_A_MM = 25.4 / 72, UNIDAD = 0.55 * PT_A_MM, INTERLINEADO = 1.25, PUNTOS_MM = 300 / 25.4, SILENCIO = 2;
    const PT_MAX = 144, PT_MIN = 5, PT_PASO = 0.5, PUNTOS_QR_MIN = 3, EPS = 1e-6;
    const FUENTE = "Consolas, Inconsolata, 'DejaVu Sans Mono', 'Courier New', monospace";
    const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;' };
    const esc = (t) => t.replace(/[&<>]/g, (c) => ESC[c]).replace(/ /g, '\u00a0');
    const largo = (t) => Array.from(t).length;   // caracteres, no unidades UTF-16: igual que Python
    const vertical = (e) => e.rotacion === 90 || e.rotacion === 270;

    function envolver(texto, cols) {
        const out = [];
        texto.split('\n').forEach((parrafo) => {
            let linea = '';
            parrafo.split(' ').forEach((palabra, i) => {
                const prueba = i === 0 ? palabra : linea + ' ' + palabra;
                if (largo(prueba) <= cols) { linea = prueba; return; }
                if (i) out.push(linea);
                let resto = Array.from(palabra);
                while (resto.length > cols) { out.push(resto.slice(0, cols).join('')); resto = resto.slice(cols); }
                linea = resto.join('');
            });
            out.push(linea);
        });
        return out;
    }
    function cabe(texto, pt, w, h) {
        const cols = Math.max(1, Math.floor(w / (pt * UNIDAD) + EPS)), lineas = envolver(texto, cols);
        const larga = Math.max(...texto.split(/[ \n]/).map(largo));
        return { ok: larga <= cols && lineas.length * pt * INTERLINEADO * PT_A_MM <= h + EPS, lineas };
    }
    /** {pt, lineas, ok}: con `auto`, el tamaño más grande que cabe sin partir palabras. */
    function ajustar(e) {
        const w = vertical(e) ? e.h : e.w, h = vertical(e) ? e.w : e.h;
        if (!e.auto) return Object.assign({ pt: e.pt }, cabe(e.texto, e.pt, w, h));
        for (let pt = PT_MAX; pt > PT_MIN; pt -= PT_PASO) { const r = cabe(e.texto, pt, w, h); if (r.ok) return { pt, ok: true, lineas: r.lineas }; }
        return Object.assign({ pt: PT_MIN }, cabe(e.texto, PT_MIN, w, h));
    }
    const puntosQr = (e, n) => Math.floor(Math.min(e.w, e.h) * PUNTOS_MM / (n + 2 * SILENCIO) + EPS);
    const ladoMinQr = (n) => Math.ceil((n + 2 * SILENCIO) * PUNTOS_QR_MIN / PUNTOS_MM * 10) / 10;

    function svgTexto(e) {
        const { pt, lineas } = ajustar(e), w = vertical(e) ? e.h : e.w, alto = pt * INTERLINEADO * PT_A_MM;
        const [x, ancla] = { izq: [-w / 2, 'start'], centro: [0, 'middle'], der: [w / 2, 'end'] }[e.alinea];
        const filas = lineas.map((t, i) => (t.trim() ? `<text x="${x.toFixed(3)}" y="${((i + 0.5 - lineas.length / 2) * alto).toFixed(3)}" text-anchor="${ancla}" dominant-baseline="central">${esc(t)}</text>` : '')).join('');
        return `<g transform="translate(${(e.x + e.w / 2).toFixed(3)} ${(e.y + e.h / 2).toFixed(3)}) rotate(${e.rotacion})" font-family="${FUENTE}" font-size="${(pt * PT_A_MM).toFixed(4)}" font-weight="${e.negrita ? 700 : 400}">${filas}</g>`;
    }
    /** `filas` = matriz del servidor ('0101…'); sin ella (aún cargando o contenido vacío) no se dibuja. */
    function svgQr(e, filas) {
        if (!filas) return '';
        const n = filas.length, mod = puntosQr(e, n) / PUNTOS_MM, x0 = e.x + (e.w - n * mod) / 2, y0 = e.y + (e.h - n * mod) / 2, m = mod.toFixed(4);
        let s = '';
        filas.forEach((f, r) => { for (let c = 0; c < n; c++) if (f[c] === '1') s += `<rect x="${(x0 + c * mod).toFixed(4)}" y="${(y0 + r * mod).toFixed(4)}" width="${m}" height="${m}"/>`; });
        return `<g shape-rendering="crispEdges">${s}</g>`;
    }
    function svgElemento(e, filas) {
        if (e.tipo === 'texto') return svgTexto(e);
        if (e.tipo === 'qr') return svgQr(e, filas);
        if (e.tipo === 'linea') return `<rect x="${e.x.toFixed(3)}" y="${e.y.toFixed(3)}" width="${e.w.toFixed(3)}" height="${e.h.toFixed(3)}"/>`;
        const g = Math.min(e.grosor, e.w / 2, e.h / 2);
        return `<rect x="${(e.x + g / 2).toFixed(3)}" y="${(e.y + g / 2).toFixed(3)}" width="${(e.w - g).toFixed(3)}" height="${(e.h - g).toFixed(3)}" fill="none" stroke="#000" stroke-width="${g.toFixed(3)}"/>`;
    }
    const contenido = (d, qrDe) => d.elementos.map((e) => svgElemento(e, e.tipo === 'qr' ? qrDe(e.texto) : null)).join('');
    /** ¿Entra en un rollo a tamaño real, derecha o girada? */
    const cabeEnRollo = (d, r) => (d.ancho <= r.ancho + EPS && d.alto <= r.alto + EPS) || (d.alto <= r.ancho + EPS && d.ancho <= r.alto + EPS);

    const M = { envolver, ajustar, puntosQr, ladoMinQr, svgElemento, contenido, cabeEnRollo, PUNTOS_QR_MIN };
    if (typeof module !== 'undefined' && module.exports) module.exports = M; else raiz.TQTEtiqueta = M;
})(typeof window !== 'undefined' ? window : globalThis);
