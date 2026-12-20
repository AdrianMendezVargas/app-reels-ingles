"""
PRUEBA v2 de render_reel.py: gancho tipo quiz, sin escena de promesa, pantalla llena.
Campos extra del JSON: quiz {question, options[3], answer 0-2}, hook_emoji, y sit/emoji por palabra.
Siempre requiere --out (no toca estado.json).

Un episodio = un JSON en _build\\episodes\\epNN.json. No se edita código por episodio.

Uso (desde _build):
  python -I render_reel.py episodes\\ep13.json              valida, genera audio y renderiza
  python -I render_reel.py episodes\\ep13.json --check      solo layout y solapamientos (sin audio)
  python -I render_reel.py episodes\\ep13.json --engine kokoro
  python -I render_reel.py episodes\\ep13.json --out X.mp4  render de prueba (no toca estado.json)

Salidas:
  Video:  <carpeta padre de _build>\\<out_name>
  Estado: _build\\estado.json (se actualiza solo al renderizar el video final)

Reglas que aplica solo:
- Texto se parte en líneas (800 px; palabra grande 860 px). Tarjetas miden su contenido.
- Límites: x 110..970, y <= 1280. Solapamientos entre textos se reportan como error.
- Valida contra estado.json: palabras repetidas o descartadas, tema/gancho/CTA iguales al anterior.
- Caché de audio por huella del texto: si cambia cualquier texto o motor, se regenera.
- Voz por defecto: edge-tts. Kokoro solo con --engine kokoro (si el usuario lo pide).
"""
import json, os, sys, wave, shutil, hashlib, asyncio, argparse, subprocess as sp
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

# =====================================================================
# ARGUMENTOS Y EPISODIO
# =====================================================================
ap = argparse.ArgumentParser()
ap.add_argument("config")
ap.add_argument("--check", action="store_true")
ap.add_argument("--engine", choices=["edge", "kokoro"], default="edge")
ap.add_argument("--out")
ap.add_argument("--sin-validar", action="store_true", help="omite validación de estado (solo pruebas)")
ap.add_argument("--musica", action="store_true", help="música de fondo sintética")
ARGS = ap.parse_args()
if not (ARGS.out or ARGS.check):
    ap.error("la prueba v2 requiere --out")

BUILD = os.path.dirname(os.path.abspath(__file__))   # carpeta _build (donde está este script)
VIDEOS = os.path.dirname(BUILD)                      # carpeta padre: aquí se guardan los MP4
ESTADO = os.path.join(BUILD, "estado.json")

with open(ARGS.config, encoding="utf-8") as f:
    EP = json.load(f)
EP["hook_pieces"] = [tuple(p) for p in EP["hook_pieces"]]
ENGINE = ARGS.engine
OUT = ARGS.out or os.path.join(VIDEOS, EP["out_name"])
N_WORDS = len(EP["words"])

# =====================================================================
# MOTOR DE VOZ, CONSTANTES, RUTAS
# =====================================================================
EDGE_VOICE = {"en": "en-US-ChristopherNeural", "es": "es-MX-JorgeNeural"}
EDGE_RATE = {"en": "+0%", "es": "+10%"}
KOKORO_VOICE = {"en": "am_fenrir", "es": "em_alex"}
KOKORO_SPEED = 0.9

FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS, SR = 1080, 1920, 30, 24000
AUDIO_DIR = os.path.join(BUILD, f"audio_ep{EP['number']}_v2_{ENGINE}")
MIX = os.path.join(BUILD, "_tmp_mix.wav")

BG = (31, 41, 55)
YEL = (255, 221, 0)
WHITE = (255, 255, 255)
GREEN = (22, 163, 74)
SCENE_BG = [(255, 107, 53), (91, 63, 211), (0, 128, 115), (200, 40, 90)]
LETTERS = "ABC"
INK = (31, 41, 55)
ACC = (255, 107, 53)
MUTED = (107, 114, 128)
CARD = (255, 255, 255)
FB = "C:/Windows/Fonts/arialbd.ttf"

X_MIN, X_MAX = 110, 970
Y_MAX = 1280
BODY_W = 800
HEAD_W = 860
GAP, TAIL = 0.10, 0.25

# =====================================================================
# VALIDACIÓN CONTRA EL ESTADO DE LA SERIE
# =====================================================================
def validar():
    errores, avisos = [], []
    if not 3 <= N_WORDS <= 4:
        errores.append(f"formato corto: 3 o 4 palabras, hay {N_WORDS}")
    if not os.path.exists(ESTADO):
        return errores, avisos
    with open(ESTADO, encoding="utf-8") as f:
        est = json.load(f)
    otros = [e for e in est["episodios"] if e["numero"] != str(EP["number"])]
    usadas = {p for e in otros for p in e["palabras"]}
    for w in EP["words"]:
        if w["word"] in usadas:
            errores.append(f"palabra ya usada en otro episodio: '{w['word']}'")
        if w["word"] in est.get("descartadas", []):
            errores.append(f"palabra descartada: '{w['word']}'")
    if otros:
        prev = max(otros, key=lambda e: int(e["numero"]))
        if EP.get("theme") == prev.get("tema"):
            avisos.append(f"mismo tema que el episodio {prev['numero']}: {prev['tema']}")
        if EP.get("gancho_tipo") and EP.get("gancho_tipo") == prev.get("gancho_tipo"):
            avisos.append(f"mismo gancho que el episodio {prev['numero']}: {prev['gancho_tipo']}")
        if EP.get("cta_mode") and EP.get("cta_mode") == prev.get("cta_mode"):
            avisos.append(f"mismo modo de CTA que el episodio {prev['numero']}: {prev['cta_mode']}")
    return errores, avisos

def guardar_estado():
    est = {"descartadas": [], "episodios": []}
    if os.path.exists(ESTADO):
        with open(ESTADO, encoding="utf-8") as f:
            est = json.load(f)
    entrada = {
        "numero": str(EP["number"]), "tema": EP.get("theme"),
        "palabras": [w["word"] for w in EP["words"]],
        "gancho_tipo": EP.get("gancho_tipo"), "cta_mode": EP.get("cta_mode"),
        "archivo": EP["out_name"],
    }
    est["episodios"] = [e for e in est["episodios"] if e["numero"] != entrada["numero"]] + [entrada]
    est["episodios"].sort(key=lambda e: int(e["numero"]))
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, indent=2)

# =====================================================================
# ESCENAS
# =====================================================================
WORDS = EP["words"]
QUIZ = EP["quiz"]
SCENES = [dict(kind="hook", min=2.6, pieces=EP["hook_pieces"] + [("pause", "1.5")])]  # 1,5 s para elegir
for i, w in enumerate(WORDS):
    SCENES.append(dict(kind="word", idx=i, min=4.5,
                       pieces=[("en", w["word"]), ("es", f"Significa {w['trad']}."), ("en", w["ex"])]))
CTA_MODE = EP.get("cta_mode", "fill")   # fill | write | error | correct
if CTA_MODE not in ("fill", "write", "error", "correct"):
    raise SystemExit(f"cta_mode desconocido: {CTA_MODE}")
SEC = EP.get("cta_secondary")           # opcional: {"type": "save|follow|like", "text": "...", "voice": "..."}
if SEC and SEC.get("type") not in ("save", "follow", "like"):
    raise SystemExit("cta_secondary.type debe ser save, follow o like")
_voz = [("es", EP["cta_instruction_es"])]
if CTA_MODE == "fill":
    # La voz lee la oración SIN la palabra del hueco: la respuesta solo aparece en pantalla.
    _pre, _sep, _post = EP["cta_screen_sentence"].partition("___")
    if not _sep:
        raise SystemExit("cta_screen_sentence debe tener ___ en el lugar del hueco")
    if _pre.strip():
        _voz.append(("en", _pre.strip()))
    _voz.append(("pause", "2.5"))  # pausa para pensar la respuesta
    if _post.strip():
        _voz.append(("en", _post.strip()))
elif CTA_MODE == "error":
    # oración en inglés CON un error; la voz la lee y deja una pausa para encontrarlo
    _voz.append(("en", EP["cta_screen_sentence"]))
    _voz.append(("pause", "2.5"))
_sec_idx = None
if SEC and SEC.get("voice"):
    _voz.append(("es", SEC["voice"]))
    _sec_idx = len(_voz) - 1
SCENES.append(dict(kind="cta", min=5.0, pieces=_voz, sec_idx=_sec_idx))

# =====================================================================
# DIBUJO
# =====================================================================
_FONTS = {}
def font(path, size):
    k = (path, size)
    if k not in _FONTS:
        _FONTS[k] = ImageFont.truetype(path, size)
    return _FONTS[k]

TOTAL = None  # se calcula con el audio; el chequeo de layout no lo necesita

LAYOUT_ISSUES = []
CURRENT = {"label": ""}
CAJAS = []  # (x0, y0, x1, y1, texto) de cada línea de texto de la escena

def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        test = (cur + " " + w).strip()
        if d.textlength(test, font=f) <= maxw:
            cur = test
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines

def wrapped(d, lines, f, maxw):
    out = []
    for line in lines:
        if line:
            out += wrap(d, line, f, maxw)
    return out

def block_height(lines, f, gap=1.15):
    return len(lines) * int(f.size * gap)

def check_box(what, x0, x1, y0, y1):
    if x0 < X_MIN or x1 > X_MAX or y1 > Y_MAX:
        LAYOUT_ISSUES.append(f"[{CURRENT['label']}] {what}: x {x0:.0f}-{x1:.0f}, y {y0:.0f}-{y1:.0f}")

def block(d, lines, f, y, color, gap=1.15, maxw=BODY_W, dx=0):
    """Dibuja líneas centradas, partiéndolas si no caben. Devuelve el y inferior."""
    lines = wrapped(d, lines, f, maxw)
    lh = int(f.size * gap)
    for i, line in enumerate(lines):
        w = d.textlength(line, font=f)
        x = (W - w) / 2 + dx
        y0 = y + i * lh
        d.text((x, y0), line, font=f, fill=color)
        check_box(f"texto '{line[:28]}'", x, x + w, y0, y0 + f.size)
        CAJAS.append((x, y0, x + w, y0 + f.size, line))
    return y + len(lines) * lh

def card(d, x0, y0, x1, y1):
    check_box("tarjeta", x0, x1, y0, y1)
    d.rounded_rectangle((x0, y0, x1, y1), radius=36, fill=CARD)

def fit_word(d, text, start=170, maxw=HEAD_W):
    size = start
    while d.textlength(text, font=font(FB, size)) > maxw and size > 60:
        size -= 6
    return font(FB, size)

POP_S = 0.4  # duración de la entrada de la palabra grande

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
    """Desplazamiento vertical (px hacia abajo) de un elemento que entra desde abajo. 0 una vez entrado."""
    return (1 - back(prog(t, t0, dur))) * px

def gt(s, t):
    """Tiempo global del video."""
    return s.get("start", 0.0) + t

def bg_color(s):
    return SCENE_BG[s["idx"] % len(SCENE_BG)] if s["kind"] == "word" else BG

def draw_bg(d, s, t):
    """Fondo intenso por escena con círculos en movimiento."""
    T = gt(s, t)
    base = bg_color(s)
    soft = tuple(int(c + (255 - c) * 0.08) for c in base)
    for k, (cx, cy, r, v) in enumerate([(180, 520, 330, 1.1), (930, 1050, 400, 0.8), (540, 1560, 360, 1.0)]):
        x = cx + 110 * np.sin(T * v + k * 2.1)
        y = cy + 140 * np.cos(T * v * 0.8 + k)
        d.ellipse((x - r, y - r, x + r, y + r), fill=soft)

def draw_progress(d, s, t):
    if not TOTAL:
        return
    x0, x1, y0 = X_MIN, X_MAX, 78
    d.rounded_rectangle((x0, y0, x1, y0 + 14), radius=7, fill=(90, 90, 100))
    w = (x1 - x0) * min(gt(s, t) / TOTAL, 1.0)
    if w > 14:
        d.rounded_rectangle((x0, y0, x0 + w, y0 + 14), radius=7, fill=YEL)

def draw_wipe(d, s, t):
    if s is SCENES[0] or t >= 0.22:
        return
    e = ease_out(prog(t, 0, 0.22))
    d.rectangle((0, int(H * e), W, H), fill=WHITE)

def emoji(d, ch, cy, size, t):
    """Emoji grande a color; "late" cada 1,2 s para que siempre haya movimiento."""
    beat = 1 + 0.18 * np.sin(np.pi * prog(t % 1.2, 0, 0.3)) if t < 90 else 1
    f = font("C:/Windows/Fonts/seguiemj.ttf", max(1, int(size * pop(t) * beat)))
    tilt = 14 * np.sin(t * 5) if t < 90 else 0
    d.text((W / 2 + tilt, cy), ch, font=f, anchor="mm", embedded_color=True)

def karaoke(d, lines, f, y, frac, base=INK, dim=MUTED, gap=1.15):
    """Dibuja líneas centradas y resalta la palabra que se está diciendo (frac = avance de la voz 0..1).
    Las que faltan salen en gris, las dichas en tinta, la actual en naranja. frac>=1 => todo en tinta."""
    words = [w for ln in lines for w in ln.split()]
    total = sum(len(w) + 1 for w in words)
    cur, acc = len(words), 0
    if frac < 1:
        for i, w in enumerate(words):
            acc += len(w) + 1
            if acc / total > frac:
                cur = i
                break
    lh = int(f.size * gap)
    sp = d.textlength(" ", font=f)
    k = 0
    for li, line in enumerate(lines):
        lw = d.textlength(line, font=f)
        x = (W - lw) / 2
        y0 = y + li * lh
        check_box(f"texto '{line[:28]}'", x, x + lw, y0, y0 + f.size)
        CAJAS.append((x, y0, x + lw, y0 + f.size, line))
        for w in line.split():
            col = base if k < cur else (ACC if k == cur else dim)
            d.text((x, y0), w, font=f, fill=col)
            x += d.textlength(w, font=f) + sp
            k += 1
    return y + len(lines) * lh

def solapamientos(m=2):
    out = []
    for i, a in enumerate(CAJAS):
        for b in CAJAS[i + 1:]:
            if a[0] < b[2] - m and b[0] < a[2] - m and a[1] < b[3] - m and b[1] < a[3] - m:
                out.append(f"'{a[4][:24]}' se encima de '{b[4][:24]}'")
    return out

def header(d):
    block(d, [f"INGLÉS EN 30 SEGUNDOS · #{EP['number']}"], font(FB, 46), 150, WHITE)

def draw_hook(d, s, t):
    header(d)
    ps = s["piece_starts"]
    block(d, [QUIZ["question"]], font(FB, 62), 225, WHITE, gap=1.15)
    emoji(d, EP["hook_emoji"], 505, 190, t)
    f_big = fit_word(d, EP["hook_word"], 180)
    f_pop = font(FB, int(f_big.size * pop(t)))
    shake = 16 * np.sin(t * 70) * (1 - prog(t, 0, 0.5)) if t < 90 else 0
    block(d, [EP["hook_word"]], f_pop, 620 + (f_big.size - f_pop.size) / 2, YEL, maxw=HEAD_W, dx=shake)
    # las 3 opciones están desde el primer cuadro: el espectador juega de inmediato
    for k, opt in enumerate(QUIZ["options"]):
        y = 865 + k * 140
        dx = (1 - ease_out(prog(t, 0.08 * k, 0.25))) * 60
        card(d, 140, y, 940, y + 118)
        d.ellipse((165 + dx, y + 19, 245 + dx, y + 99), fill=ACC)
        d.text((205 + dx, y + 59), LETTERS[k], font=font(FB, 52), fill=WHITE, anchor="mm")
        size = 50
        while d.textlength(opt, font=font(FB, size)) > 650 and size > 40:
            size -= 2
        d.text((270 + dx, y + 59), opt, font=font(FB, size), fill=INK, anchor="lm")
    # cuenta regresiva durante la pausa
    t_p = ps[-1]
    if 0 < t_p <= t < t_p + 1.5:
        n = 3 - int((t - t_p) / 0.5)
        d.ellipse((790, 420, 930, 560), fill=YEL)
        d.text((860, 490), str(n), font=font(FB, 90), fill=INK, anchor="mm")

def draw_word(d, s, t):
    i = s["idx"]
    w = WORDS[i]
    ps = s["piece_starts"]
    du = s["piece_durs"]
    header(d)
    block(d, [w["sit"]], font(FB, 56), 230 + slide(t, 0.0, -30), WHITE)
    emoji(d, w["emoji"], 465, 165, t)
    f_big = fit_word(d, w["word"], 180)
    f_word = font(FB, int(f_big.size * pop(t)))
    side = 1 if i % 2 == 0 else -1
    dx = side * 220 * (1 - ease_out(prog(t, 0, 0.3)))
    block(d, [w["word"]], f_word, 565 + (f_big.size - f_word.size) / 2, YEL, gap=1.0, maxw=HEAD_W, dx=dx)
    if t >= ps[1]:
        block(d, [w["pron"]], font(FB, 72), 768 + slide(t, ps[1], 40), WHITE)
    y = 870
    f_m = font(FB, 56)
    txt = w["trad"]
    if i == 0:  # revela la respuesta del quiz
        txt = f"¡Era la {LETTERS[QUIZ['answer']]}! {txt}"
    ml = wrapped(d, [txt], f_m, 760)
    m_h = 44 + 66 * len(ml)
    t_m = ps[1] + 0.5
    if t >= t_m:
        dy = slide(t, t_m, 70)
        check_box("tarjeta", 140, 940, y, y + m_h)
        d.rounded_rectangle((140, y + dy, 940, y + m_h + dy), radius=36, fill=GREEN if i == 0 else WHITE)
        block(d, ml, f_m, y + 24 + dy, WHITE if i == 0 else INK, gap=1.18)
    y += m_h + 22
    if t >= ps[2]:
        dy = slide(t, ps[2], 70)
        lines = wrapped(d, [w["ex"]], font(FB, 56), 720)
        card(d, 140, y + dy, 940, y + 44 + 66 * len(lines) + dy)
        frac = (t - ps[2]) / max(du[2], 0.3)
        karaoke(d, lines, font(FB, 56), y + 24 + dy, frac, gap=1.18)

def draw_cta(d, s, t):
    header(d)
    ps = s["piece_starts"]
    d0, d1 = slide(t, 0.0, 60), slide(t, 0.25, 80)
    if CTA_MODE in ("write", "correct"):
        dflt = {"write": ("Escribe una oración", "con una de estas palabras", "una sola oración"),
                "correct": ("Corrige la oración fijada", "está en el primer comentario", "escríbela bien en inglés")}[CTA_MODE]
        title = EP.get("cta_title", dflt[0])
        y = block(d, [title], font(FB, 84), 470 + d0, WHITE) - d0
        lines_a = wrapped(d, [EP.get("cta_line_a", dflt[1])], font(FB, 60), BODY_W)
        lines_b = wrapped(d, [EP.get("cta_line_b", dflt[2])], font(FB, 50), BODY_W)
        c0 = y + 40
        c_h = 40 + block_height(lines_a, font(FB, 60)) + 30 + block_height(lines_b, font(FB, 50)) + 30
        card(d, 110, c0 + d1, 970, c0 + c_h + d1)
        yy = block(d, lines_a, font(FB, 60), c0 + 40 + d1, INK) - d1
        block(d, lines_b, font(FB, 50), yy + 30 + d1, MUTED)
        y_after = c0 + c_h
    else:
        title = EP.get("cta_title", "Termina mi frase" if CTA_MODE == "fill" else "¿Qué error hay aquí?")
        y = block(d, [title], font(FB, 84), 470 + d0, WHITE) - d0
        sent = wrapped(d, [EP["cta_screen_sentence"]], font(FB, 60), BODY_W)
        hint = wrapped(d, [EP["cta_screen_hint"]], font(FB, 44), BODY_W)
        c0 = y + 40
        c_h = 60 + block_height(sent, font(FB, 60)) + 110 + block_height(hint, font(FB, 44)) + 40
        card(d, 110, c0 + d1, 970, c0 + c_h + d1)
        yy = block(d, sent, font(FB, 60), c0 + 60 + d1, INK) - d1
        blank_y = yy + 40
        check_box("hueco", 270, 810, blank_y, blank_y + 6)
        # la barra es un temporizador: se vacía durante la pausa de la voz (tiempo para pensar la respuesta)
        wbar = 540
        pi = next((i for i, (lg, _) in enumerate(s["pieces"]) if lg == "pause"), None)
        if pi is not None:
            pdur = float(s["pieces"][pi][1])
            if ps[pi] <= t < ps[pi] + pdur:
                wbar = 540 * (1 - prog(t, ps[pi], pdur))
        d.rectangle((270, blank_y + d1, 270 + max(wbar, 0), blank_y + 6 + d1), fill=ACC)
        block(d, hint, font(FB, 44), blank_y + 60 + d1, MUTED)
        y_after = c0 + c_h
    t_f = 0.9
    y_end = y_after
    if t >= t_f:
        dz = slide(t, t_f, 60)
        y = block(d, [EP["cta_footer"]], font(FB, 40), y_after + 50 + dz, YEL, maxw=880) - dz
        y_end = block(d, [EP["cta_reward"]], font(FB, 44), y + 30 + dz, WHITE) - dz
    # CTA secundario (guardar / seguir / like): aparece cuando la voz lo dice
    if SEC:
        t_s = ps[s["sec_idx"]] if s.get("sec_idx") is not None else 2.0
        if t >= t_s:
            draw_secondary(d, 262, t, t_s)  # arriba, bajo el encabezado: abajo no hay espacio

def draw_icon(d, kind, x, y, col):
    """Icono de 40x40 px con esquina superior izquierda (x, y)."""
    if kind == "save":
        d.polygon([(x + 4, y), (x + 36, y), (x + 36, y + 40), (x + 20, y + 28), (x + 4, y + 40)], fill=col)
    elif kind == "like":
        d.ellipse((x, y + 2, x + 21, y + 23), fill=col)
        d.ellipse((x + 19, y + 2, x + 40, y + 23), fill=col)
        d.polygon([(x + 1, y + 16), (x + 39, y + 16), (x + 20, y + 40)], fill=col)
    else:  # follow: "+"
        d.rectangle((x + 16, y, x + 24, y + 40), fill=col)
        d.rectangle((x, y + 16, x + 40, y + 24), fill=col)

def draw_secondary(d, y, t, t0, fit=False):
    """Pastilla naranja con icono y texto corto. fit=True: solo si cabe sobre y<=1280. Devuelve True si se dibujó."""
    f = font(FB, 44)
    txt = SEC["text"]
    tw = d.textlength(txt, font=f)
    w, h = tw + 40 + 28 + 60, 96
    if fit and y + h > Y_MAX:
        return False
    y = y + slide(t, t0, 50)
    pad = 5 * np.sin((t - t0) * 6) if t < 99 else 0   # late suave
    x0 = (W - w) / 2
    check_box("pastilla", x0, x0 + w, y, y + h)
    d.rounded_rectangle((x0 - pad, y - pad, x0 + w + pad, y + h + pad), radius=48, fill=ACC)
    draw_icon(d, SEC["type"], x0 + 30, y + 28, CARD)
    tx = x0 + 30 + 40 + 28
    d.text((tx, y + 24), txt, font=f, fill=CARD)
    CAJAS.append((tx, y + 24, tx + tw, y + 24 + f.size, txt))
    return True

DRAW = {"hook": draw_hook, "word": draw_word, "cta": draw_cta}

def draw_scene(s, t):
    CAJAS.clear()
    img = Image.new("RGB", (W, H), bg_color(s))
    d = ImageDraw.Draw(img)
    draw_bg(d, s, t)
    DRAW[s["kind"]](d, s, t)
    draw_progress(d, s, t)
    draw_wipe(d, s, t)
    return img

def scene_label(s):
    return s["kind"] if s["kind"] != "word" else f"palabra {s['idx'] + 1}"

# =====================================================================
# 1) LAYOUT Y SOLAPAMIENTOS (sin audio)
# =====================================================================
def layout_check():
    LAYOUT_ISSUES.clear()
    for s in SCENES:
        s["piece_starts"] = [0.0] * len(s["pieces"])
        s["piece_durs"] = [1.0] * len(s["pieces"])
        CURRENT["label"] = scene_label(s)
        draw_scene(s, 99.0)
        for msg in solapamientos():
            LAYOUT_ISSUES.append(f"[{CURRENT['label']}] {msg}")
    return list(dict.fromkeys(LAYOUT_ISSUES))

errores, avisos = ([], []) if ARGS.sin_validar else validar()
for m in avisos:
    print("AVISO:", m)
if errores:
    print("ESTADO NO VÁLIDO. No se renderiza:")
    for m in errores:
        print("  -", m)
    sys.exit(1)

issues = layout_check()
if issues:
    print("LAYOUT NO VÁLIDO. No se renderiza hasta corregirlo:")
    for m in issues:
        print("  -", m)
    sys.exit(1)
print("layout OK (sin solapamientos, dentro de x 110-970, y <= 1280)")
if ARGS.check:
    sys.exit(0)

# =====================================================================
# 2) AUDIO (caché por huella del texto)
# =====================================================================
os.makedirs(AUDIO_DIR, exist_ok=True)

def _fingerprint():
    payload = json.dumps([p for s in SCENES for p in s["pieces"]], ensure_ascii=False) + ENGINE + json.dumps(EDGE_RATE)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

FP_FILE = os.path.join(AUDIO_DIR, "_fingerprint.txt")
if not (os.path.exists(FP_FILE) and open(FP_FILE).read() == _fingerprint()):
    for f in os.listdir(AUDIO_DIR):
        os.remove(os.path.join(AUDIO_DIR, f))
    with open(FP_FILE, "w") as f:
        f.write(_fingerprint())

def _to_sr(x, sr_in):
    if sr_in == SR:
        return x
    n_out = int(round(len(x) * SR / sr_in))
    return np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x).astype(np.float32)

def trim(x):
    idx = np.where(np.abs(x) > 0.02)[0]
    pad = int(0.03 * SR)
    return x[max(0, idx[0] - pad): idx[-1] + pad] if len(idx) else x

def _synth(text, lang, path_wav):
    if ENGINE == "edge":
        import edge_tts
        mp3 = path_wav + ".mp3"
        async def _go():
            await edge_tts.Communicate(text, EDGE_VOICE[lang], rate=EDGE_RATE[lang]).save(mp3)
        asyncio.run(_go())
        sp.run([FF, "-y", "-loglevel", "error", "-i", mp3, "-ac", "1", "-ar", "24000",
                "-sample_fmt", "s16", path_wav], check=True)
        os.remove(mp3)
        return {"engine": "edge-tts", "voice": EDGE_VOICE[lang], "rate": EDGE_RATE[lang]}
    from gradio_client import Client
    kc = Client("http://127.0.0.1:7860/")
    res = kc.predict(voice_name=KOKORO_VOICE[lang], text=text, format="wav",
                     speed=KOKORO_SPEED, api_name="/generate_tts_with_logs")
    shutil.copy(res[0], path_wav)
    return {"engine": "kokoro", "voice": KOKORO_VOICE[lang], "speed": KOKORO_SPEED}

def tts(text, lang, path_wav, meta_path):
    meta = _synth(text, lang, path_wav)
    meta.update({"text": text, "lang": lang})
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with wave.open(path_wav) as wf:
        sr_in, ch, sw = wf.getframerate(), wf.getnchannels(), wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())
    assert sw == 2, f"expected 16-bit wav, got {sw*8}-bit"
    x = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return trim(_to_sr(x, sr_in))

clips, n = {}, 0
for s in SCENES:
    for lang, text in s["pieces"]:
        key = (lang, text)
        if key in clips:
            continue
        if lang == "pause":  # silencio de la duración indicada
            clips[key] = np.zeros(int(float(text) * SR), dtype=np.float32)
            continue
        base = os.path.join(AUDIO_DIR, f"{n:02d}_{lang}")
        wav_p, meta_p = base + ".wav", base + ".json"
        if os.path.exists(wav_p) and os.path.exists(meta_p):
            with wave.open(wav_p) as wf:
                x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            clips[key] = trim(x)
        else:
            clips[key] = tts(text, lang, wav_p, meta_p)
        n += 1

# Línea de tiempo
BPM = 107
BEAT = 60 / BPM
t0 = 0.0
for s in SCENES:
    s["start"] = t0
    off, s["piece_starts"], s["piece_durs"] = 0.0, [], []
    for lang, text in s["pieces"]:
        s["piece_starts"].append(off)
        s["piece_durs"].append(len(clips[(lang, text)]) / SR)
        off += len(clips[(lang, text)]) / SR + GAP
    s["dur"] = max(s["min"], off - GAP + TAIL)
    if ARGS.musica:
        s["dur"] = np.ceil(s["dur"] / BEAT - 1e-6) * BEAT
    t0 += s["dur"]
TOTAL = t0
hook_voz = SCENES[0]["dur"] - TAIL
if hook_voz > 3.0:
    print(f"AVISO: el gancho dura {hook_voz:.2f} s de voz (máximo 3 s)")

# Mezcla + silbido de transición
audio = np.zeros(int((TOTAL + 1) * SR), dtype=np.float32)
rng = np.random.default_rng(7)
for s in SCENES:
    for (lang, text), ps in zip(s["pieces"], s["piece_starts"]):
        c = clips[(lang, text)]
        i = int((s["start"] + ps) * SR)
        audio[i:i + len(c)] += c
    m = int(0.32 * SR)
    noise = np.convolve(rng.standard_normal(m).astype(np.float32), np.ones(10, dtype=np.float32) / 10, mode="same")
    env = np.sin(np.linspace(0, np.pi, m)) ** 2
    i = int(s["start"] * SR)
    audio[i:i + m] += 0.12 * noise * env / (np.abs(noise).max() + 1e-6)

# Efectos nuevos (sintéticos, suaves, sin derechos): golpe en el gancho, "ding" al revelar y ticks del temporizador
def _add(at, x):
    i = int(at * SR)
    if i < len(audio):
        audio[i:i + len(x)] += x[:len(audio) - i]

def _tone(freq, dur, gain, decay=14.0):
    tt = np.arange(int(dur * SR)) / SR
    return (gain * np.sin(2 * np.pi * freq * tt) * np.exp(-decay * tt)).astype(np.float32)

hook = SCENES[0]
tt = np.arange(int(0.4 * SR)) / SR
_add(0.0, (0.30 * np.sin(2 * np.pi * (140 * np.exp(-6 * tt) + 40) * tt) * np.exp(-9 * tt)).astype(np.float32))  # golpe grave
for s in SCENES:
    if s["kind"] == "word":
        _add(s["start"] + s["piece_starts"][1] + 0.5, _tone(1320, 0.25, 0.10))   # ding: traducción
        _add(s["start"] + s["piece_starts"][2], _tone(880, 0.18, 0.07, 20.0))    # tick: ejemplo
    if s["kind"] in ("cta", "hook"):
        for k, (lg, tx) in enumerate(s["pieces"]):
            if lg == "pause":
                pd = float(tx)
                for j in range(int(pd)):
                    _add(s["start"] + s["piece_starts"][k] + j, _tone(660, 0.12, 0.08, 25.0))  # tick por segundo
                _add(s["start"] + s["piece_starts"][k] + pd - 0.05, _tone(1320, 0.25, 0.09))     # fin del tiempo
# Música de fondo sintética (sin derechos): bombo, hi-hat, bajo y acordes a 107 BPM
def musica():
    mus = np.zeros_like(audio)
    r = np.random.default_rng(11)
    def put(at, x):
        i = int(at * SR)
        if i < len(mus):
            mus[i:i + len(x)] += x[:len(mus) - i]
    def nota(f, dur, gain, decay):
        tt = np.arange(int(dur * SR)) / SR
        x = np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)
        return (gain * x * np.exp(-decay * tt) * np.minimum(tt / 0.005, 1)).astype(np.float32)
    tk = np.arange(int(0.18 * SR)) / SR
    kick = (0.9 * np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-30 * tk)) / SR) * np.exp(-18 * tk)).astype(np.float32)
    nh = int(0.05 * SR)
    hat = (0.18 * np.diff(r.standard_normal(nh + 1)) * np.exp(-90 * np.arange(nh) / SR)).astype(np.float32)
    acordes = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]  # Am F C G
    for b in range(int(TOTAL / BEAT) + 1):
        at, ch = b * BEAT, acordes[(b // 4) % 4]
        put(at, kick)
        put(at + BEAT / 2, hat)
        put(at, nota(ch[0] / 2, BEAT * 0.45, 0.45, 5))
        put(at + BEAT / 2, nota(ch[0] / 2, BEAT * 0.4, 0.30, 7))
        for f in ch:
            put(at + BEAT / 2, nota(f, BEAT * 0.5, 0.12, 9))
        put(at + BEAT * 0.75, nota(ch[b % 3] * 2, BEAT * 0.3, 0.14, 12))
    return mus

if ARGS.musica:
    voz = np.concatenate([c[np.abs(c) > 0.02] for c in clips.values()])
    voz_rms = np.sqrt(np.mean(voz ** 2))
    mus = musica()
    mus *= voz_rms * 10 ** (-18 / 20) / np.sqrt(np.mean(mus ** 2))  # 18 dB bajo la voz
    env = np.ones_like(mus)
    for s in SCENES:  # baja 5 dB más mientras suena inglés
        for (lang, text), ps in zip(s["pieces"], s["piece_starts"]):
            if lang == "en":
                i = int((s["start"] + ps) * SR)
                env[i:i + len(clips[(lang, text)])] = 10 ** (-5 / 20)
    k = int(0.15 * SR)
    env = np.convolve(np.pad(env, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:-k]
    env *= np.clip((TOTAL - np.arange(len(env)) / SR) / 0.6, 0, 1)  # salida suave
    audio += (mus * env).astype(np.float32)
    # subida de tensión en la cuenta regresiva y acorde al revelar la respuesta
    tt = np.arange(int(1.5 * SR)) / SR
    _add(SCENES[0]["piece_starts"][-1], (0.05 * np.sin(2 * np.pi * (300 * tt + 200 * tt ** 2)) * (tt / 1.5) ** 2).astype(np.float32))
    w1 = SCENES[1]
    for f in (523.25, 659.25, 783.99):
        _add(w1["start"] + w1["piece_starts"][1] + 0.5, _tone(f, 0.7, 0.07, 5.0))
    print(f"música: {20 * np.log10(np.sqrt(np.mean((mus * env) ** 2)) / voz_rms):.1f} dB respecto a la voz")
print(f"pico de la mezcla antes de recortar: {np.abs(audio).max():.2f}")
audio = np.clip(audio, -1, 1)
with wave.open(MIX, "wb") as wf:
    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes((audio * 32767).astype(np.int16).tobytes())

# =====================================================================
# 3) CODIFICACIÓN
# =====================================================================
def frame_for(T):
    s = next((sc for sc in SCENES if sc["start"] <= T < sc["start"] + sc["dur"]), SCENES[-1])
    return draw_scene(s, T - s["start"]).tobytes()

n_frames = int(round(TOTAL * FPS))
cmd = [FF, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
       "-i", MIX, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
       "-c:a", "aac", "-b:a", "160k", "-t", f"{TOTAL:.3f}", "-movflags", "+faststart", OUT]
p = sp.Popen(cmd, stdin=sp.PIPE, stderr=sp.PIPE)
for f in range(n_frames):
    p.stdin.write(frame_for(f / FPS))
p.stdin.close()
err = p.stderr.read().decode(errors="ignore")
rc = p.wait()
if os.path.exists(MIX):
    os.remove(MIX)

print("escenas:", " | ".join(f"{s['kind'] if s['kind'] != 'word' else 'palabra' + str(s['idx'] + 1)} {s['start']:.2f}+{s['dur']:.2f}" for s in SCENES))
print(f"TOTAL {TOTAL:.2f}s  ->  {OUT}")
if rc != 0:
    print("ERROR ffmpeg:", err[-2000:])
    sys.exit(rc)
if not ARGS.out:
    guardar_estado()
    print("estado.json actualizado")
