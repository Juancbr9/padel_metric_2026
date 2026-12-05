#!/bin/bash
# Saca de descargas/padel-metric-anuncio.mp4 las escenas que usa el reel (sin el rótulo de arriba).
cd "$(dirname "$0")"
V=../descargas/padel-metric-anuncio.mp4
for c in "a 5.6 9.0" "b 9.0 11.3" "c 11.5 17.0" "d 17.6 20.4" "e 22.6 26.5" "f 27.0 30.8" "g 36.0 38.3" "h 6.0 9.0"; do
  set -- $c; mkdir -p clips/$1
  ffmpeg -v error -y -ss $2 -to $3 -i $V -vf "fps=30,crop=1080:1690:0:230" -q:v 3 clips/$1/%04d.jpg
done
