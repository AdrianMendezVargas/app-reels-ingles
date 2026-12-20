"""Calendario de publicación: reparte episodios en días según la configuración.

La cantidad de reels por día sale de config["calendario"]["videos_por_dia"].
Cada día tiene su carpeta (p. ej. Videos\\2026-12-21) y dentro los reels van en orden.

    from config import load_config
    from calendario import programar
    plan = programar(episodios, load_config())
    for p in plan: print(p["fecha"], p["orden_dia"], p["episodio"]["numero"], p["carpeta"])

Desde la terminal (carpeta app):  python calendario.py 9
"""
from __future__ import annotations

import datetime as _dt
import os
import sys

from config import ROOT_DIR, load_config


def _carpetas_existentes(root: str, formato: str) -> dict[_dt.date, int]:
    """Carpetas por fecha que ya hay en root -> cuántos .mp4 tiene cada una."""
    out = {}
    if not os.path.isdir(root):
        return out
    for name in os.listdir(root):
        full = os.path.join(root, name)
        if not os.path.isdir(full):
            continue
        try:
            d = _dt.datetime.strptime(name, formato).date()
        except ValueError:
            continue
        out[d] = sum(1 for f in os.listdir(full) if f.lower().endswith(".mp4"))
    return out


def _clave_orden(ep, i):
    n = ep.get("numero", ep.get("number")) if isinstance(ep, dict) else None
    try:
        return (0, int(n), i)
    except (TypeError, ValueError):
        return (1, 0, i)


def _siguiente_dia_valido(d: _dt.date, dias_semana) -> _dt.date:
    while d.weekday() not in dias_semana:
        d += _dt.timedelta(days=1)
    return d


def programar(episodios, cfg: dict | None = None, root: str | None = None,
              hoy: _dt.date | None = None) -> list[dict]:
    """Devuelve una entrada por episodio: fecha, carpeta, orden_dia (1..videos_por_dia) y episodio.

    - Nunca programa antes de fecha_inicio (o de mañana si está vacía).
    - Con continuar_desde_existentes, empieza después de la última carpeta por fecha;
      con completar_ultimo_dia, termina de llenar esa carpeta si aún no tiene videos_por_dia.
    """
    cfg = cfg or load_config()
    cal = cfg["calendario"]
    por_dia = cal["videos_por_dia"]
    dias_semana = set(cal["dias_semana"])
    formato = cal["formato_carpeta"]
    root = root or ROOT_DIR
    hoy = hoy or _dt.date.today()

    eps = list(episodios)
    if cal["orden_episodios"] == "numero":
        eps = [e for _, e in sorted(((_clave_orden(e, i), e) for i, e in enumerate(eps)), key=lambda t: t[0])]

    base = _dt.date.fromisoformat(cal["fecha_inicio"]) if cal["fecha_inicio"] else hoy + _dt.timedelta(days=1)
    dia, ocupados = base, 0
    if cal["continuar_desde_existentes"]:
        existentes = _carpetas_existentes(root, formato)
        if existentes:
            ultimo = max(existentes)
            if cal["completar_ultimo_dia"] and existentes[ultimo] < por_dia and ultimo >= base:
                dia, ocupados = ultimo, existentes[ultimo]
            elif ultimo >= base:
                dia = ultimo + _dt.timedelta(days=1)
    dia = _siguiente_dia_valido(dia, dias_semana)

    plan = []
    for ep in eps:
        if ocupados >= por_dia:
            dia = _siguiente_dia_valido(dia + _dt.timedelta(days=1), dias_semana)
            ocupados = 0
        ocupados += 1
        plan.append({
            "fecha": dia,
            "carpeta": os.path.join(root, dia.strftime(formato)),
            "orden_dia": ocupados,
            "episodio": ep,
        })
    return plan


def resumen_por_dia(plan: list[dict]) -> dict[_dt.date, list]:
    out: dict[_dt.date, list] = {}
    for p in plan:
        out.setdefault(p["fecha"], []).append(p["episodio"])
    return out


def episodios_pendientes(carpeta: str | None = None, estado_path: str | None = None) -> list[dict]:
    """Episodios guardados en app/episodios que todavía no están en estado.json (no se han renderizado como final)."""
    import glob
    import json
    from renderer import estado as _estado
    from renderer.base import EPISODIOS_DIR
    hechos = {e["numero"] for e in (_estado.cargar(estado_path) if estado_path else _estado.cargar())["episodios"]}
    out = []
    for p in sorted(glob.glob(os.path.join(carpeta or EPISODIOS_DIR, _estado.prefijo() + "ep*.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                ep = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(ep, dict) and str(ep.get("number", "")).zfill(2) not in hechos and ep.get("words"):
            ep["_archivo"] = p
            out.append(ep)
    return out


def hashtags_de(ep: dict, cfg: dict) -> list[str]:
    """Hashtags del episodio (los que propuso la IA o editó el usuario); si no tiene, los de la serie."""
    tags = [t for t in (ep.get("hashtags") or []) if str(t).strip()]
    return tags or list(cfg["serie"]["hashtags"])


def descripcion(ep: dict, cfg: dict) -> str:
    """Texto listo para pegar al publicar: descripción del episodio + hashtags.

    Sin descripción propia usa el título «Serie #N: palabras», como antes.
    """
    texto = str(ep.get("descripcion") or "").strip()
    if not texto:
        palabras = ", ".join(w["word"] for w in ep.get("words", []))
        texto = f"{cfg['serie']['nombre']} #{ep.get('number', '')}: {palabras}"
    return texto + "\n" + " ".join(hashtags_de(ep, cfg))


def a_csv(plan: list[dict], cfg: dict) -> str:
    """El calendario como CSV (fecha, orden del día, episodio, archivo, descripción y hashtags) para abrir en Excel."""
    import csv
    import io
    from renderer import nombre_archivo
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["fecha", "orden_dia", "episodio", "carpeta", "archivo", "descripcion", "hashtags"])
    for p in plan:
        ep = p["episodio"]
        archivo = ep.get("out_name") or (nombre_archivo(ep) if ep.get("words") else "")
        w.writerow([p["fecha"].isoformat(), p["orden_dia"], ep.get("number", ep.get("numero", "")),
                    p["carpeta"], archivo, descripcion(ep, cfg) if ep.get("words") else "",
                    " ".join(hashtags_de(ep, cfg)) if ep.get("words") else ""])
    return buf.getvalue()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 9
    cfg = load_config()
    eps = [{"numero": str(i + 1).zfill(2)} for i in range(n)]
    print(f"videos_por_dia = {cfg['calendario']['videos_por_dia']}")
    for fecha, lista in resumen_por_dia(programar(eps, cfg)).items():
        print(fecha.isoformat(), "->", ", ".join("ep" + e["numero"] for e in lista))
