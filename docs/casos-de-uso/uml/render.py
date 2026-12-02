"""Gera os SVGs dos diagramas PlantUML desta pasta usando o servidor publico do PlantUML.

    python docs/casos-de-uso/uml/render.py
"""
import glob
import os
import string
import urllib.request
import zlib

AQUI = os.path.dirname(os.path.abspath(__file__))
_ALFABETO = string.digits + string.ascii_uppercase + string.ascii_lowercase + "-_"
_B64 = string.ascii_uppercase + string.ascii_lowercase + string.digits + "+/"


def codificar(texto):
    comprimido = zlib.compress(texto.encode("utf-8"), 9)[2:-4]
    import base64
    b64 = base64.b64encode(comprimido).decode("ascii").rstrip("=")
    return b64.translate(str.maketrans(_B64, _ALFABETO))


def main():
    for arq in sorted(glob.glob(os.path.join(AQUI, "*.puml"))):
        with open(arq, "r", encoding="utf-8") as f:
            codigo = codificar(f.read())
        url = "https://www.plantuml.com/plantuml/svg/" + codigo
        req = urllib.request.Request(url, headers={"User-Agent": "DEX0199"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            svg = resp.read()
        destino = arq[:-5] + ".svg"
        with open(destino, "wb") as f:
            f.write(svg)
        print("OK", os.path.basename(destino), len(svg), "bytes")


if __name__ == "__main__":
    main()
