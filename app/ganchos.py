"""Revisión de ganchos según las reglas de retención del Brief.

`revisar(ep)` devuelve (duros, suaves): los duros hacen que la IA rehaga la propuesta;
los suaves solo salen como AVISO en `--check`. No bloquea el render.
"""
from __future__ import annotations

import re

# Aperturas que el espectador salta (saludo, presentación, "hoy vamos a…", preguntas de relleno).
APERTURAS_MALAS = [
    "hola", "bienvenid", "hoy vamos", "hoy te", "hoy aprender", "hoy veremos", "en este video", "en este vídeo",
    "te voy a enseñar", "vamos a aprender", "oye", "mira", "¿alguna vez te has preguntado", "alguna vez te has preguntado",
    "¿sabías que", "aprende ", "soy ",
]
MAX_PALABRAS_TITULO = 6
MAX_PALABRAS_VOZ = 9      # ~3 s de voz


def _n(texto: str) -> int:
    return len(re.findall(r"\w+", texto, re.UNICODE))


def revisar(ep: dict) -> tuple[list[str], list[str]]:
    duros, suaves = [], []
    titulo = str(ep.get("hook_title") or "").strip()
    voz = " ".join(str(p[1]) for p in ep.get("hook_pieces", []))
    for texto, donde in ((titulo, "texto de arriba"), (voz, "voz")):
        bajo = texto.lower().lstrip("¡¿ ")
        for mala in APERTURAS_MALAS:
            if bajo.startswith(mala.lstrip("¿")):
                duros.append(f"Gancho: el {donde} abre con «{mala.strip()}»; empieza directo con el problema o el reto")
                break
    if titulo and _n(titulo) > MAX_PALABRAS_TITULO and ep.get("plantilla", "quiz") != "quiz":
        suaves.append(f"Gancho: el texto de arriba tiene {_n(titulo)} palabras (máx. {MAX_PALABRAS_TITULO})")
    if _n(voz) > MAX_PALABRAS_VOZ:
        suaves.append(f"Gancho: la voz tiene {_n(voz)} palabras (máx. {MAX_PALABRAS_VOZ}, ~3 s)")
    # Pregunta de respuesta obvia: «¿Qué significa X?» sin tensión ni reto.
    if re.match(r"\s*[¿]?\s*qu[eé] significa\b", voz.lower()) and ep.get("gancho_tipo") != "pregunta de desafío":
        suaves.append("Gancho: «¿Qué significa…?» sin reto ni tensión; añade un contraste o un tiempo límite")
    # El gancho no debe enseñar la palabra de la primera ficha completa salvo en error común / verdadero o falso.
    if ep.get("plantilla") == "emojis" and ep["words"][0]["word"].lower() in str(ep.get("hook_word", "")).lower():
        duros.append("Gancho: hook_word revela la respuesta del reto de emojis")
    return duros, suaves
