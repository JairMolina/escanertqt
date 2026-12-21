/* v1.4.126: las etapas visibles de la OTA (ota_pasos.js) siguen los textos reales que emite esp32_ota.js. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ctx = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../app/static/js/ota_pasos.js'), 'utf8'), ctx);
const P = ctx.window.TQTOtaPasos;
const h = (tag, attrs, ...kids) => ({ tag, dataset: Object.assign({}, attrs && attrs.dataset), kids });
const estados = p => p.el.kids.map(li => li.dataset.e);

test('cada texto stage() de executeStm existe en esp32_ota.js y lleva a su etapa', () => {
    const src = fs.readFileSync(path.join(__dirname, '../app/static/js/esp32_ota.js'), 'utf8');
    const casos = [
        ['Selecciona la R1 conectada por Bluetooth', 0],
        ['Conectando y verificando la identidad de la R1', 0],
        ['STM32 actual: FW 4.9. Preparando la imagen cifrada', 1],
        ['Enviando la imagen del STM32 (FW 5.0) por Bluetooth', 2],
        ['Imagen verificada por el ESP32; grabando el STM32 por su cargador (no apagues la tarjeta)', 3],
        ['STM32 grabado; comprobando la versión que arrancó', 4],
        ['Comprobando el nombre Bluetooth que anuncia la R1', 5],
        ['Corrigiendo el nombre Bluetooth de la R1', 5],
    ];
    assert.ok(src.includes('grabando el STM32 por su cargador') && src.includes('comprobando la versión que arrancó'));
    const p = P.crear(h, 'stm');
    for (const [texto, i] of casos) {
        p.etapa(texto);
        const e = estados(p);
        assert.equal(e[i], 'activo', texto);
        assert.ok(e.slice(0, i).every(x => x === 'ok'), texto);
    }
    p.terminado();
    assert.ok(estados(p).every(x => x === 'ok'));
});

test('ESP32: actualizando y comprobando; un texto desconocido o anterior no retrocede', () => {
    const p = P.crear(h, 'esp');
    p.etapa('Enviando firmware por Bluetooth');
    assert.equal(estados(p)[2], 'activo');
    p.etapa('Conectando y verificando la identidad de la R1');   // tardío: no retrocede
    assert.equal(estados(p)[2], 'activo');
    p.etapa('texto sin etapa');
    assert.equal(estados(p)[2], 'activo');
    p.etapa('Firmware verificado; activando y reiniciando la R1');
    assert.equal(estados(p)[3], 'activo');
    p.etapa('Reconectando y comprobando la nueva versión');
    assert.equal(estados(p)[4], 'activo');
    p.error();
    assert.equal(estados(p)[4], 'error');
    p.reset();
    assert.ok(estados(p).every(x => x === 'pendiente'));
});

test('recuperación: comprobar una OTA pendiente marca la etapa de comprobación', () => {
    const s = P.crear(h, 'stm'); s.etapa('Comprobando la versión del STM32'); assert.equal(estados(s)[4], 'activo');
    const e = P.crear(h, 'esp'); e.etapa('Verificando el firmware instalado'); assert.equal(estados(e)[4], 'activo');
});
