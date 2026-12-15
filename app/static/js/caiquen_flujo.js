/* caiquen_flujo.js - Inicio (vista por defecto de Caiquén): los 5 pasos del flujo con su contador de pendientes y el botón al paso.
 *   1 Programar · 2 Recibir ECUMATICS · 3 Recibir Caiquén 212 · 4 Emparejar · 5 Etiquetas y Excel
 * Datos: GET /api/caiquen/resumen (hoy, sin_firmware, sueltos_212, sin_pareja, parejas_sin_imprimir). Si el servidor aún no manda alguno,
 * se calcula con GET /api/caiquen/parejas o con lo que haya (por_estado.RECIBIDA, c212.sin_tarjeta); si tampoco se puede, la cifra se ve «—». */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon } = T;
    const $ = (id) => document.getElementById(id);
    let viejo = false, seq = 0, sec = null;

    const num = (v) => (typeof v === 'number' ? v : null);
    const fmt = (v) => (v === null ? '—' : Number(v).toLocaleString('es-MX'));

    async function datos() {
        const d = await P.resumen(true);
        if (!d) return null;
        let sinPareja = num(d.sin_pareja), sinImprimir = num(d.parejas_sin_imprimir);
        if (sinPareja === null || sinImprimir === null) {   // servidor sin los campos nuevos: se derivan de /parejas
            const { api } = T, r = await api('/api/caiquen/parejas');
            if (r.ok && r.data) {
                if (sinPareja === null) sinPareja = (r.data.sin_pareja || []).length;
                if (sinImprimir === null) sinImprimir = (r.data.parejas || []).filter((p) => !p.impresa_en).length;
            }
        }
        return { hoy: num(d.hoy), sinFw: num(P.sinFw(d)), sinTarjeta: num(P.sinTarjeta(d)), sinPareja, sinImprimir };
    }

    /** Un paso: número, título, cifra principal con su texto, línea secundaria opcional y botones. */
    function paso(n, titulo, cifra, texto, pendiente, botones, extra) {
        const alDia = pendiente === false;
        return h('li', { class: 'fl-paso', 'data-pend': pendiente ? '1' : '0' },
            h('div', { class: 'fl-cab' },
                h('span', { class: 'fl-n', 'aria-hidden': 'true' }, String(n)),
                h('h2', { class: 'fl-t' }, h('span', { class: 'sr-only' }, `Paso ${n}: `), titulo)),
            h('p', { class: 'fl-cifra' }, h('b', { class: 'mono' }, fmt(cifra)), ' ', h('span', null, texto)),
            extra ? h('p', { class: 'fl-extra' }, extra) : null,
            alDia ? h('p', { class: 'fl-ok' }, icon('check'), 'Al día') : (pendiente ? h('p', { class: 'fl-pend' }, 'Pendiente') : null),
            h('div', { class: 'fl-acc' }, botones));
    }
    const ir = (href, txt, primario) => h('a', { class: 'btn' + (primario ? ' btn-primary' : ''), href }, txt);

    function pinta(d) {
        $('flError').replaceChildren();
        const pend = (v) => (v === null ? null : v > 0);
        const ro = P.soloLectura();
        $('flPasos').replaceChildren(
            paso(1, 'Programar', d.sinFw, d.sinFw === 1 ? 'ECUMATICS sin firmware' : 'ECUMATICS sin firmware', pend(d.sinFw), [ir('#programar', ro ? 'Ver' : 'Programar', !ro && d.sinFw > 0)]),
            paso(2, 'Recibir ECUMATICS', d.hoy, d.hoy === 1 ? 'recibida hoy' : 'recibidas hoy', null, [ir('#recibir', ro ? 'Ver' : 'Recibir ECUMATICS', !ro)],
                'Escanea el QR de cada ECUMATICS programada, o pega la lista.'),
            paso(3, 'Recibir Caiquén 212', d.sinTarjeta, 'Caiquén 212 sin tarjeta', pend(d.sinTarjeta), [ir('#recibir212', ro ? 'Ver' : 'Recibir Caiquén 212', !ro)],
                'Teclea la serie impresa; a los que no la traen TQT les asigna una (X00001, X00002…).'),
            paso(4, 'Emparejar', d.sinPareja, d.sinPareja === 1 ? 'ECUMATICS sin pareja' : 'ECUMATICS sin pareja', pend((d.sinPareja || 0) + (d.sinTarjeta || 0)), [ir('#emparejar', ro ? 'Ver' : 'Emparejar', !ro && (d.sinPareja > 0 || d.sinTarjeta > 0))],
                `${fmt(d.sinTarjeta)} ${d.sinTarjeta === 1 ? 'Caiquén 212 espera' : 'Caiquén 212 esperan'} su ECUMATICS.`),
            paso(5, 'Etiquetas y Excel', d.sinImprimir, d.sinImprimir === 1 ? 'pareja sin etiqueta impresa' : 'parejas sin etiqueta impresa', pend(d.sinImprimir),
                [ir('#emparejar', ro ? 'Ver parejas' : 'Imprimir etiquetas', !ro && d.sinImprimir > 0), ir('#inventario', 'Inventario'), ir('#excel', 'Excel')]));
        $('flAct').textContent = 'Actualizado ' + new Date().toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit' });
    }

    async function cargar() {
        const k = ++seq;
        $('flPasos').setAttribute('aria-busy', 'true');
        const d = await datos();
        if (k !== seq) return;
        $('flPasos').removeAttribute('aria-busy');
        if (!d) {
            $('flError').replaceChildren(P.error('No se pudieron leer los pendientes. Revisa la conexión con el servidor.', cargar));
            return;
        }
        pinta(d);
    }

    P.registrar('inicio', {
        montar(el) {
            sec = el;
            $('bFRef').addEventListener('click', cargar);
            document.addEventListener('caiquen:cambio', () => { if (sec.hidden) viejo = true; else cargar(); });
        },
        entrar() { viejo = false; cargar(); },
    });
})();
