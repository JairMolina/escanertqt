/* descarga_bd.js (v1.4.129) - «Descargar copia de la base (.db)» con barra de progreso y tiempo restante.
 * Lo usan /admin (admin.js) y el centro de administración del portal (centro_admin.js).
 * 1) Preparar: POST /api/admin/respaldo/preparar y sondeo de GET …/preparar/{id} → {estado, fase, pct, faltan_s, bytes}.
 * 2) Descargar: con showSaveFilePicker (Chrome/Edge) se pide el destino al hacer clic y el archivo se escribe a disco
 *    por partes (sin cargar 200+ MB en memoria) mostrando MB, velocidad y tiempo restante. Sin esa API (Firefox/Safari)
 *    o en un iframe, el navegador baja el archivo con su propia barra de descargas.
 * Uso: TQTDescargaBd(boton, { adm: (ruta, opts) => Promise<{ok,status,data,error}>, aviso: (texto, mal) => void }) */
(function () {
    'use strict';
    var MB = 1024 * 1024;

    function tiempo(s) {
        if (s == null || !isFinite(s)) return 'calculando…';
        s = Math.max(0, Math.round(s));
        if (s < 60) return 'faltan ~' + s + ' s';
        return 'faltan ~' + Math.floor(s / 60) + ' min ' + (s % 60) + ' s';
    }
    function mb(b) { return (b / MB).toFixed(b < 10 * MB ? 1 : 0) + ' MB'; }

    function barra(btn) {
        var viejo = btn.parentNode && btn.parentNode.querySelector('.bd-prog');
        if (viejo) viejo.remove();
        var caja = document.createElement('div');
        caja.className = 'bd-prog';
        caja.style.cssText = 'margin-top:10px;display:grid;gap:6px;max-width:520px';
        var p = document.createElement('progress');
        p.max = 100; p.value = 0; p.style.cssText = 'width:100%;height:10px;accent-color:var(--accent, #f5a524)';
        var t = document.createElement('p');
        t.className = 'muted mono'; t.setAttribute('aria-live', 'polite'); t.style.cssText = 'margin:0;font-size:.85rem';
        p.setAttribute('aria-label', 'Avance de la copia de la base');
        caja.appendChild(p); caja.appendChild(t);
        btn.insertAdjacentElement('afterend', caja);
        return {
            // el texto cambia cada 250 ms: el lector de pantalla solo lo anuncia en saltos de 10 % (y el <progress> lleva aria-valuetext)
            poner: function (pct, texto) {
                if (pct == null) p.removeAttribute('value'); else p.value = Math.max(0, Math.min(100, pct));
                p.setAttribute('aria-valuetext', texto);
                var tramo = pct == null ? -1 : Math.floor(pct / 10);
                t.setAttribute('aria-live', tramo !== this.tramo || pct >= 100 ? 'polite' : 'off'); this.tramo = tramo;
                t.textContent = texto;
            },
            quitar: function (ms) { setTimeout(function () { caja.remove(); }, ms || 0); },
        };
    }

    async function pedirDestino() {
        if (typeof window.showSaveFilePicker !== 'function' || window.self !== window.top) return null;
        var d = new Date(), z = function (n) { return String(n).padStart(2, '0'); };
        try {
            return await window.showSaveFilePicker({
                suggestedName: 'tqt_produccion_' + d.getFullYear() + z(d.getMonth() + 1) + z(d.getDate()) + '-' + z(d.getHours()) + z(d.getMinutes()) + '.db',
                types: [{ description: 'Base de datos SQLite', accept: { 'application/vnd.sqlite3': ['.db'] } }],
            });
        } catch (e) {
            if (e && e.name === 'AbortError') throw e;   // el usuario canceló: no se prepara nada
            return null;                                 // otra falla: descarga normal del navegador
        }
    }

    async function bajarConAvance(url, destino, total, b) {
        var res = await fetch(url, { cache: 'no-store', credentials: 'same-origin' });
        if (!res.ok || !res.body) throw new Error('El servidor respondió ' + res.status + '.');
        total = Number(res.headers.get('Content-Length')) || total || 0;
        var w = await destino.createWritable(), r = res.body.getReader(), hecho = 0, t0 = performance.now(), ult = 0;
        try {
            for (;;) {
                var x = await r.read();
                if (x.done) break;
                await w.write(x.value);
                hecho += x.value.byteLength;
                var ahora = performance.now();
                if (ahora - ult > 250) {
                    ult = ahora;
                    var vel = hecho / Math.max((ahora - t0) / 1000, 0.001);
                    b.poner(total ? 100 * hecho / total : null, 'Descargando · ' + mb(hecho) + (total ? ' de ' + mb(total) : '') + ' · ' +
                        (vel / MB).toFixed(1) + ' MB/s · ' + (total ? tiempo((total - hecho) / vel) : 'calculando…'));
                }
            }
            await w.close();
        } catch (e) { try { await w.abort(); } catch (e2) { /* nada */ } throw e; }
        return hecho;
    }

    window.TQTDescargaBd = async function (btn, o) {
        if (btn.dataset.ocupado) return;   // doble clic con el diálogo de guardar abierto
        btn.dataset.ocupado = '1';
        var texto = btn.textContent, avisar = o.aviso || function () {};
        var destino;
        try { destino = await pedirDestino(); } catch (e) { delete btn.dataset.ocupado; return; }   // canceló el diálogo de guardar
        var b = barra(btn), t0 = Date.now();
        var fin = function (m, mal) {
            delete btn.dataset.ocupado; btn.disabled = false; btn.textContent = texto;
            if (mal && destino && typeof destino.remove === 'function') destino.remove().catch(function () {});   // sin .db vacío o a medias
            if (m) avisar(m, mal); if (mal) b.quitar();
        };
        btn.disabled = true; btn.textContent = 'Preparando copia…';
        b.poner(null, 'Preparando copia en el servidor · calculando…');
        var r = await o.adm('/api/admin/respaldo/preparar', { method: 'POST', timeout: 30000 });
        if (!r.ok) return fin(r.status === 401 ? '' : 'No se pudo preparar la copia: ' + (r.error || r.status), true);
        var id = r.data.id, d;
        for (;;) {
            await new Promise(function (ok) { setTimeout(ok, 1000); });
            var e = await o.adm('/api/admin/respaldo/preparar/' + encodeURIComponent(id), { timeout: 30000 });
            if (!e.ok && e.status !== 0) return fin(e.status === 401 ? '' : 'No se pudo preparar la copia: ' + (e.error || e.status), true);
            d = e.data || {};
            if (d.estado === 'error') return fin(d.error || 'No se pudo copiar la base.', true);
            if (d.estado === 'lista') break;
            if (Date.now() - t0 > 15 * 60 * 1000) return fin('La copia tardó demasiado o se perdió la conexión. Vuelve a pedirla.', true);   // el servidor la descarta a los 15 min
            if (!e.ok) continue;   // sin conexión momentánea: se sigue sondeando
            b.poner(d.pct || null, (d.fase === 'verificando' ? 'Verificando integridad' : 'Preparando copia') + ' · ' + Math.round(d.pct || 0) + ' % · ' + tiempo(d.faltan_s));
        }
        var url = '/api/admin/respaldo/archivo/' + encodeURIComponent(id);
        var aviso = 'Contiene datos y cuentas reales: guárdala en un lugar seguro.';
        if (!destino) {
            var a = document.createElement('a');
            a.href = url; a.download = d.nombre || ''; a.style.display = 'none';
            document.body.appendChild(a); a.click(); setTimeout(function () { a.remove(); }, 2000);
            b.poner(100, 'Copia lista (' + mb(d.bytes || 0) + '). El navegador la está bajando: el avance y el tiempo restante se ven en su barra de descargas.');
            b.quitar(15000);
            return fin('Descargando: ' + d.nombre + '. ' + aviso, false);
        }
        btn.textContent = 'Descargando…';
        try {
            var n = await bajarConAvance(url, destino, d.bytes, b);
            b.poner(100, 'Descarga completa · ' + mb(n) + ' guardados en «' + destino.name + '».');
            b.quitar(15000);
            fin('Base guardada: ' + destino.name + '. ' + aviso, false);
        } catch (err) {
            fin('La descarga se interrumpió: ' + ((err && err.message) || 'sin conexión') + ' Vuelve a pedir la copia.', true);
        }
    };
})();
