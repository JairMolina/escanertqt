/* v1.4.120: Reporte Externo de Pruebas TQT. Traduce el reporte técnico de una ejecución (etapas, avisos y motivo) a
   lenguaje sencillo para cualquier persona: qué hizo el perno/motor y si salió bien. Nunca muestra comandos (PPON,
   POFF, STATUS…), tramas (S29, MOV, ON/OFF, err=…), MAC ni el LOG. Módulo puro (sin DOM) para poder probarlo. */
(function (root) {
  "use strict";

  const RESULTADO = {
    aprobado: { k: "ok", txt: "Aprobada", frase: "La tarjeta pasó todas las revisiones de funcionamiento." },
    aprobado_con_advertencias: { k: "warn", txt: "Aprobada con observaciones", frase: "La tarjeta funcionó correctamente, con algunas observaciones menores que se detallan abajo." },
    fallido: { k: "bad", txt: "No aprobada", frase: "La tarjeta no pasó la prueba: una de las revisiones falló." },
    no_verificado: { k: "muted", txt: "No se pudo verificar", frase: "La prueba no pudo confirmar el funcionamiento completo de la tarjeta; debe repetirse o revisarse." },
  };
  const ESTADO = { aprobado: "Correcto", fallido: "Falló", no_verificado: "No se pudo verificar" };
  const POSICION = { abierto: "abierto", cerrado: "cerrado" };

  const VIA = { serial: "por cable", ble: "por Bluetooth" };
  // Primer movimiento / repetición / inverso cuando la etapa no llegó a ejecutarse y conserva su nombre genérico.
  const GENERICO = {
    "primer movimiento": ["Primer movimiento del perno", "Se ordena mover el perno a la posición contraria a la que tenía."],
    "repetición sin movimiento": ["Repetición de la orden", "Se repite la misma orden con el perno ya en su lugar; no debe moverse de más."],
    "movimiento inverso": ["Movimiento de regreso del perno", "Se ordena regresar el perno a su posición original."],
    "repetición inversa": ["Repetición de la orden de regreso", "Se repite la orden de regreso con el perno ya en su lugar; no debe moverse de más."],
  };

  function accion(cmd) {
    if (/PPON/i.test(cmd)) return { verbo: "abrir", hecho: "abierto" };
    if (/POFF/i.test(cmd)) return { verbo: "cerrar", hecho: "cerrado" };
    return null;
  }

  /** Título y descripción en lenguaje sencillo de una etapa, según su nombre y su resultado. */
  function describirEtapa(step, i) {
    const nombre = String(step?.name || ""), ok = step?.state === "aprobado", det = String(step?.detail || "");
    if (/^Restablecer e identificar/i.test(nombre) || i === 0 && !nombre)
      return ["Encendido e identificación de la tarjeta", ok
        ? "Se reinició la tarjeta principal (R1) y respondió identificándose correctamente."
        : "Se reinicia la tarjeta principal (R1) y se comprueba que responda e informe su identidad."];
    if (/estado inicial del motor/i.test(nombre)) {
      const pos = (det.match(/Inicio:\s*(abierto|cerrado)/i) || [])[1];
      let t = ok ? "Los sensores del perno funcionan" + (pos ? " y el perno estaba " + POSICION[pos.toLowerCase()] : "") + "." : "Se revisa en qué posición está el perno y que sus sensores funcionen.";
      if (ok && /recuperado|asentar solo|medio camino/i.test(det)) t += " Al inicio el perno estaba a medio camino y se acomodó automáticamente.";
      return ["Revisión inicial del perno", t];
    }
    if (/conectar R2/i.test(nombre))
      return ["Conexión Bluetooth con la tarjeta secundaria (R2)", ok
        ? "La tarjeta secundaria se encontró y se conectó por Bluetooth."
        : "Se busca la tarjeta secundaria (R2) por Bluetooth y se conecta."];
    if (/^Localizar y conectar R1/i.test(nombre))
      return ["Conexión Bluetooth con la tarjeta principal (R1)", ok
        ? "La tarjeta principal se encontró y se conectó por Bluetooth."
        : "Se busca la tarjeta principal (R1) por Bluetooth y se conecta."];
    let m = nombre.match(/^R2\s+BLE\s*·\s*(\w+)/i);
    if (m && accion(m[1])) {
      const a = accion(m[1]);
      return ["Orden de " + a.verbo + " desde la tarjeta secundaria (R2)", ok
        ? "Desde la R2 se ordenó " + a.verbo + " el perno: quedó " + a.hecho + " y la tarjeta principal registró el aviso."
        : "Desde la R2 se ordena " + a.verbo + " el perno y la tarjeta principal debe registrarlo."];
    }
    m = nombre.match(/^R([12])\s+(serial|BLE)\s*·\s*(\w+)\s+(movimiento|repetición)/i);
    if (m && accion(m[3])) {
      const a = accion(m[3]), via = VIA[m[2].toLowerCase()], mov = m[4].toLowerCase() === "movimiento";
      if (mov)
        return ["Orden de " + a.verbo + " el perno " + via, ok
          ? "Se ordenó " + a.verbo + " el perno " + via + ": el motor lo movió y quedó " + a.hecho + "." + (/reintento/i.test(det) ? " Necesitó repetir la orden una vez para asentar." : "")
          : "Se ordena " + a.verbo + " el perno " + via + " y debe quedar " + a.hecho + "."];
      return ["Repetir la orden de " + a.verbo + " " + via, ok
        ? "Se repitió la orden con el perno ya " + a.hecho + ": el motor no se movió de más, como debe ser."
        : "Se repite la orden con el perno ya " + a.hecho + "; el motor no debe moverse de más."];
    }
    m = nombre.match(/^R([12])\s+(serial|BLE)\s*·\s*(.+)$/i);
    if (m && GENERICO[m[3].trim().toLowerCase()]) {
      const g = GENERICO[m[3].trim().toLowerCase()];
      return [g[0] + " " + VIA[m[2].toLowerCase()] + (m[1] === "2" ? " desde la tarjeta secundaria (R2)" : ""), g[1]];
    }
    return ["Etapa " + (Number.isInteger(i) ? i + 1 : "—"), "Revisión de funcionamiento de la tarjeta."];
  }

  /** Motivo sencillo de una etapa o de la prueba que no salió bien (sin comandos ni tramas). */
  function motivo(texto) {
    const t = String(texto || "");
    if (!t) return "";
    const R = [   // el orden importa: la primera regla que coincide gana
      [/sin informe|No se generó el informe/i, "La prueba se interrumpió y no generó un informe completo."],
      [/detenid|cancelad|interrump|No se autorizó/i, "La prueba se detuvo antes de terminar."],
      [/No se encontró la R2|R2.*no visible|R2 inequívoca|no es R2|no identifica a R2/i, "No se encontró la tarjeta secundaria (R2) por Bluetooth: puede estar apagada, fuera de alcance o conectada a un celular."],
      [/por R2/, "La tarjeta principal no confirmó la orden enviada desde la tarjeta secundaria (R2)."],
      [/R1 BLE ambigua|no localizada/i, "No se pudo localizar la tarjeta principal (R1) por Bluetooth."],
      [/inventario|tarjeta (seleccionada|confirmada)|identidad física|no resoluble|única tarjeta/i, "Los datos de identidad de la tarjeta no coinciden con los registrados; requiere revisión."],
      [/\bMACR?\b.*(no coincide|distinta)|discrepancia/i, "La identidad Bluetooth de la tarjeta no coincide con la que ella informa; requiere revisión."],
      [/error motor|\berr\s*=?\s*[34]\b|rotección/i, "La tarjeta reportó una falla o protección del motor."],
      [/MOV (subió|cambió)|MOV de R1 cambió|inesperad/i, "El motor se movió más veces de lo esperado."],
      [/no producirá transición|ya está|Repetición incorrecta|no se prueba movimiento/i, "El perno no estaba en la posición esperada para esta revisión."],
      [/inconsistentes|ON=0 OFF=0|asent|S29 final|medio camino|no observó|no se mantuvo|SEN_MOT|sigue ejecutando/i, "El perno no llegó a su posición a tiempo o sus sensores dieron una lectura incongruente."],
      [/Comunicaci|tramas|bytes|\bACK\b|\bCOM\b|serial|S29|MOV no válido|No se verificó la repetición/i, "Hubo fallas de comunicación con la tarjeta y el resultado no se puede certificar."],
      [/\bBLE\b|Bluetooth|GATT|discover services|Característica|Servicio|escribible|Se eligió/, "Falló la conexión Bluetooth con la tarjeta."],
      [/notific|\berr\s*=?\s*1[34]\b/i, "La tarjeta principal no registró el aviso de la orden enviada desde la R2."],
      [/no respondi|No llegó|Lista para usarse|Esperando|timeout|tiempo/i, "La tarjeta no respondió a tiempo."],
    ];
    for (const [re, txt] of R) if (re.test(t)) return txt;
    return "La revisión no se completó. El área técnica conserva el detalle.";
  }

  /** Observación sencilla de un aviso técnico; null si no aporta a un lector externo. */
  function observacion(w) {
    const t = String(w || "");
    if (/medio camino/i.test(t)) return "Al iniciar, el perno estaba a medio camino y se acomodó automáticamente.";
    if (/no asentó|repiti/i.test(t)) return "En un movimiento el perno no terminó de asentar al primer intento; se repitió la orden y quedó en su lugar.";
    if (/err=15|rotección/i.test(t)) return "La tarjeta activó su protección del motor en algún momento de la prueba.";
    if (/Cotejo incompleto|inventario/i.test(t)) return "No se pudo cotejar la tarjeta con el inventario; conviene revisarlo.";
    if (/ACK|reintento|trama|parcial|bytes|Comunicaci/i.test(t)) return "Hubo fallas de comunicación con la tarjeta durante la prueba.";
    return null;
  }

  function duracion(s) {
    if (typeof s !== "number" || !isFinite(s)) return "—";
    s = Math.max(0, Math.round(Number(s)));
    return s < 60 ? s + " s" : Math.floor(s / 60) + " min " + String(s % 60).padStart(2, "0") + " s";
  }

  /** Datos del Reporte Externo a partir de la ejecución (`/runs/{id}`) y su reporte técnico. */
  function construir(run, report) {
    run = run || {};
    report = report || {};
    const res = run.result || (["queued", "running"].includes(run.state) ? null : "no_verificado");
    const own = (o, k) => typeof k === "string" && Object.prototype.hasOwnProperty.call(o, k);
    const r = (own(RESULTADO, res) && RESULTADO[res]) || { k: "muted", txt: "En curso", frase: "La prueba todavía no termina." };
    const steps = Array.isArray(report.steps) ? report.steps : [];
    const etapas = steps.map((s, i) => {
      const [titulo, texto] = describirEtapa(s, i);
      const estado = (own(ESTADO, s?.state) && ESTADO[s.state]) || (s?.state === "ejecutando" ? "En curso" : "No se realizó");
      return { n: i + 1, titulo, texto, estado, k: s?.state === "aprobado" ? "ok" : s?.state === "fallido" ? "bad" : "muted",
        motivo: s?.state === "fallido" || s?.state === "no_verificado" ? motivo(s.detail || report.issue) : "",
        duracion: s?.duration_s != null ? duracion(s.duration_s) : "—" };
    });
    const vistas = new Set();
    const observaciones = [];
    for (const w of Array.isArray(report.warnings) ? report.warnings : []) {
      const o = observacion(w);
      if (o && !vistas.has(o)) { vistas.add(o); observaciones.push(o); }
    }
    const fallo = etapas.find((e) => e.motivo);
    let causa = "";
    if (res !== "aprobado" && res !== "aprobado_con_advertencias" && report.issue) {
      causa = motivo(report.issue);
      if (fallo && causa === fallo.motivo) causa = "";
    }
    const pk = String(report.ending_position || "").toLowerCase(), pos = own(POSICION, pk) ? POSICION[pk] : null;
    const ok = etapas.filter((e) => e.k === "ok").length;
    return {
      tarjeta: report.card || run.inventory?.nombre || "—",
      fecha: typeof run.created === "number" && isFinite(run.created) ? new Date(run.created * 1000).toLocaleString() : "—",
      operador: run.operator || "—",
      duracion: typeof run.updated === "number" && typeof run.created === "number" ? duracion(run.updated - run.created) : "—",
      resultado: r.txt, k: r.k, resumen: r.frase,
      avance: etapas.length ? ok + " de " + etapas.length + " revisiones correctas" : "",
      firmware: report.firmware || "—", hardware: report.hardware || "—",
      posicionFinal: pos ? "El perno quedó " + pos + " al terminar." : "",
      etapas, observaciones, causa,
      fallo: fallo ? "Se detuvo en la revisión " + fallo.n + " («" + fallo.titulo + "»): " + fallo.motivo : "",
    };
  }

  /** Nombre del archivo al imprimir/guardar PDF: «Reporte · TQT_R1_V30_0029». */
  function tituloArchivo(nombre) {
    const n = String(nombre || "").replace(/[\u0000-\u001f\\/:*?"<>|]+/g, "_").trim().replace(/[. ]+$/, "").slice(0, 120);
    return "Reporte · " + (n || "TQT");
  }

  const api = { construir, describirEtapa, motivo, observacion, tituloArchivo };
  root.TQTReporteExterno = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
