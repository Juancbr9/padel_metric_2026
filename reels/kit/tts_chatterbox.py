"""Voz con Chatterbox multilingüe (licencia MIT, sin conexión). Se ejecuta con el Python de /root/venv-tts.

Uso: python tts_chatterbox.py trabajos.json
trabajos.json: {"ref": "voz_ref.wav", "exageracion": 0.6, "cfg": 0.45,
                "frases": [{"texto": "...", "salida": "esc_00_t0.wav", "semilla": 1}, ...]}
"""
import json, sys
import torch, torchaudio as ta
from chatterbox.mtl_tts import ChatterboxMultilingualTTS

cfg = json.load(open(sys.argv[1], encoding="utf-8"))
modelo = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
for f in cfg["frases"]:
    torch.manual_seed(f.get("semilla", 0))
    w = modelo.generate(f["texto"], language_id="es", audio_prompt_path=cfg["ref"],
                        exaggeration=cfg.get("exageracion", 0.6), cfg_weight=cfg.get("cfg", 0.45),
                        temperature=cfg.get("temperatura", 0.8))
    ta.save(f["salida"], w, modelo.sr)
    print("hecho", f["salida"], round(w.shape[-1] / modelo.sr, 2), flush=True)
