/* caiquen_lote.js - «Pegar lista» (compartido por Recibir ECUMATICS y Emparejar) y selector de versión de las series sueltas.
 *   CQ.lote.crear({tipo: 'tarjetas'|'parejas', getLote(), sinConfig}) → {el, reiniciar()}
 *   CQ.versionCampo() → {campo, refrescar()}  (select Vxx + «Otra…» + vista previa del nombre; guarda en CQ.setVersion)
 * (CQ.copiar vive en caiquen.js.)
 * API: POST /api/caiquen/pcb/lote (ECUMATICS) · POST /api/caiquen/parejas/lote (ECUMATICS + Caiquén 212) · POST /api/caiquen/parejas/imprimir
 * Siempre en dos pasos: Revisar (confirmar=false, no escribe) y Registrar N válidas (confirmar=true). Los nombres se ven ECUMATICS_V…. */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon, api } = T;
    const CLAVE_LOTE = 'tqt.caiquen.lote';
    const MAX = { tarjetas: 1000, parejas: 1000 }, MAX_CHARS = 120000;
    let uid = 0;

    // estado → [texto, tono, ¿cuenta como válida?]
    const EST = {
        NUEVA: ['Nueva', 'ok', true], AGREGADA: ['Registrada', 'ok', false], VALIDA: ['Lista', 'ok', true],
        SIN_SERIE: ['Serie asignada por TQT', 'info', true], EMPAREJADA: ['Emparejada', 'ok', false],
        REPETIDA: ['Ya estaba', 'warn', false], DUPLICADA_EN_LOTE: ['Repetida en el lote', 'warn', false], SIN_CAMBIO: ['Ya emparejada', 'warn', false],
        INVALIDA: ['No válida', 'bad', false], CONFLICTO: ['Conflicto', 'bad', false], AJENA: ['Otro producto', 'bad', false],
    };
    const BIEN = new Set(['NUEVA', 'AGREGADA', 'VALIDA', 'SIN_SERIE', 'EMPAREJADA']);   // el resto va a «Con problemas»
    const estado = (r) => EST[r] || [r || '—', 'bad', false];
    const ver = (t) => P.ecumatics(String(t == null ? '' : t));

    const copiar = (texto, ok) => P.copiar(texto, ok);

    // ------------------------------------------------------------------ selector de versión
    function versionCampo() {
        const id = 'cqVer' + (++uid);
        const sel = h('select', { class: 'input', id, 'aria-describedby': id + 'Ay' });
        const otra = h('input', { class: 'input mono', type: 'text', maxlength: '4', inputmode: 'decimal', autocomplete: 'off', placeholder: 'Ej. 12', 'aria-label': 'Otra versión', hidden: '' });
        const ay = h('p', { class: 'ayuda', id: id + 'Ay', 'aria-live': 'polite' });
        const campo = h('div', { class: 'ver-campo' }, h('label', { for: id }, 'Versión de las series sueltas'), h('div', { class: 'man-fila' }, sel, otra), ay);
        let extra = [];
        function refrescar() {
            const actual = P.version();
            const vs = [...new Set(['11', '1', ...extra, actual])].sort((a, b) => parseFloat(b) - parseFloat(a));
            sel.replaceChildren(...vs.map((v) => h('option', { value: v }, 'V' + v)), h('option', { value: '__otra' }, 'Otra…'));
            sel.value = actual; otra.hidden = true;
            ay.textContent = `Una serie de 4 dígitos como 4 queda como ECUMATICS_V${actual}_0004. Un QR completo siempre manda su propia versión.`;
        }
        sel.addEventListener('change', () => {
            if (sel.value === '__otra') { otra.hidden = false; otra.value = ''; otra.focus(); return; }
            P.setVersion(sel.value);
        });
        const aplica = () => {
            if (P.setVersion(otra.value)) { otra.removeAttribute('aria-invalid'); return true; }
            otra.setAttribute('aria-invalid', 'true'); ay.textContent = 'La versión es un número de 1 o 2 cifras (por ejemplo 11) o con un decimal (1.1).'; return false;
        };
        otra.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); aplica(); } });
        otra.addEventListener('blur', () => { if (otra.value.trim()) aplica(); else refrescar(); });
        document.addEventListener('caiquen:version', refrescar);
        refrescar();
        Promise.resolve(P.resumen()).then((d) => { if (d && d.versiones) { extra = d.versiones.map((x) => String(x.version)).filter((v) => /^[0-9]{1,2}(\.[0-9])?$/.test(v)); refrescar(); } });
        return { campo, refrescar };
    }

    // ------------------------------------------------------------------ pegar lote
    function crear(cfg) {
        const tipo = cfg.tipo === 'parejas' ? 'parejas' : 'tarjetas', max = MAX[tipo];
        const url = tipo === 'parejas' ? '/api/caiquen/parejas/lote' : '/api/caiquen/pcb/lote';
        const id = 'cqLt' + (++uid);
        let res = null, filtro = 'todas', abierta = false, ocupado = false, pendientes = [], revisado = '';

        const ta = h('textarea', { class: 'input mono lt-ta', id, rows: '10', spellcheck: 'false', autocomplete: 'off', autocapitalize: 'characters', 'aria-describedby': id + 'Ay ' + id + 'N' });
        const cuenta = h('p', { class: 'lt-cuenta mono', id: id + 'N', 'aria-live': 'polite' });
        const ay = h('p', { class: 'ayuda', id: id + 'Ay' }, tipo === 'parejas'
            ? 'Una línea por pareja: la ECUMATICS y la serie del Caiquén 212 separadas por espacio, tab, coma o punto y coma (ej. 0004 12345). Usa - o SIN para un Caiquén 212 que no trae serie: TQT le asigna una (X00001…). Las líneas con # se ignoran.'
            : 'Una línea por ECUMATICS: el QR completo (ECUMATICS_V11_0004) o solo la serie de 1 a 4 dígitos (se usa la versión de «Opciones avanzadas»). Las líneas con # se ignoran.');
        let vc = null, inLote = null;
        if (!cfg.sinConfig) {
            vc = versionCampo();
            inLote = h('input', { class: 'input', type: 'text', maxlength: '60', autocomplete: 'off', list: 'dlLotes', id: id + 'L', placeholder: 'Ej. Marzo 2026' });
            try { inLote.value = localStorage.getItem(CLAVE_LOTE) || ''; } catch (e) { /* nada */ }
            inLote.addEventListener('change', () => { try { localStorage.setItem(CLAVE_LOTE, inLote.value.trim()); } catch (e) { /* nada */ } });
        }
        const lote = () => (cfg.getLote ? cfg.getLote() : (inLote ? inLote.value.trim() : ''));
        let fw = null, cImp = null, cSin = null, cAlta = null;
        const chk = (txt, marcado, ayuda) => { const i = h('input', { type: 'checkbox' }); i.checked = marcado; return { i, el: h('label', { class: 'cqep-chk lt-chk' }, i, h('span', null, txt, ayuda ? h('small', null, ayuda) : null)) }; };
        let opciones = [];
        if (tipo === 'parejas') {
            fw = h('input', { class: 'input mono', type: 'text', maxlength: '40', autocomplete: 'off', spellcheck: 'false', id: id + 'F' });
            cImp = chk('Imprimir etiquetas', true); cSin = chk('Las líneas sin serie son Caiquén 212 sin serie', false, 'Reciben una serie asignada por TQT (X00001…) que se imprime en la etiqueta.');
            cAlta = chk('Registrar las ECUMATICS que no existan', true, 'Se marcan como «ECUMATICS nueva» en la revisión: cuidado con erratas.');
            opciones = [h('div', { class: 'field' }, h('label', { for: id + 'F' }, 'Firmware del Caiquén 212 ', h('span', { class: 'opcional' }, '(opcional)')), fw), cImp.el, cSin.el, cAlta.el];
        }

        const bRev = h('button', { class: 'btn btn-primary', type: 'button', onclick: () => revisar() }, icon('search'), 'Revisar');
        const bLimpia = h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => reiniciar(true) }, 'Limpiar');
        const zonaRes = h('div', { class: 'lt-res', 'aria-live': 'polite' });
        const zonaPend = h('div', { class: 'lt-pend' });

        const izq = h('div', { class: 'lt-izq' },
            h('div', { class: 'field' }, h('label', { for: id }, tipo === 'parejas' ? 'Parejas (una por línea)' : 'ECUMATICS (una por línea)'), ta, cuenta, ay),
            vc ? vc.campo : null,
            inLote ? h('div', { class: 'field' }, h('label', { for: id + 'L' }, 'Lote de recepción'), inLote) : null,
            ...opciones,
            h('div', { class: 'lt-botones' }, bRev, bLimpia));
        const der = h('div', { class: 'lt-der' }, zonaRes, zonaPend);
        const el = h('div', { class: 'lt' }, izq, der);

        // ---- contador de líneas
        const lineas = () => ta.value.split(/\r\n|\r|\n/).filter((l) => { const t = l.replace(/^﻿/, '').trim(); return t && !t.startsWith('#'); });
        function pintaCuenta() {
            const n = lineas().length, largo = ta.value.length, mal = n > max || largo > MAX_CHARS;
            cuenta.textContent = `${n} / ${max} líneas` + (largo > MAX_CHARS ? ` · ${largo} / ${MAX_CHARS} caracteres` : '');
            cuenta.dataset.k = mal ? 'bad' : '';
            bRev.disabled = ocupado || n === 0 || mal;
            return { n, mal };
        }
        ta.addEventListener('input', () => {
            pintaCuenta();
            if (res && ta.value !== revisado) { if (res.confirmado) { res = null; zonaRes.replaceChildren(); } else pintaRes(); }
        });

        function cuerpo(confirmar) {
            const b = { texto: ta.value, version: P.version(), lote: lote(), confirmar };
            if (tipo === 'parejas') Object.assign(b, { fw: fw.value.trim() || null, alta_tarjeta: cAlta.i.checked, vacia_es_sin_serie: cSin.i.checked, imprimir: cImp.i.checked });
            return b;
        }
        const validas = () => (res ? res.items.filter((x) => estado(x.resultado)[2]).length : 0);
        const cambiado = () => !!res && !res.confirmado && ta.value !== revisado;

        async function enviar(confirmar) {
            if (ocupado) return;
            ocupado = true; pintaCuenta(); pintaRes(confirmar ? 'Registrando…' : 'Revisando…');
            const r = await api(url, { method: 'POST', body: cuerpo(confirmar), timeout: 60000 });
            ocupado = false; pintaCuenta();
            if (!r.ok) {
                zonaRes.replaceChildren(P.error(P.falla(r, 'No se pudo procesar la lista'), () => enviar(confirmar)));
                return;
            }
            res = r.data; revisado = ta.value;
            if (res.confirmado) {
                P.cambio();
                const imp = res.impresion;
                if (imp && imp.pendientes && imp.pendientes.length) pendientes = imp.pendientes.slice();
                pintaPend(imp && imp.mensaje);
                if (res.items.some((x) => ['AGREGADA', 'EMPAREJADA'].includes(x.resultado))) P.sonar.ok(); else P.sonar.dup();
            }
            filtro = res.confirmado && res.items.some((x) => !BIEN.has(x.resultado)) ? 'problemas' : 'todas';
            abierta = res.items.length <= 5 || res.items.some((x) => !BIEN.has(x.resultado));   // corta o con problemas: se ve; si no, plegada
            pintaRes();
        }
        const revisar = () => { if (pintaCuenta().mal || !lineas().length) return; pendientes = []; pintaPend(); enviar(false); };

        // ---- resultados
        function chips(r) {
            const m = r.resumen || {}, c = r.confirmado, lista = [];
            const add = (n, txt, k) => { if (n) lista.push(h('span', { class: 'lt-chip', 'data-k': k }, h('b', { class: 'mono' }, String(n)), ' ' + txt)); };
            if (tipo === 'parejas') {
                add(c ? m.emparejadas : m.validas, c ? 'emparejadas' : 'listas', 'ok');
                if (m.asignadas && m.primera_asignada) add(m.asignadas, (m.asignadas === 1 ? 'recibirá ' : 'recibirán ') + (m.primera_asignada === m.ultima_asignada ? m.primera_asignada : `${m.primera_asignada}–${m.ultima_asignada}`), 'info');
                else add(m.sin_serie, 'con serie asignada por TQT', 'info');
                add(m.tarjetas_nuevas, 'ECUMATICS nuevas', 'info');
                add(m.repetidas, 'repetidas en el lote', 'warn'); add(m.ya_emparejadas, 'ya emparejadas', 'warn');
                add(m.conflictos, 'en conflicto', 'bad'); add(m.invalidas, 'no válidas', 'bad');
            } else {
                add(c ? m.agregadas : m.nuevas, c ? 'registradas' : 'nuevas', 'ok');
                add(m.repetidas, 'ya estaban', 'warn'); add(m.duplicadas_en_lote, 'repetidas en el lote', 'warn'); add(m.invalidas, 'no válidas', 'bad');
            }
            return h('div', { class: 'lt-chips' }, lista);
        }
        function fila(x) {
            const [txt, k] = estado(x.resultado);
            const tarj = x.tarjeta ? ver(x.tarjeta) : '';
            return h('tr', { 'data-k': k },
                h('td', { class: 'lt-n mono', 'data-label': '#' }, String(x.linea)),
                h('td', { class: 'mono lt-txt', 'data-label': 'Texto' }, ver(x.texto)),
                h('td', { class: 'mono', 'data-label': 'ECUMATICS' }, tarj || ver(x.etiqueta) || '—',
                    x.tarjeta_nueva ? h('span', { class: 'lt-nueva' }, 'ECUMATICS nueva') : null),
                tipo === 'parejas' ? h('td', { class: 'mono', 'data-label': 'Caiquén 212' }, x.serie ? x.serie + (x.serie_origen === 'interna' ? ' · asignada por TQT' : ' · la trae') : '—') : null,
                h('td', { 'data-label': 'Estado' }, h('span', { class: 'lt-est', 'data-k': k }, txt)),
                h('td', { class: 'lt-msg', 'data-label': 'Mensaje' }, x.mensaje || ''));
        }
        function pintaRes(ocupadoTxt) {
            if (ocupadoTxt) { zonaRes.setAttribute('aria-busy', 'true'); zonaRes.replaceChildren(h('div', { class: 'tp-carga' }, h('span', { class: 'tp-giro', 'aria-hidden': 'true' }), ocupadoTxt)); return; }
            zonaRes.removeAttribute('aria-busy');
            if (!res) { zonaRes.replaceChildren(h('p', { class: 'lt-vacio' }, 'Pega las líneas y pulsa Revisar. Nada se guarda hasta que confirmes.')); return; }
            const todos = res.items || [];
            const items = filtro === 'problemas' ? todos.filter((x) => !BIEN.has(x.resultado)) : filtro === 'validas' ? todos.filter((x) => BIEN.has(x.resultado)) : todos;
            const nProb = todos.filter((x) => !BIEN.has(x.resultado)).length, n = validas(), viejo = cambiado();
            const filtros = h('div', { class: 'lt-filtros', role: 'group', 'aria-label': 'Filtrar líneas' },
                ...[['todas', `Todas (${todos.length})`], ['validas', `Válidas (${todos.length - nProb})`], ['problemas', `Con problemas (${nProb})`]].map(([k, t]) =>
                    h('button', { class: 'lt-f', type: 'button', 'aria-pressed': String(filtro === k), onclick: () => { filtro = k; pintaRes(); } }, t)));
            const cols = ['#', 'Texto', 'ECUMATICS', ...(tipo === 'parejas' ? ['Caiquén 212'] : []), 'Estado', 'Mensaje'];
            const tabla = items.length
                ? h('div', { class: 'lt-tabla' }, h('table', null, h('thead', null, h('tr', null, cols.map((c) => h('th', { scope: 'col' }, c)))), h('tbody', null, items.map(fila))))
                : h('p', { class: 'lt-vacio' }, 'Ninguna línea en este filtro.');
            const det = P.plegable({ titulo: `Detalle de las ${todos.length} líneas`, abierto: abierta }, filtros, tabla);
            det.addEventListener('toggle', () => { abierta = det.open; });
            const acc = res.confirmado
                ? h('div', { class: 'lt-acc' },
                    nProb ? h('button', { class: 'btn', type: 'button', onclick: () => copiar(todos.filter((x) => !BIEN.has(x.resultado)).map((x) => x.texto).join('\n'), 'Líneas con problemas copiadas') }, icon('paste'), 'Copiar líneas con problemas') : null,
                    h('button', { class: 'btn btn-primary', type: 'button', onclick: () => reiniciar(true) }, icon('plus'), 'Nueva lista'))
                : h('div', { class: 'lt-acc' },
                    viejo ? h('p', { class: 'lt-aviso' }, 'El texto cambió: vuelve a pulsar Revisar.') : null,
                    h('button', { class: 'btn btn-primary', type: 'button', disabled: ocupado || viejo || n === 0, onclick: () => enviar(true) }, icon('check'), `Registrar ${n} ${tipo === 'parejas' ? (n === 1 ? 'pareja' : 'parejas') : (n === 1 ? 'ECUMATICS' : 'ECUMATICS')}`));
            zonaRes.replaceChildren(...[   // replaceChildren no ignora null (pintaba «null»): se filtra
                h('h2', { class: 'lt-t' }, res.confirmado ? 'Resultado' : 'Vista previa'),
                res.confirmado ? null : h('p', { class: 'ayuda' }, 'Todavía no se guardó nada. El servidor vuelve a comprobar todo al registrar.'),
                chips(res), det, acc].filter(Boolean));
        }

        function pintaPend(msg) {
            const n = pendientes.length;
            if (!n && !msg) { zonaPend.replaceChildren(); return; }
            zonaPend.replaceChildren(h('div', { class: 'lt-aviso-caja', 'data-k': n ? 'warn' : '' },
                msg ? h('p', null, msg) : null,
                n ? h('button', { class: 'btn', type: 'button', onclick: imprimirPend }, icon('printer'), `Imprimir pendientes (${n})`) : null));
        }
        async function imprimirPend() {
            if (!pendientes.length || ocupado) return;
            ocupado = true;
            const r = await api('/api/caiquen/parejas/imprimir', { method: 'POST', body: { ids: pendientes.slice(0, 200) } });
            ocupado = false;
            if (!r.ok) { T.toast(P.falla(r, 'No se pudo imprimir; la DYMO no está disponible'), { kind: 'bad' }); return; }
            const d = r.data || {};
            pendientes = Array.isArray(d.pendientes) ? d.pendientes : [];
            T.toast(`${d.enviadas || 0} etiquetas enviadas a la DYMO`, { kind: pendientes.length ? 'warn' : 'ok' });
            pintaPend(d.mensaje);
        }

        function reiniciar(foco) {
            ta.value = ''; res = null; revisado = ''; filtro = 'todas'; pendientes = [];
            pintaCuenta(); pintaRes(); pintaPend();
            if (foco) ta.focus();
        }
        pintaCuenta(); pintaRes();
        /** v1.4.136: el modo Rango llena el texto y revisa en el mismo paso (misma vista previa y misma confirmación). */
        function cargar(texto) { ta.value = texto; const c = pintaCuenta(); if (c.n && !c.mal) revisar(); }
        return { el, reiniciar, enfocar: () => ta.focus(), cargar };
    }

    P.versionCampo = versionCampo;
    P.lote = { crear };
})();
