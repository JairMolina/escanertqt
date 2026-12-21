/* BLE OTA v1. Device protocol is authenticated/encrypted by the server, not by browser-held keys.
   v1.4.123: también la R1 (ESP32 5.x y, a través de él, el STM32 con imágenes .tqtstm). */
(function () {
    'use strict';
    const SERVICE = 'd45a0001-6a76-4e41-9f38-a7043f0ec069';
    const UUID = {
        info: 'd45a0002-6a76-4e41-9f38-a7043f0ec069',
        control: 'd45a0003-6a76-4e41-9f38-a7043f0ec069',
        data: 'd45a0004-6a76-4e41-9f38-a7043f0ec069',
        status: 'd45a0005-6a76-4e41-9f38-a7043f0ec069'
    };
    // v1.4.146: servicio de comandos de 4 letras de la R1 (RST4) y nombre que anuncia la placa (GAP).
    const R1_SERVICE = '4fafc201-1fb5-459e-8fcc-c5c9c331914b', R1_CHAR = 'beb5483e-36e1-4688-b7f5-ea07361b26a8';
    const GAP_SERVICE = '00001800-0000-1000-8000-00805f9b34fb', GAP_NAME = '00002a00-0000-1000-8000-00805f9b34fb';
    const STORAGE = 'tqt-r2-ota-pending';
    const STM_STORAGE = 'tqt-r1-stm-ota-pending';
    let unit = 'R2';   // texto de los mensajes: «la R2» o «la R1»
    // Errores del ESP32/cargador de la R1 al grabar el STM32, en palabras del operador.
    const STM_ERRORS = { stm_hw: 'el cargador rechazó la imagen: la tarjeta no es de un HW de la lista (no se borró nada)',
        stm_bl_old: 'la tarjeta tiene el cargador V1.0; graba de nuevo la base 4.9 por J-Link', stm_partition: 'el ESP32 no tiene zona para la imagen del STM32',
        busy_or_not_provisioned: 'el ESP32 está ocupado o no tiene su clave OTA', authorization_failed: 'la R1 no aceptó la firma de la imagen' };
    const devices = new Map();
    // Only devices already granted to this origin can be reused without a native chooser.
    navigator.bluetooth?.getDevices?.().then(items => items.forEach(d => devices.set(d.name,d))).catch(()=>{});
    const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
    const decode = value => new Uint8Array(Uint8Array.from(atob(value), c => c.charCodeAt(0)));
    function pending() { try { return JSON.parse(sessionStorage.getItem(STORAGE) || 'null'); } catch (_) { return null; } }
    function save(value) { if (value) sessionStorage.setItem(STORAGE, JSON.stringify(value)); else sessionStorage.removeItem(STORAGE); }
    function check(signal) { if (signal?.aborted) throw new Error('Actualización cancelada.'); }
    async function bounded(promise, signal, ms = 15000) {
        check(signal);
        let timer, abort;
        try {
            return await Promise.race([promise,
                new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('Bluetooth no respondió a tiempo.')), ms); }),
                new Promise((_, reject) => { abort = () => reject(new Error('Actualización cancelada.')); signal?.addEventListener('abort', abort, { once: true }); })]);
        } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort); }
    }
    async function json(characteristic, signal) {
        const value = await bounded(characteristic.readValue(), signal);
        try { return JSON.parse(new TextDecoder().decode(value)); }
        catch (_) { throw new Error('La ' + unit + ' respondió información OTA inválida.'); }
    }
    async function connect(device, signal) {
        const server = await bounded(device.gatt.connect(), signal);
        const service = await bounded(server.getPrimaryService(SERVICE), signal);
        const chars = {};
        // Serialized GATT requests avoid "operation already in progress" on Windows.
        for (const [key, id] of Object.entries(UUID)) chars[key] = await bounded(service.getCharacteristic(id), signal);
        chars.fast = !!(chars.data.properties?.writeWithoutResponse && chars.status.properties?.notify);
        if (chars.fast) {
            const states = ['idle', 'manifest', 'receiving', 'ready', 'restarting', 'error','enrollment','stm_flashing','stm_verifying','stm_done'];
            chars.onStatus = event => {
                const value = event.target.value;
                if (value.byteLength !== 10 || !states[value.getUint8(0)]) return;
                chars.latest = { state: states[value.getUint8(0)], offset: value.getUint32(1, true),
                    total: value.getUint32(5, true), error: value.getUint8(9) };
                chars.onProgress?.(chars.latest);
                // v1.4.0: wake pending waiters on the notification itself (no timer polling; background-tab safe).
                for (const wake of [...chars.waiters]) wake();
            };
            chars.waiters = new Set();
            chars.onDisconnect = () => { chars.dropped = true; for (const wake of [...chars.waiters]) wake(); };
            device.addEventListener?.('gattserverdisconnected', chars.onDisconnect);
            chars.device = device;
            chars.status.addEventListener('characteristicvaluechanged', chars.onStatus);
            try { await bounded(chars.status.startNotifications(), signal); }
            catch (error) { cleanup(chars); throw error; }
        }
        return chars;
    }
    function cleanup(chars) {
        if (chars?.onStatus) chars.status.removeEventListener('characteristicvaluechanged', chars.onStatus);
        if (chars?.onDisconnect) chars.device?.removeEventListener?.('gattserverdisconnected', chars.onDisconnect);
        if (chars?.waiters) { chars.dropped = true; for (const wake of [...chars.waiters]) wake(); chars.waiters.clear(); }
    }
    async function bootInfo(chars, signal) {
        const deadline = Date.now() + 20000;
        let info;
        do {
            info = await json(chars.info, signal);
            if (info.boot_valid) return info;
            await sleep(200);
        } while (Date.now() < deadline);
        throw new Error('La ' + unit + ' todavía no confirmó su arranque.');
    }
    // v1.4.0: fast mode waits on BLE notifications (event-driven); the timer is only the no-confirmation limit.
    function waitEvent(chars, accept, signal, ms) {
        return new Promise((resolve, reject) => {
            let done = false, timer, wake, abort;
            const finish = fn => { if (done) return; done = true; clearTimeout(timer); chars.waiters.delete(wake);
                signal?.removeEventListener('abort', abort); fn(); };
            const evaluate = () => {
                if (done) return;
                if (signal?.aborted) return finish(() => reject(new Error('Actualización cancelada.')));
                const status = chars.latest;
                if (status?.state === 'error') {
                    done = true; clearTimeout(timer); chars.waiters.delete(wake); signal?.removeEventListener('abort', abort);
                    return json(chars.status, signal).catch(() => status)
                        .then(detail => reject(new Error('La ' + unit + ' detuvo OTA: ' + (STM_ERRORS[detail.error] || detail.error))));
                }
                if (status && accept(status)) return finish(() => resolve(status));
                if (chars.dropped) return finish(() => reject(new Error('Bluetooth se desconectó durante la OTA.')));
            };
            wake = evaluate;
            abort = () => finish(() => reject(new Error('Actualización cancelada.')));
            signal?.addEventListener('abort', abort, { once: true });
            timer = setTimeout(() => finish(() => reject(new Error('La ' + unit + ' no confirmó el bloque OTA a tiempo.'))), ms);
            chars.waiters.add(wake);
            evaluate(); // covers a notification that arrived before waiting
        });
    }
    async function waitState(chars, accept, signal, ms = 15000) {
        check(signal);
        if (chars.fast) return waitEvent(chars, accept, signal, ms);
        const deadline = Date.now() + ms;
        do {
            check(signal);
            const status = await json(chars.status, signal);
            if (status?.state === 'error') {
                throw new Error('La ' + unit + ' detuvo OTA: ' + (STM_ERRORS[status.error] || status.error));
            }
            if (status && accept(status)) return status;
            chars.onProgress?.(status);
            await sleep(chars.slowPoll || 30);
        } while (Date.now() < deadline);
        throw new Error('La ' + unit + ' no confirmó el bloque OTA a tiempo.');
    }
    async function stream(chars, bytes, chunk, signal, manifest, progress) {
        const started = performance.now();
        for (let offset = 0, batch = 0; offset < bytes.length;) {
            check(signal);
            const length = Math.min(chunk, bytes.length - offset);
            const packet = new Uint8Array(length + 4);
            new DataView(packet.buffer).setUint32(0, offset, true);
            packet.set(bytes.subarray(offset, offset + length), 4);
            await bounded(chars.fast ? chars.data.writeValueWithoutResponse(packet) : chars.data.writeValueWithResponse(packet), signal);
            offset += length;
            // Firmware v1 queues eight packets. Drain at that boundary before sending more.
            if (++batch === 8 || offset === bytes.length) {
                await waitState(chars, status => manifest ?
                    (status.state === 'manifest' && status.offset >= offset) || (offset === bytes.length && status.state === 'receiving') :
                    (status.state === 'receiving' && status.offset >= offset) || (offset === bytes.length && status.state === 'ready'), signal);
                batch = 0; if (!manifest) progress(offset, bytes.length, { elapsed: (performance.now() - started) / 1000 });
            }
        }
    }
    async function enroll(chars,pcb,firmwareId,api,info,signal,stage) {
        if(!chars.fast || info.enrollment!==1) throw new Error('La base genérica no admite el alta rápida esperada.');
        stage('Asignando identidad y credencial de la '+(pcb.tipo==='R1'?'R1':'R2')+' seleccionada');
        const prepared=await api('/api/esp32/enroll/prepare/'+pcb.id,{method:'POST',body:{firmware_id:firmwareId,device:info}});
        if(!prepared.ok)throw new Error(prepared.error);
        const bytes=decode(prepared.data.ticket),chunk=Math.min(500,info.chunk || 16);
        chars.latest=null;
        await bounded(chars.control.writeValueWithResponse(new Uint8Array([4])),signal);
        await waitState(chars,s=>s.state==='enrollment',signal);
        for(let offset=0,batch=0;offset<bytes.length;){
            const length=Math.min(chunk,bytes.length-offset),packet=new Uint8Array(length+4);
            new DataView(packet.buffer).setUint32(0,offset,true);packet.set(bytes.subarray(offset,offset+length),4);
            await bounded(chars.data.writeValueWithoutResponse(packet),signal);offset+=length;
            if(++batch===8 || offset===bytes.length){
                await waitState(chars,s=>(s.state==='enrollment' && s.offset>=offset) || (offset===bytes.length && s.state==='idle'),signal);
                batch=0;
            }
        }
        const assigned=await bootInfo(chars,signal);
        const checked=await api('/api/esp32/enroll/result/'+prepared.data.id,{method:'POST',body:assigned});
        if(!checked.ok)throw new Error(checked.error);
        if(checked.data?.registered) assigned.registered=checked.data;   // v1.4.135: R1
        return assigned;
    }
    async function readDevice(device, signal) {
        const deadline = Date.now() + 45000;
        let last, chars;
        do {
            check(signal);
            try {
                chars = await connect(device, signal);
                const info = await bootInfo(chars, signal);
                return {chars,info};
            } catch (e) {
                last = e; cleanup(chars); chars = null;
                device.gatt.disconnect(); check(signal);
                if(String(e?.message).includes('información OTA inválida')) throw e;
                await sleep(500);
            }
        } while (Date.now() < deadline);
        throw new Error('No se pudo conectar y leer la ' + unit + '. Comprueba alimentación y libera Bluetooth. ' + (last?.message || ''));
    }
    function chooseDevice(pcb) {
        // Keep requestDevice in the click gesture, before network operations.
        const name = pcb.nombre, legacy = pcb.nombre.replace(/-/g, '_');
        if (devices.get(name)) return Promise.resolve(devices.get(name));
        if (pcb.tipo === 'R1') {
            // La R1 anuncia el nombre que le da su STM32 (p. ej. TQT_R1_V3_0_0071); la identidad se comprueba después con INFO.
            const serie = String(pcb.serie || name.slice(-4));
            // v1.4.135: una R1 con la base genérica anuncia ...0000 (STM32 4.9 genérico) o ...XXXX (ESP32 genérico); la web la
            // identifica después por su MAC y, al darla de alta, le asigna esta tarjeta.
            return navigator.bluetooth.requestDevice({ filters: [{ name }, { name: legacy }, { namePrefix: 'TQT_R1_' }, { namePrefix: 'TQT-R1-' }],
                optionalServices: [SERVICE, R1_SERVICE, GAP_SERVICE] }).then(d => { const n = String(d.name || ''); if (!n.endsWith(serie) && !/(0000|XXXX)$/.test(n)) throw new Error('Elegiste «' + d.name + '»: no termina en ' + serie + ' ni es una R1 genérica.'); return d; });
        }
        const generic = 'TQT_R2_V' + pcb.version + '_XXXX';
        return navigator.bluetooth.requestDevice({ filters: [{ name }, { name: legacy }, { name: generic }], optionalServices: [SERVICE] });
    }
    /* v1.4.146: nombre Bluetooth de la R1.
       La base genérica (STM32 4.9) guarda «TQT_R1_V30_0000» en la EEPROM al arrancar o al restablecerse, y grabar el STM32
       conserva ese nombre. Después de grabar se lee el nombre que ANUNCIA la placa (no el del inventario ni el de la lista
       del navegador, que puede ser viejo) y, si es el genérico, RST4 repone el de la identidad grabada. */
    const canon = n => String(n || '').trim().toUpperCase().replace(/-/g, '_');
    const pausa = (ms, signal) => bounded(sleep(ms), signal, ms + 5000);
    async function leerNombre(device, signal, limite = 25000) {
        const fin = Date.now() + limite;
        do {
            check(signal);
            try {
                const server = device.gatt.connected ? device.gatt : await bounded(device.gatt.connect(), signal);
                const service = await bounded(server.getPrimaryService(GAP_SERVICE), signal);
                const value = await bounded((await bounded(service.getCharacteristic(GAP_NAME), signal)).readValue(), signal);
                const nombre = new TextDecoder().decode(value).replace(/\0+$/, '').trim();
                if (nombre) return nombre;
            } catch (e) { check(signal); device.gatt.disconnect(); }
            await pausa(700, signal);
        } while (Date.now() < fin);
        return null;
    }
    async function corregirNombre(device, pcb, signal, stage, forzar = false, espera = 0) {
        stage('Comprobando el nombre Bluetooth que anuncia la R1');
        const antes = await leerNombre(device, signal);
        let nombre = antes;
        if (canon(antes) === canon(pcb.nombre)) return { ok: true, nombre, antes, cambiado: false };
        // Un nombre distinto del genérico pudo ponerlo una persona: RST4 borraría también sus ajustes, así que solo se avisa.
        if (!forzar && !/(0000|XXXX)$/.test(canon(antes || device.name))) return { ok: false, nombre, antes, cambiado: false };
        if (espera) await pausa(espera, signal);   // el STM32 recién grabado todavía está arrancando
        for (let intento = 1; intento <= 3; intento++) {
            stage('Corrigiendo el nombre Bluetooth de la R1' + (intento > 1 ? ' (intento ' + intento + ' de 3)' : ''));
            try {
                const server = device.gatt.connected ? device.gatt : await bounded(device.gatt.connect(), signal);
                const service = await bounded(server.getPrimaryService(R1_SERVICE), signal);
                const char = await bounded(service.getCharacteristic(R1_CHAR), signal);
                await bounded(char.writeValueWithResponse(new TextEncoder().encode('RST4')), signal);
                // Conectados hasta que el STM32 termine de arrancar: el ESP32 aplica el nombre reiniciándose al soltar
                // Bluetooth, y si lo hace antes el STM32 se queda sin la MAC («S29 sin MAC»).
                await pausa(15000, signal);
            } catch (e) { check(signal); }
            device.gatt.disconnect();
            await pausa(4000, signal);
            stage('Comprobando el nombre Bluetooth después del reinicio');
            nombre = await leerNombre(device, signal);
            if (canon(nombre) === canon(pcb.nombre)) return { ok: true, nombre, antes, cambiado: true };
        }
        return { ok: false, nombre, antes, cambiado: false };
    }
    /* Botón «Corregir nombre Bluetooth»: placas ya programadas que siguen anunciando 0000. No graba firmware. */
    async function fixName({ pcb, signal, stage }) {
        if (!navigator.bluetooth || !window.isSecureContext) throw new Error('Se necesita Bluetooth y Chrome/Edge en HTTPS o localhost.');
        check(signal);
        unit = 'R1';
        let device, chars;
        const abortDevice = () => device?.gatt?.disconnect();
        try {
            const selection = chooseDevice(pcb);
            stage('Selecciona la R1 conectada por Bluetooth');
            device = await bounded(selection, signal, 120000);
            devices.set(pcb.nombre, device);
            signal?.addEventListener('abort', abortDevice);
            stage('Conectando y verificando la identidad de la R1');
            let info;
            ({ chars, info } = await readDevice(device, signal));
            if (info.enrollment === 1) throw new Error('Esta R1 todavía tiene la base genérica: primero dala de alta (sección ESP32) y graba su STM32.');
            if (canon(info.nombre) !== canon(pcb.nombre)) throw new Error('La placa elegida es ' + info.nombre + ', no ' + pcb.nombre + '.');
            if (String(info.stm_fw || '') === '4.9') throw new Error('El STM32 todavía tiene la base genérica 4.9: grábalo primero por Bluetooth. El nombre se corrige solo al terminar.');
            cleanup(chars); chars = null;
            return await corregirNombre(device, pcb, signal, stage, true);
        } finally {
            signal?.removeEventListener('abort', abortDevice);
            cleanup(chars);
            device?.gatt?.disconnect();
        }
    }
    function stmPending() { try { return JSON.parse(sessionStorage.getItem(STM_STORAGE) || 'null'); } catch (_) { return null; } }
    function stmSave(value) { if (value) sessionStorage.setItem(STM_STORAGE, JSON.stringify(value)); else sessionStorage.removeItem(STM_STORAGE); }
    /* v1.4.123: OTA del STM32 de la R1. El servidor arma la imagen .tqtstm (aplicación del catálogo + identidad de la placa),
       la firma con la clave de la unidad y la cifra; el ESP32 la guarda, la comprueba y la graba por el cargador del STM32. */
    async function executeStm(options, recovery = false) {
        const { pcb, firmwareId, api, signal, stage, progress, committing } = options;
        if (!navigator.bluetooth || !window.isSecureContext) throw new Error('OTA requiere Bluetooth y Chrome/Edge en HTTPS o localhost.');
        check(signal);
        unit = 'R1';
        let device, chars, job = null, committed = false;
        const abortDevice = () => device?.gatt?.disconnect();
        // El STM32 ya quedó grabado y registrado: un fallo aquí se informa, pero no deshace el resultado.
        const conNombre = async data => {
            committing(false); cleanup(chars);
            let nombre_ble;
            try { nombre_ble = await corregirNombre(device, pcb, signal, stage, false, 6000); }
            catch (e) { nombre_ble = { ok: false, nombre: null, error: String(e?.message || e) }; }
            return Object.assign({}, data, { nombre_ble });
        };
        try {
            const selection = chooseDevice(pcb);
            stage('Selecciona la R1 conectada por Bluetooth');
            device = await bounded(selection, signal, 120000);
            devices.set(pcb.nombre, device);
            signal?.addEventListener('abort', abortDevice);
            stage('Conectando y verificando la identidad de la R1');
            let info;
            ({ chars, info } = await readDevice(device, signal));
            if (![pcb.nombre, pcb.nombre.replace(/-/g, '_')].includes(info.nombre) || info.ota_protocol !== 1) throw new Error('La placa no corresponde a la R1 elegida o no tiene OTA compatible.');
            if (info.stm_ota !== 1) throw new Error('El ESP32 de esta R1 no actualiza el STM32: instala primero el ESP32 5.0 por serial.');
            if (recovery) {
                const saved = stmPending();
                if (!saved || saved.pcb_id !== pcb.id) throw new Error('No hay actualización del STM32 pendiente para esta R1.');
                stage('Comprobando la versión del STM32');
                const result = await api('/api/esp32/ota/stm/result/' + saved.job_id, { method: 'POST', body: info });
                if (!result.ok) throw new Error(result.error);
                stmSave(null); return await conNombre(result.data);
            }
            if (stmPending()) throw new Error('Primero comprueba o descarta la actualización del STM32 pendiente.');
            stage('STM32 actual: FW ' + (info.stm_fw || '?') + '. Preparando la imagen cifrada');
            const prepared = await api('/api/esp32/ota/stm/prepare/' + pcb.id, { method: 'POST', body: { firmware_id: firmwareId, device: info } });
            if (!prepared.ok) throw new Error(prepared.error);
            job = prepared.data.job_id;
            const chunk = Math.min(chars.fast ? 500 : 180, Math.max(1, info.chunk || 16));
            chars.latest = null;
            await bounded(chars.control.writeValueWithResponse(new Uint8Array([5])), signal);
            await waitState(chars, s => s.state === 'manifest', signal);
            await stream(chars, decode(prepared.data.manifest), chunk, signal, true, progress);
            stage('Enviando la imagen del STM32 (FW ' + prepared.data.fw + ') por Bluetooth');
            const encrypted = decode(prepared.data.encrypted_image);
            progress(0, encrypted.length, { elapsed: 0 });
            await stream(chars, encrypted, chunk, signal, false, progress);
            await waitState(chars, s => s.state === 'ready', signal, 60000);
            // Desde aquí el ESP32 ya tiene la imagen verificada: si se corta, la reintenta solo.
            stmSave({ pcb_id: pcb.id, nombre: pcb.nombre, job_id: job, fw: prepared.data.fw }); committing(true); committed = true;
            stage('Imagen verificada por el ESP32; grabando el STM32 por su cargador (no apagues la tarjeta)');
            let shown = -1;
            chars.onProgress = s => { if (s && (s.state === 'stm_flashing' || s.state === 'stm_verifying') && s.total) {
                const p = Math.floor(s.offset / s.total * 100); if (p !== shown) { shown = p; progress(s.offset, s.total, { elapsed: 0, stm: true }); } } };
            chars.slowPoll = 300;
            await bounded(chars.control.writeValueWithResponse(new Uint8Array([2])), signal);
            await waitState(chars, s => s.state === 'stm_done', signal, 300000);
            chars.onProgress = null;
            stage('STM32 grabado; comprobando la versión que arrancó');
            info = await bootInfo(chars, signal);
            const result = await api('/api/esp32/ota/stm/result/' + job, { method: 'POST', body: info });
            if (!result.ok) throw new Error(result.error);
            stmSave(null);
            return await conNombre(result.data);
        } catch (error) {
            if (job && !committed) {
                if (device?.gatt?.connected && chars?.control) {
                    try { await bounded(chars.control.writeValueWithResponse(new Uint8Array([3])), null, 3000); } catch (_) { /* disconnect also aborts */ }
                }
                await api('/api/esp32/ota/cancel/' + job, { method: 'POST', body: { error: String(error?.message || error).slice(0, 1000) } });
            }
            if (committed && stmPending()) throw new Error(String(error?.message || error) + ' El ESP32 guarda la imagen y reintenta solo: deja la R1 encendida y luego pulsa «Comprobar STM32 pendiente».');
            throw error;
        } finally {
            signal?.removeEventListener('abort', abortDevice);
            if (chars) { chars.onProgress = null; chars.slowPoll = 0; }
            cleanup(chars);
            device?.gatt?.disconnect(); committing(false);
        }
    }
    async function execute(options, recovery = false) {
        const { pcb, firmwareId, api, signal, stage, progress, committing } = options;
        if (!navigator.bluetooth || !window.isSecureContext) throw new Error('OTA requiere Bluetooth y Chrome/Edge en HTTPS o localhost.');
        check(signal);
        let device, chars, job = null, committed = false;
        const abortDevice = () => device?.gatt?.disconnect();
        async function completed(result) {
            save(null);
            if(result.data.migration_required) {
                if(options.migrationAttempt) throw new Error('No se confirmó la transición al nombre exacto.');
                // Reuse the fresh connection that just authenticated the bridge.
                // A queued disconnect event can otherwise tear down the next connect.
                cleanup(chars);committing(false);
                stage('Compatibilidad instalada; aplicando el nombre exacto del inventario');
                return await execute({...options,migrationAttempt:true},false);
            }
            return result.data;
        }
        try {
            // Keep requestDevice in the click gesture, before network operations.
            unit = pcb.tipo === 'R1' ? 'R1' : 'R2';
            const name=pcb.nombre;
            const legacy=pcb.nombre.replace(/-/g, '_');
            const selection = chooseDevice(pcb);
            stage('Selecciona la ' + unit + ' conectada por Bluetooth');
            device = await bounded(selection, signal, 120000);
            devices.set(name,device);
            signal?.addEventListener('abort', abortDevice);
            stage('Conectando y verificando la identidad de la ' + unit);
            let info;
            ({chars,info} = await readDevice(device, signal));
            if(unit==='R1' && info.enrollment===1 && !recovery) {   // v1.4.135: R1 genérica: el alta la deja registrada con su 5.x
                const done=await enroll(chars,pcb,firmwareId,api,info,signal,stage);
                return done.registered;
            }
            if(unit==='R2' && info.enrollment===1 && !recovery) info=await enroll(chars,pcb,firmwareId,api,info,signal,stage);
            if (![name,legacy].includes(info.nombre) || info.ota_protocol !== 1) throw new Error('La placa no corresponde a la ' + unit + ' elegida o no tiene OTA compatible.');
            if (recovery) {
                const saved = pending();
                if (!saved || saved.pcb_id !== pcb.id) throw new Error('No hay OTA pendiente para esta ' + unit + '.');
                stage('Verificando el firmware instalado');
                const result = await api('/api/esp32/ota/result/' + saved.job_id, { method: 'POST', body: info });
                if (!result.ok) throw new Error(result.error);
                return await completed(result);
            }
            if (pending()) throw new Error('Primero verifica o descarta la OTA pendiente.');
            stage('Autorizando y preparando el firmware cifrado');
            const prepared = await api('/api/esp32/ota/prepare/' + pcb.id, { method: 'POST', body: { firmware_id: firmwareId, device: info } });
            if (!prepared.ok) throw new Error(prepared.error);
            job = prepared.data.job_id;
            const chunk = Math.min(chars.fast ? 500 : 180, Math.max(1, info.chunk || 16));
            chars.latest = null;
            await bounded(chars.control.writeValueWithResponse(new Uint8Array([1])), signal);
            await waitState(chars, s => s.state === 'manifest', signal);
            await stream(chars, decode(prepared.data.manifest), chunk, signal, true, progress);
            stage('Enviando firmware por Bluetooth');
            const encrypted = decode(prepared.data.encrypted_image);
            progress(0, encrypted.length, { elapsed: 0 });
            await stream(chars, encrypted, chunk, signal, false, progress);
            await waitState(chars, s => s.state === 'ready', signal);
            // Cancellation is safe up to this point. Afterwards the device may already boot the new slot.
            save({ pcb_id: pcb.id, nombre: pcb.nombre, job_id: job }); committing(true); committed = true;
            stage('Firmware verificado; activando y reiniciando la ' + unit);
            await bounded(chars.control.writeValueWithResponse(new Uint8Array([2])), signal);
            const disconnectDeadline = Date.now() + 10000;
            while (device.gatt.connected && Date.now() < disconnectDeadline) await sleep(100);
            // Some Bluetooth stacks retain connected=true across the ESP32 reset.
            // Reopen GATT and let the server authenticate the new image, nonce and
            // partition; a missed disconnect event is not a failed installation.
            if (device.gatt.connected) {
                cleanup(chars);
                device.gatt.disconnect();
                await sleep(300);
            }
            stage('Reconectando y comprobando la nueva versión');
            cleanup(chars);
            ({chars,info} = await readDevice(device, signal));
            const result = await api('/api/esp32/ota/result/' + job, { method: 'POST', body: info });
            if (!result.ok) throw new Error(result.error);
            return await completed(result);
        } catch (error) {
            if (job && !committed) {
                if (device?.gatt?.connected && chars?.control) {
                    try { await bounded(chars.control.writeValueWithResponse(new Uint8Array([3])), null, 3000); } catch (_) { /* disconnect also aborts */ }
                }
                await api('/api/esp32/ota/cancel/' + job, { method: 'POST',body:{error:String(error?.message || error).slice(0,1000)} });
            }
            if (committed && pending()) throw new Error(String(error?.message || error) + ' Quedó un resultado pendiente de verificación; no repitas la instalación por serial.');
            throw error;
        } finally {
            signal?.removeEventListener('abort', abortDevice);
            cleanup(chars);
            device?.gatt?.disconnect(); committing(false);
        }
    }
    window.TQTR2OTA = {
        execute, pending, executeStm, stmPending, fixName,
        async discardStm(api) {
            const value = stmPending(); if (!value) return;
            const result = await api('/api/esp32/ota/cancel/' + value.job_id, { method: 'POST' });
            if (!result.ok) throw new Error(result.error); stmSave(null);
        },
        async discard(api) {
            const value = pending(); if (!value) return;
            const result = await api('/api/esp32/ota/cancel/' + value.job_id, { method: 'POST' });
            if (!result.ok) throw new Error(result.error); save(null);
        }
    };
})();
