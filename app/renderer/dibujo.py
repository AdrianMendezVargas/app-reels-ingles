"""Dibujo de cada fotograma (PIL) y chequeo de layout.

Port fiel de render_reel_v2.py: mismas posiciones, tamaños y animaciones. Los colores,
la fuente, la zona segura y el encabezado salen de la configuración (Estilo).
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from .base import (BODY_W, HEAD_W, H, LETTERS, W, back, ease_out, font, pop, prog, slide)
from .escenas import etiqueta, texto_revelacion


class Lienzo:
    def __init__(self, ep: dict, scenes: list[dict], st):
        self.ep = ep
        self.scenes = scenes
        self.st = st
        self.quiz = ep.get("quiz")
        self.words = ep["words"]
        self.sec = ep.get("cta_secondary")
        self.total = None            # se fija con el audio; sin él no hay barra de progreso
        self.issues: list[str] = []
        self.label = ""
        self.cajas: list = []        # (x0, y0, x1, y1, texto) de cada línea de texto de la escena
        self.fb = st.fuente

    # ------------------------------------------------------------------ utilidades
    def wrap(self, d, text, f, maxw):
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

    def wrapped(self, d, lines, f, maxw):
        out = []
        for line in lines:
            if line:
                out += self.wrap(d, line, f, maxw)
        return out

    @staticmethod
    def block_height(lines, f, gap=1.15):
        return len(lines) * int(f.size * gap)

    def check_box(self, what, x0, x1, y0, y1):
        st = self.st
        if x0 < st.x_min or x1 > st.x_max or y1 > st.y_max:
            self.issues.append(f"[{self.label}] {what}: x {x0:.0f}-{x1:.0f}, y {y0:.0f}-{y1:.0f}")

    def block(self, d, lines, f, y, color, gap=1.15, maxw=BODY_W, dx=0):
        """Dibuja líneas centradas, partiéndolas si no caben. Devuelve el y inferior."""
        lines = self.wrapped(d, lines, f, maxw)
        lh = int(f.size * gap)
        for i, line in enumerate(lines):
            w = d.textlength(line, font=f)
            x = (W - w) / 2 + dx
            y0 = y + i * lh
            d.text((x, y0), line, font=f, fill=color)
            self.check_box(f"texto '{line[:28]}'", x, x + w, y0, y0 + f.size)
            self.cajas.append((x, y0, x + w, y0 + f.size, line))
        return y + len(lines) * lh

    def card(self, d, x0, y0, x1, y1):
        self.check_box("tarjeta", x0, x1, y0, y1)
        d.rounded_rectangle((x0, y0, x1, y1), radius=36, fill=self.st.tarjeta)

    def fit_word(self, d, text, start=170, maxw=HEAD_W):
        size = start
        while d.textlength(text, font=font(self.fb, size)) > maxw and size > 60:
            size -= 6
        return font(self.fb, size)

    @staticmethod
    def gt(s, t):
        return s.get("start", 0.0) + t

    def bg_color(self, s):
        cs = self.st.colores_escena
        return cs[s["idx"] % len(cs)] if s["kind"] in ("word", "word_l") else self.st.fondo

    def draw_bg(self, d, s, t):
        """Fondo intenso por escena con círculos en movimiento."""
        T = self.gt(s, t)
        base = self.bg_color(s)
        soft = tuple(int(c + (255 - c) * 0.08) for c in base)
        for k, (cx, cy, r, v) in enumerate([(180, 520, 330, 1.1), (930, 1050, 400, 0.8), (540, 1560, 360, 1.0)]):
            x = cx + 110 * np.sin(T * v + k * 2.1)
            y = cy + 140 * np.cos(T * v * 0.8 + k)
            d.ellipse((x - r, y - r, x + r, y + r), fill=soft)

    def draw_progress(self, d, s, t):
        if not self.total:
            return
        x0, x1, y0 = self.st.x_min, self.st.x_max, 78
        d.rounded_rectangle((x0, y0, x1, y0 + 14), radius=7, fill=(90, 90, 100))
        w = (x1 - x0) * min(self.gt(s, t) / self.total, 1.0)
        if w > 14:
            d.rounded_rectangle((x0, y0, x0 + w, y0 + 14), radius=7, fill=self.st.amarillo)

    def draw_wipe(self, d, s, t):
        """Transición de entrada. Formato largo: s["wipe"] rota 0 cortina, 1 lateral, 2 círculo (nunca igual dos veces seguidas)."""
        if s is self.scenes[0] or t >= 0.22:
            return
        e = ease_out(prog(t, 0, 0.22))
        tipo = s.get("wipe", 0)
        if tipo == 1:
            d.rectangle((0, 0, int(W * (1 - e)), H), fill=self.st.acento)
        elif tipo == 2:
            r = (1 - e) * 1250
            if r > 1:   # anillo blanco que se cierra hacia el centro
                d.ellipse((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), outline=self.st.blanco, width=int(r))
        else:
            d.rectangle((0, int(H * e), W, H), fill=self.st.blanco)

    def emoji(self, d, ch, cy, size, t):
        """Emoji grande a color; "late" cada 1,2 s para que siempre haya movimiento."""
        beat = 1 + 0.18 * np.sin(np.pi * prog(t % 1.2, 0, 0.3)) if t < 90 else 1
        f = font(self.st.fuente_emoji, max(1, int(size * pop(t) * beat)))
        tilt = 14 * np.sin(t * 5) if t < 90 else 0
        d.text((W / 2 + tilt, cy), ch, font=f, anchor="mm", embedded_color=True)

    def karaoke(self, d, lines, f, y, frac, gap=1.15):
        """Resalta la palabra que se está diciendo (frac = avance de la voz 0..1)."""
        base, dim = self.st.texto, self.st.gris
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
            self.check_box(f"texto '{line[:28]}'", x, x + lw, y0, y0 + f.size)
            self.cajas.append((x, y0, x + lw, y0 + f.size, line))
            for w in line.split():
                col = base if k < cur else (self.st.acento if k == cur else dim)
                d.text((x, y0), w, font=f, fill=col)
                x += d.textlength(w, font=f) + sp
                k += 1
        return y + len(lines) * lh

    def solapamientos(self, m=2):
        out = []
        for i, a in enumerate(self.cajas):
            for b in self.cajas[i + 1:]:
                if a[0] < b[2] - m and b[0] < a[2] - m and a[1] < b[3] - m and b[1] < a[3] - m:
                    out.append(f"'{a[4][:24]}' se encima de '{b[4][:24]}'")
        return out

    def header(self, d):
        self.block(d, [self.st.encabezado.format(numero=self.ep["number"])], font(self.fb, 46), 150, self.st.blanco)

    # ------------------------------------------------------------------ escenas
    def draw_hook(self, d, s, t):
        """Gancho: la parte común (encabezado, título, palabra grande, cuenta) y el cuerpo de cada plantilla."""
        st, fb, ep = self.st, self.fb, self.ep
        self.header(d)
        ps = s["piece_starts"]
        plantilla = ep.get("plantilla", "quiz")
        self.block(d, [ep.get("hook_title") or self.quiz["question"]], font(fb, 62), 225, st.blanco, gap=1.15)
        if plantilla == "emojis":
            self.emoji_fila(d, ep["emojis"]["icons"], 505, t)
        else:
            self.emoji(d, ep["hook_emoji"], 505, 190, t)
        f_big = self.fit_word(d, ep["hook_word"], 180)
        f_pop = font(fb, int(f_big.size * pop(t)))
        shake = 16 * np.sin(t * 70) * (1 - prog(t, 0, 0.5)) if t < 90 else 0
        self.block(d, [ep["hook_word"]], f_pop, 620 + (f_big.size - f_pop.size) / 2, st.amarillo, maxw=HEAD_W, dx=shake)
        t_p = ps[-1]
        pausa = float(s["pieces"][-1][1])
        self.en_cuenta = 0 < t_p <= t < t_p + pausa
        self.pos_cuenta = (860, 490)   # al lado del emoji; la fila de emojis la mueve abajo
        {"quiz": self.cuerpo_quiz, "error_comun": self.cuerpo_error,
         "verdadero_falso": self.cuerpo_vf, "emojis": self.cuerpo_emojis}[plantilla](d, t)
        # cuenta regresiva durante la pausa
        if self.en_cuenta:
            n = 3 - int((t - t_p) / (pausa / 3))
            cx, cy = self.pos_cuenta
            d.ellipse((cx - 70, cy - 70, cx + 70, cy + 70), fill=st.amarillo)
            d.text((cx, cy), str(n), font=font(fb, 90), fill=st.texto, anchor="mm")

    def emoji_fila(self, d, icons, cy, t):
        """Varios emojis en fila (plantilla emojis): entran uno tras otro y laten."""
        n = len(icons)
        size = {2: 190, 3: 170, 4: 140}[n]
        gap = 230 if n < 4 else 200
        for k, ch in enumerate(icons):
            tk = t - 0.12 * k
            beat = 1 + 0.12 * np.sin(np.pi * prog((t + 0.3 * k) % 1.2, 0, 0.3)) if t < 90 else 1
            f = font(self.st.fuente_emoji, max(1, int(size * pop(max(tk, 0)) * beat)))
            x = W / 2 + (k - (n - 1) / 2) * gap
            d.text((x, cy), ch, font=f, anchor="mm", embedded_color=True)

    def icono(self, d, tipo, cx, cy, r, col):
        """✔ o ✖ dibujados con líneas (la fuente no trae esos símbolos)."""
        w = max(4, r // 3)
        if tipo == "ok":
            d.line([(cx - r, cy), (cx - r * 0.3, cy + r * 0.7), (cx + r, cy - r * 0.7)], fill=col, width=w, joint="curve")
        else:
            d.line([(cx - r * 0.8, cy - r * 0.8), (cx + r * 0.8, cy + r * 0.8)], fill=col, width=w)
            d.line([(cx - r * 0.8, cy + r * 0.8), (cx + r * 0.8, cy - r * 0.8)], fill=col, width=w)

    def cuerpo_error(self, d, t):
        """Lo que dices (con ✖) y un hueco para la forma de un nativo."""
        st, fb, e = self.st, self.fb, self.ep["error"]
        dx = (1 - ease_out(prog(t, 0.08, 0.25))) * 60
        f = font(fb, 54)
        lineas = self.wrapped(d, [e["wrong"]], f, 640)
        h = 44 + 66 * len(lineas)
        self.card(d, 140, 865, 940, 865 + h)
        d.ellipse((165 + dx, 865 + h / 2 - 40, 245 + dx, 865 + h / 2 + 40), fill=(200, 40, 60))
        self.icono(d, "x", 205 + dx, 865 + h / 2, 22, st.blanco)
        y = 865 + 24
        for ln in lineas:
            d.text((275 + dx, y), ln, font=f, fill=st.texto)
            self.cajas.append((275 + dx, y, 275 + dx + d.textlength(ln, font=f), y + f.size, ln))
            self.check_box(f"texto '{ln[:28]}'", 275 + dx, 275 + dx + d.textlength(ln, font=f), y, y + f.size)
            y += 66
        y2 = 865 + h + 40
        dx2 = (1 - ease_out(prog(t, 0.16, 0.25))) * 60
        self.card(d, 140, y2, 940, y2 + 118)
        d.ellipse((165 + dx2, y2 + 19, 245 + dx2, y2 + 99), fill=st.verde)
        self.icono(d, "ok", 205 + dx2, y2 + 59, 24, st.blanco)
        d.text((275 + dx2, y2 + 59), "Un nativo dice: ______", font=font(fb, 46), fill=st.gris, anchor="lm")

    def cuerpo_vf(self, d, t):
        """Afirmación y dos botones: VERDADERO / FALSO."""
        st, fb, v = self.st, self.fb, self.ep["vf"]
        lineas = self.wrapped(d, [v["statement"]], font(fb, 52), 720)
        h = 44 + 62 * len(lineas)
        dx = (1 - ease_out(prog(t, 0.08, 0.25))) * 60
        self.card(d, 140, 865, 940, 865 + h)
        yy = 865 + 24
        for ln in lineas:
            f = font(fb, 52)
            w = d.textlength(ln, font=f)
            self.check_box(f"texto '{ln[:28]}'", (W - w) / 2, (W + w) / 2, yy, yy + f.size)
            d.text((W / 2, yy), ln, font=f, fill=st.texto, anchor="ma")
            self.cajas.append(((W - w) / 2, yy, (W + w) / 2, yy + f.size, ln))
            yy += 62
        y = 865 + h + 30
        for k, (txt, col, tipo) in enumerate((("VERDADERO", st.verde, "ok"), ("FALSO", (200, 40, 60), "x"))):
            x0 = 140 + k * 410 + (1 - ease_out(prog(t, 0.16 + 0.08 * k, 0.25))) * (60 if k else -60)
            self.check_box("botón", x0, x0 + 390, y, y + 130)
            d.rounded_rectangle((x0, y, x0 + 390, y + 130), radius=36, fill=col)
            self.icono(d, tipo, x0 + 55, y + 65, 20, st.blanco)
            d.text((x0 + 90, y + 65), txt, font=font(fb, 40 if k == 0 else 48), fill=st.blanco, anchor="lm")

    def cuerpo_emojis(self, d, t):
        """Pista con letras y recuadro para pensar la respuesta."""
        st, fb, e = self.st, self.fb, self.ep["emojis"]
        pista = e.get("pista") or "¿Qué palabra en inglés es?"
        lineas = self.wrapped(d, [pista], font(fb, 50), 700)
        h = 44 + 62 * len(lineas)
        dx = (1 - ease_out(prog(t, 0.1, 0.25))) * 60
        self.card(d, 140, 900, 940, 900 + h)
        self.block(d, lineas, font(fb, 50), 924 + dx * 0, st.texto, gap=1.24)
        if self.en_cuenta:   # la cuenta ocupa el sitio del texto: a un lado taparía los emojis
            self.pos_cuenta = (540, 900 + h + 100)
        else:
            self.block(d, ["Piensa la palabra en inglés"], font(fb, 44), 900 + h + 40, st.blanco)

    def cuerpo_quiz(self, d, t):
        st, fb, quiz = self.st, self.fb, self.quiz
        # las 3 opciones están desde el primer cuadro: el espectador juega de inmediato
        for k, opt in enumerate(quiz["options"]):
            y = 865 + k * 140
            dx = (1 - ease_out(prog(t, 0.08 * k, 0.25))) * 60
            self.card(d, 140, y, 940, y + 118)
            d.ellipse((165 + dx, y + 19, 245 + dx, y + 99), fill=st.acento)
            d.text((205 + dx, y + 59), LETTERS[k], font=font(fb, 52), fill=st.blanco, anchor="mm")
            size = 50
            while d.textlength(opt, font=font(fb, size)) > 650 and size > 40:
                size -= 2
            if d.textlength(opt, font=font(fb, size)) > 650:
                self.check_box(f"opción '{opt[:28]}' no cabe", 270 + 0, 270 + 9999, y, y + 118)
            d.text((270 + dx, y + 59), opt, font=font(fb, size), fill=st.texto, anchor="lm")

    def draw_word(self, d, s, t):
        st, fb = self.st, self.fb
        i = s["idx"]
        w = self.words[i]
        ps = s["piece_starts"]
        du = s["piece_durs"]
        self.header(d)
        self.block(d, [w["sit"]], font(fb, 56), 230 + slide(t, 0.0, -30), st.blanco)
        self.emoji(d, w["emoji"], 465, 165, t)
        f_big = self.fit_word(d, w["word"], 180)
        f_word = font(fb, int(f_big.size * pop(t)))
        side = 1 if i % 2 == 0 else -1
        dx = side * 220 * (1 - ease_out(prog(t, 0, 0.3)))
        self.block(d, [w["word"]], f_word, 565 + (f_big.size - f_word.size) / 2, st.amarillo, gap=1.0, maxw=HEAD_W, dx=dx)
        if t >= ps[1]:
            self.block(d, [w["pron"]], font(fb, 72), 768 + slide(t, ps[1], 40), st.blanco)
        y = 870
        f_m = font(fb, 56)
        txt = w["trad"]
        if i == 0:  # revela la respuesta del quiz
            txt = texto_revelacion(self.ep) + txt
        ml = self.wrapped(d, [txt], f_m, 760)
        m_h = 44 + 66 * len(ml)
        t_m = ps[1] + 0.5
        if t >= t_m:
            dy = slide(t, t_m, 70)
            self.check_box("tarjeta", 140, 940, y, y + m_h)
            d.rounded_rectangle((140, y + dy, 940, y + m_h + dy), radius=36, fill=st.verde if i == 0 else st.tarjeta)
            self.block(d, ml, f_m, y + 24 + dy, st.blanco if i == 0 else st.texto, gap=1.18)
        y += m_h + 22
        if t >= ps[2]:
            dy = slide(t, ps[2], 70)
            lines = self.wrapped(d, [w["ex"]], font(fb, 56), 720)
            self.card(d, 140, y + dy, 940, y + 44 + 66 * len(lines) + dy)
            frac = (t - ps[2]) / max(du[2], 0.3)
            self.karaoke(d, lines, font(fb, 56), y + 24 + dy, frac, gap=1.18)

    def draw_cta(self, d, s, t):
        st, fb, ep = self.st, self.fb, self.ep
        mode = ep["cta_mode"]
        self.header(d)
        ps = s["piece_starts"]
        d0, d1 = slide(t, 0.0, 60), slide(t, 0.25, 80)
        if mode in ("write", "correct"):
            dflt = {"write": ("Escribe una oración", "con una de estas palabras", "una sola oración"),
                    "correct": ("Corrige la oración fijada", "está en el primer comentario", "escríbela bien en inglés")}[mode]
            title = ep.get("cta_title") or dflt[0]
            y = self.block(d, [title], font(fb, 84), 470 + d0, st.blanco) - d0
            lines_a = self.wrapped(d, [ep.get("cta_line_a") or dflt[1]], font(fb, 60), BODY_W)
            lines_b = self.wrapped(d, [ep.get("cta_line_b") or dflt[2]], font(fb, 50), BODY_W)
            c0 = y + 40
            c_h = 40 + self.block_height(lines_a, font(fb, 60)) + 30 + self.block_height(lines_b, font(fb, 50)) + 30
            self.card(d, 110, c0 + d1, 970, c0 + c_h + d1)
            yy = self.block(d, lines_a, font(fb, 60), c0 + 40 + d1, st.texto) - d1
            self.block(d, lines_b, font(fb, 50), yy + 30 + d1, st.gris)
            y_after = c0 + c_h
        else:
            title = ep.get("cta_title") or ("Termina mi frase" if mode == "fill" else "¿Qué error hay aquí?")
            y = self.block(d, [title], font(fb, 84), 470 + d0, st.blanco) - d0
            sent = self.wrapped(d, [ep["cta_screen_sentence"]], font(fb, 60), BODY_W)
            hint = self.wrapped(d, [ep["cta_screen_hint"]], font(fb, 44), BODY_W)
            c0 = y + 40
            c_h = 60 + self.block_height(sent, font(fb, 60)) + 110 + self.block_height(hint, font(fb, 44)) + 40
            self.card(d, 110, c0 + d1, 970, c0 + c_h + d1)
            yy = self.block(d, sent, font(fb, 60), c0 + 60 + d1, st.texto) - d1
            blank_y = yy + 40
            self.check_box("hueco", 270, 810, blank_y, blank_y + 6)
            # la barra es un temporizador: se vacía durante la pausa de la voz
            wbar = 540
            pi = next((i for i, (lg, _) in enumerate(s["pieces"]) if lg == "pause"), None)
            if pi is not None:
                pdur = float(s["pieces"][pi][1])
                if ps[pi] <= t < ps[pi] + pdur:
                    wbar = 540 * (1 - prog(t, ps[pi], pdur))
            d.rectangle((270, blank_y + d1, 270 + max(wbar, 0), blank_y + 6 + d1), fill=st.acento)
            self.block(d, hint, font(fb, 44), blank_y + 60 + d1, st.gris)
            y_after = c0 + c_h
        t_f = 0.9
        if t >= t_f:
            dz = slide(t, t_f, 60)
            y = self.block(d, [ep["cta_footer"]], font(fb, 40), y_after + 50 + dz, st.amarillo, maxw=880) - dz
            self.block(d, [ep["cta_reward"]], font(fb, 44), y + 30 + dz, st.blanco)
        # CTA secundario (guardar / seguir / like): aparece cuando la voz lo dice
        if self.sec:
            t_s = ps[s["sec_idx"]] if s.get("sec_idx") is not None else 2.0
            if t >= t_s:
                self.draw_secondary(d, 262, t, t_s)  # arriba, bajo el encabezado

    def draw_icon(self, d, kind, x, y, col):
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

    def draw_secondary(self, d, y, t, t0, fit=False):
        """Pastilla naranja con icono y texto corto."""
        st = self.st
        f = font(self.fb, 44)
        txt = self.sec["text"]
        tw = d.textlength(txt, font=f)
        # Un texto largo reduce la letra (hasta 30) para que la pastilla quepa en la zona segura.
        while tw + 40 + 28 + 60 > st.x_max - st.x_min and f.size > 30:
            f = font(self.fb, f.size - 2)
            tw = d.textlength(txt, font=f)
        w, h = tw + 40 + 28 + 60, 96
        if fit and y + h > st.y_max:
            return False
        y = y + slide(t, t0, 50)
        pad = 5 * np.sin((t - t0) * 6) if t < 99 else 0   # late suave
        x0 = (W - w) / 2
        self.check_box("pastilla", x0, x0 + w, y, y + h)
        d.rounded_rectangle((x0 - pad, y - pad, x0 + w + pad, y + h + pad), radius=48, fill=st.acento)
        self.draw_icon(d, self.sec["type"], x0 + 30, y + 28, st.tarjeta)
        tx = x0 + 30 + 40 + 28
        d.text((tx, y + 24), txt, font=f, fill=st.tarjeta)
        self.cajas.append((tx, y + 24, tx + tw, y + 24 + f.size, txt))
        return True

    # ------------------------------------------------------------------ formato largo
    def draw_promesa(self, d, s, t):
        st, fb, ep = self.st, self.fb, self.ep
        self.header(d)
        titulo = ep.get("promise_title") or f"{len(self.words)} palabras"
        f_big = self.fit_word(d, titulo, 170)
        f_pop = font(fb, int(f_big.size * pop(t)))
        self.block(d, [titulo], f_pop, 560 + (f_big.size - f_pop.size) / 2, st.amarillo, maxw=HEAD_W)
        sub = self.wrapped(d, [ep.get("promise_sub") or "y un reto al final"], font(fb, 60), BODY_W)
        h = 44 + 70 * len(sub)
        dy = slide(t, 0.25, 70)
        self.card(d, 140, 800 + dy, 940, 800 + h + dy)
        self.block(d, sub, font(fb, 60), 824 + dy, st.texto, gap=1.17)

    def _cuenta(self, d, s, t, idx):
        """Círculo con cuenta regresiva durante la pieza de pausa `idx`."""
        ps = s["piece_starts"]
        pausa = float(s["pieces"][idx][1])
        if 0 < ps[idx] <= t < ps[idx] + pausa:
            n = 3 - int((t - ps[idx]) / (pausa / 3))
            d.ellipse((790, 420, 930, 560), fill=self.st.amarillo)
            d.text((860, 490), str(max(n, 1)), font=font(self.fb, 90), fill=self.st.texto, anchor="mm")
            return True
        return False

    def draw_word_largo(self, d, s, t):
        """Palabra sin traducción, «¿LA SABES?» con cuenta, y luego pronunciación, traducción y ejemplo."""
        st, fb = self.st, self.fb
        i = s["idx"]
        w = self.words[i]
        ps, du = s["piece_starts"], s["piece_durs"]
        self.header(d)
        self.block(d, [w["sit"]], font(fb, 56), 230 + slide(t, 0.0, -30), st.blanco)
        self.emoji(d, w["emoji"], 465, 165, t)
        f_big = self.fit_word(d, w["word"], 180)
        f_word = font(fb, int(f_big.size * pop(t)))
        side = 1 if i % 2 == 0 else -1
        dx = side * 220 * (1 - ease_out(prog(t, 0, 0.3)))
        self.block(d, [w["word"]], f_word, 565 + (f_big.size - f_word.size) / 2, st.amarillo, gap=1.0, maxw=HEAD_W, dx=dx)
        t_rev = ps[s["reveal_idx"]]
        if t < t_rev:
            if ps[1] <= t:
                self.block(d, ["¿LA SABES?"], font(fb, 72), 768 + slide(t, ps[1], 40), st.blanco)
            self._cuenta(d, s, t, 1)
            return
        self.block(d, [w["pron"]], font(fb, 72), 768 + slide(t, t_rev, 40), st.blanco)
        y = 870
        f_m = font(fb, 56)
        txt = w["trad"]
        if i == 0:
            txt = texto_revelacion(self.ep) + txt
        ml = self.wrapped(d, [txt], f_m, 760)
        m_h = 44 + 66 * len(ml)
        dy = slide(t, t_rev + 0.3, 70)
        self.check_box("tarjeta", 140, 940, y, y + m_h)
        d.rounded_rectangle((140, y + dy, 940, y + m_h + dy), radius=36, fill=st.verde if i == 0 else st.tarjeta)
        self.block(d, ml, f_m, y + 24 + dy, st.blanco if i == 0 else st.texto, gap=1.18)
        y += m_h + 22
        t_ex = ps[s["ex_idx"]]
        if t >= t_ex:
            dy = slide(t, t_ex, 70)
            lines = self.wrapped(d, [w["ex"]], font(fb, 56), 720)
            self.card(d, 140, y + dy, 940, y + 44 + 66 * len(lines) + dy)
            frac = (t - t_ex) / max(du[s["ex_idx"]], 0.3)
            self.karaoke(d, lines, font(fb, 56), y + 24 + dy, frac, gap=1.18)

    def draw_reto(self, d, s, t):
        """Mini-reto: oración con hueco, temporizador que se vacía y la respuesta al final."""
        st, fb, r = self.st, self.fb, self.ep["reto"]
        self.header(d)
        ps = s["piece_starts"]
        d0, d1 = slide(t, 0.0, 60), slide(t, 0.25, 80)
        y = self.block(d, [r.get("title") or "Mini-reto"], font(fb, 84), 470 + d0, st.blanco) - d0
        sent = self.wrapped(d, [r["sentence"]], font(fb, 60), BODY_W)
        c0 = y + 40
        c_h = 60 + self.block_height(sent, font(fb, 60)) + 110 + self.block_height(["x"], font(fb, 44)) + 40
        self.card(d, 110, c0 + d1, 970, c0 + c_h + d1)
        yy = self.block(d, sent, font(fb, 60), c0 + 60 + d1, st.texto) - d1
        blank_y = yy + 40
        wbar = 540
        pi = next(i for i, (lg, _) in enumerate(s["pieces"]) if lg == "pause")
        pdur = float(s["pieces"][pi][1])
        if ps[pi] <= t < ps[pi] + pdur:
            wbar = 540 * (1 - prog(t, ps[pi], pdur))
        d.rectangle((270, blank_y + d1, 270 + max(wbar, 0), blank_y + 6 + d1), fill=st.acento)
        if t >= ps[-1]:
            self.block(d, [r["answer"]], font(fb, 64), blank_y + 28 + d1, st.verde, gap=1.0)
        else:
            self.block(d, [r.get("hint") or "tienes unos segundos"], font(fb, 44), blank_y + 60 + d1, st.gris)

    def draw_resumen(self, d, s, t):
        """Lista de las palabras de hoy; cada una entra cuando la voz la dice."""
        st, fb = self.st, self.fb
        self.header(d)
        ps = s["piece_starts"]
        self.block(d, ["Hoy aprendiste"], font(fb, 76), 290 + slide(t, 0.0, 60), st.blanco)
        for k, w in enumerate(self.words):
            if t < ps[1 + k]:
                continue
            y = 420 + k * 138 + slide(t, ps[1 + k], 60)
            self.card(d, 140, y, 940, y + 118)
            self.block(d, [w["word"]], font(fb, 50), y + 8, st.texto, gap=1.0, maxw=720)
            if len(self.wrapped(d, [w["trad"]], font(fb, 36), 720)) > 1:
                self.issues.append(f"[{self.label}] la traducción de '{w['word']}' no cabe en una línea del resumen")
            self.block(d, [w["trad"]], font(fb, 36), y + 68, st.gris, gap=1.0, maxw=720)

    # ------------------------------------------------------------------ fotogramas
    def draw_scene(self, s, t) -> Image.Image:
        self.cajas.clear()
        img = Image.new("RGB", (W, H), self.bg_color(s))
        d = ImageDraw.Draw(img)
        self.draw_bg(d, s, t)
        {"hook": self.draw_hook, "word": self.draw_word, "cta": self.draw_cta, "promesa": self.draw_promesa,
         "word_l": self.draw_word_largo, "reto": self.draw_reto, "resumen": self.draw_resumen}[s["kind"]](d, s, t)
        self.draw_progress(d, s, t)
        self.draw_wipe(d, s, t)
        return img

    def frame_at(self, T) -> Image.Image:
        s = next((sc for sc in self.scenes if sc["start"] <= T < sc["start"] + sc["dur"]), self.scenes[-1])
        return self.draw_scene(s, T - s["start"])

    def layout_check(self, keep_frames=False):
        """Dibuja el estado final de cada escena (t grande) sin audio. Devuelve (problemas, fotogramas)."""
        self.issues.clear()
        frames = []
        for s in self.scenes:
            if "piece_starts" not in s:
                s["piece_starts"] = [0.0] * len(s["pieces"])
                s["piece_durs"] = [1.0] * len(s["pieces"])
            self.label = etiqueta(s)
            img = self.draw_scene(s, 99.0)
            if keep_frames:
                frames.append((self.label, img))
            for msg in self.solapamientos():
                self.issues.append(f"[{self.label}] {msg}")
        return list(dict.fromkeys(self.issues)), frames
