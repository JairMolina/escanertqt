/* speedlocker_salida.js - Pestaña Salida (v1.4.144): la placa programada se marca FINALIZADA (ya soldada) y después ENTREGADA (en almacén).
 * Se elige el paso una vez y cada placa leída (QR de la placa, QR de la etiqueta o serie) se marca sin pedir confirmación.
 * El servidor exige el orden Programada → Finalizada → Entregada. Expone SL.salida.marcar(placa, estado) para Consultar.
 * API: GET /api/speedlocker/pcb/por-codigo · PATCH /api/speedlocker/pcb/{id} {estado} */
(function () {
    'use strict';
    const T = window.TQT, P = window.SL;
    const { h, icon, api } = T;
    const CLAVE = 'tqt.speedlocker.salida';
    const PASOS = {
        FINALIZADA: { titulo: 'Finalizar', ayuda: 'La placa ya está programada y soldada.', hecho: 'finalizada', previo: 'PROGRAMADA', cola: 'Por finalizar' },
        ENTREGADA: { titulo: 'Entregar a almacén', ayuda: 'La placa terminada se lleva a almacén.', hecho: 'entregada a almacén', previo: 'FINALIZADA', cola: 'Por entregar' },
    };
    const st = { paso: 'FINALIZADA', ocupado: false, sesion: [] };
    let sec = null, ui = {}, viejo = false;

    function aviso(k, txt) { ui.aviso.dataset.k = k || ''; ui.aviso.textContent = txt || ''; ui.aviso.hidden = !txt; }

    /** Cambia el estado en el servidor; devuelve la respuesta de api(). */
    const marcar = (p, estado) => api(`/api/speedlocker/pcb/${p.id}`, { method: 'PATCH', body: { estado } });

    function pintaPaso() {
        Object.keys(PASOS).forEach((k) => { ui['r' + k].checked = k === st.paso; });
        ui.boton.lastChild.textContent = PASOS[st.paso].titulo;
    }
    function pintaSesion() {
        ui.sesN.textContent = st.sesion.length ? `(${st.sesion.length})` : '';
        ui.sesLista.replaceChildren(...st.sesion.slice(0, 30).map((x) => h('li', null,
            h('button', { class: 'i-nom mono', type: 'button', title: 'Ver ficha e historial', onclick: () => P.abrir('consultar', x.nombre) }, x.nombre),
            P.estadoBadge(x.estado))));
        ui.sesVacio.hidden = st.sesion.length > 0;
    }
    async function pintaColas(forzar) {
        const d = await P.resumen(forzar);
        const pe = (d && d.por_estado) || {};
        Object.keys(PASOS).forEach((k) => { ui['n' + k].textContent = d ? Number(pe[PASOS[k].previo] || 0).toLocaleString('es-MX') : '–'; });
    }

    function mal(txt) { P.sonar.mal(); aviso('bad', txt); return { ok: false, texto: txt }; }

    async function leer(texto) {
        const codigo = P.normal(texto);
        if (!codigo) return { ok: false, texto: 'Código vacío' };
        if (P.soloLectura()) return { ok: false, texto: 'Tu rol es de consulta: no puedes registrar salidas.' };
        if (st.ocupado) return { ok: false, texto: 'Espera a que termine la placa anterior.' };
        const otro = P.ajeno(codigo);
        if (otro) return mal(otro);
        const paso = st.paso, def = PASOS[paso];
        st.ocupado = true; ui.boton.disabled = true; P.cam.bloquear();
        aviso('', `Buscando ${codigo}…`);
        try {
            const r = await P.porCodigo(codigo);
            if (r.status === 404) return mal(`${codigo} no está registrada. Regístrala primero en Recibir.`);
            if (!r.ok) return mal((r.error || 'No se pudo buscar la placa.') + ' Revisa la conexión.');
            const p = r.data.pcb;
            if (p.estado === paso || p.estado === 'ENTREGADA') {   // releer una placa nunca la regresa de paso
                P.sonar.dup();
                const t = `${p.nombre} ya estaba ${p.estado === 'ENTREGADA' ? 'entregada a almacén' : 'finalizada'}.`;
                aviso('warn', t); return { ok: true, texto: t };
            }
            const g = await marcar(p, paso);
            if (!g.ok) return mal(g.error || 'No se pudo guardar. Inténtalo otra vez.');
            st.sesion = [{ nombre: p.nombre, estado: paso }].concat(st.sesion.filter((x) => x.nombre !== p.nombre));
            P.sonar.ok(); P.cam.destello('ok');
            const t = `${p.nombre} ${def.hecho}.`;
            aviso('ok', t + ' Escanea la siguiente.');
            pintaSesion(); P.cambio(); pintaColas();
            return { ok: true, texto: t };
        } finally {
            st.ocupado = false; ui.boton.disabled = false; P.cam.liberar();
        }
    }

    function opcionPaso(k) {
        const d = PASOS[k];
        const r = ui['r' + k] = h('input', { type: 'radio', name: 'sPaso', id: 's' + k, value: k, onchange: () => {
            st.paso = k; try { localStorage.setItem(CLAVE, k); } catch (e) { /* nada */ }
            pintaPaso(); aviso('', '');
        } });
        ui['n' + k] = h('b', { class: 'mono' }, '–');
        return h('label', { class: 'chk s-paso', for: 's' + k }, r,
            h('span', null, h('b', null, d.titulo), h('small', null, d.ayuda), h('small', { class: 's-cola' }, d.cola + ': ', ui['n' + k])));
    }

    P.registrar('salida', {
        montar(el) {
            sec = el;
            try { const g = localStorage.getItem(CLAVE); if (PASOS[g]) st.paso = g; } catch (e) { /* nada */ }
            ui.cod = h('input', { class: 'input mono', id: 'sCod', type: 'text', autocomplete: 'off', autocapitalize: 'characters', spellcheck: 'false', maxlength: '300', enterkeyhint: 'done', 'aria-describedby': 'sCodAy' });
            ui.boton = h('button', { class: 'btn btn-primary', type: 'submit' }, icon('check'), h('span', null, ''));
            ui.aviso = h('p', { class: 'p-aviso s-aviso', role: 'status', 'aria-live': 'polite', hidden: true });
            ui.sesN = h('span', { class: 'cuenta mono' });
            ui.sesLista = h('ol', { class: 'lista' });
            ui.sesVacio = h('p', { class: 'hist-vacio' }, 'Las placas que marques aparecen aquí.');
            const f = h('form', { class: 'p-buscar', novalidate: true, onsubmit: async (e) => {
                e.preventDefault();
                const t = ui.cod.value.trim();
                if (!t) { ui.cod.focus(); T.toast('Escribe el código o la serie de la placa', { kind: 'warn' }); return; }
                const r = await leer(t);
                if (r.ok) ui.cod.value = '';
                ui.cod.focus({ preventScroll: true });
            } }, h('div', { class: 'field' }, h('label', { for: 'sCod' }, 'Placa'), ui.cod,
                h('p', { class: 'ayuda', id: 'sCodAy' }, 'Escanea el QR de la placa o de su etiqueta, o escribe la serie.')), ui.boton);
            el.querySelector('#sLado').replaceChildren(ui.aviso,   // junto a la cámara: en el celular se lee sin desplazarse
                h('fieldset', { class: 's-pasos' }, h('legend', null, '¿Qué vas a registrar?'), opcionPaso('FINALIZADA'), opcionPaso('ENTREGADA')),
                f,
                h('section', { class: 'historial', 'aria-labelledby': 'tSSes' },
                    h('div', { class: 'hist-cab' }, h('h2', { id: 'tSSes' }, 'Marcadas en esta sesión ', ui.sesN)), ui.sesLista, ui.sesVacio));
            pintaPaso(); pintaSesion();
            document.addEventListener('speedlocker:cambio', () => { if (sec.hidden) viejo = true; });
        },
        entrar() {
            pintaColas(viejo); viejo = false;
            if (P.soloLectura()) return;
            P.cam.unir(sec.querySelector('.cam-slot'), {
                pista: 'Apunta al QR de la placa o de su etiqueta.',
                onCode: (t) => leer(t),
                onManual: () => ui.cod.focus(),
            });
        },
        recibirDato(codigo) { if (codigo) ui.cod.value = codigo; },
        /** Lectura del celular vinculado (botón de escaneo). */
        escaneo(texto) { return leer(texto); },
    });
    P.salida = { marcar, PASOS };
})();
