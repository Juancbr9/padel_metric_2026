// Motor de los reels: cada página define ESCENAS[id](el, p, ts, esc, t) y llama a Motor.iniciar().
// render.mjs llama a window.pintar(t) para cada fotograma; todo depende solo de t (determinista).
// También reúne los momentos (efectos de sonido, sacudidas, destellos) para la mezcla de audio.
(function () {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = {
    lin: (x) => clamp(x),
    out: (x) => 1 - Math.pow(1 - clamp(x), 3),
    inOut: (x) => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; },
    back: (x) => { x = clamp(x); const c = 1.7; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); },
    // Muelle: rebota un poco al llegar
    muelle: (x) => { x = clamp(x); return x === 1 ? 1 : 1 - Math.exp(-6 * x) * Math.cos(10 * x); },
  };
  // Valor que va de a a b entre los segundos t0 y t1 (con curva)
  const tw = (t, t0, t1, a, b, curva = ease.out) => a + (b - a) * curva((t - t0) / Math.max(t1 - t0, 1e-6));
  const limpiar = (s) => s.toLowerCase().replace(/[^\wáéíóúüñ]/g, '');

  const M = { clamp, ease, tw, escenas: [], duracion: 0, momentos: [], cortes: [], estilo: 'calido' };

  function grupos(palabras, max) {
    const gs = []; let g = [];
    for (const p of palabras) {
      g.push(p);
      if (g.length >= max || /[.,:;?!…]$/.test(p[0])) { gs.push(g); g = []; }
    }
    if (g.length) gs.push(g);
    return gs;
  }

  M.esc = (id) => M.escenas.find((e) => e.id === id);
  // Segundo (absoluto) en que empieza una palabra de una escena (por prefijo, n = qué aparición)
  M.palabra = (id, pal, n = 0, fin = false) => {
    const e = M.esc(id);
    const ps = e.palabras.filter((p) => limpiar(p[0]).startsWith(limpiar(pal)));
    if (!ps.length) { console.error(`No encuentro "${pal}" en ${id}`); return e.inicio; }
    const p = ps[Math.min(n, ps.length - 1)];
    return fin ? p[2] : p[1];
  };
  // Segundo relativo a la escena
  M.rel = (id, pal, n = 0, fin = false) => M.palabra(id, pal, n, fin) - M.esc(id).inicio;

  M.iniciar = async function ({ escenas, subtitulos = {}, momentos = () => [], cortes = () => [], estilo = 'calido',
    entrada = {} }) {
    const T = window.TIEMPOS;
    M.duracion = T.duracion;
    M.escenas = T.escenas;
    M.estilo = estilo;
    const raiz = document.getElementById('escenas');
    for (const e of T.escenas) {
      const el = document.createElement('div');
      el.className = 'escena esc-' + e.id;
      el.innerHTML = (document.getElementById('tpl-' + e.id) || { innerHTML: '' }).innerHTML;
      raiz.appendChild(el);
      e.el = el;
      e.grupos = grupos(e.palabras, subtitulos.max || 3);
    }
    // Capas comunes: destello y barra de progreso
    const destello = document.createElement('div');
    destello.id = 'destello';
    Object.assign(destello.style, { position: 'absolute', inset: 0, background: '#fff', opacity: 0, zIndex: 90, pointerEvents: 'none' });
    document.body.appendChild(destello);
    const barra = document.getElementById('progreso');

    M.momentos = momentos().filter((m) => m && isFinite(m.t));
    M.cortes = cortes();
    const sub = document.getElementById('sub');
    Object.assign(sub.style, { display: 'flex', flexWrap: 'wrap', justifyContent: 'center', columnGap: '0.32em' });
    const trans = 0.32; // duración de la entrada de cada escena

    window.pintar = async function (t) {
      for (const [i, e] of T.escenas.entries()) {
        const fin = i < T.escenas.length - 1 ? T.escenas[i + 1].inicio + trans : e.fin + 2;
        const visible = t >= e.inicio - 0.001 && t < fin;
        e.el.style.display = visible ? '' : 'none';
        if (!visible) continue;
        const ts = t - e.inicio;
        e.el.style.zIndex = i + 1;
        // Entrada de la escena (la primera no entra)
        const tipo = i === 0 ? 'nada' : (entrada[e.id] || 'deslizar');
        const k = ease.out(ts / trans);
        if (tipo === 'deslizar') {
          e.el.style.transform = `translateX(${(1 - k) * 100}%)`;
          e.el.style.filter = k < 1 ? `blur(${(1 - k) * 10}px)` : '';
        } else if (tipo === 'zoom') {
          e.el.style.transform = `scale(${1.25 - 0.25 * k})`;
          e.el.style.opacity = k;
          e.el.style.filter = k < 1 ? `blur(${(1 - k) * 12}px)` : '';
        } else if (tipo === 'subir') {
          e.el.style.transform = `translateY(${(1 - k) * 100}%)`;
          e.el.style.filter = k < 1 ? `blur(${(1 - k) * 10}px)` : '';
        } else {
          e.el.style.transform = ''; e.el.style.opacity = 1; e.el.style.filter = '';
        }
        await escenas[e.id](e.el, (t - e.inicio) / (e.fin - e.inicio), ts, e, t);
      }
      // Sacudidas de cámara y destellos
      let dx = 0, dy = 0, rot = 0, luz = 0;
      for (const m of M.momentos) {
        const d = t - m.t;
        if (d < 0 || d > 0.8) continue;
        if (m.sacudida) {
          const a = m.sacudida * Math.exp(-d * 9);
          dx += a * 26 * Math.sin(d * 71); dy += a * 20 * Math.sin(d * 53 + 1); rot += a * 0.8 * Math.sin(d * 37);
        }
        if (m.destello) luz = Math.max(luz, m.destello * Math.exp(-d * 7));
      }
      raiz.style.transform = dx || dy ? `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px) rotate(${rot.toFixed(2)}deg) scale(1.03)` : '';
      destello.style.opacity = luz.toFixed(3);
      if (barra) barra.style.transform = `scaleX(${clamp(t / M.duracion).toFixed(4)})`;

      // Subtítulo activo
      let html = '';
      for (const e of T.escenas) {
        for (const [gi, g] of e.grupos.entries()) {
          const a = g[0][1] - 0.05, b = g[g.length - 1][2] + 0.25;
          const sig = e.grupos[gi + 1];
          const hasta = sig ? Math.min(b, sig[0][1] - 0.05) : Math.min(b + 0.3, e.fin);
          if (t >= a && t < hasta) {
            html = g.map((p) => {
              const actual = t >= p[1] - 0.04 && t < p[2] + 0.05;
              const pop = actual ? tw(t, p[1] - 0.04, p[1] + 0.14, 1.08, 1.0, ease.back) : 1;
              const cls = actual ? 'w actual' : t >= p[1] - 0.04 ? 'w dicha' : 'w';
              return `<span class="${cls}" style="transform:scale(${pop.toFixed(3)})">${p[0]}</span>`;
            }).join('');
            const ent = tw(t, a, a + 0.14, 0, 1);
            sub.style.opacity = ent;
            sub.style.transform = `translate(-50%, ${((1 - ent) * 26).toFixed(1)}px) scale(${(0.9 + 0.1 * ent).toFixed(3)})`;
          }
        }
      }
      if (sub.innerHTML !== html) sub.innerHTML = html;
      if (!html) sub.style.opacity = 0;
      if (window.extra) await window.extra(t);
    };

    // Para la mezcla: efectos con sonido y cortes de música
    window.efectosLista = () => ({
      duracion: M.duracion, estilo: M.estilo,
      efectos: M.momentos.filter((m) => m.sonido).map((m) => ({ t: +(m.t + (m.adelanto || 0)).toFixed(3), tipo: m.sonido, vol: m.vol ?? 0.45 })),
      cortes: M.cortes,
    });

    await document.fonts.ready;
    await Promise.all([...document.images].map((im) => im.decode().catch(() => {})));
    window.listo = true;
  };

  // Secuencia de fotogramas (clips extraídos con ffmpeg a JPG): fija el src y espera a que se decodifique
  M.clip = async function (img, carpeta, n, t, velocidad = 1, fps = 30) {
    const i = Math.min(n, Math.max(1, Math.floor(t * fps * velocidad) + 1));
    const src = `${carpeta}/${String(i).padStart(4, '0')}.jpg`;
    if (img.getAttribute('src') !== src) {
      img.setAttribute('src', src);
      await img.decode().catch(() => {});
    }
  };

  // Aparición con muelle de un elemento en el segundo t0 (relativo a la escena)
  M.aparece = (el, ts, t0, { desde = 0.4, y = 0, x = 0, dur = 0.5, rot = 0 } = {}) => {
    const k = (ts - t0) / dur;
    if (k < 0) { el.style.opacity = 0; return; }
    const s = desde + (1 - desde) * ease.muelle(k);
    el.style.opacity = clamp(k * 4);
    el.style.transform = `translate(${(x * (1 - ease.out(k))).toFixed(1)}px, ${(y * (1 - ease.out(k))).toFixed(1)}px) scale(${s.toFixed(3)}) rotate(${(rot * (1 - ease.out(k))).toFixed(2)}deg)`;
  };

  window.Motor = M;
})();
