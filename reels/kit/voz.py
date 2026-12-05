"""Genera la voz de un reel y los tiempos de cada palabra.

Uso: python3 voz.py guion.json carpeta_salida

guion.json:
{
  "motor": "chatterbox",         # "chatterbox" (natural) o "piper" (rápido)
  "ref": "../kit/voz_ref.wav",   # chatterbox: voz de referencia (relativa al guion)
  "exageracion": 0.6, "cfg": 0.45, "tomas": 2,   # chatterbox: expresividad y tomas por frase
  "tempo": 1.06,                 # acelera la voz sin cambiar el tono (1 = igual)
  "voz": "/root/voces/es_ES-davefx-medium.onnx", "velocidad": 0.9,   # piper
  "pausa": 0.3,                  # silencio entre escenas (s)
  "cambios": [["Jota Jota", "JJ"]],   # texto hablado -> texto en pantalla
  "escenas": [{"id": "gancho", "dice": "...", "min": 3.0}, ...]
}

Con chatterbox genera varias tomas de cada frase y se queda con la que Whisper entiende mejor.
Guarda las tomas en cache/ (si no cambia el texto, no se vuelven a generar).
Escribe voz.wav y tiempos.json (escenas con inicio, fin y palabras).
"""
import difflib, hashlib, json, os, re, subprocess, sys
import numpy as np

guion_path = sys.argv[1]
guion = json.load(open(guion_path, encoding="utf-8"))
base = os.path.dirname(os.path.abspath(guion_path))
out = sys.argv[2]
cache = os.path.join(out, "cache")
os.makedirs(cache, exist_ok=True)
SR = 24000
pausa = guion.get("pausa", 0.3)
motor = guion.get("motor", "piper")
VENV = "/root/venv-tts/bin/python"
AQUI = os.path.dirname(os.path.abspath(__file__))


def leer(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def recortar(a, umbral=0.012, margen=0.04):
    """Quita el silencio del principio y del final."""
    v = np.convolve(np.abs(a), np.ones(240) / 240, mode="same")
    idx = np.where(v > umbral)[0]
    if not len(idx):
        return a
    m = int(margen * SR)
    return a[max(idx[0] - m, 0): idx[-1] + m]


def tempo(a, f):
    if abs(f - 1) < 1e-3:
        return a
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={f}", "-f", "f32le", "-"], input=a.tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


from faster_whisper import WhisperModel
whisper = WhisperModel("medium", device="cpu", compute_type="int8")


OIDO = {k: v for k, v in guion.get("oido_como", [])}   # cómo escribe Whisper algunas palabras


def limpiar(t):
    import unicodedata
    t = re.sub(r"[^\wáéíóúüñ]", "", t.lower())
    t = OIDO.get(t, t)
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def oir(a):
    a16 = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                          "-ar", "16000", "-f", "f32le", "-"], input=a.tobytes(), capture_output=True, check=True).stdout
    segs, _ = whisper.transcribe(np.frombuffer(a16, np.float32), language="es", word_timestamps=True)
    return [w for s in segs for w in s.words]


def parecido(texto, ws):
    return difflib.SequenceMatcher(None, [limpiar(t) for t in texto.split()],
                                   [limpiar(w.word) for w in ws], autojunk=False).ratio()


def tiempos_palabras(texto, ws, dur):
    """Tiempos de las palabras del guion; las que Whisper no oye igual se reparten entre las vecinas."""
    toks = texto.split()
    ini = ws[0].start if ws else 0.05
    fin = ws[-1].end if ws else dur - 0.05
    sm = difflib.SequenceMatcher(None, [limpiar(t) for t in toks], [limpiar(w.word) for w in ws], autojunk=False)
    tiempos = [None] * len(toks)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            tiempos[a + k] = (ws[b + k].start, ws[b + k].end)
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
    return [[t, a, b] for t, (a, b) in zip(toks, tiempos)]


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


# 1) Genera las tomas que falten
def clave(texto, toma):
    ajustes = json.dumps([motor, guion.get("ref"), guion.get("exageracion"), guion.get("cfg"),
                          guion.get("voz"), guion.get("velocidad"), texto, toma])
    return hashlib.sha1(ajustes.encode()).hexdigest()[:12]


tomas = guion.get("tomas", 2) if motor == "chatterbox" else 1
pendientes = []
for esc in guion["escenas"]:
    esc["_tomas"] = []
    for k in range(tomas):
        f = os.path.join(cache, clave(esc["dice"], k) + ".wav")
        esc["_tomas"].append(f)
        if not os.path.exists(f):
            pendientes.append({"texto": esc["dice"], "salida": f, "semilla": 1000 + k * 7})
if pendientes:
    print(f"Generando {len(pendientes)} tomas con {motor}…", flush=True)
    if motor == "chatterbox":
        trabajo = os.path.join(cache, "trabajo.json")
        json.dump({"ref": os.path.join(base, guion["ref"]), "exageracion": guion.get("exageracion", 0.6),
                   "cfg": guion.get("cfg", 0.45), "frases": pendientes}, open(trabajo, "w", encoding="utf-8"))
        subprocess.run([VENV, os.path.join(AQUI, "tts_chatterbox.py"), trabajo], check=True)
    else:
        for p in pendientes:
            subprocess.run(["piper", "-m", guion["voz"], "--length-scale", str(guion.get("velocidad", 1.0)),
                            "-f", p["salida"]], input=p["texto"].encode(), check=True, capture_output=True)

# 2) Elige la mejor toma de cada frase, calcula tiempos y une todo
trozos, escenas, t = [], [], 0.0
for esc in guion["escenas"]:
    mejor = None
    for f in esc["_tomas"]:
        a = tempo(recortar(leer(f)), guion.get("tempo", 1.0))
        ws = oir(a)
        r = parecido(esc["dice"], ws)
        # Penaliza tomas muy largas (Chatterbox a veces alarga o repite)
        nota = r - 0.02 * max(0, len(a) / SR - 0.075 * len(esc["dice"]))
        if mejor is None or nota > mejor[0]:
            mejor = (nota, r, a, ws)
    _, r, a, ws = mejor
    d = len(a) / SR
    pal = aplicar_cambios(tiempos_palabras(esc["dice"], ws, d), guion.get("cambios", []))
    largo = max(d + pausa, esc.get("min", 0))
    datos = {k: v for k, v in esc.items() if not k.startswith("_")}
    escenas.append({**datos, "inicio": round(t, 3), "fin": round(t + largo, 3), "voz": round(d, 3),
                    "palabras": [[p, round(x + t, 3), round(y + t, 3)] for p, x, y in pal]})
    print(f"{esc['id']:>12}: {d:5.2f}s  parecido {r:.2f}  oído: {' '.join(w.word.strip() for w in ws)}")
    pad = int(round(largo * SR)) - len(a)
    trozos.append(np.concatenate([a, np.zeros(max(pad, 0), np.float32)]))
    t += largo

voz = np.concatenate(trozos)
voz = (voz / max(np.abs(voz).max(), 1e-6) * 0.89 * 32767).astype(np.int16)
import wave
with wave.open(os.path.join(out, "voz.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(voz.tobytes())
json.dump({"duracion": round(t, 3), "escenas": escenas}, open(os.path.join(out, "tiempos.json"), "w",
          encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"Total: {t:.2f}s")
