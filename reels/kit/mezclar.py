"""Mezcla voz + música + efectos.

Uso: python3 mezclar.py voz.wav efectos.json estilo salida.wav
efectos.json: {"duracion": s, "efectos": [{"t": 1.2, "tipo": "pop", "vol": 0.5}, ...],
               "cortes": [{"t": 5.0, "dur": 0.8}]}   # cortes: la música baja casi a cero
"""
import json, os, subprocess, sys, wave
import numpy as np
from scipy.signal import sosfilt, butter
sys.path.insert(0, __import__("os").path.dirname(__file__))
import sonido as S

voz_path, ef_path, estilo, salida = sys.argv[1:5]
SR = S.SR
cfg = json.load(open(ef_path, encoding="utf-8"))
dur = cfg["duracion"]
n = int((dur + 0.05) * SR)

raw = subprocess.run(["ffmpeg", "-v", "error", "-i", voz_path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
voz = np.frombuffer(raw, np.float32).astype(float)
voz = np.pad(voz, (0, max(0, n - len(voz))))[:n]
# Voz un poco más presente: realce suave de agudos y graves controlados
voz = sosfilt(butter(2, 90, "high", fs=SR, output="sos"), voz)
voz = voz / max(np.abs(voz).max(), 1e-6)
# Compresor suave (3:1 por encima de -20 dB) para que la voz suene presente y pareja
env_v = np.abs(voz)
a_k, r_k = np.exp(-1 / (0.003 * SR)), np.exp(-1 / (0.12 * SR))
from scipy.signal import lfilter
nivel = lfilter([1 - r_k], [1, -r_k], env_v)          # seguimiento de nivel (liberación 120 ms)
nivel = np.maximum(nivel, lfilter([1 - a_k], [1, -a_k], env_v))
umbral = 10 ** (-20 / 20)
gan = np.where(nivel > umbral, (nivel / umbral) ** (1 / 3 - 1), 1.0)
voz = voz * gan
voz = voz / max(np.abs(voz).max(), 1e-6) * 0.92

# Envolvente de la voz para bajar la música cuando se habla
v = np.abs(voz)
k = int(0.03 * SR)
v = np.convolve(v, np.ones(k) / k, mode="same")
activa = (v > 0.02).astype(float)
# ataque rápido, liberación lenta
lib = int(0.35 * SR)
suave = np.convolve(activa, np.ones(lib) / lib, mode="full")[:n]
suave = np.clip(np.maximum(activa, suave) * 1.0, 0, 1)
ganancia_musica = float(os.environ.get('MUSICA', 0.18)) * (1 - 0.6 * suave)   # baja ~8 dB cuando hay voz

musica = S.musica(estilo, dur)[:n]
musica = np.pad(musica, ((0, max(0, n - len(musica))), (0, 0)))
for c in cfg.get("cortes", []):
    i, j = int(c["t"] * SR), int((c["t"] + c["dur"]) * SR)
    f = int(0.05 * SR)
    g = np.ones(n)
    g[i:j] = 0.08
    g[max(i - f, 0):i] = np.linspace(1, 0.08, len(g[max(i - f, 0):i]))
    g[j:j + f] = np.linspace(0.08, 1, len(g[j:j + f]))
    musica *= g[:, None]
mezcla = musica * ganancia_musica[:, None] + (0 if os.environ.get("SIN_VOZ") else np.stack([voz, voz], 1))

cache = {}
for e in cfg["efectos"]:
    if e["tipo"] not in cache:
        x = S.efecto(e["tipo"])
        cache[e["tipo"]] = x / max(np.abs(x).max(), 1e-6)
    if not os.environ.get("SIN_EFECTOS"):
        S.colocar(mezcla, cache[e["tipo"]] * e.get("vol", 0.4) * float(os.environ.get('EFECTOS', 0.3)), max(0, e["t"]))

# Limitador suave
mezcla = np.tanh(mezcla / 0.98 * 1.05) * 0.95
with wave.open(salida, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mezcla * 32767).astype(np.int16).tobytes())
print("mezcla lista:", salida, f"{dur:.1f}s")
