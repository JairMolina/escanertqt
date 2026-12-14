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
        if (modo === 'lote') return { ok: false, texto: 'Estás en «Pegar lote»: cambia a «Una por una» para escanear.' };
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

    // ------------------------------------------------------------------ segmentos
    function aplicaSegmentos() {
        sec.dataset.tipo = tipo; sec.dataset.modo = modo;
        sec.querySelectorAll('[data-tipo].rc-op').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.tipo === tipo)));
        sec.querySelectorAll('[data-modo].rc-op').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.modo === modo)));
        const lote = modo === 'lote';
        $('rLotePanel').hidden = !lote;
        sec.querySelector('.cam-slot').hidden = lote; sec.querySelector('.lado').hidden = lote;
        $('r212').hidden = tipo !== '212';
        $('manLbl').textContent = tipo === '212' ? 'Escribir tarjeta ECUMATICS' : 'Escribir código';
        if (lote) {
            P.cam.apagar();
            if (!lotePanel || lotePanelTipo !== tipo) {
                lotePanel = P.lote.crear({ tipo: tipo === '212' ? 'parejas' : 'tarjetas', sinConfig: true, getLote: () => $('loteSl').value.trim() });
                lotePanelTipo = tipo;
                $('rLotePanel').replaceChildren(lotePanel.el);
            }
        } else if (!sec.hidden) { uneCamara(); }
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
            try { const t = localStorage.getItem(CLAVE_TIPO), m = localStorage.getItem(CLAVE_MODO); if (t === '212') tipo = t; if (m === 'lote') modo = m; } catch (e) { /* nada */ }
            sec.querySelectorAll('.rc-op').forEach((b) => b.addEventListener('click', () => { if (b.dataset.tipo) pon('tipo', b.dataset.tipo); else pon('modo', b.dataset.modo); }));
            $('rVersionCampo').replaceChildren(...P.versionCampo().campo.childNodes);
            const s212 = $('r212Serie');
            s212.addEventListener('input', () => { s212.value = s212.value.replace(/\D/g, '').slice(0, 5); s212.removeAttribute('aria-invalid'); valida212(); });
            s212.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); enviar212(false); } });
            $('r212Fw').addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); enviar212(false); } });
            $('r212Ok').addEventListener('click', () => enviar212(false));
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
            if (modo !== 'lote') uneCamara();
            pintaHoy();
        },
        /** v1.4.30: lectura del celular vinculado (botón de escaneo). */
        escaneo(texto) { return registrar(texto, 'remoto') || { ok: false, texto: 'Código vacío' }; },
    });
})();
