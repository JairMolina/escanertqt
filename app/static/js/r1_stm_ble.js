/* v1.4.126: R1 · STM32 por Bluetooth, dentro de la sección STM32 (junto a «Por cable (J-Link)»).
   El ESP32 5.x de la R1 recibe la imagen cifrada, la comprueba y la graba por el cargador del STM32.
   Antes (1.4.123) vivía en la sección del ESP32; la lógica es la misma (window.TQTR2OTA.executeStm). */
window.TQTR1StmBle = function (ctx) {
    'use strict';
    const { h, api, T } = ctx;
    const toast = ctx.toast || (() => {});
    let pcb = null, capability = null, busy = false, committing = false, controller = null, request = 0, items = [], defaultId = '';
    const select = h('select', { class: 'input', id: 'stm-r1-ble-fw' });
    const hint = h('p', { class: 'hint', 'aria-live': 'polite' });
    const pasos = window.TQTOtaPasos.crear(h, 'stm');
    const fill = h('div', { class: 'prog-bar-fill' });
    const bar = h('div', { class: 'prog-bar', hidden: true }, fill);
    const progressTxt = h('p', { class: 'hint', hidden: true, role: 'status', 'aria-live': 'polite' });
    const result = h('div', { class: 'prog-resultado', hidden: true, role: 'status' });
    const log = h('pre', { class: 'prog-mon-log prog-ble-log', hidden: true, role: 'log', 'aria-label': 'Registro de la actualización por Bluetooth' });
    const btnRun = h('button', { class: 'btn btn-primary', type: 'button', onclick: () => run(false) }, 'Actualizar STM32 por Bluetooth');
    const btnVerify = h('button', { class: 'btn', type: 'button', hidden: true, onclick: () => run(true) }, 'Comprobar STM32 pendiente');
    const btnDiscard = h('button', { class: 'btn btn-ghost', type: 'button', hidden: true, onclick: async () => {
        try { await window.TQTR2OTA.discardStm(api); write('Actualización pendiente descartada.'); } catch (e) { write('✗ ' + e.message); }
        enable();
    } }, 'Descartar pendiente');
    // v1.4.146: placas ya programadas que se siguen anunciando como 0000; no graba firmware
    const btnName = h('button', { class: 'btn', type: 'button', onclick: () => corregirNombre() }, 'Corregir nombre Bluetooth');
    const btnStop = h('button', { class: 'btn', type: 'button', hidden: true, onclick: () => controller?.abort() }, 'Detener');
    const el = h('div', { class: 'stack prog-ble' },
        h('div', { class: 'field' }, h('label', { for: select.id }, 'Firmware STM32 por Bluetooth (5.x; la 4.9 solo es la base por J-Link)'), select, hint),
        h('div', { class: 'row wrap prog-acciones' }, btnRun, btnName, btnVerify, btnDiscard, btnStop),
        pasos.el, bar, progressTxt, result, log);
    function write(line) { log.hidden = false; log.textContent += line + '\n'; log.scrollTop = log.scrollHeight; }
    function enable() {
        const saved = window.TQTR2OTA?.stmPending?.();
        const espSaved = window.TQTR2OTA?.pending?.();
        const own = saved && pcb && saved.pcb_id === pcb.id;
        select.disabled = busy || !items.length;
        btnRun.disabled = busy || !pcb || !capability?.stm_ota || !select.value || Boolean(saved) || Boolean(espSaved) || !navigator.bluetooth;
        btnRun.textContent = busy ? 'Actualizando…' : pcb ? 'Actualizar STM32 de ' + pcb.nombre.slice(-4) + ' por Bluetooth' : 'Actualizar STM32 por Bluetooth';
        btnVerify.hidden = !own; btnDiscard.hidden = !saved; btnVerify.disabled = btnDiscard.disabled = busy;
        btnName.disabled = busy || !pcb || Boolean(saved) || Boolean(espSaved) || !navigator.bluetooth;
        btnStop.hidden = !controller; btnStop.disabled = committing;
        hint.textContent = !pcb ? 'Elige una R1 de la lista.'
            : !navigator.bluetooth ? 'Este navegador no tiene Bluetooth: usa Chrome o Edge en HTTPS.'
            : own ? 'Hay una actualización del STM32 por comprobar: deja la R1 encendida y pulsa «Comprobar STM32 pendiente».'
            : saved ? 'Comprueba o descarta la actualización del STM32 pendiente de ' + (saved.nombre || 'otra R1') + '.'
            : espSaved ? 'Primero comprueba o descarta la actualización del ESP32 pendiente de ' + (espSaved.nombre || 'otra placa') + ' (sección ESP32).'
            : !capability ? 'Consultando la R1…'
            : !capability.stm_ota ? 'Primero el ESP32 de esta R1 necesita su clave (sección ESP32): instálalo por cable o, si tiene la base genérica, dalo de alta por Bluetooth. El STM32 debe tener la base 4.9 (por J-Link desde la web o la base genérica).'
            : !items.length ? 'No hay firmware STM32 de la línea con cargador (4.9/5.x) para el HW de esta R1.'
            : 'El ESP32 recibe la imagen cifrada, la comprueba y graba el STM32 por su cargador (unos 30 s). El motor debe estar en reposo y la tarjeta alimentada. Mantén esta pestaña visible.';
        ctx.alCambiar?.();
    }
    async function seleccionar(p) {
        if (busy) return;
        pcb = p && p.tipo === 'R1' ? p : (p ? Object.assign({ tipo: 'R1' }, p) : null);
        capability = null; items = []; select.replaceChildren(); result.hidden = true; pasos.reset();
        bar.hidden = progressTxt.hidden = true; fill.style.width = '0';
        enable();
        if (!pcb) return;
        const n = ++request;
        const [cap, cat] = await Promise.all([
            api('/api/esp32/ota/capability/' + pcb.id),
            api('/api/stm32/firmwares?tipo=R1&hw=' + encodeURIComponent(pcb.version || ''))]);
        if (n !== request) return;
        capability = cap.ok ? cap.data : { stm_ota: false };
        // solo la línea con cargador (perfil 3: 4.9/5.x) se actualiza por Bluetooth; la 4.9 es solo la base por J-Link
        items = (cat.ok ? cat.data.items : []).filter(f => f.profile === 3 && f.fw !== '4.9');
        defaultId = cat.ok ? cat.data.default_id : '';
        const newest = items.slice().sort((a, b) => String(b.fw).localeCompare(String(a.fw), undefined, { numeric: true }))[0];
        select.replaceChildren(...items.map(f => h('option', { value: f.id },
            'FW ' + f.fw + ' · HW ' + f.hw + (f.release_status !== 'aprobado' ? ' · BETA' : '') + (f.id === defaultId ? ' · aprobado más reciente' : ''))));
        select.value = items.some(f => f.id === defaultId) ? defaultId : newest?.id || '';
        enable();
    }
    function confirmar(title, text, label) {
        return new Promise(resolve => T.sheet({ title, body: h('p', null, text),
            actions: [{ label, kind: 'primary', onClick: () => { resolve(true); return true; } },
                { label: 'Cancelar', kind: 'ghost', onClick: () => { resolve(false); return true; } }] }));
    }
    /* Aviso con el nombre LEÍDO de la placa, no con el del inventario. */
    function avisoNombre(target, n) {
        if (n?.ok) {
            write('Nombre Bluetooth leído de la placa: ' + n.nombre + (n.cambiado ? ' (antes ' + (n.antes || 'sin leer') + ')' : '') + ' ✓');
            return T.banner('ok', 'check', 'La placa se anuncia por Bluetooth como ' + n.nombre + '.');
        }
        const leido = n?.nombre ? 'La placa se anuncia como ' + n.nombre + ', no como ' + target.nombre + '.' : 'No se pudo leer el nombre que anuncia la placa.';
        write('⚠ ' + leido + (n?.error ? ' ' + n.error : ''));
        return T.banner('warn', 'alert', leido + ' Déjala encendida y pulsa «Corregir nombre Bluetooth».');
    }
    async function corregirNombre() {
        if (!pcb || busy || !window.TQTR2OTA?.fixName) return;
        const target = pcb;
        if (!await confirmar('Corregir nombre Bluetooth', 'La R1 ' + target.nombre + ' volverá a sus valores de fábrica y se reiniciará para tomar su nombre real. No se graba firmware, pero se pierden sus ajustes personalizados (tiempo, protección, mapeo). Tarda unos 30 segundos.', 'Elegir la R1 y corregir')) return;
        controller = new AbortController(); busy = true; committing = false;
        result.hidden = true; pasos.reset(); bar.hidden = true; progressTxt.hidden = false; log.textContent = ''; enable();
        try {
            const n = await window.TQTR2OTA.fixName({ pcb: target, signal: controller.signal,
                stage: text => { write(text + '…'); progressTxt.textContent = text + '…'; pasos.etapa(text); } });
            if (n.ok) pasos.terminado(); else pasos.error();
            progressTxt.textContent = n.ok ? 'Nombre Bluetooth correcto: ' + n.nombre : 'El nombre no cambió.';
            result.hidden = false; result.replaceChildren(avisoNombre(target, n));
        } catch (e) {
            pasos.error(); write('✗ ' + e.message); progressTxt.textContent = e.message;
        } finally { busy = false; controller = null; enable(); }
    }
    async function run(recovery) {
        if (!pcb || busy || !window.TQTR2OTA?.executeStm) return;
        const target = pcb, chosen = select.selectedOptions[0]?.textContent || '';
        if (!recovery && /BETA/.test(chosen) && !await confirmar('Firmware en prueba', 'El firmware STM32 elegido es BETA (aún sin aprobar). Úsalo solo en placas de prueba.', 'Instalar BETA')) return;
        controller = new AbortController(); busy = true; committing = false;
        result.hidden = true; pasos.reset(); fill.style.width = '0'; bar.hidden = false;
        progressTxt.hidden = false; progressTxt.textContent = recovery ? 'Comprobando la actualización pendiente…' : 'Preparando la actualización del STM32…';
        log.textContent = ''; enable();
        const t0 = performance.now();
        try {
            const r = await window.TQTR2OTA.executeStm({ pcb: target, firmwareId: select.value, api, signal: controller.signal,
                stage: text => { write(text + '…'); progressTxt.textContent = text + '…'; pasos.etapa(text); },
                progress: (done, total, timing = {}) => {
                    const percent = Math.floor(done / Math.max(1, total) * 100); fill.style.width = percent + '%';
                    progressTxt.textContent = (timing.stm ? 'Programando STM32 ' : 'Enviando al ESP32 ') + percent + '% · ' + Math.round(done / 1024) + ' / ' + Math.round(total / 1024) + ' KB';
                },
                committing: value => { committing = value; enable(); } }, recovery);
            pasos.terminado(r.nombre_ble?.ok ? '' : 'nombre'); fill.style.width = '100%';
            const seg = Math.round((performance.now() - t0) / 1000);
            write('STM32 actualizado y verificado ✓ · FW ' + (r.previous_fw || '?') + ' → ' + r.fw + ' (' + seg + ' s)');
            progressTxt.textContent = 'STM32 actualizado y verificado · FW ' + r.fw;
            result.hidden = false;
            result.replaceChildren(T.banner('ok', 'check', target.nombre + ': STM32 actualizado por Bluetooth a FW ' + r.fw + '.'),
                avisoNombre(target, r.nombre_ble),
                h('p', { class: 'hint' }, 'La versión la confirmó el propio STM32 al arrancar. El inventario ya muestra FW ' + r.fw + '.'));
            toast('R1 · STM32 actualizado a FW ' + r.fw, { kind: 'ok' });
            ctx.alTerminar?.(target);
        } catch (e) {
            pasos.error(); write('✗ ' + e.message); progressTxt.textContent = e.message;
        } finally {
            busy = false; controller = null; committing = false; enable();
        }
    }
    return { el, seleccionar, ocupado: () => busy, desmontar() { controller && !committing && controller.abort(); } };
};
