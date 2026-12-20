"""Carga por lotes: de un CSV o JSON a episodios revisados, guardados y renderizados en cola.

JSON: una lista de episodios (formato de epNN.json) o {"episodios": [...]}.
CSV: una fila por palabra; las filas con el mismo `episodio` forman un episodio. Columnas:
  episodio, tema, word, pron, trad, ex, sit, emoji          (obligatorias)
  formato (corto | largo), reto_frase (con ___) + reto_respuesta,
  plantilla (quiz | error_comun | verdadero_falso | emojis), error_mal + error_bien, vf_frase + vf_respuesta (V/F),
  emojis (separados por espacio) + pista,
  gancho_tipo, hook_word, hook_emoji, pregunta, opcion_a, opcion_b, opcion_c, respuesta (A/B/C),
  cta_mode, cta_instruction_es, cta_screen_sentence, cta_screen_hint, cta_reward,
  sec_tipo, sec_texto                                         (opcionales; los datos del episodio
                                                              se toman de su primera fila)
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field

import ia
from plantillas import PLANTILLAS
from renderer import estado

PALABRA_COLS = ["word", "pron", "trad", "ex", "sit", "emoji"]
PLANTILLA_CSV = (
    "episodio,tema,word,pron,trad,ex,sit,emoji,pregunta,opcion_a,opcion_b,opcion_c,respuesta,cta_mode,cta_screen_sentence,cta_screen_hint\n"
    '1,casa,rent,rent,"alquiler, renta",The rent is due on the first of every month.,Llega el día 1 del mes…,🏠,Cada mes le pagas esto a tu casero:,La luz,El alquiler,El internet,B,fill,Every month I pay my ___,completa con una de estas palabras\n'
    '1,casa,landlord,LAND-lord,"casero, dueño que alquila",Our landlord fixed the sink yesterday.,Algo se rompe. Llamas al…,🔧,,,,,,,,\n'
    '1,casa,to move in,tu MUV in,mudarse a una casa nueva,We are going to move in next Saturday.,"Por fin, tu casa nueva:",📦,,,,,,,,\n'
)


@dataclass
class Item:
    ep: dict
    errores: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    origen: str = ""      # "episodio 1" del archivo
    ruta: str = ""        # donde se guardó

    @property
    def estado(self) -> str:
        return "ERROR" if self.errores else ("avisos" if self.avisos else "OK")


def leer_json(texto: str) -> list[dict]:
    d = json.loads(texto)
    if isinstance(d, dict):
        d = d.get("episodios", [d])
    if not isinstance(d, list) or not all(isinstance(e, dict) for e in d):
        raise ValueError("El JSON debe ser una lista de episodios.")
    return d


def leer_csv(texto: str) -> list[dict]:
    filas = list(csv.DictReader(io.StringIO(texto.lstrip("﻿"))))
    if filas and not {"word", "episodio"} <= set(filas[0]):
        raise ValueError("El CSV necesita al menos las columnas episodio y word (ver la plantilla).")
    grupos: dict[str, list[dict]] = {}
    for f in filas:
        f = {k: (v or "").strip() for k, v in f.items() if k}
        if any(f.get(c) for c in PALABRA_COLS):
            grupos.setdefault(f.get("episodio") or "1", []).append(f)
    eps = []
    for clave, fs in grupos.items():
        p = fs[0]
        ep = {"_origen": f"episodio {clave}", "theme": p.get("tema", ""),
              "words": [{c: f.get(c, "") for c in PALABRA_COLS} for f in fs]}
        if p.get("gancho_tipo"):
            ep["gancho_tipo"] = p["gancho_tipo"]
        if p.get("hook_word"):
            ep["hook_word"] = p["hook_word"]
        if p.get("formato"):
            ep["formato"] = p["formato"]
        if p.get("reto_frase") and p.get("reto_respuesta"):
            ep["reto"] = {"sentence": p["reto_frase"], "answer": p["reto_respuesta"]}
        if p.get("plantilla"):
            ep["plantilla"] = p["plantilla"]
        if p.get("error_mal") and p.get("error_bien"):
            ep["error"] = {"wrong": p["error_mal"], "right": p["error_bien"]}
        if p.get("vf_frase"):
            ep["vf"] = {"statement": p["vf_frase"], "answer": p.get("vf_respuesta", "").lower() in ("v", "verdadero", "true", "si", "sí")}
        if p.get("emojis"):
            ep["emojis"] = {"icons": p["emojis"].split(), "pista": p.get("pista", "")}
        if p.get("hook_emoji"):
            ep["hook_emoji"] = p["hook_emoji"]
        ops = [p.get(f"opcion_{x}", "") for x in "abc"]
        if p.get("pregunta") and all(ops):
            r = (p.get("respuesta") or "A").upper()
            ep["quiz"] = {"question": p["pregunta"], "options": ops, "answer": "ABC".index(r) if r in "ABC" else 0}
        for k in ("cta_mode", "cta_instruction_es", "cta_screen_sentence", "cta_screen_hint", "cta_reward"):
            if p.get(k):
                ep[k] = p[k]
        if p.get("sec_tipo"):
            ep["cta_secondary"] = {"type": p["sec_tipo"], "text": p.get("sec_texto", "")}
        eps.append(ep)
    return eps


def con_defaults(ep: dict) -> dict:
    """Rellena lo que se puede deducir sin IA (gancho, CTA genérico). El quiz no se inventa."""
    ep = dict(ep)
    ws = ep.get("words") or []
    if ws:
        ep.setdefault("hook_word", ws[0]["word"])
        ep.setdefault("hook_pieces", [["es", "¿Qué significa"], ["en", ep["hook_word"]]])
        ep.setdefault("cta_footer", " · ".join(w["word"] for w in ws))
    ep.setdefault("cta_mode", "write")
    if ep["cta_mode"] == "write":
        ep.setdefault("cta_instruction_es", "Escribe en los comentarios una oración con una de estas palabras:")
    ep.setdefault("cta_reward", "Comenta. Leo las mejores en el próximo video")
    return ep


def revisar(eps: list[dict], cfg: dict, *, completar_con_ia: bool = False, modelo=None, esfuerzo=None,
            ejecutor=None, carpetas=estado.CARPETAS_EPISODIOS) -> list[Item]:
    """Completa, numera y valida cada episodio. No guarda nada."""
    from renderer import check
    estado.configurar(cfg)
    items: list[Item] = []
    sig = int(estado.siguiente_numero(carpetas=carpetas))
    usadas: dict[str, str] = {}      # palabra -> origen, para repetidas dentro del propio lote
    for i, crudo in enumerate(eps, 1):
        crudo = dict(crudo)
        origen = crudo.pop("_origen", f"episodio {i}")
        it = Item(ep={}, origen=origen)
        items.append(it)
        ep = con_defaults(crudo)
        dato = PLANTILLAS.get(ep.get("plantilla", "quiz"), PLANTILLAS["quiz"])["dato"]
        faltan = [k for k in (dato, "hook_word") if not ep.get(k)]
        if completar_con_ia and (faltan or not ep.get("cta_secondary")):
            try:
                ep, probs = ia.proponer(ep.get("theme", ""), cfg, modelo=modelo, esfuerzo=esfuerzo, ejecutor=ejecutor,
                                        parcial=ep, n_palabras=len(ep.get("words", [])) or 3, numero=str(sig))
                it.avisos.append("completado con IA")
            except ia.IAError as e:
                it.errores.append(str(e))
                it.ep = ep
                continue
        ep["number"] = str(sig).zfill(2)
        sig += 1
        it.ep = ep
        r = check(ep, cfg)
        it.errores += r.errores + ["Layout: " + m for m in r.layout]
        it.avisos += r.avisos
        for w in ep.get("words", []):
            k = w.get("word", "").lower()
            if k in usadas:
                it.errores.append(f"palabra repetida en el lote ({usadas[k]}): '{w['word']}'")
            usadas.setdefault(k, origen)
    return items


def guardar(items: list[Item]) -> list[Item]:
    """Guarda en app/episodios los que no tienen errores. Devuelve los guardados."""
    ok = []
    for it in items:
        if not it.errores:
            it.ruta = ia.guardar_episodio(it.ep)
            ok.append(it)
    return ok
