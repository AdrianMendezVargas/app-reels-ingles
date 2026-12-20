"""Del JSON del episodio a la lista de escenas (formato quiz, el aprobado en ep12_v2).

Cada escena tiene kind (hook | word | cta), una duración mínima y las piezas de voz
(idioma, texto). Una pieza ("pause", "1.5") es un silencio de esa duración.
"""
from __future__ import annotations

from .base import EpisodioError

PLANTILLAS = ("quiz", "error_comun", "verdadero_falso", "emojis")
CTA_MODES = ("fill", "write", "error", "correct")
SEC_TYPES = ("save", "follow", "like")


def normalizar(ep: dict) -> dict:
    """Copia del episodio con hook_pieces como tuplas y comprobaciones de campos."""
    ep = dict(ep)
    plantilla = ep.setdefault("plantilla", "quiz")
    if plantilla not in PLANTILLAS:
        raise EpisodioError(f"plantilla desconocida: {plantilla} (hay: {', '.join(PLANTILLAS)})")
    dato = {"quiz": "quiz", "error_comun": "error", "verdadero_falso": "vf", "emojis": "emojis"}[plantilla]
    faltan = [k for k in ("number", "hook_word", "hook_pieces", "words", dato,
                          "cta_instruction_es", "cta_footer", "cta_reward") if not ep.get(k)]
    if faltan:
        raise EpisodioError("faltan campos: " + ", ".join(faltan))
    ep["number"] = str(ep["number"])
    # Una pieza que es solo puntuación ("?") no genera audio en edge-tts: se une a la frase anterior.
    piezas: list = []
    for p in ep["hook_pieces"]:
        lang, texto = p[0], str(p[1])
        if piezas and not any(c.isalnum() for c in texto) and texto.strip():
            piezas[-1] = (piezas[-1][0], piezas[-1][1].rstrip() + texto.strip())
        else:
            piezas.append((lang, texto))
    ep["hook_pieces"] = piezas
    for lang, texto in ep["hook_pieces"]:
        if lang not in ("en", "es"):
            raise EpisodioError(f"idioma de pieza desconocido en el gancho: {lang}")
        if not any(c.isalnum() for c in str(texto)):
            raise EpisodioError(f"pieza de voz del gancho sin texto que leer: {texto!r}")
    for i, w in enumerate(ep["words"], 1):
        falta = [k for k in ("word", "pron", "trad", "ex", "sit", "emoji") if not str(w.get(k, "")).strip()]
        if falta:
            raise EpisodioError(f"palabra {i}: faltan {', '.join(falta)}")
    _validar_plantilla(ep, plantilla)
    formato = ep.setdefault("formato", "corto")
    if formato not in ("corto", "largo"):
        raise EpisodioError(f"formato desconocido: {formato} (corto o largo)")
    if formato == "largo":
        r = ep.get("reto") or {}
        if "___" not in str(r.get("sentence", "")) or not str(r.get("answer", "")).strip():
            raise EpisodioError("el formato largo necesita reto.sentence (con ___) y reto.answer")
    mode = ep.setdefault("cta_mode", "fill")
    if mode not in CTA_MODES:
        raise EpisodioError(f"cta_mode desconocido: {mode}")
    if mode in ("fill", "error"):
        for k in ("cta_screen_sentence", "cta_screen_hint"):
            if not ep.get(k):
                raise EpisodioError(f"el modo {mode} necesita {k}")
    if mode == "fill" and "___" not in ep["cta_screen_sentence"]:
        raise EpisodioError("cta_screen_sentence debe tener ___ en el lugar del hueco")
    sec = ep.get("cta_secondary")
    if sec:
        if sec.get("type") not in SEC_TYPES:
            raise EpisodioError("cta_secondary.type debe ser save, follow o like")
        if not sec.get("text"):
            raise EpisodioError("cta_secondary necesita text")
    else:
        ep["cta_secondary"] = None
    ep.setdefault("hook_emoji", "🤔")
    return ep


def _validar_plantilla(ep: dict, plantilla: str) -> None:
    """Datos del gancho según la plantilla, y el texto de arriba (hook_title)."""
    if plantilla == "quiz":
        q = ep["quiz"]
        if len(q.get("options", [])) != 3 or not q.get("question"):
            raise EpisodioError("el quiz necesita una pregunta y 3 opciones")
        if q.get("answer") not in (0, 1, 2):
            raise EpisodioError("quiz.answer debe ser 0, 1 o 2")
        ep.setdefault("hook_title", q["question"])
    elif plantilla == "error_comun":
        e = ep["error"]
        for k in ("wrong", "right"):
            if not str(e.get(k, "")).strip():
                raise EpisodioError(f"error_comun necesita error.{k}")
        if e["wrong"].strip().lower() == e["right"].strip().lower():
            raise EpisodioError("error.wrong y error.right no pueden ser iguales")
        ep.setdefault("hook_title", "¿Dices así?")
    elif plantilla == "verdadero_falso":
        v = ep["vf"]
        if not str(v.get("statement", "")).strip():
            raise EpisodioError("verdadero_falso necesita vf.statement")
        if not isinstance(v.get("answer"), bool):
            raise EpisodioError("vf.answer debe ser true o false")
        ep.setdefault("hook_title", "¿Verdadero o falso?")
    else:
        e = ep["emojis"]
        icons = e.get("icons", [])
        if not 2 <= len(icons) <= 4 or not all(str(i).strip() for i in icons):
            raise EpisodioError("emojis.icons necesita de 2 a 4 emojis")
        ep.setdefault("hook_title", "Adivina la palabra")


def texto_revelacion(ep: dict) -> str:
    """Lo que antecede a la traducción de la primera palabra: la respuesta del gancho."""
    p = ep.get("plantilla", "quiz")
    if p == "quiz":
        return f"¡Era la {'ABC'[ep['quiz']['answer']]}! "
    if p == "error_comun":
        return f"Se dice «{ep['error']['right'].strip().rstrip('.!?')}». "
    if p == "verdadero_falso":
        return f"¡Era {'VERDADERO' if ep['vf']['answer'] else 'FALSO'}! "
    return "¡Era esta! "


def _habla(texto: str) -> bool:
    """True si el texto tiene algo que leer en voz (una pieza solo de puntuación, como «.», no genera audio)."""
    return any(c.isalnum() for c in texto)


def construir(ep: dict, cfg: dict) -> list[dict]:
    d = cfg["duraciones"]
    scenes = [dict(kind="hook", min=d["gancho"],
                   pieces=list(ep["hook_pieces"]) + [("pause", str(d["pausa_quiz"]))])]
    largo = ep.get("formato") == "largo"
    if largo:
        n = len(ep["words"])
        scenes.append(dict(kind="promesa", min=d["promesa_larga"],
                           pieces=[("es", ep.get("promise_voice") or f"{n} palabras. Y al final, un reto.")]))
    for i, w in enumerate(ep["words"]):
        if largo:
            # palabra sin traducción, pausa para adivinar, revelación, ejemplo
            scenes.append(dict(kind="word_l", idx=i, min=d["palabra_larga"], reveal_idx=2, ex_idx=3,
                               pieces=[("en", w["word"]), ("pause", str(d["pausa_adivinar"])),
                                       ("es", f"Significa {w['trad']}."), ("en", w["ex"])]))
        else:
            scenes.append(dict(kind="word", idx=i, min=d["palabra"], reveal_idx=1, ex_idx=2,
                               pieces=[("en", w["word"]), ("es", f"Significa {w['trad']}."), ("en", w["ex"])]))
    if largo:
        r = ep["reto"]
        pre, _, post = r["sentence"].partition("___")
        voz = [("es", r.get("instruction_es") or "Reto rápido. Completa la frase:")]
        if _habla(pre):
            voz.append(("en", pre.strip()))
        voz.append(("pause", str(d["pausa_reto"])))
        if _habla(post):
            voz.append(("en", post.strip()))
        voz.append(("en", r["answer"].strip()))
        scenes.append(dict(kind="reto", min=d["reto"], pieces=voz))
        scenes.append(dict(kind="resumen", min=d["resumen"],
                           pieces=[("es", "Resumen. Hoy aprendiste:")] + [("en", w["word"]) for w in ep["words"]]))
    mode = ep["cta_mode"]
    pausa = str(d["pausa_cta"])
    voz = [("es", ep["cta_instruction_es"])]
    if mode == "fill":
        # La voz lee la oración SIN la palabra del hueco: la respuesta solo aparece en pantalla.
        pre, _, post = ep["cta_screen_sentence"].partition("___")
        if _habla(pre):
            voz.append(("en", pre.strip()))
        voz.append(("pause", pausa))
        if _habla(post):
            voz.append(("en", post.strip()))
    elif mode == "error":
        voz.append(("en", ep["cta_screen_sentence"]))
        voz.append(("pause", pausa))
    sec_idx = None
    sec = ep.get("cta_secondary")
    if sec and sec.get("voice"):
        voz.append(("es", sec["voice"]))
        sec_idx = len(voz) - 1
    scenes.append(dict(kind="cta", min=d["cta"], pieces=voz, sec_idx=sec_idx))
    if largo:   # una transición distinta a la anterior: cortina, lateral y círculo, en rotación
        for k, sc in enumerate(scenes):
            sc["wipe"] = k % 3
    return scenes


def duracion_minima(scenes: list[dict]) -> float:
    return sum(s["min"] for s in scenes)


def etiqueta(s: dict) -> str:
    return f"palabra {s['idx'] + 1}" if "idx" in s else s["kind"]
