"""Validación contra el historial de la serie (_build/estado.json) y su actualización."""
from __future__ import annotations

import json
import os
import re

from .base import BUILD_DIR, EPISODIOS_DIR, ESTADO_PATH

CARPETAS_EPISODIOS = (os.path.join(BUILD_DIR, "episodes"), EPISODIOS_DIR)


def cargar(path: str = ESTADO_PATH) -> dict:
    if not os.path.exists(path):
        return {"descartadas": [], "episodios": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def siguiente_numero(path: str = ESTADO_PATH, carpetas: tuple = ()) -> str:
    """Uno más que el mayor número en estado.json o en los JSON de episodios (epNN*.json) de carpetas."""
    nums = [int(e["numero"]) for e in cargar(path)["episodios"] if str(e["numero"]).isdigit()]
    for c in carpetas:
        if os.path.isdir(c):
            for f in os.listdir(c):
                m = re.match(r"ep(\d+)", f)
                if m and f.endswith(".json"):
                    nums.append(int(m.group(1)))
    return str(max(nums, default=0) + 1).zfill(2)


def validar(ep: dict, path: str = ESTADO_PATH) -> tuple[list[str], list[str]]:
    errores, avisos = [], []
    n = len(ep["words"])
    if not 3 <= n <= 4:
        errores.append(f"formato corto: 3 o 4 palabras, hay {n}")
    if not os.path.exists(path):
        return errores, avisos
    est = cargar(path)
    otros = [e for e in est["episodios"] if e["numero"] != str(ep["number"])]
    usadas = {p.lower() for e in otros for p in e["palabras"]}
    descartadas = {p.lower() for p in est.get("descartadas", [])}
    for w in ep["words"]:
        if w["word"].lower() in usadas:
            errores.append(f"palabra ya usada en otro episodio: '{w['word']}'")
        if w["word"].lower() in descartadas:
            errores.append(f"palabra descartada: '{w['word']}'")
    if otros:
        prev = max(otros, key=lambda e: int(e["numero"]))
        if ep.get("theme") == prev.get("tema"):
            avisos.append(f"mismo tema que el episodio {prev['numero']}: {prev['tema']}")
        if ep.get("gancho_tipo") and ep.get("gancho_tipo") == prev.get("gancho_tipo"):
            avisos.append(f"mismo gancho que el episodio {prev['numero']}: {prev['gancho_tipo']}")
        if ep.get("cta_mode") and ep.get("cta_mode") == prev.get("cta_mode"):
            avisos.append(f"mismo modo de CTA que el episodio {prev['numero']}: {prev['cta_mode']}")
    return errores, avisos


def guardar(ep: dict, archivo: str, path: str = ESTADO_PATH) -> None:
    est = cargar(path)
    entrada = {
        "numero": str(ep["number"]), "tema": ep.get("theme"),
        "palabras": [w["word"] for w in ep["words"]],
        "gancho_tipo": ep.get("gancho_tipo"), "cta_mode": ep.get("cta_mode"),
        "archivo": archivo,
    }
    est["episodios"] = [e for e in est["episodios"] if e["numero"] != entrada["numero"]] + [entrada]
    est["episodios"].sort(key=lambda e: int(e["numero"]))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
