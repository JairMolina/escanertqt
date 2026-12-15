/* caiquen_recibir.js - Pestaña Recibir: alta de placas Caiquén por QR, lector USB o serie tecleada (POST /api/caiquen/escanear).
 * Lote por dispositivo (localStorage), contador de recibidas hoy (GET /api/caiquen/resumen → hoy) e historial de la sesión
 * (sessionStorage, se borra al cerrar sesión).
 * Segmentos «Tarjetas ECUMATICS / Caiquén 212» × «Una por una / Pegar lote» (localStorage), versión de las series sueltas (CQ.version),
 * 212 una por una (tarjeta + serie de 5 dígitos o «No trae serie» → POST /api/caiquen/parejas/lote) y Pegar lote (caiquen_lote.js). */
(function () {
    'use strict';
    const T = window.TQT, P = window.CQ;
    const { h, icon, api } = T;
    const $ = (id) => document.getElementById(id);
    const CLAVE = 'tqt.caiquen.historial', CLAVE_LOTE = 'tqt.caiquen.lote', CLAVE_TIPO = 'tqt.caiquen.recibir.tipo', CLAVE_MODO = 'tqt.caiquen.recibir.modo', MAX = 12;
    const ORIGEN = { camara: 'Cámara', manual: 'Escrito a mano', remoto: 'Celular vinculado' };
    const RES = { AGREGADA: ['ok', 'registrada'], REPETIDA: ['warn', 'ya estaba registrada'], INVALIDA: ['bad', ''] };
    let sec = null, tipo = 'tarjetas', modo = 'uno', tarj = null, ocupado212 = false, lotePanel = null, lotePanelTipo = '';

    function leeHist() {
        try { const a = JSON.parse(sessionStorage.getItem(CLAVE) || '[]'); return Array.isArray(a) ? a.slice(0, MAX) : []; } catch (e) { return []; }
    }
    function guardaHist() { try { sessionStorage.setItem(CLAVE, JSON.stringify(hist)); } catch (e) { /* modo privado: queda en memoria */ } }
    let hist = leeHist();
    const fmtHora = (ms) => { try { return new Date(ms).toLocaleTimeString('es-MX', { hour: '2-digit', minute: '2-digit', second: '2-digit' }); } catch (e) { return ''; } };

    async function copiar(texto) {
        let ok = false;
        try { if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(texto); ok = true; } } catch (e) { ok = false; }
        if (!ok) {
            const ta = h('textarea', { readonly: '', style: 'position:fixed;top:-100px;opacity:0' }); ta.value = texto;
            document.body.appendChild(ta); ta.select();
            try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
            ta.remove();
        }
        T.toast(ok ? 'Código copiado' : 'No se pudo copiar. Mantén presionado el código para copiarlo.', { kind: ok ? 'ok' : 'warn' });
    }

    function pintaUltimo(animar) {
        const u = hist[0], box = $('ultimo');
        box.dataset.vacio = u ? '0' : '1';
        $('uCodigo').textContent = u ? u.codigo : 'Aún no hay lecturas';
        $('uOrigen').textContent = u ? ORIGEN[u.origen] || '' : '';
        $('uHora').textContent = u ? fmtHora(u.t) + (u.veces > 1 ? ` · leído ${u.veces} veces` : '') : '';
        $('bCopiar').disabled = !u;
        if (animar) { box.classList.remove('nuevo'); void box.offsetWidth; box.classList.add('nuevo'); }
    }
    function pintaLista() {
        $('hLista').replaceChildren(...hist.map((x) => h('li', null,
            h('div', { class: 'dato' },
                h('span', { class: 'cod', title: x.codigo }, x.codigo),
                h('span', { class: 'meta' }, fmtHora(x.t) + ' · ' + (ORIGEN[x.origen] || ''),
                    x.veces > 1 ? h('span', { class: 'veces' }, ` · ×${x.veces}`) : null)),
            h('button', { class: 'iconbtn', type: 'button', 'aria-label': 'Copiar ' + x.codigo, title: 'Copiar código', onclick: () => copiar(x.codigo) }, icon('paste')))));
        $('hVacio').hidden = hist.length > 0;
        $('bVaciar').hidden = hist.length === 0;
        $('hCuenta').textContent = hist.length ? `(${hist.length})` : '';
    }
    async function pintaHoy() {
        const d = await P.resumen();
        $('rHoyN').textContent = d && typeof d.hoy === 'number' ? String(d.hoy) : '–';
        $('rHoy').title = d ? '' : 'No se pudo leer el conteo del servidor';
    }

    function pintaEstado(k, txt) { const e = $('uEstado'); e.hidden = !txt; e.dataset.k = k; e.textContent = txt; }

    async function darDeAlta(codigo) {
        if (P.soloLectura()) { pintaEstado('bad', 'Tu rol es de consulta: no puedes registrar placas.'); return { ok: false, texto: 'Rol de consulta: no puede registrar placas' }; }
        const otro = P.ajeno(codigo);
        if (otro) { pintaEstado('bad', otro); P.sonar.mal(); return { ok: false, texto: otro }; }
        pintaEstado('', 'Registrando…');
        const r = await api('/api/caiquen/escanear', { method: 'POST', body: { codigo, lote: $('loteSl').value.trim(), version: P.version() } });
        const vigente = !hist[0] || hist[0].codigo === codigo;   // si ya llegó otra lectura, no se pinta esta
        if (!r.ok) {
            const msg = (r.error || 'No se pudo registrar.') + ' Revisa la conexión y vuelve a leer el código.';
            if (vigente) { pintaEstado('bad', msg); P.sonar.mal(); }
            return { ok: false, texto: msg };
        }
        const d = r.data || {}, [k, txt] = RES[d.resultado] || ['bad', ''];
        const texto = d.pcb ? `${P.ecu(d.pcb)} · ${txt}${d.pcb.lote ? ' · lote ' + d.pcb.lote : ''}` : (d.mensaje || 'Código no válido');
        if (vigente) { pintaEstado(k, texto); if (k === 'bad') P.sonar.mal(); }
        if (d.resultado === 'AGREGADA') { P.cambio(); }
        return { ok: k !== 'bad', texto };
    }

    /** Registra una lectura: si ya estaba, sube al inicio y cuenta otra vez (aviso de repetido). */
    function registrar(texto, origen) {
        if (modo !== 'uno') return { ok: false, texto: 'Estás en «' + (modo === 'lote' ? 'Pegar lote' : 'Rango de lote') + '»: cambia a «Una por una» para escanear.' };
        if (tipo === '212') return leer212(texto, origen);
        const codigo = origen === 'manual' ? P.normal(texto) : String(texto || '').replace(/[\r\n\t]+/g, ' ').trim().slice(0, 300);
        if (!codigo) return false;
        const i = hist.findIndex((x) => x.codigo === codigo);
        const previo = i >= 0 ? hist.splice(i, 1)[0] : null;
        hist.unshift({ codigo, origen, t: Date.now(), veces: previo ? (previo.veces || 1) + 1 : 1 });
        hist = hist.slice(0, MAX);
        guardaHist();
        pintaUltimo(true); pintaLista();
        if (previo) P.sonar.dup(); else P.sonar.ok();
        return darDeAlta(codigo);   // promesa {ok, texto} (la usa el botón de escaneo)
    }


    // ------------------------------------------------------------------ Caiquén 212 una por una
    const SERIE_RE = /^\d{5}$/;
    const finTxt = (t) => String(t).replace(/[.\s]+$/, '') + '.';
    function pinta212Msg(k, txt) { const e = $('r212Msg'); e.hidden = !txt; e.dataset.k = k; e.textContent = txt; }
    function valida212() { $('r212Ok').disabled = ocupado212 || !tarj || !SERIE_RE.test($('r212Serie').value.trim()); }
    function pinta212Sel() {
        $('r212Sel').replaceChildren(tarj
            ? h('span', { class: 'cqep-chip-sel' }, h('b', { class: 'mono' }, tarj.nombre),
                h('button', { class: 'cqep-x', type: 'button', 'aria-label': `Quitar ${tarj.nombre}`, onclick: () => { tarj = null; pinta212Sel(); $('manCod').focus(); } }, icon('x')))
            : h('span', { class: 'cqep-vacia' }, 'Aún no hay tarjeta: escanéala o escríbela arriba'));
        valida212();
    }
    /** Paso 1: la tarjeta ECUMATICS (cámara, USB, celular o a mano) → foco a la serie del 212. */
    function leer212(texto) {
        const codigo = P.normal(String(texto || ''));
        if (!codigo) return { ok: false, texto: 'Código vacío' };
        const otro = P.ajeno(codigo);
        if (otro) { pinta212Msg('bad', otro); P.sonar.mal(); return { ok: false, texto: otro }; }
        tarj = { codigo, nombre: P.ecumatics(codigo) };
        pinta212Msg('', ''); P.sonar.ok(); pinta212Sel();
        $('r212Serie').focus();
        return { ok: true, texto: `${tarj.nombre} lista: falta la serie del Caiquén 212` };
    }
    /** Paso 2: serie de 5 dígitos o «No trae serie» → lote de 1 línea con confirmar=true. */
    async function enviar212(sinSerie) {
        if (ocupado212 || P.soloLectura()) return;
        if (!tarj) { pinta212Msg('bad', 'Escanea o escribe primero la tarjeta ECUMATICS.'); $('manCod').focus(); return; }
        const serie = $('r212Serie').value.trim();
        if (!sinSerie && !SERIE_RE.test(serie)) { $('r212Serie').setAttribute('aria-invalid', 'true'); pinta212Msg('bad', 'El número de serie son exactamente 5 dígitos (por ejemplo 00123).'); $('r212Serie').focus(); return; }
        ocupado212 = true; valida212(); $('r212Sin').disabled = true; pinta212Msg('', 'Registrando…');
        const imprimir = $('r212Imp').checked;
        const r = await api('/api/caiquen/parejas/lote', { method: 'POST', body: {
            texto: `${tarj.codigo} ${sinSerie ? '-' : serie}`, version: P.version(), fw: $('r212Fw').value.trim() || null, lote: $('loteSl').value.trim(),
            alta_tarjeta: true, vacia_es_sin_serie: false, imprimir, confirmar: true } });
        ocupado212 = false; $('r212Sin').disabled = false;
        if (!r.ok) { pinta212Msg('bad', finTxt(r.error || 'No se pudo registrar') + ' Revisa la conexión y vuelve a intentarlo.'); P.sonar.mal(); valida212(); return; }
        const d = r.data || {}, it = (d.items || [])[0] || {}, [k] = RES212[it.resultado] || ['bad'];
        if (it.resultado !== 'EMPAREJADA') { pinta212Msg(k, finTxt(it.mensaje || 'No se pudo registrar la pareja')); if (k === 'bad') P.sonar.mal(); else P.sonar.dup(); valida212(); return; }
        const im = d.impresion || {}, pend = im.pendientes && im.pendientes.length;
        let txt = `${tarj.nombre} + Caiquén 212 ${it.serie || serie}${it.tarjeta_nueva ? ' (tarjeta nueva)' : ''} registrados.`;
        if (it.serie_origen === 'interna') txt += ` Pega la etiqueta SN ${it.serie} en el Caiquén.`;
        if (imprimir && pend) txt += ' ' + finTxt(im.mensaje || 'La DYMO no está disponible: reimprime desde Emparejar');
        pinta212Msg(pend || it.tarjeta_nueva ? 'warn' : 'ok', txt);
        P.sonar.ok(); P.cambio();
        tarj = null; $('r212Serie').value = ''; $('r212Serie').removeAttribute('aria-invalid'); pinta212Sel();
        $('manCod').focus();
    }
    const RES212 = { EMPAREJADA: ['ok'], SIN_CAMBIO: ['warn'], REPETIDA: ['warn'] };

    // ------------------------------------------------------------------ rango de Caiquén 212 (v1.4.136)
    // N Caiquén sin tarjeta: serie de 5 dígitos si la trae; vacía = «sin serie» → el servidor le asigna la siguiente serie libre.
    // Revisar y Registrar usan el mismo endpoint (POST /api/caiquen/212/lote): vista previa y confirmación en una transacción.
    let rangoVista = null;
    const RANGO_EST = { VALIDA: ['Lista', 'ok'], SIN_SERIE: ['Sin serie (recibe la siguiente)', 'info'], REGISTRADA: ['Registrada', 'ok'],
        CONFLICTO: ['Conflicto', 'bad'], DUPLICADA_EN_LOTE: ['Repetida en el lote', 'warn'], INVALIDA: ['No válida', 'bad'] };
    const filasRango = () => [...document.querySelectorAll('#rrTabla tbody tr')];
    function rangoMsg(txt, k) { const e = $('rrAy'); e.textContent = txt || ''; e.dataset.k = k || ''; }
    function rangoCuenta() {
        const f = filasRango();
        const con = f.filter((tr) => tr.querySelector('.rr-ser').value.length === 5 && !tr.querySelector('.rr-sin-chk').checked).length;
        $('rrRes').textContent = f.length ? `${f.length} Caiquén · ${con} con serie · ${f.length - con} sin serie` : '';
        $('rrRevisar').disabled = ocupado212 || !f.length;
    }
    function rangoSiguiente(el) {
        const lista = [...document.querySelectorAll('#rrTabla .rr-ser:not(:disabled)')];
        const i = lista.indexOf(el);
        (lista[i + 1] || el).focus();
    }
    function filaRango(pos) {
        const ser = h('input', { class: 'input mono rr-ser', type: 'text', inputmode: 'numeric', maxlength: '5', autocomplete: 'off', placeholder: 'sin serie', 'aria-label': `Caiquén ${pos}: serie de 5 dígitos (vacía si no trae)` });
        const sin = h('input', { type: 'checkbox', class: 'rr-sin-chk', 'aria-label': `Caiquén ${pos}: sin serie` });
        ser.addEventListener('input', () => { ser.value = ser.value.replace(/\D/g, '').slice(0, 5); ser.removeAttribute('aria-invalid'); if (ser.value) sin.checked = false; rangoVista = null; $('rrVista').replaceChildren(); rangoCuenta(); });
        ser.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); rangoSiguiente(ser); } });
        sin.addEventListener('change', () => { if (sin.checked) ser.value = ''; ser.disabled = sin.checked; rangoVista = null; $('rrVista').replaceChildren(); rangoCuenta(); if (!sin.checked) ser.focus(); });
        return h('tr', null,
            h('td', { class: 'mono' }, String(pos)),
            h('td', null, ser),
            h('td', null, h('label', { class: 'rr-sin' }, sin, ' sin serie')));
    }
    function generaRango() {
        const n = parseInt($('rrN').value, 10);
        if (!(n >= 1 && n <= 200)) { rangoMsg('Cuántos llegaron: de 1 a 200.', 'bad'); $('rrN').focus(); return; }
        rangoVista = null; $('rrVista').replaceChildren();
        const filas = Array.from({ length: n }, (_, i) => filaRango(i + 1));
        $('rrTabla').replaceChildren(h('table', { class: 'rr-t' },
            h('thead', null, h('tr', null, h('th', { scope: 'col' }, '#'), h('th', { scope: 'col' }, 'Serie del Caiquén 212'), h('th', { scope: 'col' }, 'Sin serie'))),
            h('tbody', null, filas)));
        rangoMsg('Teclea la serie de los que la traen (Enter pasa a la siguiente). Los demás quedan sin serie y reciben la siguiente libre al revisar.');
        rangoCuenta();
        filas[0].querySelector('.rr-ser').focus();
    }
    async function revisarRango(confirmar) {
        if (ocupado212 || P.soloLectura()) return;
        const f = filasRango();
        if (!f.length) { rangoMsg('Genera primero las filas.', 'bad'); return; }
        for (let i = 0; i < f.length; i++) {
            const ser = f[i].querySelector('.rr-ser'), s = ser.value.trim();
            if (s && !SERIE_RE.test(s)) { ser.setAttribute('aria-invalid', 'true'); rangoMsg(`Caiquén ${i + 1}: la serie son 5 dígitos, o déjala vacía si no la trae.`, 'bad'); ser.focus(); return; }
        }
        const series = f.map((tr) => (tr.querySelector('.rr-sin-chk').checked ? '' : tr.querySelector('.rr-ser').value.trim()));
        ocupado212 = true; rangoCuenta();
        $('rrVista').replaceChildren(h('div', { class: 'tp-carga' }, h('span', { class: 'tp-giro', 'aria-hidden': 'true' }), confirmar ? 'Registrando…' : 'Revisando…'));
        const r = await api('/api/caiquen/212/lote', { method: 'POST', body: { series, fw: $('rrFw').value.trim() || null, lote: $('loteSl').value.trim(), confirmar } });
        ocupado212 = false; rangoCuenta();
        if (!r.ok) { $('rrVista').replaceChildren(); rangoMsg(finTxt(r.error || 'No se pudo procesar el rango') + ' Revisa la conexión y vuelve a intentarlo.', 'bad'); return; }
        rangoVista = r.data;
        if (confirmar) {
            const n = rangoVista.resumen.validas;
            P.sonar.ok(); P.cambio();
            $('rrTabla').replaceChildren();   // ya registradas: no quedan filas que pudieran reenviarse
            rangoMsg(`${n} Caiquén 212 registrados sin tarjeta. Empáralos en Emparejar cuando tengas sus tarjetas.`, 'ok');
        }
        pintaRangoVista();
        rangoCuenta();
    }
    function pintaRangoVista() {
        const d = rangoVista; if (!d) { $('rrVista').replaceChildren(); return; }
        const m = d.resumen || {}, c = d.confirmado, chips = [];
        const add = (n, txt, k) => { if (n) chips.push(h('span', { class: 'lt-chip', 'data-k': k }, h('b', { class: 'mono' }, String(n)), ' ' + txt)); };
        add(m.validas, c ? 'registrados' : 'listos', 'ok'); add(m.sin_serie, 'sin serie (reciben serie libre)', 'info');
        add(m.conflictos, 'en conflicto', 'bad'); add(m.repetidas, 'repetidos en el lote', 'warn'); add(m.invalidas, 'no válidos', 'bad');
        const tabla = h('div', { class: 'lt-tabla' }, h('table', null,
            h('thead', null, h('tr', null, ['#', 'Serie', 'Estado', 'Mensaje'].map((x) => h('th', { scope: 'col' }, x)))),
            h('tbody', null, (d.items || []).map((x) => {
                const [txt, k] = RANGO_EST[x.resultado] || [x.resultado, 'bad'];
                return h('tr', { 'data-k': k },
                    h('td', { class: 'lt-n mono', 'data-label': '#' }, String(x.linea)),
                    h('td', { class: 'mono', 'data-label': 'Serie' }, x.serie || '—'),
                    h('td', { 'data-label': 'Estado' }, h('span', { class: 'lt-est', 'data-k': k }, txt)),
                    h('td', { class: 'lt-msg', 'data-label': 'Mensaje' }, x.mensaje || ''));
            }))));
        const acc = c
            ? h('div', { class: 'lt-acc' }, h('button', { class: 'btn btn-primary', type: 'button', onclick: () => { rangoVista = null; $('rrVista').replaceChildren(); $('rrN').value = ''; $('rrFw').value = ''; rangoMsg(''); } }, icon('plus'), 'Nuevo rango'))
            : h('div', { class: 'lt-acc' }, h('button', { class: 'btn btn-primary', type: 'button', disabled: ocupado212 || !m.validas, onclick: () => revisarRango(true) }, icon('check'), `Registrar ${m.validas || 0} sin tarjeta`));
        $('rrVista').replaceChildren(h('h3', { class: 'lt-t' }, c ? 'Resultado' : 'Vista previa'),
            h('p', { class: 'ayuda' }, c ? 'Lo registrado queda pendiente de emparejar.' : 'Todavía no se guardó nada. El servidor vuelve a comprobar todo al registrar.'),
            h('div', { class: 'lt-chips' }, chips), tabla, acc);
    }

    // ------------------------------------------------------------------ segmentos
    function aplicaSegmentos() {
        if (tipo !== '212' && modo === 'rango') modo = 'uno';   // el rango es solo de Caiquén 212
        sec.dataset.tipo = tipo; sec.dataset.modo = modo;
        const bRango = sec.querySelector('[data-modo="rango"]');
        if (bRango) bRango.hidden = tipo !== '212';
        sec.querySelectorAll('[data-tipo].rc-op').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tipo === tipo)));
        sec.querySelectorAll('[data-modo].rc-op').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.modo === modo)));
        const lote = modo === 'lote', rango = modo === 'rango';
        $('rLotePanel').hidden = !lote;
        $('rRango').hidden = !rango;
        sec.querySelector('.cam-slot').hidden = lote || rango; sec.querySelector('.lado').hidden = lote || rango;
        $('r212').hidden = tipo !== '212';
        $('manLbl').textContent = tipo === '212' ? 'Escribir tarjeta ECUMATICS' : 'Escribir código';
        if (rango) P.cam.apagar();
        if (lote) {
            P.cam.apagar();
            if (!lotePanel || lotePanelTipo !== tipo) {
                lotePanel = P.lote.crear({ tipo: tipo === '212' ? 'parejas' : 'tarjetas', sinConfig: true, getLote: () => $('loteSl').value.trim() });
                lotePanelTipo = tipo;
                $('rLotePanel').replaceChildren(lotePanel.el);
            }
        } else if (!rango && !sec.hidden) { uneCamara(); }
    }
    function pon(k, v) { if (k === 'tipo') tipo = v; else modo = v; try { localStorage.setItem(k === 'tipo' ? CLAVE_TIPO : CLAVE_MODO, v); } catch (e) { /* nada */ } aplicaSegmentos(); }
    function uneCamara() {
        P.cam.unir(sec.querySelector('.cam-slot'), {
            pista: tipo === '212' ? 'Apunta al código QR de la tarjeta ECUMATICS.' : 'Apunta al código QR de la placa para registrarla.',
            onCode: (t) => registrar(t, 'camara'),
            onManual: () => $('manCod').focus(),
        });
    }

    P.registrar('recibir', {
        montar(el) {
            sec = el;
            try { const t = localStorage.getItem(CLAVE_TIPO), m = localStorage.getItem(CLAVE_MODO); if (t === '212') tipo = t; if (m === 'lote' || m === 'rango') modo = m; } catch (e) { /* nada */ }
            sec.querySelectorAll('.rc-op').forEach((b) => b.addEventListener('click', () => { if (b.dataset.tipo) pon('tipo', b.dataset.tipo); else pon('modo', b.dataset.modo); }));
            $('rVersionCampo').replaceChildren(...P.versionCampo().campo.childNodes);
            const s212 = $('r212Serie');
            s212.addEventListener('input', () => { s212.value = s212.value.replace(/\D/g, '').slice(0, 5); s212.removeAttribute('aria-invalid'); valida212(); });
            s212.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); enviar212(false); } });
            $('r212Fw').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); enviar212(false); } });
            $('r212Ok').addEventListener('click', () => enviar212(false));
            $('rrGen').addEventListener('click', generaRango);
            $('rrN').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); generaRango(); } });
            $('rrRevisar').addEventListener('click', () => revisarRango(false));
            $('r212Sin').addEventListener('click', () => enviar212(true));
            pinta212Sel();
            const inLote = $('loteSl');
            try { inLote.value = localStorage.getItem(CLAVE_LOTE) || ''; } catch (e) { /* nada */ }
            inLote.addEventListener('change', () => { try { localStorage.setItem(CLAVE_LOTE, inLote.value.trim()); } catch (e) { /* nada */ } });
            $('bCopiar').addEventListener('click', () => { if (hist[0]) copiar(hist[0].codigo); });
            $('bVaciar').addEventListener('click', () => {
                hist = []; guardaHist(); pintaUltimo(false); pintaLista(); pintaEstado('', '');
                P.cam.olvidar();
                T.toast('Lecturas borradas de este dispositivo');
            });
            $('fManual').addEventListener('submit', (e) => {
                e.preventDefault();
                const inp = $('manCod');
                if (!inp.value.trim()) { inp.focus(); T.toast('Escribe el código o la serie de la placa', { kind: 'warn' }); return; }
                if (registrar(inp.value, 'manual')) { inp.value = ''; inp.focus(); }
            });
            document.addEventListener('caiquen:cambio', () => { if (!sec.hidden) pintaHoy(); });
            pintaUltimo(false); pintaLista();
            aplicaSegmentos();
        },
        entrar() {
            if (modo === 'uno') uneCamara();
            pintaHoy();
        },
        /** v1.4.30: lectura del celular vinculado (botón de escaneo). */
        escaneo(texto) { return registrar(texto, 'remoto') || { ok: false, texto: 'Código vacío' }; },
    });
})();
