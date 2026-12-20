"""Constantes, rutas, fuentes y curvas de animación del renderizador.

Todo lo que se puede configurar sale de config.json (ver app/config.py). Aquí solo se
convierte a los tipos que usa el dibujo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from PIL import ImageFont

from config import APP_DIR, CONTENT_DIR, REPO_DIR, ROOT_DIR  # noqa: E402,F401  (ROOT_DIR = CONTENT_DIR)

# Todo lo generado vive en CONTENT_DIR (REELS_CONTENIDO o <repo>/contenido); el repo solo tiene código.
BUILD_DIR = CONTENT_DIR                              # nombre histórico: caché de audio y temporales
ESTADO_PATH = os.path.join(CONTENT_DIR, "estado.json")
PREVIEW_DIR = os.path.join(CONTENT_DIR, "preview")
AUDIO_DIR = os.path.join(CONTENT_DIR, "audio")
EPISODIOS_DIR = os.path.join(CONTENT_DIR, "episodios")
EJEMPLOS_DIR = os.path.join(APP_DIR, "ejemplos")     # episodios de ejemplo, sí van en git

W, H, FPS, SR = 1080, 1920, 30, 24000
BODY_W = 800
HEAD_W = 860
POP_S = 0.4          # duración de la entrada de la palabra grande
LETTERS = "ABC"
FUENTE_EMOJI = "C:/Windows/Fonts/seguiemj.ttf"


class EpisodioError(ValueError):
    """El JSON del episodio no tiene lo que necesita el formato."""


def _rgb(v):
    return tuple(int(c) for c in v)


@dataclass
class Estilo:
    fondo: tuple
    texto: tuple
    acento: tuple
    gris: tuple
    tarjeta: tuple
    amarillo: tuple
    verde: tuple
    blanco: tuple
    colores_escena: list
    fuente: str
    fuente_emoji: str
    x_min: int
    x_max: int
    y_max: int
    encabezado: str

    @classmethod
    def desde_config(cls, cfg: dict) -> "Estilo":
        e = cfg["estilo"]
        z = e["zona_segura"]
        return cls(
            fondo=_rgb(e["fondo"]), texto=_rgb(e["texto"]), acento=_rgb(e["acento"]),
            gris=_rgb(e["gris"]), tarjeta=_rgb(e["tarjeta"]), amarillo=_rgb(e["amarillo"]),
            verde=_rgb(e["verde"]), blanco=_rgb(e["blanco"]),
            colores_escena=[_rgb(c) for c in e["colores_escena"]],
            fuente=e["fuente"], fuente_emoji=e.get("fuente_emoji", FUENTE_EMOJI),
            x_min=int(z["x_min"]), x_max=int(z["x_max"]), y_max=int(z["y_max"]),
            encabezado=cfg["serie"]["encabezado"],
        )


_FONTS: dict = {}


def font(path: str, size: int):
    k = (path, size)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(path, size)
    return _FONTS[k]


def prog(t, t0, dur):
    """Progreso 0..1 de una animación que empieza en t0 y dura dur."""
    return min(max((t - t0) / dur, 0.0), 1.0)


def ease_out(x):
    return 1 - (1 - x) ** 3


def back(x):
    """Ease-out con rebote (sobrepasa 1 y vuelve). back(1)=1."""
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def pop(t, t0=0.0):
    """Escala de entrada con rebote: 60% -> ~105% -> 100% en 0,4 s. t=99 en el chequeo => 100%."""
    return 0.6 + 0.4 * back(prog(t, t0, POP_S))


def slide(t, t0, px=60, dur=0.35):
    """Desplazamiento vertical de un elemento que entra desde abajo. 0 una vez entrado."""
    return (1 - back(prog(t, t0, dur))) * px
