/* v1.4.126: etapas visibles de una actualización por Bluetooth (OTA) de la R1/R2.
   Usa los mismos estilos que los pasos de la instalación USB (.prog-pasos / .prog-paso).
   Las etapas se deducen del texto que emite esp32_ota.js en stage(); un texto desconocido no mueve la etapa. */
(function () {
    'use strict';
    const ETAPAS = {
        stm: [
            ['conectar', 'Conectar y verificar', /^Selecciona|^Conectando/i],
            ['preparar', 'Preparar imagen', /Preparando la imagen|STM32 actual/i],
            ['enviar', 'Enviar al ESP32', /Enviando la imagen/i],
            ['programar', 'Programando STM32', /grabando el STM32|Imagen verificada/i],
            ['comprobar', 'Comprobando versión', /comprobando la versión que arrancó|STM32 grabado|Comprobando la versión del STM32/i],
            ['nombre', 'Nombre Bluetooth', /nombre Bluetooth/i],   // v1.4.146
            ['guardar', 'Guardado en la web', /^$/],
        ],
        esp: [
            ['conectar', 'Conectar y verificar', /^Selecciona|^Conectando/i],
            ['preparar', 'Preparar firmware', /Autorizando|preparando el firmware|Asignando identidad/i],
            ['enviar', 'Enviando por Bluetooth', /Enviando firmware/i],
            ['actualizar', 'Actualizando (reinicio)', /activando y reiniciando|Compatibilidad instalada/i],
            ['comprobar', 'Comprobando versión', /Reconectando|comprobando la nueva versión|Verificando el firmware instalado/i],
            ['guardar', 'Guardado en la web', /^$/],
        ],
    };
    function crear(h, tipo) {
        const lista = ETAPAS[tipo] || ETAPAS.esp;
        const els = {};
        const el = h('ol', { class: 'prog-pasos prog-pasos-ota', 'aria-label': 'Etapas de la actualización por Bluetooth' }, ...lista.map(([id, t]) => {
            const li = h('li', { class: 'prog-paso', dataset: { e: 'pendiente' } }, h('span', { class: 'prog-paso-ico' }), h('span', { class: 'prog-paso-t' }, t));
            els[id] = li;
            return li;
        }));
        let actual = -1;
        function ir(i) {
            if (i < actual) return;   // nunca retrocede: un mensaje tardío no deshace el avance
            lista.forEach(([id], k) => { els[id].dataset.e = k < i ? 'ok' : k === i ? 'activo' : 'pendiente'; });
            actual = i;
        }
        return {
            el,
            reset() { actual = -1; lista.forEach(([id]) => { els[id].dataset.e = 'pendiente'; }); },
            etapa(texto) { const i = lista.findIndex(([, , re]) => re.source !== '^$' && re.test(String(texto || ''))); if (i >= 0) ir(i); },
            terminado(falla) { lista.forEach(([id]) => { els[id].dataset.e = id === falla ? 'error' : 'ok'; }); actual = lista.length; },
            error() { const a = lista.find(([id]) => els[id].dataset.e === 'activo'); if (a) els[a[0]].dataset.e = 'error'; },
        };
    }
    window.TQTOtaPasos = { crear, ETAPAS };
})();
