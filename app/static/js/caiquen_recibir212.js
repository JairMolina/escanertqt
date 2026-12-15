/* caiquen_recibir212.js - Recibir Caiquén 212 (paso 3 del flujo): Caiquén 212 que llegan sin su ECUMATICS, «Por cantidad» o «Pegar lista».
 * La serie impresa (5 dígitos) se TECLEA; a los que no la traen TQT les asigna la siguiente (X00008…).
 * API: GET /api/caiquen/212/siguiente-serie (lectura, sin reservar; si el servidor no lo tiene, se oculta) ·
 *      POST /api/caiquen/212/lote {series[], fw, lote, confirmar} → vista previa (confirmar=false) y registro (true).
 * Los 212 se emparejan después en Emparejar. */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon, api } = T;
    const $ = (id) => document.getElementById(id);
    const CLAVE_LOTE = 'tqt.caiquen.lote', MAX = 1000;
    const SERIE_RE = /^\d{5}$/;
    const EST = { VALIDA: ['Lista', 'ok'], SIN_SERIE: ['Serie asignada por TQT', 'info'], REGISTRADA: ['Registrado', 'ok'], CONFLICTO: ['Conflicto', 'bad'],
        DUPLICADA_EN_LOTE: ['Repetida en la lista', 'warn'], INVALIDA: ['No válida', 'bad'] };
    const BUENAS = new Set(['VALIDA', 'SIN_SERIE', 'REGISTRADA']);
    let sec = null, modo = 'cantidad', ocupado = false, vista = null;

    const ayuda = (txt, k) => { const e = $('r2Ay'); e.textContent = txt || ''; e.dataset.k = k || ''; };
    const olvidaVista = () => { vista = null; $('r2Vista').replaceChildren(); };
    const filas = () => [...document.querySelectorAll('#r2Tabla tbody tr')];

    // ------------------------------------------------------------------ siguiente serie asignada
    async function siguiente() {
        const r = await api('/api/caiquen/212/siguiente-serie'), s = r.ok && r.data && r.data.serie;
        $('r2SigN').textContent = s || '';
        $('r2Sig').hidden = !s;   // el servidor no lo ofrece (404): se oculta sin romper
        return s || '';
    }

    const pintaConf = () => { $('r2ConfR').textContent = `${$('r2Lote').value.trim() || 'Sin lote'} · ${$('r2Fw').value.trim() ? 'FW ' + $('r2Fw').value.trim() : 'sin firmware'}`; };

    // ------------------------------------------------------------------ entrada de series
    /** Series para el servidor: '' = no trae serie. null si hay una mal escrita (ya enfocada y avisada). */
    function leeSeries() {
        if (modo === 'lista') {
            const out = [], lineas = $('r2Ta').value.split(/\r\n|\r|\n/);
            for (const l of lineas) {
                const t = l.replace(/^﻿/, '').trim();
                if (!t || t.startsWith('#')) continue;
                if (/^(-|sin|sin serie)$/i.test(t)) { out.push(''); continue; }
                if (!SERIE_RE.test(t)) { $('r2Ta').setAttribute('aria-invalid', 'true'); ayuda(`«${t.slice(0, 20)}» no es una serie: son 5 dígitos, o - si no trae serie.`, 'bad'); $('r2Ta').focus(); return null; }
                out.push(t);
            }
            return out;
        }
        const out = [], f = filas();
        for (let i = 0; i < f.length; i++) {
            const ser = f[i].querySelector('.rr-ser'), s = ser.value.trim(), sin = f[i].querySelector('.rr-sin-chk').checked;
            if (!sin && s && !SERIE_RE.test(s)) { ser.setAttribute('aria-invalid', 'true'); P.despliega(ser); ayuda(`Caiquén 212 ${i + 1}: la serie son 5 dígitos. Si no trae serie, marca «No trae serie».`, 'bad'); ser.focus(); return null; }
            out.push(sin ? '' : s);   // vacía sin marcar también se toma como «no trae serie»
        }
        return out;
    }
    function cuenta() {
        let n = 0, con = 0;
        if (modo === 'lista') {
            const l = $('r2Ta').value.split(/\r\n|\r|\n/).map((x) => x.trim()).filter((x) => x && !x.startsWith('#'));
            n = l.length; con = l.filter((x) => SERIE_RE.test(x)).length;
        } else {
            const f = filas(); n = f.length;
            con = f.filter((tr) => tr.querySelector('.rr-ser').value.length === 5 && !tr.querySelector('.rr-sin-chk').checked).length;
        }
        $('r2Filas').hidden = !filas().length;
        $('r2Res').textContent = n ? `${n} en total · ${con} con serie · ${n - con} sin serie` : '';
        $('r2Revisar').disabled = ocupado || n === 0 || n > MAX;
        if (n > MAX) ayuda(`Son demasiados: el máximo por envío es ${MAX}.`, 'bad');
        return n;
    }
    function siguienteFila(el) {
        const l = [...document.querySelectorAll('#r2Tabla .rr-ser:not(:disabled)')], i = l.indexOf(el);
        (l[i + 1] || el).focus();
    }
    function filaNueva(pos) {
        const ser = h('input', { class: 'input mono rr-ser', type: 'text', inputmode: 'numeric', maxlength: '5', autocomplete: 'off', 'aria-label': `Serie del Caiquén 212 número ${pos}` });
        const sin = h('input', { type: 'checkbox', class: 'rr-sin-chk', 'aria-label': `Caiquén 212 número ${pos}: no trae serie` });
        ser.addEventListener('input', () => { ser.value = ser.value.replace(/\D/g, '').slice(0, 5); ser.removeAttribute('aria-invalid'); if (ser.value) sin.checked = false; olvidaVista(); cuenta(); });
        ser.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); siguienteFila(ser); } });
        sin.addEventListener('change', () => { if (sin.checked) ser.value = ''; ser.disabled = sin.checked; olvidaVista(); cuenta(); if (!sin.checked) ser.focus(); });
        return h('tr', null,
            h('td', { class: 'mono rr-pos', 'data-label': 'N.º' }, String(pos)),
            h('td', { 'data-label': 'Serie' }, ser),
            h('td', { 'data-label': 'Sin serie' }, h('label', { class: 'rr-sin' }, sin, h('span', null, 'No trae serie'))));
    }
    function generar() {
        const n = parseInt($('r2N').value, 10);
        if (!(n >= 1 && n <= MAX)) { ayuda(`Cuántos llegaron: de 1 a ${MAX}.`, 'bad'); $('r2N').setAttribute('aria-invalid', 'true'); $('r2N').focus(); return; }
        $('r2N').removeAttribute('aria-invalid');
        olvidaVista();
        const f = Array.from({ length: n }, (_, i) => filaNueva(i + 1));
        $('r2Tabla').replaceChildren(h('table', { class: 'rr-t' },
            h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'N.º'), h('th', { scope: 'col' }, 'Serie del Caiquén 212'), h('th', { scope: 'col' }, 'Sin serie'))),
            h('tbody', null, f)));
        ayuda('Teclea la serie de los que la traen (Enter pasa al siguiente). Marca «No trae serie» en los demás.');
        $('r2Filas').open = true;
        cuenta();
        f[0].querySelector('.rr-ser').focus();
    }

    // ------------------------------------------------------------------ revisar y registrar
    async function enviar(confirmar) {
        if (ocupado || P.soloLectura()) return;
        const series = leeSeries();
        if (series === null) return;
        if (!series.length) { ayuda(modo === 'lista' ? 'Pega al menos una serie.' : 'Genera primero las filas.', 'bad'); return; }
        ocupado = true; cuenta();
        $('r2Vista').replaceChildren(h('div', { class: 'tp-carga' }, h('span', { class: 'tp-giro', 'aria-hidden': 'true' }), confirmar ? 'Registrando…' : 'Revisando…'));
        const r = await api('/api/caiquen/212/lote', { method: 'POST', body: { series, fw: $('r2Fw').value.trim() || null, lote: $('r2Lote').value.trim(), confirmar }, timeout: 60000 });
        ocupado = false; cuenta();
        if (!r.ok) { $('r2Vista').replaceChildren(); ayuda(P.falla(r, 'No se pudo procesar la lista'), 'bad'); return; }
        ayuda('');
        vista = r.data;
        $('r2Filas').open = false;   // ya revisadas: se pliegan para dejar a la vista el resultado
        if (confirmar) {
            P.sonar.ok(); P.cambio(); siguiente();
            $('r2Tabla').replaceChildren(); $('r2Ta').value = ''; cuenta();
        }
        pinta();
        const t = $('r2Vista').querySelector('h2'); if (t) { t.tabIndex = -1; t.focus({ preventScroll: true }); t.scrollIntoView({ block: 'start' }); }
    }

    /** Resumen llano: usa `resumen` del servidor y, si falta un dato, lo calcula de las filas. */
    function resumen(d) {
        const it = d.items || [], m = d.resumen || {};
        const asig = it.filter((x) => x.serie_origen === 'interna' && BUENAS.has(x.resultado));
        const num = (k, calc) => (typeof m[k] === 'number' ? m[k] : calc);
        const trae = num('traen_serie', it.filter((x) => x.serie_origen === 'fabricante' && BUENAS.has(x.resultado)).length);
        const asignadas = num('asignadas', asig.length);
        return {
            trae, asignadas, conflictos: num('conflictos', it.filter((x) => x.resultado === 'CONFLICTO').length),
            invalidas: num('invalidas', it.filter((x) => x.resultado === 'INVALIDA').length),
            repetidas: it.filter((x) => x.resultado === 'DUPLICADA_EN_LOTE').length,
            primera: m.primera_asignada || (asig[0] && asig[0].serie) || '', ultima: m.ultima_asignada || (asig.length && asig[asig.length - 1].serie) || '',
            validas: it.filter((x) => BUENAS.has(x.resultado)).length, asig: asig.map((x) => x.serie),
        };
    }
    function frase(c, hecho) {
        const rango = c.primera ? (c.primera === c.ultima ? c.primera : `${c.primera}–${c.ultima}`) : '';
        const p = [`${c.trae} ${hecho ? (c.trae === 1 ? 'traía serie' : 'traían serie') : (c.trae === 1 ? 'trae serie' : 'traen serie')}`];
        p.push(c.asignadas ? `${c.asignadas} ${hecho ? (c.asignadas === 1 ? 'recibió' : 'recibieron') : (c.asignadas === 1 ? 'recibirá' : 'recibirán')} ${rango || 'serie asignada por TQT'}` : '0 con serie asignada');
        p.push(`${c.conflictos} en conflicto`);
        if (c.invalidas) p.push(`${c.invalidas} no ${c.invalidas === 1 ? 'válido' : 'válidos'}`);
        if (c.repetidas) p.push(`${c.repetidas} ${c.repetidas === 1 ? 'repetido' : 'repetidos'} en la lista`);
        return p.join(' · ');
    }
    function pinta() {
        const d = vista;
        if (!d) { $('r2Vista').replaceChildren(); return; }
        const c = resumen(d), hecho = !!d.confirmado, items = d.items || [];
        const tabla = h('div', { class: 'lt-tabla' }, h('table', null,
            h('caption', { class: 'sr-only' }, hecho ? 'Caiquén 212 registrados' : 'Vista previa de los Caiquén 212'),
            h('thead', null, h('tr', null, ['N.º', 'Serie', 'Origen', 'Estado', 'Mensaje'].map((x) => h('th', { scope: 'col' }, x)))),
            h('tbody', null, items.map((x) => {
                const [txt, k] = EST[x.resultado] || [x.resultado || '—', 'bad'];
                const origen = x.serie ? (x.serie_origen === 'interna' ? 'asignada por TQT' : 'la trae') : '';
                return h('tr', { 'data-k': k },
                    h('td', { class: 'lt-n mono', 'data-label': 'N.º' }, String(x.linea)),
                    h('td', { class: 'mono', 'data-label': 'Serie' }, x.serie ? h('b', null, x.serie) : '—'),
                    h('td', { 'data-label': 'Origen' }, origen || '—'),
                    h('td', { 'data-label': 'Estado' }, h('span', { class: 'lt-est', 'data-k': k }, txt)),
                    h('td', { class: 'lt-msg', 'data-label': 'Mensaje' }, x.mensaje || ''));
            }))));
        const filasV = P.plegable({ titulo: `Detalle de las ${items.length} filas`, abierto: items.length <= 5 || !!(c.conflictos || c.invalidas || c.repetidas) }, tabla);
        let acc;
        if (hecho) {
            const n = c.validas;
            acc = h('div', { class: 'lt-acc' },
                c.asig.length ? h('button', { class: 'btn', type: 'button', onclick: () => P.copiar(c.asig.join('\n'), 'Series asignadas copiadas') }, icon('paste'), `Copiar series asignadas (${c.asig.length})`) : null,
                h('a', { class: 'btn', href: '#emparejar' }, icon('link'), 'Ir a Emparejar'),
                h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { olvidaVista(); $('r2N').value = ''; ayuda(''); (modo === 'lista' ? $('r2Ta') : $('r2N')).focus(); } }, icon('plus'), 'Registrar más'));
            $('r2Vista').replaceChildren(h('h2', { class: 'lt-t' }, `Listo: ${n} Caiquén 212 registrados`),
                h('p', { class: 'ayuda' }, frase(c, true) + '.'),
                c.asig.length ? h('p', { class: 'ayuda' }, `Pon la serie asignada (${c.asig.length === 1 ? c.asig[0] : c.primera + '–' + c.ultima}) en una etiqueta del Caiquén 212: la etiqueta DYMO con QR se imprime al emparejar.`) : null,
                filasV, acc);
            return;
        }
        const n = c.validas;
        acc = h('div', { class: 'lt-acc' },
            c.conflictos || c.invalidas || c.repetidas ? h('p', { class: 'lt-aviso', role: 'status' }, 'Las líneas en conflicto, no válidas o repetidas no se registran. Corrígelas y vuelve a revisar si las necesitas.') : null,
            h('button', { class: 'btn btn-primary', type: 'button', disabled: ocupado || n === 0, onclick: () => enviar(true) }, icon('check'), `Registrar ${n} Caiquén 212`));
        $('r2Vista').replaceChildren(h('h2', { class: 'lt-t' }, 'Vista previa'),
            h('p', { class: 'ayuda' }, 'Todavía no se guardó nada. El servidor vuelve a comprobar todo al registrar.'),
            h('p', { class: 'r2-frase', role: 'status' }, frase(c, false)), filasV, acc);
    }

    // ------------------------------------------------------------------ modos
    function aplica() {
        sec.querySelectorAll('.rc-op').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.modo === modo)));
        $('r2Cantidad').hidden = modo !== 'cantidad';
        $('r2Lista').hidden = modo !== 'lista';
        olvidaVista(); ayuda('');
        cuenta();
    }

    P.registrar('recibir212', {
        montar(el) {
            sec = el;
            sec.querySelectorAll('.rc-op').forEach((b) => b.addEventListener('click', () => { modo = b.dataset.modo; aplica(); b.focus(); }));
            const inLote = $('r2Lote');
            try { inLote.value = localStorage.getItem(CLAVE_LOTE) || ''; } catch (e) { /* nada */ }
            inLote.addEventListener('change', () => { try { localStorage.setItem(CLAVE_LOTE, inLote.value.trim()); } catch (e) { /* nada */ } olvidaVista(); });
            $('r2Fw').addEventListener('input', () => { olvidaVista(); pintaConf(); });
            inLote.addEventListener('input', pintaConf);
            $('r2Gen').addEventListener('click', generar);
            $('r2N').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); generar(); } });
            $('r2Ta').addEventListener('input', () => { $('r2Ta').removeAttribute('aria-invalid'); olvidaVista(); ayuda(''); cuenta(); });
            $('r2Revisar').addEventListener('click', () => enviar(false));
            document.addEventListener('caiquen:cambio', () => { if (!sec.hidden) siguiente(); });
            aplica();
        },
        entrar() {
            try { $('r2Lote').value = localStorage.getItem(CLAVE_LOTE) || $('r2Lote').value; } catch (e) { /* nada */ }
            pintaConf();
            siguiente();
        },
    });
})();
