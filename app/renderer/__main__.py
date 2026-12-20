"""Línea de comandos equivalente a render_reel_v2.py (desde la carpeta app):

  python -m renderer episodios\\ep20.json --check
  python -m renderer episodios\\ep20.json --out prueba.mp4 [--musica | --sin-musica]
  python -m renderer episodios\\ep20.json --final        (carpeta Videos y actualiza estado.json)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import load_config            # noqa: E402
from renderer import check, render, EpisodioError   # noqa: E402

ap = argparse.ArgumentParser(prog="python -m renderer")
ap.add_argument("config")
ap.add_argument("--check", action="store_true")
ap.add_argument("--engine", choices=["edge", "kokoro"])
ap.add_argument("--out")
ap.add_argument("--final", action="store_true", help="render final: valida estado y lo actualiza")
g = ap.add_mutually_exclusive_group()
g.add_argument("--musica", dest="musica", action="store_true", default=None)
g.add_argument("--sin-musica", dest="musica", action="store_false")
args = ap.parse_args()

with open(args.config, encoding="utf-8") as f:
    ep = json.load(f)
cfg = load_config()

if args.check:
    r = check(ep, cfg)
    for m in r.avisos:
        print("AVISO:", m)
    for m in r.errores:
        print("ERROR:", m)
    for m in r.layout:
        print("LAYOUT:", m)
    print("check OK" if r.ok else "check con errores: no se renderiza")
    sys.exit(0 if r.ok else 1)

try:
    render(ep, cfg, args.out, musica=args.musica, final=args.final, engine=args.engine)
except EpisodioError as e:
    print("NO SE RENDERIZA:\n" + str(e))
    sys.exit(1)
