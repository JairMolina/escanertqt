// v1.4.120: Reporte Externo de Pruebas TQT (node puro): lenguaje sencillo, sin comandos ni tramas, y nombre del PDF.
"use strict";
const assert = require("assert");
const path = require("path");
const X = require(path.join(__dirname, "..", "app", "static", "js", "tqt_reporte_externo.js"));

const PROHIBIDO = /\b(PPON|POFF|STATUS|RESET\w*|S29|MOV|PB=|TQT=|ON=|OFF=|err\s*=|ACK|MACR?|SEN_MOT|GATT)\b|([0-9A-F]{2}:){5}[0-9A-F]{2}/i;
const textos = (d) => [d.resumen, d.fallo, d.causa, d.posicionFinal, ...d.observaciones,
  ...d.etapas.flatMap((e) => [e.titulo, e.texto, e.motivo, e.estado])].filter(Boolean);

const steps = [
  ["Restablecer e identificar R1", "aprobado", "TQT_R1_V30_0029 | ID 29 | FW 4.3 | MAC 30AEA4112233"],
  ["Verificar estado inicial del motor", "aprobado", "Inicio: cerrado (ON=1 OFF=0); MOTOR=1 · recuperado automáticamente con PPON (estaba a medio camino)"],
  ["R1 serial · PPON movimiento", "aprobado", "PPON → abierto; MOV 3→4; PB=1 · reintento automático (no asentó al primer comando)"],
  ["R1 serial · PPON repetición", "aprobado", "PPON → abierto; MOV 4→4; PB=1"],
  ["R1 serial · POFF movimiento", "aprobado", "POFF → cerrado; MOV 4→5; PB=1"],
  ["R1 serial · POFF repetición", "aprobado", "POFF → cerrado; MOV 5→5; PB=1"],
  ["Localizar y conectar R1 BLE", "aprobado", "TQT_R1 (30:AE:A4:11:22:33) | criterio MAC"],
  ["R1 ble · PPON movimiento", "fallido", "No llegó S29 final: abierto, MOV=6, PB=2, TQT=0"],
  ["R1 BLE · Repetición sin movimiento", "pendiente", ""],
  ["R1 BLE · Movimiento inverso", "pendiente", ""],
  ["R1 BLE · Repetición inversa", "pendiente", ""],
  ["Desconectar R1 y conectar R2 BLE automáticamente", "pendiente", ""],
  ["R2 BLE · Primer movimiento", "pendiente", ""],
  ["R2 BLE · Movimiento inverso", "pendiente", ""],
].map(([name, state, detail]) => ({ name, state, detail, duration_s: 4.2 }));
const report = { card: "TQT_R1_V30_0029", firmware: "4.3", hardware: "3.0", ending_position: "abierto", steps,
  issue: "No llegó S29 final: abierto, MOV=6, PB=2, TQT=0",
  warnings: ["Motor: PPON (serial) no asentó el perno en 10 s (sensores ON=0 OFF=0); se repitió el comando y asentó abierto.",
    "Motor: al iniciar el perno estaba a medio camino (ON=0 OFF=0); se destrabó automáticamente con PPON."] };
const d = X.construir({ result: "fallido", state: "done", operator: "Operador", created: 1764800000, updated: 1764800190 }, report);

assert.strictEqual(d.resultado, "No aprobada");
assert.strictEqual(d.etapas.length, 14);
assert.strictEqual(d.avance, "7 de 14 revisiones correctas");
assert.ok(/abrir el perno por Bluetooth/.test(d.etapas[7].titulo), d.etapas[7].titulo);
assert.ok(/no llegó a su posición/.test(d.etapas[7].motivo));
assert.ok(/revisión 8/.test(d.fallo));
assert.ok(/R2/.test(d.etapas[12].titulo));
assert.strictEqual(d.observaciones.length, 2);
for (const t of textos(d)) assert.ok(!PROHIBIDO.test(t), "texto técnico en el reporte externo: " + t);

// R2 no encontrada → no verificada, motivo claro
const nv = X.construir({ result: "no_verificado" }, { steps: [{ name: "Desconectar R1 y conectar R2 BLE automáticamente", state: "no_verificado",
  detail: "No se encontró la R2 (MACR 30:AE:A4:44:55:66) en 3 escaneos BLE. Detectados: ninguno" }] });
assert.strictEqual(nv.resultado, "No se pudo verificar");
assert.ok(/secundaria \(R2\)/.test(nv.etapas[0].motivo));
for (const t of textos(nv)) assert.ok(!PROHIBIDO.test(t), t);

// entradas vacías no rompen
const v = X.construir(null, null);
assert.strictEqual(v.etapas.length, 0);
X.construir({ state: "running" }, { steps: [null, {}], warnings: [null] });

assert.strictEqual(X.tituloArchivo("TQT_R1_V30_0029"), "Reporte · TQT_R1_V30_0029");
assert.strictEqual(X.tituloArchivo("a/b:c"), "Reporte · a_b_c");
console.log("tqt_reporte_externo: OK");
