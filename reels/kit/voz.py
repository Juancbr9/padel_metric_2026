"""Genera la voz de un reel y los tiempos de cada palabra.

Uso: python3 voz.py guion.json carpeta_salida

guion.json:
{
  "voz": "/root/voces/es_ES-davefx-medium.onnx",
  "velocidad": 0.92,            # length_scale de Piper (<1 = más rápido)
  "pausa": 0.35,                # silencio entre escenas (s)
  "cambios": [["Jota Jota", "JJ"]],   # texto hablado -> texto en pantalla
  "escenas": [{"id": "gancho", "dice": "...", "min": 3.0}, ...]
}

Escribe voz.wav y tiempos.json (escenas con inicio, fin y palabras).
"""
import json, os, re, subprocess, sys, wave
import numpy as np

guion = json.load(open(sys.argv[1], encoding="utf-8"))
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
SR = 22050
pausa = guion.get("pausa", 0.35)


def duracion(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def leer16k(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


from faster_whisper import WhisperModel
modelo = WhisperModel("medium", device="cpu", compute_type="int8")


def tokens(texto):
    return texto.split()


def limpiar(t):
    return re.sub(r"[^\wáéíóúüñ]", "", t.lower())


def tiempos_palabras(path, texto):
    """Tiempos de las palabras del guion usando Whisper; si no cuadran, reparte por longitud."""
    import difflib
    toks = tokens(texto)
    segs, _ = modelo.transcribe(leer16k(path), language="es", word_timestamps=True)
    ws = [w for s in segs for w in s.words]
    dur = duracion(path)
    ini = ws[0].start if ws else 0.05
    fin = ws[-1].end if ws else dur - 0.05
    # Anclas: palabras del guion que Whisper ha oído igual
    sm = difflib.SequenceMatcher(None, [limpiar(t) for t in toks], [limpiar(w.word) for w in ws],
                                 autojunk=False)
    tiempos = [None] * len(toks)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            tiempos[a + k] = (ws[b + k].start, ws[b + k].end)
    # Huecos (números, palabras mal oídas): se reparten entre las anclas vecinas por longitud
    i = 0
    while i < len(toks):
        if tiempos[i] is not None:
            i += 1
            continue
        j = i
        while j < len(toks) and tiempos[j] is None:
            j += 1
        t0 = tiempos[i - 1][1] if i > 0 else ini
        t1 = tiempos[j][0] if j < len(toks) else fin
        pesos = np.array([len(limpiar(t)) + 2 for t in toks[i:j]], float)
        bordes = t0 + np.concatenate([[0], np.cumsum(pesos)]) / pesos.sum() * max(t1 - t0, 0.05)
        for k in range(i, j):
            tiempos[k] = (float(bordes[k - i]), float(bordes[k - i + 1]))
        i = j
    res = [[t, a, b] for t, (a, b) in zip(toks, tiempos)]
    oido = " ".join(w.word.strip() for w in ws)
    return res, oido


def aplicar_cambios(palabras, cambios):
    """Junta palabras habladas en el texto que se ve (p. ej. 'Jota Jota' -> 'JJ')."""
    for dicho, visto in cambios:
        d = [limpiar(x) for x in dicho.split()]
        i = 0
        while i <= len(palabras) - len(d):
            if [limpiar(p[0]) for p in palabras[i:i + len(d)]] == d:
                cola = re.sub(r"^[\wáéíóúüñÁÉÍÓÚÜÑ]+", "", palabras[i + len(d) - 1][0])
                palabras[i:i + len(d)] = [[visto + cola, palabras[i][1], palabras[i + len(d) - 1][2]]]
            i += 1
    return palabras


trozos, escenas, t = [], [], 0.0
for n, esc in enumerate(guion["escenas"]):
    wav = os.path.join(out, f"esc_{n:02d}.wav")
    subprocess.run(["piper", "-m", guion["voz"], "--length-scale", str(guion.get("velocidad", 1.0)),
                    "-f", wav], input=esc["dice"].encode(), check=True, capture_output=True)
    d = duracion(wav)
    pal, oido = tiempos_palabras(wav, esc["dice"])
    pal = aplicar_cambios(pal, guion.get("cambios", []))
    largo = max(d + pausa, esc.get("min", 0))
    escenas.append({**esc, "inicio": round(t, 3), "fin": round(t + largo, 3), "voz": round(d, 3),
                    "palabras": [[p, round(a + t, 3), round(b + t, 3)] for p, a, b in pal]})
    print(f"{esc['id']:>12}: {d:5.2f}s  oído: {oido}")
    trozos.append((wav, largo))
    t += largo

# Une las escenas con su silencio
pcm = []
for wav, largo in trozos:
    with wave.open(wav) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    pad = int(round(largo * SR)) - len(a)
    pcm.append(np.concatenate([a, np.zeros(max(pad, 0), np.int16)]))
with wave.open(os.path.join(out, "voz.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(np.concatenate(pcm).tobytes())

json.dump({"duracion": round(t, 3), "escenas": escenas}, open(os.path.join(out, "tiempos.json"), "w",
          encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"Total: {t:.2f}s")
