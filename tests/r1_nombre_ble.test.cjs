/* v1.4.146: después de grabar el STM32 por Bluetooth la R1 no puede quedar anunciándose como 0000.
   Modelo de la R1 según su firmware: la EEPROM conserva el nombre al grabar; RST4 lo repone desde la identidad de la Flash;
   el ESP32 aplica el nombre nuevo reiniciándose al quedar sin cliente Bluetooth. Sin hardware. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../app/static/js/esp32_ota.js'), 'utf8');
const texto = v => new DataView(new TextEncoder().encode(typeof v === 'string' ? v : JSON.stringify(v)).buffer);

function r1({ eeprom = 'TQT_R1_V30_0000', stmFw = '4.9', perfil = 'TQT-R1-V30-0128', enrollment = 0, sordos = 0, gap = true } = {}) {
    const m = { eeprom, flash: stmFw === '4.9' ? 'TQT_R1_V30_0000' : 'TQT_R1_V30_0128', ble: eeprom, stmFw, rst4: 0, registrada: false, cancelada: 0, pendiente: false };
    const st = { state: 'idle', offset: 0, total: 0, error: '' };
    const imagen = new Uint8Array(400).fill(7), manifiesto = new Uint8Array(138);
    const chars = {
        'd45a0002': { readValue: async () => texto({ nombre: perfil, ota_protocol: 1, stm_ota: 1, stm_fw: m.stmFw, boot_valid: true, chunk: 180, enrollment }) },
        'd45a0003': { writeValueWithResponse: async b => {
            if (b[0] === 5) Object.assign(st, { state: 'manifest', offset: 0 });
            if (b[0] === 2) { m.stmFw = '5.0'; m.flash = 'TQT_R1_V30_0128'; st.state = 'stm_done'; }   // la EEPROM no se toca
        } },
        'd45a0004': { writeValueWithResponse: async b => {
            st.offset += b.length - 4;
            if (st.state === 'manifest' && st.offset === 138) Object.assign(st, { state: 'receiving', offset: 0 });
            else if (st.state === 'receiving' && st.offset === imagen.length) st.state = 'ready';
        } },
        'd45a0005': { readValue: async () => texto(st) },
        'beb5483e': { writeValueWithResponse: async b => {
            assert.equal(new TextDecoder().decode(b), 'RST4');
            m.rst4++;
            if (m.rst4 > sordos) { m.eeprom = m.flash; m.pendiente = m.ble !== m.eeprom; }
        } },
        '00002a00': { readValue: async () => { if (!gap) throw new Error('NotSupported'); return texto(m.ble); } },
    };
    const permitidos = new Set();
    const device = { name: eeprom, gatt: { connected: false,
        async connect() { this.connected = true; return this; },
        async getPrimaryService(id) { if (!permitidos.has(id)) throw new Error('SecurityError ' + id); return { getCharacteristic: async c => chars[c.slice(0, 8)] }; },
        disconnect() { this.connected = false; if (m.pendiente) { m.ble = m.eeprom; m.pendiente = false; } } } };
    const storage = new Map();
    const context = vm.createContext({ window: { isSecureContext: true },
        navigator: { bluetooth: { requestDevice: async o => { o.optionalServices.forEach(s => permitidos.add(s)); return device; } } },
        sessionStorage: { getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v), removeItem: k => storage.delete(k) },
        TextDecoder, TextEncoder, Uint8Array, DataView, atob: s => Buffer.from(s, 'base64').toString('binary'),
        Date: { now: () => performance.now() * 200 }, setTimeout: (f, ms) => setTimeout(f, ms / 200), clearTimeout, performance, console });
    vm.runInContext(source, context);
    const api = async url => {
        if (url.includes('/stm/prepare/')) return { ok: true, data: { job_id: 'j', fw: '5.0', manifest: Buffer.from(manifiesto).toString('base64'), encrypted_image: Buffer.from(imagen).toString('base64') } };
        if (url.includes('/stm/result/')) { m.registrada = true; return { ok: true, data: { fw: '5.0', previous_fw: '4.9' } }; }
        if (url.includes('/cancel/')) { m.cancelada++; return { ok: true }; }
        throw new Error(url);
    };
    const etapas = [];
    const opciones = { pcb: { id: 149, tipo: 'R1', serie: '0128', nombre: 'TQT-R1-V30-0128' }, firmwareId: 'fw50', api, signal: new AbortController().signal,
        stage: t => etapas.push(t), progress() {}, committing() {} };
    return { m, etapas, opciones, ota: context.window.TQTR2OTA, storage };
}

test('base genérica: al terminar la grabación la placa anuncia su número real', async () => {
    const p = r1();
    const r = await p.ota.executeStm(p.opciones);
    assert.equal(p.m.ble, 'TQT_R1_V30_0128');
    assert.equal(p.m.rst4, 1);
    assert.deepEqual({ ...r.nombre_ble }, { ok: true, nombre: 'TQT_R1_V30_0128', antes: 'TQT_R1_V30_0000', cambiado: true });
    assert.equal(p.storage.size, 0);
});

test('si el STM32 aún arrancaba y perdió el primer RST4, se reintenta', async () => {
    const p = r1({ sordos: 1 });
    assert.equal((await p.ota.executeStm(p.opciones)).nombre_ble.ok, true);
    assert.equal(p.m.rst4, 2);
});

test('con el nombre ya correcto no se borran los ajustes', async () => {
    const p = r1({ eeprom: 'TQT_R1_V30_0128', stmFw: '5.0' });
    const r = await p.ota.executeStm(p.opciones);
    assert.equal(r.nombre_ble.ok, true); assert.equal(p.m.rst4, 0);
});

test('un nombre distinto del genérico solo se avisa', async () => {
    const p = r1({ eeprom: 'TQT_R1_V30_0077', stmFw: '5.0', perfil: 'TQT-R1-V30-0128' });
    const chooser = p.ota; p.opciones.pcb.serie = '0077';   // la placa se elige en la ventana por su nombre anterior
    const r = await chooser.executeStm(p.opciones);
    assert.equal(r.nombre_ble.ok, false); assert.equal(r.nombre_ble.nombre, 'TQT_R1_V30_0077'); assert.equal(p.m.rst4, 0);
});

test('si nunca cambia, la grabación queda registrada y se informa el nombre leído', async () => {
    const p = r1({ sordos: 99 });
    const r = await p.ota.executeStm(p.opciones);
    assert.equal(p.m.registrada, true); assert.equal(p.m.cancelada, 0); assert.equal(p.m.rst4, 3);
    assert.equal(r.nombre_ble.ok, false); assert.equal(r.nombre_ble.nombre, 'TQT_R1_V30_0000');
});

test('si el navegador no deja leer el nombre, no se da por bueno', async () => {
    const p = r1({ gap: false });
    const r = await p.ota.executeStm(p.opciones);
    assert.ok(p.m.rst4 >= 1); assert.equal(r.nombre_ble.ok, false); assert.equal(r.nombre_ble.nombre, null);
});

test('una placa ya en 5.0 que quedó como 0000 se corrige al volver a actualizar su STM32', async () => {
    const p = r1({ stmFw: '5.0' });
    const r = await p.ota.executeStm(p.opciones);
    assert.equal(r.nombre_ble.cambiado, true); assert.equal(p.m.ble, 'TQT_R1_V30_0128');
});

/* v1.4.148 */
test('lo pendiente de otra R1 no bloquea esta ni se pierde', async () => {
    const p = r1(), otra = { pcb_id: 139, nombre: 'TQT-R1-V30-0103', job_id: 'j103', fw: '5.0' };
    p.storage.set('tqt-r1-stm-ota-pending', JSON.stringify(otra));   // forma anterior: un solo registro por pestaña
    assert.equal(p.ota.stmPending(149), null);
    assert.equal(p.ota.stmPending(139).job_id, 'j103');
    await p.ota.executeStm(p.opciones);
    assert.equal(p.m.registrada, true);
    assert.equal(p.ota.stmPending(149), null);
    assert.equal(p.ota.stmPending(139).job_id, 'j103');
    await p.ota.discardStm(p.opciones.api, 139);
    assert.equal(p.m.cancelada, 1); assert.equal(p.storage.size, 0);
});

test('lo pendiente de la misma R1 sí impide volver a grabarla', async () => {
    const p = r1();
    p.storage.set('tqt-r1-stm-ota-pending', JSON.stringify({ 149: { pcb_id: 149, job_id: 'j149' } }));
    await assert.rejects(p.ota.executeStm(p.opciones), /pendiente de esta R1/);
    assert.equal(p.m.registrada, false);
});

test('un dato guardado ilegible no bloquea', () => {
    const p = r1(); p.storage.set('tqt-r1-stm-ota-pending', '{roto');
    assert.equal(p.ota.stmPending(149), null);
});

test('no queda el botón manual: la corrección es automática', () => {
    const ui = fs.readFileSync(path.join(__dirname, '../app/static/js/r1_stm_ble.js'), 'utf8');
    assert.ok(!/fixName|Corregir nombre/.test(ui + source));
});
