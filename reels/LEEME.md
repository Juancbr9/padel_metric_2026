# Reel de Padel Metric

`reel-padel-metric.mp4`: vídeo vertical (1080 × 1920) en estilo encadenado ("si apuntas cada punto, tienes un marcador; pero…; a todo esto junto se le llama Padel Metric"), con voz, subtítulos palabra a palabra, música de fondo, efectos de sonido y animaciones.

## Cómo se hace

1. **Guion** en `guion.json`: una frase por escena (lo que dice la voz).
2. **Voz**: `python3 kit/voz.py guion.json .`. Usa Chatterbox (licencia MIT, sin conexión) con la voz de referencia `kit/voz_ref.wav` (voz sintética de Kokoro, Apache 2.0). Genera dos tomas de cada frase y se queda con la que Whisper entiende mejor; guarda `voz.wav` y `tiempos.json`.
3. **Escenas del anuncio**: `./extraer-clips.sh` (las saca de `descargas/padel-metric-anuncio.mp4`).
4. **Página**: `python3 montar.py` crea `reel.html` a partir de `reel.plantilla.html` con el logo. `momentos()` dice qué efecto de sonido, sacudida o destello va en cada palabra.
5. **Vídeo**: `node kit/render.mjs reel.html tiempos.json voz.wav reel-padel-metric.mp4` (mezcla voz, música y efectos con `kit/mezclar.py` y `kit/sonido.py`).

La música y los efectos se sintetizan con código (`kit/sonido.py`): son originales y libres de derechos.

## Instalación

```bash
pip install faster-whisper scipy
python3 -m venv /root/venv-tts
/root/venv-tts/bin/pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu
/root/venv-tts/bin/pip install --no-deps chatterbox-tts kokoro misaki
/root/venv-tts/bin/pip install conformer diffusers librosa omegaconf s3tokenizer safetensors resemble-perth pyloudnorm transformers soundfile
```

También hacen falta Node con Playwright y ffmpeg.
