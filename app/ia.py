"""Propuestas de episodios con la IA, usando Claude Code (`claude -p`) con la suscripción del usuario.

No usa clave de API: ANTHROPIC_API_KEY se quita del entorno de la llamada (config ia.ignorar_api_key).
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess as sp

import ganchos
from plantillas import GANCHOS, PLANTILLAS
from renderer import estado
from renderer.base import EPISODIOS_DIR, EpisodioError
from renderer.escenas import normalizar

REGLAS = """Reglas del Brief (obligatorias):
- Videos de vocabulario en inglés para hispanohablantes, 3 o 4 palabras, vertical 9:16.
- Gancho (decide en 1.5 a 3 s si se ve el video): el primer fotograma ya muestra la palabra y la frase de arriba; cero saludo, logo
  ni presentación («hola», «hoy vamos a», «¿sabías que», «¿alguna vez te has preguntado»). Frase de arriba de 6 palabras o menos;
  voz de 3 s como máximo (9 palabras), sin muletillas. Brecha de curiosidad: plantea el problema, NO da la respuesta ni enseña la
  palabra completa. Habla al espectador con una situación reconocible. Prefiere tensión o contraste: error vs. forma de un nativo,
  creencia común que resulta falsa («falso amigo»), o reto con tiempo. Prohibidas las preguntas de respuesta obvia y las afirmaciones
  planas («X es clave»). Usa un dato concreto cuando sea verificable («3 palabras», «el error #1»). Lo que se promete se cumple en el video.
  No repetir la fórmula del episodio anterior.
- hook_pieces: cada idioma en su propia pieza (["es","..."], ["en","..."]); nunca inglés dentro de una pieza en español.
- Palabras de uso real y frecuente, sin arcaísmos ni jerga regional. Pronunciación figurada fiel al sonido real.
- Oraciones de ejemplo en inglés, gramaticalmente correctas y naturales. Traducción y situación en español.
- Texto corto: nada de frases largas que no quepan en una tarjeta.
- CTA principal: comentar. Cualquier oración que el espectador deba completar, corregir o usar va en inglés; solo la instrucción va en español.
  Modos: fill (cta_screen_sentence con ___ y cta_screen_hint), write, error (cta_screen_sentence con un error y cta_screen_hint), correct.
  Secundario opcional (uno): save (con razón concreta), follow (ligado a la serie), like (como votación). Prohibido pedir cosas a cambio de nada.
  El texto de la pastilla secundaria (cta_secondary.text) es de UNA línea: máximo 24 caracteres (p. ej. «Guárdalo y repásalo»).
  La recompensa debe ser cumplible ("Leo las mejores en el próximo video").
- No inventar datos que no se puedan verificar. No usar más de 4 palabras.
- Publicación: "descripcion" es el texto del pie del video (1 o 2 frases en español, máximo 150 caracteres, con gancho de curiosidad,
  que mencione de qué trata y termine invitando a comentar; sin hashtags dentro). "hashtags" son 5 a 8 hashtags recomendados
  (cada uno empieza con # y no lleva espacios): mezcla de amplios (#aprendeingles), del tema del episodio y de nicho; sin repetir ni inventar marcas.
- Rotar: gancho_tipo, cta_mode y secundario distintos a los del episodio anterior."""


EJEMPLO_PUBLICACION = {
    "descripcion": "¿Sabes pedirle algo a tu casero en inglés? 3 palabras de la casa que sí vas a usar. ¿Cuál no conocías? 👇",
    "hashtags": ["#aprendeingles", "#inglesfacil", "#vocabularioingles", "#english", "#ingles", "#casa"],
}


class IAError(RuntimeError):
    pass


def _contexto_estado() -> str:
    est = estado.cargar()
    usadas = sorted({p for e in est["episodios"] for p in e["palabras"]} | set(est.get("descartadas", [])))
    ult = max(est["episodios"], key=lambda e: int(e["numero"]), default=None)
    t = "Palabras ya usadas o descartadas (NO repetir): " + (", ".join(usadas) or "ninguna") + "."
    if ult:
        t += (f"\nEpisodio anterior: tema '{ult.get('tema')}', gancho '{ult.get('gancho_tipo')}', "
              f"CTA '{ult.get('cta_mode')}'. Usa otros.")
    return t


def construir_prompt(tema: str, cfg: dict, *, plantilla: str = "quiz", n_palabras: int = 3, numero: str | None = None,
                     gancho: str = "", cta: str = "", formato: str = "corto", parcial: dict | None = None, error: str = "") -> str:
    estado.configurar(cfg)
    pl = PLANTILLAS[plantilla]
    serie = cfg["serie"]
    largo = formato == "largo"
    partes = [
        f"Eres guionista de reels de la serie «{serie['nombre']}» (materia: {serie['materia']}). "
        f"En el JSON, los campos 'en' (palabra, pronunciación, ejemplo) están en el idioma que se enseña ({serie['materia']}) "
        f"y las traducciones, situaciones e instrucciones en español.",
        f"Plantilla: {pl['nombre']}. {pl['descripcion']}",
        (REGLAS.replace('3 o 4 palabras', '5 o 6 palabras').replace('No usar más de 4 palabras', 'No usar más de 6 palabras') if largo else REGLAS),
        _contexto_estado(),
        "Formato de salida: un único objeto JSON, sin texto antes ni después y sin bloques de código, "
        "con exactamente estas claves (ejemplo de un episodio válido):\n" + json.dumps({**pl["ejemplo"], **EJEMPLO_PUBLICACION}, ensure_ascii=False, indent=1),
        f"Número de episodio: {numero or estado.siguiente_numero(carpetas=estado.CARPETAS_EPISODIOS)}. "
        f"Cantidad de palabras: {n_palabras}" + (" (formato largo)." if largo else "."),
    ]
    if largo:
        ejemplo_l = dict(pl["ejemplo"]); ejemplo_l.update({"formato": "largo", "promise_title": "5 palabras",
                         "promise_sub": "para ...", "reto": {"sentence": "Oración con ___ en el idioma que se enseña", "answer": "palabra"}})
        partes.append("FORMATO LARGO (65-90 s): usa 5 o 6 palabras, añade \"formato\": \"largo\", promise_title (corto, p. ej. «5 palabras»), "
                      "promise_sub y reto {sentence con ___, answer: una de las palabras}. Ejemplo de las claves nuevas:\n"
                      + json.dumps({k: ejemplo_l[k] for k in ("formato", "promise_title", "promise_sub", "reto")}, ensure_ascii=False))
    if parcial:
        partes.append("Completa este episodio incompleto SIN cambiar lo que ya tiene (palabras, textos, números):\n"
                      + json.dumps(parcial, ensure_ascii=False, indent=1))
    else:
        partes.append(f"Tema: {tema}.")
    partes.append("gancho_tipo debe ser exactamente uno de: " + ", ".join(GANCHOS) + ".")
    if gancho:
        partes.append(f"Fórmula de gancho pedida: {gancho}.")
    if cta:
        partes.append(f"Modo de CTA pedido: {cta}.")
    if error:
        partes.append("Tu respuesta anterior no fue válida: " + error + "\nCorrígela y responde solo con el JSON.")
    return "\n\n".join(partes)


def comando(cfg: dict, modelo: str | None = None, esfuerzo: str | None = None) -> list[str]:
    ia = cfg["ia"]
    modelo = modelo or ia["modelo"]
    esfuerzo = esfuerzo or ia["esfuerzo"]
    cmd = shlex.split(ia["comando"], posix=(os.name != "nt"))
    if modelo:
        cmd += shlex.split(ia["arg_modelo"].format(modelo=modelo))
    if esfuerzo:
        cmd += shlex.split(ia["arg_esfuerzo"].format(esfuerzo=esfuerzo))
    exe = shutil.which(cmd[0])
    if not exe:
        raise IAError(f"No encuentro '{cmd[0]}'. Instala Claude Code e inicia sesión con tu suscripción "
                      "(comando `claude`), o cambia ia.comando en config.json.")
    cmd[0] = exe
    return cmd


def ejecutar(prompt: str, cfg: dict, modelo: str | None = None, esfuerzo: str | None = None) -> str:
    """Llama a claude -p con el prompt por stdin y devuelve su salida."""
    env = dict(os.environ)
    if cfg["ia"].get("ignorar_api_key", True):
        env.pop("ANTHROPIC_API_KEY", None)
    try:
        r = sp.run(comando(cfg, modelo, esfuerzo), input=prompt, capture_output=True, text=True, encoding="utf-8",
                   env=env, timeout=cfg["ia"].get("timeout_s", 300))
    except sp.TimeoutExpired:
        raise IAError("La IA tardó demasiado. Prueba un esfuerzo menor o sube ia.timeout_s.")
    if r.returncode != 0:
        raise IAError("claude falló: " + (r.stderr.strip() or r.stdout.strip() or f"código {r.returncode}")[:600])
    return r.stdout


def extraer_json(texto: str) -> dict:
    """Primer objeto JSON del texto (tolera bloques ``` y texto alrededor)."""
    texto = re.sub(r"```(?:json)?", "", texto)
    ini = texto.find("{")
    if ini < 0:
        raise IAError("La respuesta no trae JSON.")
    try:
        obj, _ = json.JSONDecoder().raw_decode(texto[ini:])
    except json.JSONDecodeError as e:
        raise IAError(f"JSON inválido: {e}")
    if not isinstance(obj, dict):
        raise IAError("La respuesta no es un objeto JSON.")
    return obj


def limpiar_publicacion(ep: dict, cfg: dict) -> dict:
    """Deja descripcion (texto sin hashtags) y hashtags (con #, sin espacios ni repetidos, máx. 10) en orden.

    Si la IA no los trajo o vienen vacíos, se quitan: la descripción de calendario usa entonces los de la serie.
    """
    desc = re.sub(r"\s+", " ", re.sub(r"(?<!\w)#\w+", "", str(ep.get("descripcion") or ""))).strip()
    crudos = ep.get("hashtags") or []
    if isinstance(crudos, str):
        crudos = crudos.split()
    tags: list[str] = []
    for t in crudos:
        t = "#" + re.sub(r"[^\w]", "", str(t).strip().lstrip("#"))
        if len(t) > 1 and t.lower() not in [x.lower() for x in tags]:
            tags.append(t)
    for k, v in (("descripcion", desc), ("hashtags", tags[:10])):
        if v:
            ep[k] = v
        else:
            ep.pop(k, None)
    return ep


def proponer_publicacion(ep: dict, cfg: dict, *, modelo: str | None = None, esfuerzo: str | None = None,
                         ejecutor=None) -> tuple[str, list[str]]:
    """Pide solo la descripción y los hashtags de un episodio ya hecho. Devuelve (descripcion, hashtags)."""
    run = ejecutor or (lambda p: ejecutar(p, cfg, modelo, esfuerzo))
    serie = cfg["serie"]
    prompt = "\n\n".join([
        f"Eres community manager de la serie de reels «{serie['nombre']}» (materia: {serie['materia']}).",
        "Escribe el texto de publicación de este episodio.\n" + REGLAS.split("- Publicación:")[1].split("- Rotar")[0].strip(),
        "Episodio:\n" + json.dumps({k: ep.get(k) for k in ("theme", "gancho_tipo", "hook_word", "words")}, ensure_ascii=False),
        "Hashtags habituales de la serie (puedes incluir los que encajen): " + " ".join(serie["hashtags"]),
        "Responde solo con un objeto JSON, sin bloques de código: " + json.dumps(EJEMPLO_PUBLICACION, ensure_ascii=False),
    ])
    r = limpiar_publicacion(extraer_json(run(prompt)), cfg)
    if not r.get("descripcion"):
        raise IAError("La IA no devolvió una descripción.")
    return r["descripcion"], r.get("hashtags", [])


def validar(ep: dict, cfg: dict) -> list[str]:
    """Problemas que impiden usar la propuesta (formato, palabras repetidas, layout)."""
    from renderer import check
    try:
        normalizar(ep)
    except EpisodioError as e:
        return [str(e)]
    r = check(ep, cfg)
    return r.errores + ["Layout: " + m for m in r.layout] + ganchos.revisar(ep)[0]


def proponer(tema: str, cfg: dict, *, modelo: str | None = None, esfuerzo: str | None = None, ejecutor=None,
             parcial: dict | None = None, reintentos: int = 1, **kw) -> tuple[dict, list[str]]:
    """Devuelve (episodio, problemas). Reintenta una vez pasando el error a la IA.

    `ejecutor(prompt) -> str` permite simular la IA en las pruebas.
    """
    run = ejecutor or (lambda p: ejecutar(p, cfg, modelo, esfuerzo))
    error, ep, problemas = "", {}, []
    for _ in range(reintentos + 1):
        try:
            ep = extraer_json(run(construir_prompt(tema, cfg, parcial=parcial, error=error, **kw)))
        except IAError as e:
            if not ejecutor and ("claude falló" in str(e) or "No encuentro" in str(e) or "tardó" in str(e)):
                raise
            error, problemas = str(e), [str(e)]
            continue
        if parcial:   # lo que ya tenía el episodio manda sobre la IA
            ep = {**ep, **{k: v for k, v in parcial.items() if v not in ("", None, [], {})}}
        if kw.get("numero"):
            ep["number"] = str(kw["numero"])
        limpiar_publicacion(ep, cfg)
        problemas = validar(ep, cfg)
        if not problemas:
            return ep, []
        error = "; ".join(problemas)
    return ep, problemas


def guardar_episodio(ep: dict) -> str:
    os.makedirs(EPISODIOS_DIR, exist_ok=True)
    ruta = os.path.join(EPISODIOS_DIR, f"{estado.prefijo()}ep{str(ep['number']).zfill(2)}.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(ep, f, ensure_ascii=False, indent=2)
    return ruta
