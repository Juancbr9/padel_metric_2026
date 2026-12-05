"""Música de fondo y efectos de sonido sintetizados (originales, sin derechos de terceros).

musica(estilo, duracion, bpm=None, intro_compases=2) -> array estéreo (n, 2) a 48 kHz
efecto(tipo) -> array estéreo (n, 2)
"""
import numpy as np
from scipy.signal import butter, sosfilt, lfilter, fftconvolve

SR = 48000
rng = np.random.default_rng(7)


def t_(dur):
    return np.arange(int(dur * SR)) / SR


def lp(x, f, orden=2):
    return sosfilt(butter(orden, min(f, SR / 2 - 100), "low", fs=SR, output="sos"), x)


def hp(x, f, orden=2):
    return sosfilt(butter(orden, f, "high", fs=SR, output="sos"), x)


def bp(x, f1, f2, orden=2):
    return sosfilt(butter(orden, [f1, min(f2, SR / 2 - 100)], "band", fs=SR, output="sos"), x)


def env(n, a=0.005, d=0.2, s=0.0, r=0.05, dur=None):
    """ADSR sencillo (en segundos) para n muestras."""
    e = np.zeros(n)
    ia, idd = int(a * SR), int(d * SR)
    e[:ia] = np.linspace(0, 1, ia, endpoint=False) if ia else 1
    seg = e[ia:ia + idd]
    e[ia:ia + idd] = s + (1 - s) * np.exp(-np.linspace(0, 5, len(seg)))
    e[ia + idd:] = s
    ir = int(r * SR)
    if ir and n > ir:
        e[-ir:] *= np.linspace(1, 0, ir)
    return e


def hz(nota):
    return 440 * 2 ** ((nota - 69) / 12)


def saw(f, dur, armonicos=None):
    t = t_(dur)
    tope = max(1, int((SR / 2 - 2000) / f))   # sin armónicos por encima de Nyquist (evita aliasing)
    n = min(armonicos or tope, tope, 40)
    return sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, n + 1)) * (2 / np.pi)


def reverb(st, seg=1.6, mezcla=0.22, pre=0.02):
    n = int(seg * SR)
    caida = np.exp(-np.linspace(0, 7, n))
    ir = np.stack([rng.standard_normal(n) * caida, rng.standard_normal(n) * caida], 1)
    ir[:int(pre * SR)] = 0
    ir = lp(ir.T, 6000).T
    ir /= np.sqrt((ir ** 2).sum(0))
    mojado = np.stack([fftconvolve(st[:, c], ir[:, c])[:len(st)] for c in range(2)], 1)
    return st * (1 - mezcla) + mojado * mezcla * 1.6


def a_estereo(x, pan=0.0):
    return np.stack([x * np.sqrt((1 - pan) / 2), x * np.sqrt((1 + pan) / 2)], 1)


def colocar(dest, x, inicio):
    i = int(inicio * SR)
    if i >= len(dest):
        return
    j = min(len(dest), i + len(x))
    dest[i:j] += x[: j - i]


# ---------- instrumentos ----------
def bombo(dur=0.45):
    t = t_(dur)
    f = 48 + 110 * np.exp(-t * 28)
    fase = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(fase) * np.exp(-t * 7.5)
    x[:240] += rng.standard_normal(240) * np.linspace(0.5, 0, 240)
    return np.tanh(x * 1.6)


def palmada(dur=0.3):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    e = np.zeros(n)
    for k, d in enumerate([0, 0.011, 0.022]):
        i = int(d * SR)
        e[i:] += np.exp(-np.arange(n - i) / SR * (60 if k < 2 else 16))
    return bp(x * e, 900, 3200) * 1.8


def charles(dur=0.06, abierto=False):
    t = t_(0.25 if abierto else dur)
    return hp(rng.standard_normal(len(t)), 7500) * np.exp(-t * (14 if abierto else 70)) * 0.5


def epiano(nota, dur):
    """Piano eléctrico (FM) cálido."""
    t = t_(dur + 0.4)
    f = hz(nota)
    idx = 1.6 * np.exp(-t * 4)
    x = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t))
    x += 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6)
    return x * env(len(t), 0.004, 1.2, 0.35, 0.35)


def pulsado(nota, dur, brillo=1.0):
    """Cuerda pulsada (Karplus-Strong)."""
    f = hz(nota)
    N = int(SR / f)
    n = int((dur + 0.6) * SR)
    x = np.zeros(n)
    x[:N] = lp(rng.uniform(-1, 1, N), 2500 + 4000 * brillo)
    a = np.zeros(N + 2); a[0] = 1; a[N] = -0.4985; a[N + 1] = -0.4985
    y = lfilter([1], a, x)
    return y * env(n, 0.001, 2.5, 0.0, 0.05) * 0.8


def colchon(notas, dur, corte=1500):
    """Acordes de sierras desafinadas, filtradas."""
    x = 0
    for nt in notas:
        for desaf in (-0.08, 0.08):
            x = x + saw(hz(nt + desaf), dur + 0.3, armonicos=24)
    x = lp(x / len(notas), corte)
    return x * env(len(x), 0.08, 0.6, 0.7, 0.3)


def sierra_corta(nota, dur, corte=2600):
    t = t_(dur + 0.1)
    x = saw(hz(nota), dur + 0.1, armonicos=30) + 0.5 * saw(hz(nota + 0.1), dur + 0.1, armonicos=30)
    # filtro que se cierra: mezcla de un corte abierto y otro cerrado
    x = lp(x, corte) * np.exp(-t * 18) + lp(x, corte * 0.25) * (1 - np.exp(-t * 18))
    return x * env(len(t), 0.002, 0.18, 0.2, 0.05) * 0.6


def bajo(nota, dur, tipo="redondo"):
    t = t_(dur)
    f = hz(nota)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)
    if tipo == "sierra":
        x = lp(saw(f, dur, 12), 700) * 1.3
    return np.tanh(x * 1.4) * env(len(t), 0.004, 0.25, 0.6, 0.04)


# ---------- estilos ----------
ESTILOS = {
    # JJ: cálido y positivo (Do mayor, I-V-vi-IV)
    "calido": dict(bpm=104, acordes=[[60, 64, 67, 71], [55, 59, 62, 67], [57, 60, 64, 67], [53, 57, 60, 64]],
                   bajos=[36, 31, 33, 29]),
    # Padel: deportivo y con energía (La menor, i-VI-III-VII)
    "deporte": dict(bpm=124, acordes=[[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]],
                    bajos=[33, 29, 36, 31]),
}


def musica(estilo, duracion, intro_compases=1):
    e = ESTILOS[estilo]
    pulso = 60 / e["bpm"]
    compas = 4 * pulso
    n_comp = int(np.ceil(duracion / compas)) + 1
    total = int((n_comp * compas + 2) * SR)
    pista = {k: np.zeros((total, 2)) for k in ("bat", "arm", "baj", "mel")}
    golpes_bombo = []
    for c in range(n_comp):
        t0 = c * compas
        ac = e["acordes"][c % 4]
        raiz = e["bajos"][c % 4]
        intro = c < intro_compases
        final = c == n_comp - 1
        if estilo == "calido":
            # piano en negras con acorde, pulsado en corcheas, bajo en negras
            for b in range(4):
                for nt in ac:
                    colocar(pista["arm"], a_estereo(epiano(nt, pulso * 0.9) * 0.16, -0.2), t0 + b * pulso)
            arp = [ac[0] + 12, ac[1] + 12, ac[2] + 12, ac[1] + 12, ac[3] + 12 if len(ac) > 3 else ac[0] + 24,
                   ac[2] + 12, ac[1] + 12, ac[2] + 12]
            for k, nt in enumerate(arp):
                colocar(pista["mel"], a_estereo(pulsado(nt, pulso / 2, 0.6) * 0.22, 0.35 if k % 2 else -0.1),
                        t0 + k * pulso / 2)
            if not intro:
                for b in range(4):
                    colocar(pista["baj"], a_estereo(bajo(raiz, pulso * 0.85) * 0.5), t0 + b * pulso)
                    colocar(pista["bat"], a_estereo(bombo() * 0.75), t0 + b * pulso)
                    golpes_bombo.append(t0 + b * pulso)
                    colocar(pista["bat"], a_estereo(charles() * 0.5, 0.3), t0 + b * pulso + pulso / 2)
                for b in (1, 3):
                    colocar(pista["bat"], a_estereo(palmada() * 0.45, -0.1), t0 + b * pulso)
        else:
            colocar(pista["arm"], a_estereo(colchon(ac, compas, 1300 if intro else 2200) * 0.22), t0)
            for k in range(8):  # sierras cortas en corcheas (arpegio)
                nt = ac[[0, 1, 2, 1][k % 4]] + 12
                colocar(pista["mel"], a_estereo(sierra_corta(nt, pulso / 2 * 0.8, 1800 if intro else 3200) * 0.2,
                                                0.4 if k % 2 else -0.4), t0 + k * pulso / 2)
            if not intro:
                for b in range(4):
                    colocar(pista["bat"], a_estereo(bombo() * 0.85), t0 + b * pulso)
                    golpes_bombo.append(t0 + b * pulso)
                    colocar(pista["baj"], a_estereo(bajo(raiz, pulso / 2 * 0.8, "sierra") * 0.45),
                            t0 + b * pulso + pulso / 2)
                    for s in range(4):
                        colocar(pista["bat"], a_estereo(charles(abierto=(s == 2)) * (0.45 if s == 2 else 0.3),
                                                        0.25), t0 + b * pulso + s * pulso / 4)
                for b in (1, 3):
                    colocar(pista["bat"], a_estereo(palmada() * 0.55), t0 + b * pulso)
        if final:
            break
    # Compresión por bombo (efecto "bombeo") en armonía, bajo y melodía
    sc = np.ones(total)
    for g in golpes_bombo:
        i = int(g * SR)
        n = int(pulso * 0.9 * SR)
        seg = 1 - 0.55 * np.exp(-np.arange(n) / SR * 9)
        sc[i:i + n] = np.minimum(sc[i:i + n], seg[: len(sc[i:i + n])])
    mezcla = pista["bat"] + (pista["arm"] + pista["mel"]) * sc[:, None] + pista["baj"] * sc[:, None]
    mezcla = reverb(mezcla, 1.8 if estilo == "calido" else 1.2, 0.18)
    mezcla = mezcla[: int((duracion + 1.5) * SR)]
    # Fundido final
    f = int(1.5 * SR)
    mezcla[-f:] *= np.linspace(1, 0, f)[:, None]
    return np.tanh(mezcla / max(np.abs(mezcla).max(), 1e-6) * 1.1) * 0.9


# ---------- efectos ----------
def efecto(tipo):
    if tipo == "whoosh":  # transición de escena
        dur = 0.55; t = t_(dur); n = len(t)
        ruido = rng.standard_normal(n)
        forma = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
        # banda que sube y baja
        x = sum(bp(ruido, f, f * 1.8) * np.exp(-((t - dur * k / 6) / 0.09) ** 2) for k, f in
                enumerate([300, 500, 900, 1600, 2600, 3600, 2400]))
        x = x * forma
        pan = np.linspace(-0.8, 0.8, n)
        st = np.stack([x * np.sqrt((1 - pan) / 2), x * np.sqrt((1 + pan) / 2)], 1)
        return reverb(st, 0.8, 0.25) * 1.6
    if tipo == "swoosh":  # movimiento corto (tarjetas, gestos)
        dur = 0.28; t = t_(dur)
        x = bp(rng.standard_normal(len(t)), 1200, 6000) * np.sin(np.pi * t / dur) ** 3
        return a_estereo(x * 1.4, 0.2)
    if tipo == "pop":  # aparece un elemento
        dur = 0.12; t = t_(dur)
        f = 520 + 900 * np.exp(-t * 60)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38)
        return reverb(a_estereo(x * 0.9), 0.4, 0.15)
    if tipo == "click":
        t = t_(0.03)
        return a_estereo(hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 300) * 0.8)
    if tipo == "impacto":  # golpe grave para la revelación
        dur = 1.6; t = t_(dur)
        f = 38 + 70 * np.exp(-t * 12)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.8)
        x += lp(rng.standard_normal(len(t)), 900) * np.exp(-t * 14) * 0.6
        return reverb(a_estereo(np.tanh(x * 1.8)), 2.2, 0.3)
    if tipo == "subida":  # tensión antes del impacto
        dur = 1.2; t = t_(dur)
        f = 200 * 2 ** (t / dur * 2.5)
        x = lp(np.sin(2 * np.pi * np.cumsum(f) / SR), 4000) * (t / dur) ** 2
        x += hp(rng.standard_normal(len(t)), 2000) * (t / dur) ** 3 * 0.5
        return a_estereo(x * 0.6)
    if tipo == "campana":  # acierto / logo
        dur = 1.8; t = t_(dur)
        x = sum(a * np.sin(2 * np.pi * 1318.5 * r * t) * np.exp(-t * d) for r, a, d in
                [(1, 1, 2.5), (2.0, 0.4, 4), (2.76, 0.25, 5), (5.4, 0.12, 8)])
        return reverb(a_estereo(x * 0.45), 1.8, 0.3)
    if tipo == "error":  # "pero..." (dos notas que bajan)
        out = np.zeros(int(0.6 * SR))
        for k, (nt, ini) in enumerate([(64, 0), (58, 0.16)]):
            t = t_(0.35)
            x = np.sign(np.sin(2 * np.pi * hz(nt) * t)) * 0.35 + np.sin(2 * np.pi * hz(nt) / 2 * t) * 0.4
            x = lp(x, 2000) * env(len(t), 0.003, 0.25, 0.2, 0.05)
            i = int(ini * SR); out[i:i + len(x)] += x[: len(out) - i]
        return reverb(a_estereo(out * 0.8), 0.6, 0.2)
    if tipo == "sello":  # sello de "VENDIDA"
        dur = 0.4; t = t_(dur)
        f = 70 + 120 * np.exp(-t * 40)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
        x[:400] += rng.standard_normal(400) * np.linspace(1, 0, 400) * 0.8
        return reverb(a_estereo(np.tanh(x * 2) * 0.9), 0.5, 0.15)
    if tipo == "caja":  # registradora/ moneda: dos tonos brillantes
        out = np.zeros(int(0.7 * SR))
        for nt, ini in [(88, 0), (93, 0.08)]:
            t = t_(0.6)
            x = np.sin(2 * np.pi * hz(nt) * t) * np.exp(-t * 7)
            i = int(ini * SR); out[i:i + len(x)] += x[: len(out) - i]
        return reverb(a_estereo(out * 0.35), 1.0, 0.25)
    raise ValueError(tipo)
