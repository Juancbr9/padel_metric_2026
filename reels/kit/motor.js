// Motor de los reels: cada página define ESCENAS[id](el, p, t, esc) y llama a Motor.iniciar().
// render.mjs llama a window.pintar(t) para cada fotograma; todo depende solo de t (determinista).
(function () {
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = {
    out: (x) => 1 - Math.pow(1 - clamp(x), 3),
    inOut: (x) => { x = clamp(x); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; },
    back: (x) => { x = clamp(x); const c = 1.7; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); },
  };
  // Valor que va de a a b entre los segundos t0 y t1 (con curva)
  const tw = (t, t0, t1, a, b, curva = ease.out) => a + (b - a) * curva((t - t0) / Math.max(t1 - t0, 1e-6));

  const M = { clamp, ease, tw, escenas: [], duracion: 0 };

  // Subtítulos palabra a palabra: grupos de hasta `max` palabras, cortando en signos de puntuación
  function grupos(palabras, max) {
    const gs = []; let g = [];
    for (const p of palabras) {
      g.push(p);
      if (g.length >= max || /[.,:;?!]$/.test(p[0])) { gs.push(g); g = []; }
    }
    if (g.length) gs.push(g);
    return gs;
  }

  M.iniciar = async function ({ escenas, subtitulos = {}, precargar = [] }) {
    const T = window.TIEMPOS;
    M.duracion = T.duracion;
    M.escenas = T.escenas;
    const raiz = document.getElementById('escenas');
    // Un contenedor por escena
    for (const e of T.escenas) {
      const el = document.createElement('div');
      el.className = 'escena esc-' + e.id;
      el.innerHTML = (document.getElementById('tpl-' + e.id) || { innerHTML: '' }).innerHTML;
      raiz.appendChild(el);
      e.el = el;
      e.grupos = grupos(e.palabras, subtitulos.max || 3);
    }
    const sub = document.getElementById('sub');
    // Palabras como piezas de una fila flexible: el espacio entre ellas no depende de los espacios del HTML
    Object.assign(sub.style, { display: 'flex', flexWrap: 'wrap', justifyContent: 'center', columnGap: '0.26em' });
    const trans = subtitulos.transicion || 0.35; // solape de entrada de cada escena

    window.pintar = async function (t) {
      for (const [i, e] of T.escenas.entries()) {
        const fin = i < T.escenas.length - 1 ? T.escenas[i + 1].inicio + trans : e.fin + 1;
        const visible = t >= e.inicio - 0.001 && t < fin;
        e.el.style.display = visible ? '' : 'none';
        if (visible) {
          const p = (t - e.inicio) / (e.fin - e.inicio);
          e.el.style.zIndex = i + 1;
          await escenas[e.id](e.el, p, t - e.inicio, e, t);
        }
      }
      // Subtítulo activo
      let html = '';
      for (const e of T.escenas) {
        for (const g of e.grupos) {
          const a = g[0][1] - 0.05, b = g[g.length - 1][2] + 0.25;
          const sig = e.grupos[e.grupos.indexOf(g) + 1];
          const hasta = sig ? Math.min(b, sig[0][1] - 0.05) : Math.min(b + 0.3, e.fin);
          if (t >= a && t < hasta) {
            html = g.map((p) => {
              const activa = t >= p[1] - 0.04;
              const actual = t >= p[1] - 0.04 && t < p[2] + 0.05;
              const pop = actual ? tw(t, p[1] - 0.04, p[1] + 0.12, 1.18, 1.0) : 1;
              const cls = actual ? 'w actual' : activa ? 'w dicha' : 'w';
              return `<span class="${cls}" style="transform:scale(${pop.toFixed(3)})">${p[0]}</span>`;
            }).join('');
            const ent = tw(t, a, a + 0.15, 0, 1);
            sub.style.opacity = ent;
            sub.style.transform = `translate(-50%, ${(1 - ent) * 30}px)`;
          }
        }
      }
      if (sub.innerHTML !== html) sub.innerHTML = html;
      if (!html) sub.style.opacity = 0;
      if (window.extra) await window.extra(t);
    };

    await document.fonts.ready;
    await Promise.all(precargar.map((src) => new Promise((ok) => {
      const im = new Image(); im.onload = ok; im.onerror = () => { console.error('Falta ' + src); ok(); }; im.src = src;
    })));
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

  window.Motor = M;
})();
