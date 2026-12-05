"""Crea reels/reel.html a partir de la plantilla, con el logo de assets/logo-mark.svg dentro."""
import pathlib, re
aqui = pathlib.Path(__file__).parent
logo = (aqui.parent / "assets/logo-mark.svg").read_text(encoding="utf-8")
logo = re.sub(r'id="perf"', 'id="perf__N__"', logo).replace("url(#perf)", "url(#perf__N__)")
html = (aqui / "reel.plantilla.html").read_text(encoding="utf-8")
partes = html.split("__LOGO__")
salida = partes[0]
for i, resto in enumerate(partes[1:]):
    salida += logo.replace("__N__", str(i)) + resto  # cada copia del logo con su propia máscara
(aqui / "reel.html").write_text(salida, encoding="utf-8")
print("reel.html listo")
