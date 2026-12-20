"""Configuración de la app de reels.

Los valores por defecto viven en DEFAULTS. Lo que el usuario cambia se guarda en
app/config.json (solo las claves presentes ahí reemplazan a las de DEFAULTS), así
una versión nueva de la app puede añadir opciones sin romper configs viejas.

Uso:
    from config import load_config, save_config
    cfg = load_config()
    cfg["calendario"]["videos_por_dia"] = 2
    save_config(cfg)
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
import tempfile

APP_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(APP_DIR)            # el proyecto (código); nada generado vive aquí


def _carpeta_contenido() -> str:
    """Dónde vive TODO lo generado (episodios, estado, audio, previews, carpetas por fecha y videos).

    Se elige con la variable de entorno REELS_CONTENIDO; si no existe, <repo>/contenido (que git ignora).
    Puede apuntar fuera del repo, p. ej. D:\\ReelsContenido.
    """
    return os.path.abspath(os.path.expanduser(os.environ.get("REELS_CONTENIDO") or os.path.join(REPO_DIR, "contenido")))


CONTENT_DIR = _carpeta_contenido()
ROOT_DIR = CONTENT_DIR                         # aquí van las carpetas por fecha
CONFIG_PATH = os.path.join(APP_DIR, "config.json")

# Idiomas que se pueden enseñar. En el renderizador la voz "en" es SIEMPRE el idioma que se enseña
# y "es" el idioma del público (el rótulo «en» es solo un nombre interno).
IDIOMAS: dict = {
    "en": {"nombre": "inglés", "edge": "en-US-ChristopherNeural", "kokoro": "am_fenrir"},
    "fr": {"nombre": "francés", "edge": "fr-FR-HenriNeural", "kokoro": "ff_siwis"},
    "pt": {"nombre": "portugués", "edge": "pt-BR-AntonioNeural", "kokoro": "pm_alex"},
    "it": {"nombre": "italiano", "edge": "it-IT-DiegoNeural", "kokoro": "im_nicola"},
    "de": {"nombre": "alemán", "edge": "de-DE-ConradNeural", "kokoro": "am_fenrir"},
    "ja": {"nombre": "japonés", "edge": "ja-JP-KeitaNeural", "kokoro": "jm_kumo"},
    "es": {"nombre": "español (para otras materias)", "edge": "es-MX-JorgeNeural", "kokoro": "em_alex"},
}


def aplicar_idioma(cfg: dict, codigo: str, materia: str | None = None) -> dict:
    """Copia de cfg preparada para enseñar `codigo`: voz, nombre de materia y encabezado. No guarda nada."""
    if codigo not in IDIOMAS:
        raise ConfigError(f"idioma desconocido: {codigo}")
    i = IDIOMAS[codigo]
    n = copy.deepcopy(cfg)
    n["serie"]["idioma_objetivo"] = codigo
    n["serie"]["materia"] = materia or i["nombre"]
    n["voz"]["voces"]["en"] = i["edge"]
    n["voz"]["kokoro"]["voces"]["en"] = i["kokoro"]
    return n


DEFAULTS: dict = {
    "serie": {
        "nombre": "Inglés en 30 segundos",
        "encabezado": "INGLÉS EN 30 SEGUNDOS · #{numero}",
        "hashtags": ["#aprendeingles", "#inglesfacil", "#english", "#ingles"],
        "materia": "inglés",
        "idioma_objetivo": "en",
        "idioma_base": "es",
        # Historial de palabras de esta serie. Vacío = estado.json de la carpeta de contenido (la serie de inglés).
        # Otra materia o idioma usa su propio archivo (relativo a esa carpeta), p. ej. "estado_frances.json".
        "estado": "",
    },
    "calendario": {
        # Cuántos reels se programan por día de publicación.
        "videos_por_dia": 3,
        # Primer día del calendario (AAAA-MM-DD). Vacío = mañana.
        "fecha_inicio": "",
        # Días de la semana en que se publica: 0 = lunes ... 6 = domingo.
        "dias_semana": [0, 1, 2, 3, 4, 5, 6],
        # Nombre de la carpeta de cada día, en formato strftime, dentro de la carpeta Videos.
        "formato_carpeta": "%Y-%m-%d",
        # Si ya hay carpetas por fecha, seguir después de la última en vez de usar fecha_inicio.
        "continuar_desde_existentes": True,
        # Completar el último día existente si tiene menos de videos_por_dia reels.
        "completar_ultimo_dia": True,
        # Orden de los episodios dentro del calendario: "numero" o "como_llegan".
        "orden_episodios": "numero",
    },
    "voz": {
        "motor": "edge",
        "voces": {"en": "en-US-ChristopherNeural", "es": "es-MX-JorgeNeural"},
        "velocidad": {"en": "+0%", "es": "+10%"},
        "kokoro": {"voces": {"en": "am_fenrir", "es": "em_alex"}, "velocidad": 0.9,
                   "url": "http://127.0.0.1:7860/"},
    },
    "musica": {
        "activa": True,
        # Multiplicador sobre el volumen del formato aprobado (1.0 = igual que v2, 0 = mudo).
        "volumen": 1.0,
        "bpm": 107,
    },
    "estilo": {
        "fondo": [31, 41, 55],
        "texto": [31, 41, 55],
        "acento": [255, 107, 53],
        "gris": [107, 114, 128],
        "tarjeta": [255, 255, 255],
        "amarillo": [255, 221, 0],
        "verde": [22, 163, 74],
        "blanco": [255, 255, 255],
        "colores_escena": [[255, 107, 53], [91, 63, 211], [0, 128, 115], [200, 40, 90]],
        "fuente": "C:/Windows/Fonts/arialbd.ttf",
        "zona_segura": {"x_min": 110, "x_max": 970, "y_max": 1280},
    },
    "duraciones": {
        # Valores del formato aprobado (render_reel_v2.py), en segundos.
        "gancho": 2.6,
        "pausa_quiz": 1.5,
        "palabra": 4.5,
        "cta": 5.0,
        "gap": 0.10,
        "cola": 0.25,
        "pausa_cta": 2.5,
        "promesa": 2.0,
        # Formato largo (65-90 s, ver Brief.md).
        "promesa_larga": 4.0,
        "palabra_larga": 8.0,
        "pausa_adivinar": 3.0,
        "pausa_reto": 4.0,
        "reto": 6.0,
        "resumen": 7.0,
        "total_objetivo": [27, 30],
        "largo_objetivo": [65, 90],
    },
    "ia": {
        "comando": "claude -p",
        # Nunca usar ANTHROPIC_API_KEY: se quita del entorno al llamar a Claude Code.
        "ignorar_api_key": True,
        # Modelo y esfuerzo por defecto de las propuestas (se eligen también en la app).
        "modelo": "sonnet",
        "esfuerzo": "medium",
        # Opciones de los selectores: se pueden agregar modelos sin tocar código.
        "modelos": ["opus", "sonnet", "haiku"],
        "esfuerzos": ["low", "medium", "high", "xhigh", "max"],
        # Cómo se pasan al comando. Si tu versión de claude usa otros nombres, cámbialos aquí.
        "arg_modelo": "--model {modelo}",
        "arg_esfuerzo": "--effort {esfuerzo}",
        "timeout_s": 300,
    },
}


class ConfigError(ValueError):
    pass


def _merge(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def validate(cfg: dict) -> dict:
    """Comprueba los valores que el calendario necesita. Devuelve cfg o lanza ConfigError."""
    cal = cfg["calendario"]
    n = cal["videos_por_dia"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ConfigError(f"calendario.videos_por_dia debe ser un entero >= 1 (vale {n!r})")
    if cal["fecha_inicio"]:
        try:
            _dt.date.fromisoformat(cal["fecha_inicio"])
        except ValueError:
            raise ConfigError(f"calendario.fecha_inicio debe ser AAAA-MM-DD (vale {cal['fecha_inicio']!r})")
    dias = cal["dias_semana"]
    if not dias or any(isinstance(d, bool) or not isinstance(d, int) or not 0 <= d <= 6 for d in dias):
        raise ConfigError("calendario.dias_semana debe ser una lista no vacía de números del 0 (lunes) al 6 (domingo)")
    if cal["orden_episodios"] not in ("numero", "como_llegan"):
        raise ConfigError("calendario.orden_episodios debe ser 'numero' o 'como_llegan'")
    v = cfg["musica"]["volumen"]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 2:
        raise ConfigError("musica.volumen debe estar entre 0 y 2")
    _validar_resto(cfg)
    return cfg


COLORES_ESTILO = ("fondo", "texto", "acento", "gris", "tarjeta", "amarillo", "verde", "blanco")
_RE_VELOCIDAD = re.compile(r"^[+-]\d{1,3}%$")


def _es_rgb(c) -> bool:
    return (isinstance(c, (list, tuple)) and len(c) == 3
            and all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 255 for x in c))


def _validar_resto(cfg: dict) -> None:
    e = cfg["estilo"]
    for k in COLORES_ESTILO:
        if not _es_rgb(e[k]):
            raise ConfigError(f"estilo.{k} debe ser [R, G, B] con números de 0 a 255 (vale {e[k]!r})")
    if not e["colores_escena"] or not all(_es_rgb(c) for c in e["colores_escena"]):
        raise ConfigError("estilo.colores_escena debe ser una lista no vacía de [R, G, B]")
    z = e["zona_segura"]
    if not (0 <= z["x_min"] < z["x_max"] <= 1080 and 0 < z["y_max"] <= 1920):
        raise ConfigError("estilo.zona_segura: x_min < x_max <= 1080 e y_max entre 1 y 1920")
    if cfg["voz"]["motor"] not in ("edge", "kokoro"):
        raise ConfigError("voz.motor debe ser 'edge' o 'kokoro'")
    for lang, v in cfg["voz"]["velocidad"].items():
        if not _RE_VELOCIDAD.match(str(v)):
            raise ConfigError(f"voz.velocidad.{lang} debe verse como '+10%' o '-5%' (vale {v!r})")
    d = cfg["duraciones"]
    for k in ("gancho", "pausa_quiz", "palabra", "cta", "gap", "cola", "pausa_cta", "promesa", "promesa_larga",
              "palabra_larga", "pausa_adivinar", "pausa_reto", "reto", "resumen"):
        if isinstance(d[k], bool) or not isinstance(d[k], (int, float)) or d[k] < 0:
            raise ConfigError(f"duraciones.{k} debe ser un número >= 0 (vale {d[k]!r})")
    if cfg["musica"]["bpm"] <= 0:
        raise ConfigError("musica.bpm debe ser mayor que 0")
    h = cfg["serie"]["hashtags"]
    if not all(isinstance(x, str) and x.startswith("#") and len(x) > 1 and " " not in x for x in h):
        raise ConfigError("serie.hashtags: cada uno debe empezar con # y no llevar espacios")
    try:
        cfg["serie"]["encabezado"].format(numero="01")
    except (KeyError, IndexError, ValueError):
        raise ConfigError("serie.encabezado solo admite {numero} (las demás llaves no se pueden usar)")


def rgb_a_hex(c) -> str:
    return "#%02x%02x%02x" % tuple(int(x) for x in c)


def hex_a_rgb(h: str) -> list:
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def load_config(path: str | None = None) -> dict:
    """DEFAULTS + lo guardado en config.json (si existe), validado."""
    path = path or CONFIG_PATH
    user = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
    return validate(_merge(DEFAULTS, user))


def save_config(cfg: dict, path: str | None = None) -> None:
    """Valida y guarda la config completa (escritura atómica)."""
    path = path or CONFIG_PATH
    validate(_merge(DEFAULTS, cfg))
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def reset_config(path: str | None = None) -> dict:
    save_config(copy.deepcopy(DEFAULTS), path)
    return load_config(path)
