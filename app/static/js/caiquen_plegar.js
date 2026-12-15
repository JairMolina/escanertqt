/* caiquen_plegar.js - Secciones plegables de Caiquén (v1.4.139): <details class="pl" data-pl="clave">. Lo que el usuario abre o cierra se
 * recuerda en este dispositivo (localStorage). P.plegable(...) crea una desde JS; P.despliega(el) abre la que contiene a `el` (sin recordarlo). */
(function () {
    'use strict';
    const P = window.CQ, { h } = window.TQT, CLAVE = 'tqt.caiquen.plegar';
    let est = {};
    try { est = JSON.parse(localStorage.getItem(CLAVE) || '{}') || {}; } catch (e) { est = {}; }
    const guardado = (k, def) => (k && typeof est[k] === 'boolean' ? est[k] : !!def);

    document.querySelectorAll('details[data-pl]').forEach((d) => { d.open = guardado(d.dataset.pl, d.open); });
    // solo se recuerda el gesto del usuario (clic, Enter o Espacio en el título), no lo que abre el programa
    document.addEventListener('click', (e) => {
        const s = e.target.closest && e.target.closest('details[data-pl] > summary');
        if (!s) return;
        est[s.parentNode.dataset.pl] = !s.parentNode.open;
        try { localStorage.setItem(CLAVE, JSON.stringify(est)); } catch (x) { /* modo privado */ }
    });

    /** o: {clave, titulo, id (del título), resumen, abierto (si no hay nada recordado), clase} */
    P.plegable = (o, ...hijos) => {
        const d = h('details', { class: 'pl ' + (o.clase || ''), 'data-pl': o.clave || null },
            h('summary', null, h('h2', { class: 'pl-t', id: o.id || null }, o.titulo), o.resumen ? h('span', { class: 'pl-r' }, o.resumen) : null),
            h('div', { class: 'pl-c' }, hijos));
        d.open = guardado(o.clave, o.abierto);
        return d;
    };
    P.despliega = (el) => { for (let d = el && el.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) d.open = true; };
    P.angosto = () => matchMedia('(max-width: 767.98px)').matches;
})();
