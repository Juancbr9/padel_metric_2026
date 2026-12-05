# Reel de Padel Metric

`reel-padel-metric.mp4`: vídeo vertical (1080 × 1920, 33 s) con voz en español y subtítulos palabra a palabra.

## Cómo se hace

1. **Guion** en `guion.json`: una frase por escena (lo que dice la voz).
2. **Voz y tiempos**: `python3 kit/voz.py guion.json .` crea `voz.wav` y `tiempos.json` (voz Piper `es_ES-davefx-medium` y Whisper para saber cuándo se dice cada palabra).
3. **Escenas del anuncio**: `./extraer-clips.sh` (las saca de `descargas/padel-metric-anuncio.mp4`).
4. **Página**: `python3 montar.py` crea `reel.html` a partir de `reel.plantilla.html` con el logo.
5. **Vídeo**: `node kit/render.mjs reel.html tiempos.json voz.wav reel-padel-metric.mp4`.

Necesita `pip install piper-tts faster-whisper`, la voz en `/root/voces/` (de huggingface.co/rhasspy/piper-voices), Node con Playwright y ffmpeg.
