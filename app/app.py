"""App de reels — fase 1: formulario, vista previa y render del quiz.

Abrir (desde la carpeta app):  streamlit run app.py
"""
from __future__ import annotations

import glob
import json
import os

import pandas as pd
import streamlit as st

import ajustes_ui
import calendario
import estilo_ui
import ia
import lote
import tiktok_ui
from config import load_config, save_config
from renderer import EpisodioError, carpeta_final, check, nombre_archivo, render
from renderer import estado
from renderer.base import EJEMPLOS_DIR, EPISODIOS_DIR, PREVIEW_DIR, ROOT_DIR

st.set_page_config(page_title="Reels", page_icon="🎬", layout="wide", initial_sidebar_state="expanded")

from plantillas import GANCHOS, PLANTILLAS, disponibles
CTA_MODOS = {"write": "write: escribir una oración", "fill": "fill: completar el hueco",
             "error": "error: encontrar el error", "correct": "correct: corregir la oración fijada"}
SEC_TIPOS = {"": "sin secundario", "save": "guardar", "follow": "seguir", "like": "like"}
COLS = ["word", "pron", "trad", "ex", "sit", "emoji"]
COL_NOMBRES = {"word": "palabra (inglés)", "pron": "pronunciación", "trad": "traducción",
               "ex": "ejemplo (inglés)", "sit": "situación (arriba)", "emoji": "emoji"}

cfg = load_config()
estado.configurar(cfg)


# ---------------------------------------------------------------------- episodios
def episodios_disponibles() -> dict[str, str]:
    """Episodios con formato quiz: los de la carpeta de contenido y los ejemplos del repo."""
    rutas = sorted(glob.glob(os.path.join(EPISODIOS_DIR, "*.json")))
    rutas += sorted(glob.glob(os.path.join(EJEMPLOS_DIR, "*.json")))
    return {os.path.relpath(p, ROOT_DIR): p for p in rutas}


def vacio() -> dict:
    return {
        "formato": "corto", "reto": {"sentence": "", "answer": ""}, "promise_title": "", "promise_sub": "",
        "plantilla": "quiz", "hook_title": "", "error": {"wrong": "", "right": ""},
        "vf": {"statement": "", "answer": False}, "emojis": {"icons": [], "pista": ""},
        "number": estado.siguiente_numero(carpetas=estado.CARPETAS_EPISODIOS), "theme": "", "gancho_tipo": GANCHOS[0],
        "hook_word": "", "hook_emoji": "🤔", "hook_pieces": [["es", "¿Qué significa"], ["en", ""]],
        "quiz": {"question": "", "options": ["", "", ""], "answer": 0},
        "words": [{c: "" for c in COLS} for _ in range(3)],
        "cta_mode": "write", "cta_instruction_es": "Escribe en los comentarios una oración con una de estas palabras:",
        "cta_screen_sentence": "", "cta_screen_hint": "", "cta_sentence_en": "",
        "cta_footer": "", "cta_reward": "", "cta_secondary": None,
        "descripcion": "", "hashtags": [],
    }


def a_formulario(ep: dict):
    """Pone un episodio en los campos del formulario."""
    ss = st.session_state
    base = vacio()
    base.update(ep)
    ep = base
    ss.f_number = str(ep["number"])
    ss.f_formato = ep.get("formato") if ep.get("formato") in ("corto", "largo") else "corto"
    ss.f_reto_sentence = (ep.get("reto") or {}).get("sentence", "")
    ss.f_reto_answer = (ep.get("reto") or {}).get("answer", "")
    ss.f_promise_title = ep.get("promise_title", "") or ""
    ss.f_promise_sub = ep.get("promise_sub", "") or ""
    ss.f_plantilla = ep.get("plantilla") if ep.get("plantilla") in PLANTILLAS else "quiz"
    ss.f_hook_title = ep.get("hook_title", "") if ss.f_plantilla != "quiz" else ""
    ss.f_err_wrong = (ep.get("error") or {}).get("wrong", "")
    ss.f_err_right = (ep.get("error") or {}).get("right", "")
    ss.f_vf_statement = (ep.get("vf") or {}).get("statement", "")
    ss.f_vf_answer = bool((ep.get("vf") or {}).get("answer", False))
    ss.f_emo_icons = " ".join((ep.get("emojis") or {}).get("icons", []))
    ss.f_emo_pista = (ep.get("emojis") or {}).get("pista", "")
    ss.f_theme = ep.get("theme", "")
    ss.f_gancho_tipo = ep.get("gancho_tipo") if ep.get("gancho_tipo") in GANCHOS else GANCHOS[0]
    ss.f_hook_word = ep.get("hook_word", "")
    ss.f_hook_emoji = ep.get("hook_emoji", "🤔")
    ss.f_hook_pieces = pd.DataFrame([{"idioma": l, "texto": t} for l, t in ep["hook_pieces"]])
    q = ep["quiz"]
    ss.f_question = q.get("question", "")
    for k in range(3):
        ss[f"f_opt{k}"] = (q.get("options", ["", "", ""]) + ["", "", ""])[k]
    ss.f_answer = int(q.get("answer", 0))
    ss.f_words = pd.DataFrame([{c: w.get(c, "") for c in COLS} for w in ep["words"]])
    ss.f_cta_mode = ep.get("cta_mode", "write")
    for k in ("cta_instruction_es", "cta_screen_sentence", "cta_screen_hint", "cta_footer", "cta_reward",
              "cta_title", "cta_line_a", "cta_line_b"):
        ss["f_" + k] = ep.get(k, "") or ""
    sec = ep.get("cta_secondary") or {}
    ss.f_sec_type = sec.get("type", "")
    ss.f_sec_text = sec.get("text", "")
    ss.f_sec_voice = sec.get("voice", "")
    ss.f_descripcion = ep.get("descripcion", "") or ""
    ss.f_hashtags = " ".join(ep.get("hashtags") or [])
    ss.editor_v = ss.get("editor_v", 0) + 1   # fuerza a los data_editor a tomar los datos nuevos


def desde_formulario() -> dict:
    ss = st.session_state
    pieces = [[str(r["idioma"]).strip(), str(r["texto"]).strip()]
              for _, r in ss.f_hook_pieces_val.iterrows() if str(r["texto"] or "").strip()]
    words = []
    for _, r in ss.f_words_val.iterrows():
        w = {c: ("" if pd.isna(r.get(c)) else str(r.get(c)).strip()) for c in COLS}
        if any(w.values()):
            words.append(w)
    ep = {
        "number": ss.f_number.strip().zfill(2), "theme": ss.f_theme.strip(),
        "gancho_tipo": ss.f_gancho_tipo, "hook_word": ss.f_hook_word.strip(),
        "hook_emoji": ss.f_hook_emoji.strip() or "🤔", "hook_pieces": pieces,
        "words": words, "cta_mode": ss.f_cta_mode,
        "cta_instruction_es": ss.f_cta_instruction_es.strip(),
        "cta_footer": ss.f_cta_footer.strip() or " · ".join(w["word"] for w in words),
        "cta_reward": ss.f_cta_reward.strip(),
        "cta_screen_sentence": ss.get("f_cta_screen_sentence", "").strip() if ss.f_cta_mode in ("fill", "error") else "",
        "cta_screen_hint": ss.get("f_cta_screen_hint", "").strip() if ss.f_cta_mode in ("fill", "error") else "",
        "cta_sentence_en": "",
    }
    ep["plantilla"] = ss.f_plantilla
    ep["formato"] = ss.f_formato
    if ss.f_formato == "largo":
        ep["reto"] = {"sentence": ss.f_reto_sentence.strip(), "answer": ss.f_reto_answer.strip()}
        for k in ("promise_title", "promise_sub"):
            if ss.get("f_" + k, "").strip():
                ep[k] = ss["f_" + k].strip()
    if ss.f_plantilla == "quiz":
        ep["quiz"] = {"question": ss.f_question.strip(), "options": [ss[f"f_opt{k}"].strip() for k in range(3)],
                      "answer": int(ss.f_answer)}
    else:
        if ss.f_hook_title.strip():
            ep["hook_title"] = ss.f_hook_title.strip()
        if ss.f_plantilla == "error_comun":
            ep["error"] = {"wrong": ss.f_err_wrong.strip(), "right": ss.f_err_right.strip()}
        elif ss.f_plantilla == "verdadero_falso":
            ep["vf"] = {"statement": ss.f_vf_statement.strip(), "answer": bool(ss.f_vf_answer)}
        else:
            ep["emojis"] = {"icons": ss.f_emo_icons.split(), "pista": ss.f_emo_pista.strip()}
    for k in ("cta_title", "cta_line_a", "cta_line_b"):
        if ss.get("f_" + k, "").strip():
            ep[k] = ss["f_" + k].strip()
    if ss.f_sec_type:
        sec = {"type": ss.f_sec_type, "text": ss.get("f_sec_text", "").strip()}
        if ss.get("f_sec_voice", "").strip():
            sec["voice"] = ss.f_sec_voice.strip()
        ep["cta_secondary"] = sec
    tags = ia.limpiar_publicacion({"hashtags": ss.get("f_hashtags", "")}, cfg).get("hashtags")
    if ss.get("f_descripcion", "").strip():
        ep["descripcion"] = ss.f_descripcion.strip()
    if tags:
        ep["hashtags"] = tags
    if words:
        ep["out_name"] = nombre_archivo(ep)
    return ep


if "f_number" not in st.session_state:
    a_formulario(vacio())

# ---------------------------------------------------------------------- barra lateral
with st.sidebar:
    st.markdown(f"### 🎬 {cfg['serie']['nombre']}")
    disp = episodios_disponibles()
    sel = st.selectbox("Abrir episodio", ["(nuevo)"] + list(disp))
    if st.button("Abrir" if sel != "(nuevo)" else "Empezar uno nuevo", width="stretch"):
        if sel == "(nuevo)":
            a_formulario(vacio())
        else:
            with open(disp[sel], encoding="utf-8") as f:
                a_formulario(json.load(f))
        st.session_state.pop("check", None)
        st.rerun()
    usados = estado.cargar()
    palabras_usadas = sorted({p for e in usados["episodios"] for p in e["palabras"]})
    m = st.columns(2)
    m[0].metric("Siguiente nº", estado.siguiente_numero(carpetas=estado.CARPETAS_EPISODIOS))
    m[1].metric("Palabras usadas", len(palabras_usadas))
    with st.expander("Ver palabras usadas"):
        st.write(", ".join(palabras_usadas) or "ninguna")

estilo_ui.aplicar(cfg["serie"]["nombre"])

def sugerir_publicacion():
    """Callback: pide a la IA descripción y hashtags del episodio actual y los pone en el formulario."""
    ss = st.session_state
    ss.pub_err = None
    ep_a = desde_formulario()
    if not ep_a.get("words"):
        ss.pub_err = "Primero llena las palabras del episodio."
        return
    try:
        modelo_p, esfuerzo_p = ss.get("ia_modelo"), ss.get("ia_esfuerzo")
        d, t = ia.proponer_publicacion(ep_a, cfg, modelo=modelo_p, esfuerzo=esfuerzo_p)
        ss.f_descripcion, ss.f_hashtags = d, " ".join(t)
    except ia.IAError as e:
        ss.pub_err = str(e)


resumen_slot = st.container()

tab_ia, tab_form, tab_prev, tab_render, tab_lote, tab_cal, tab_tt, tab_cfg = st.tabs(
    ["🪄 Proponer con IA", "📝 Episodio", "👁️ Revisar", "🎞️ Render", "📦 Lote", "📅 Calendario", "🎵 TikTok", "⚙️ Ajustes"])

# ---------------------------------------------------------------------- formulario
with tab_form:
    v = st.session_state.editor_v
    with st.container(border=True):
        estilo_ui.seccion("Datos del episodio", "Número, tema y estructura del video.")
        c = st.columns([1, 2, 2])
        c[0].text_input("Número", key="f_number")
        c[1].text_input("Tema", key="f_theme", placeholder="viajes, trabajo, vida diaria, estudios…")
        c[2].selectbox("Tipo de gancho", GANCHOS, key="f_gancho_tipo")
        c = st.columns(2)
        c[0].radio("Formato", ["corto", "largo"], key="f_formato", horizontal=True,
                   format_func={"corto": "Corto · 3-4 palabras · 30 s", "largo": "Largo · 5-6 palabras · 65-90 s"}.get)
        c[1].selectbox("Plantilla", disponibles(), format_func=lambda k: PLANTILLAS[k]["nombre"], key="f_plantilla",
                       help=PLANTILLAS[st.session_state.f_plantilla]["descripcion"])
    pl = st.session_state.f_plantilla
    with st.container(border=True):
        estilo_ui.seccion("Gancho · " + PLANTILLAS[pl]["nombre"], "Lo primero que ve y oye el espectador.")
        c = st.columns([3, 1])
        c[0].text_input("Palabra grande del gancho", key="f_hook_word",
                        help="Visible desde el primer fotograma. En «Adivina con emojis» es una pista con guiones bajos, no la palabra.")
        c[1].text_input("Emoji", key="f_hook_emoji", disabled=(pl == "emojis"))
        if pl == "quiz":
            st.text_input("Pregunta del quiz (arriba)", key="f_question")
            c = st.columns(3)
            for k in range(3):
                c[k].text_input(f"Opción {'ABC'[k]}", key=f"f_opt{k}")
            st.radio("Respuesta correcta", [0, 1, 2], format_func=lambda k: "ABC"[k], key="f_answer", horizontal=True)
        else:
            st.text_input("Texto de arriba (vacío = el de la plantilla)", key="f_hook_title")
            if pl == "error_comun":
                c = st.columns(2)
                c[0].text_input("Frase incorrecta (lo que se dice mal)", key="f_err_wrong")
                c[1].text_input("Forma correcta (se revela con la 1.ª palabra)", key="f_err_right")
            elif pl == "verdadero_falso":
                st.text_input("Afirmación", key="f_vf_statement")
                st.radio("Respuesta", [True, False], format_func=lambda b: "Verdadero" if b else "Falso", key="f_vf_answer", horizontal=True)
            else:
                c = st.columns(2)
                c[0].text_input("Emojis (2 a 4, separados por espacio)", key="f_emo_icons")
                c[1].text_input("Pista", key="f_emo_pista", placeholder="Se paga cada mes · 4 letras")
        st.caption("Voz del gancho: cada idioma en su propia pieza (nunca inglés dentro de una pieza en español). "
                   f"Después se agrega una pausa de {cfg['duraciones']['pausa_quiz']} s con cuenta regresiva.")
        st.session_state.f_hook_pieces_val = st.data_editor(
            st.session_state.f_hook_pieces, key=f"ed_hook_{v}", num_rows="dynamic", width="stretch",
            column_config={"idioma": st.column_config.SelectboxColumn("idioma", options=["es", "en"], required=True),
                           "texto": st.column_config.TextColumn("texto")})


    with st.container(border=True):
        estilo_ui.seccion("Palabras (5 o 6)" if st.session_state.f_formato == "largo" else "Palabras (3 o 4)")
        st.session_state.f_words_val = st.data_editor(
            st.session_state.f_words, key=f"ed_words_{v}", num_rows="dynamic", width="stretch",
            column_config={c_: st.column_config.TextColumn(COL_NOMBRES[c_]) for c_ in COLS})
        st.caption("La primera palabra revela la respuesta del quiz: “¡Era la B! <traducción>”.")


    if st.session_state.f_formato == "largo":
        with st.container(border=True):
            estilo_ui.seccion("Formato largo: promesa y mini-reto")
            c = st.columns(2)
            c[0].text_input("Título de la promesa (vacío = «N palabras»)", key="f_promise_title")
            c[1].text_input("Subtítulo (vacío = «y un reto al final»)", key="f_promise_sub")
            c = st.columns(2)
            c[0].text_input("Oración del reto, en inglés con ___", key="f_reto_sentence")
            c[1].text_input("Respuesta del reto", key="f_reto_answer")
            st.caption("Cada palabra: se dice sin traducción, hay 3 s para adivinar y luego se revela. "
                       "Al final: mini-reto con 4 s, resumen y CTA. La transición cambia en cada escena.")

    with st.container(border=True):
        estilo_ui.seccion("Llamada a la acción (CTA)", "Qué le pides al espectador al final.")
        st.selectbox("Modo", list(CTA_MODOS), format_func=CTA_MODOS.get, key="f_cta_mode")
        st.text_input("Instrucción hablada (español)", key="f_cta_instruction_es")
        mode = st.session_state.f_cta_mode
        if mode in ("fill", "error"):
            st.text_input("Oración en pantalla (inglés)" + (" con ___ en el hueco" if mode == "fill" else " con un error"),
                          key="f_cta_screen_sentence")
            st.text_input("Pista bajo la oración", key="f_cta_screen_hint")
        c = st.columns(2)
        c[0].text_input("Pie (vacío = las palabras separadas por ·)", key="f_cta_footer")
        c[1].text_input("Recompensa", key="f_cta_reward", placeholder="Fijo la mejor corrección")
        with st.expander("Textos opcionales de la tarjeta"):
            st.text_input("Título", key="f_cta_title")
            if mode in ("write", "correct"):
                st.text_input("Línea A", key="f_cta_line_a")
                st.text_input("Línea B", key="f_cta_line_b")
        c = st.columns([1, 2, 2])
        c[0].selectbox("Secundario", list(SEC_TIPOS), format_func=SEC_TIPOS.get, key="f_sec_type")
        c[1].text_input("Texto de la pastilla", key="f_sec_text", disabled=not st.session_state.f_sec_type)
        c[2].text_input("Frase hablada (opcional)", key="f_sec_voice", disabled=not st.session_state.f_sec_type)

    with st.container(border=True):
        estilo_ui.seccion("Publicación", "Descripción y hashtags para pegar al subir el video. También van al CSV del calendario.")
        st.text_area("Descripción", key="f_descripcion", height=90, max_chars=300,
                     placeholder="Texto del pie del video (sin hashtags)…")
        st.text_input("Hashtags (separados por espacio)", key="f_hashtags", placeholder="#aprendeingles #inglesfacil …",
                      help="Vacío = se usan los hashtags de la serie (pestaña Ajustes).")
        st.button("✨ Sugerir descripción y hashtags con IA", on_click=sugerir_publicacion,
                  help="Usa las palabras y el tema del episodio; reemplaza lo de arriba.")
        if st.session_state.get("pub_err"):
            st.error(st.session_state.pub_err)

    ep = desde_formulario()
    with resumen_slot:
        estilo_ui.chips([("Episodio", ep["number"]), ("Tema", ep["theme"]), ("Plantilla", PLANTILLAS[ep["plantilla"]]["nombre"]),
                         ("Formato", ep["formato"]), ("Palabras", ", ".join(w["word"] for w in ep["words"]))])
    if ep.get("words"):
        st.markdown("**Así se publicará** (pasa el ratón por el bloque para copiar):")
        estilo_ui.publicacion_copiable(calendario.descripcion(ep, cfg))
    c = st.columns([1, 3])
    if c[0].button("💾 Guardar episodio", type="primary"):
        os.makedirs(EPISODIOS_DIR, exist_ok=True)
        ruta = os.path.join(EPISODIOS_DIR, f"{estado.prefijo()}ep{ep['number']}.json")
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(ep, f, ensure_ascii=False, indent=2)
        c[1].success(f"Guardado en {os.path.relpath(ruta, ROOT_DIR)}")
    with st.expander("JSON del episodio"):
        st.json(ep)

# ---------------------------------------------------------------------- vista previa
with tab_prev:
    st.caption("Equivale a --check: valida contra estado.json y revisa que ningún texto se corte ni se encime. "
               "Muestra el estado final de cada escena, sin audio.")
    if st.button("Revisar y ver escenas", type="primary"):
        st.session_state.check = check(ep, cfg, frames=True)
    r = st.session_state.get("check")
    if r:
        for m in r.errores:
            st.error(m)
        for m in r.layout:
            st.error("Layout: " + m)
        for m in r.avisos:
            st.warning(m)
        if r.ok:
            st.success("Todo en orden: se puede renderizar.")
        if r.frames:
            cols = st.columns(len(r.frames))
            for col, (lab, img) in zip(cols, r.frames):
                col.image(img.resize((360, 640)), caption=lab, width="stretch")

# ---------------------------------------------------------------------- render
with tab_render:
    c = st.columns(3)
    musica = c[0].toggle("Música de fondo", value=bool(cfg["musica"].get("activa", True)),
                         help="Apágala si lo vas a publicar con música de TikTok.")
    tipo = c[1].radio("Tipo", ["Prueba", "Final"], horizontal=True,
                      help="Prueba: <contenido>\\preview, no toca estado.json. Final: carpeta del día y actualiza estado.json.")
    if ep.get("words"):
        if tipo == "Final":
            destino = os.path.join(carpeta_final(ep, cfg), ep["out_name"])
        else:
            destino = os.path.join(PREVIEW_DIR, ep["out_name"].replace(".mp4", "_prueba.mp4"))
        st.write(f"Destino: `{destino}`")
        if os.path.exists(destino):
            st.warning("Ya existe un archivo con ese nombre: se reemplazará.")
        if c[2].button("Renderizar", type="primary"):
            barra = st.progress(0.0, text="Generando voz y mezcla…")
            lineas: list[str] = []
            caja = st.empty()

            def log(m):
                lineas.append(m)
                caja.code("\n".join(lineas[-12:]))
            try:
                out = render(ep, cfg, destino, musica=musica, final=(tipo == "Final"), log=log,
                             progreso=lambda f: barra.progress(f, text=f"Codificando video… {f:.0%}"))
                st.session_state.ultimo = out
                st.success(f"Listo: {out['out']} ({out['total']:.1f} s, gancho {out['gancho_voz']:.2f} s de voz)")
            except EpisodioError as e:
                st.error("No se renderiza:\n\n" + str(e))
            except Exception as e:   # red, ffmpeg, voz
                st.exception(e)
    else:
        st.info("Primero llena las palabras en el formulario.")
    u = st.session_state.get("ultimo")
    if u and os.path.exists(u["out"]):
        cc = st.columns([1, 2])
        cc[0].video(u["out"])
        cc[1].write("**Escenas**")
        cc[1].table(pd.DataFrame(u["escenas"], columns=["escena", "inicio (s)", "duración (s)"]))
        cc[1].caption("La voz no se puede escuchar desde aquí antes de entregar: revisa la pronunciación de cada palabra.")
        if ep.get("words"):
            cc[1].markdown("**Texto para publicar**")
            with cc[1]:
                estilo_ui.publicacion_copiable(calendario.descripcion(ep, cfg))


# ---------------------------------------------------------------------- IA
def selector_ia(prefijo: str):
    """Modelo y esfuerzo de la IA; devuelve (modelo, esfuerzo)."""
    cfg_ia = cfg["ia"]
    c = st.columns([2, 2, 1])
    modelos = list(dict.fromkeys(cfg_ia["modelos"] + [cfg_ia["modelo"]]))
    esfuerzos = list(dict.fromkeys(cfg_ia["esfuerzos"] + [cfg_ia["esfuerzo"]]))
    modelo = c[0].selectbox("Modelo", modelos, index=modelos.index(cfg_ia["modelo"]), key=prefijo + "_modelo")
    esfuerzo = c[1].selectbox("Esfuerzo", esfuerzos, index=esfuerzos.index(cfg_ia["esfuerzo"]), key=prefijo + "_esfuerzo")
    c[2].write("")
    if c[2].button("Guardar como defecto", key=prefijo + "_def"):
        cfg["ia"]["modelo"], cfg["ia"]["esfuerzo"] = modelo, esfuerzo
        save_config(cfg)
        c[2].success("Guardado")
    return modelo, esfuerzo


def cargar_propuesta(prop: dict):
    """Callback: corre antes de crear los widgets del formulario, así puede cambiar su estado."""
    a_formulario(prop)
    st.session_state.pop("check", None)
    st.session_state.ia_pasada = True


def abrir_de_lote(ep_l: dict):
    a_formulario(ep_l)
    st.session_state.pop("check", None)


with tab_ia:
    st.caption("La IA usa tu suscripción de Claude (`claude -p`), sin clave de API. Revisa la propuesta, pásala al "
               "formulario y renderiza solo cuando la apruebes.")
    with st.container(border=True):
        estilo_ui.seccion("Modelo", "La propuesta incluye también descripción y hashtags recomendados.")
        modelo, esfuerzo = selector_ia("ia")
    with st.container(border=True):
        estilo_ui.seccion("¿Qué video quieres?")
        c = st.columns([1, 2])
        formato_ia = c[0].radio("Formato", ["corto", "largo"], horizontal=True, key="ia_formato")
        plantilla_ia = c[1].selectbox("Plantilla", disponibles(), format_func=lambda k: PLANTILLAS[k]["nombre"], key="ia_plantilla")
        c = st.columns([3, 1, 2, 2])
        tema = c[0].text_input("Tema", key="ia_tema", placeholder="viajes, trabajo, vida diaria, estudios…")
        n_pal = c[1].selectbox("Palabras", [3, 4, 5, 6], key="ia_n", help="Corto: 3 o 4. Largo: 5 o 6.")
        gancho = c[2].selectbox("Gancho", ["(la IA elige)"] + GANCHOS, key="ia_gancho")
        cta = c[3].selectbox("CTA", ["(la IA elige)"] + list(CTA_MODOS), key="ia_cta")
        generar = st.button("✨ Generar propuesta", type="primary", disabled=not tema.strip())
    if generar:
        with st.spinner(f"Pidiendo la propuesta a Claude ({modelo}, esfuerzo {esfuerzo})…"):
            try:
                st.session_state.ia_res = ia.proponer(
                    tema.strip(), cfg, modelo=modelo, esfuerzo=esfuerzo, n_palabras=n_pal, plantilla=plantilla_ia, formato=formato_ia,
                    gancho="" if gancho.startswith("(") else gancho, cta="" if cta.startswith("(") else cta)
                st.session_state.ia_err = None
            except ia.IAError as e:
                st.session_state.ia_res, st.session_state.ia_err = None, str(e)
    if st.session_state.get("ia_err"):
        st.error(st.session_state.ia_err)
    if st.session_state.get("ia_res"):
        prop, probs = st.session_state.ia_res
        for m in probs:
            st.warning("Problema: " + m)
        if not probs:
            st.success("La propuesta pasa las validaciones. Revísala antes de usarla.")
        with st.container(border=True):
            estilo_ui.seccion("Propuesta: " + (prop.get("theme") or tema),
                              "Palabras: " + ", ".join(w.get("word", "") for w in prop.get("words", [])))
            cg = st.columns(2)
            cg[0].markdown(f"**Gancho** · {prop.get('gancho_tipo', '')}  \n{prop.get('hook_word', '')} {prop.get('hook_emoji', '')}")
            cg[1].markdown(f"**CTA** · {prop.get('cta_mode', '')}  \n{prop.get('cta_reward', '')}")
            st.markdown("**Descripción y hashtags recomendados** (pasa el ratón por el bloque para copiar):")
            estilo_ui.publicacion_copiable(calendario.descripcion(prop, cfg))
            if not prop.get("descripcion"):
                st.caption("La IA no incluyó descripción: se usa el título de la serie y sus hashtags. "
                           "Puedes pedirla en «📝 Episodio» con «Sugerir descripción y hashtags».")
        with st.expander("JSON completo de la propuesta"):
            st.json(prop, expanded=False)
        c = st.columns(2)
        c[0].button("Pasar al formulario", type="primary", on_click=cargar_propuesta, args=(prop,))
        if st.session_state.pop("ia_pasada", False):
            st.success("Cargada en el formulario: ve a la pestaña «📝 Episodio».")
        c[1].caption("Después ve a la pestaña «📝 Episodio». «Generar propuesta» otra vez da otra versión.")

# ---------------------------------------------------------------------- lote
with tab_lote:
    st.caption("Sube un CSV (una fila por palabra) o un JSON (lista de episodios). Se revisan todos antes de guardar.")
    st.download_button("Plantilla CSV de ejemplo", lote.PLANTILLA_CSV.encode("utf-8-sig"), "plantilla_lote.csv", "text/csv")
    archivo = st.file_uploader("Archivo del lote", type=["csv", "json"])
    c = st.columns([1, 3])
    con_ia = c[0].toggle("Completar con IA", help="Inventa el quiz y lo que falte; no cambia lo que ya trae el archivo.")
    if con_ia:
        modelo_l, esfuerzo_l = selector_ia("lote")
    else:
        modelo_l = esfuerzo_l = None
    if archivo and st.button("Revisar lote", type="primary"):
        try:
            texto = archivo.getvalue().decode("utf-8-sig")
            crudos = lote.leer_json(texto) if archivo.name.lower().endswith(".json") else lote.leer_csv(texto)
            with st.spinner("Revisando…"):
                st.session_state.lote = lote.revisar(crudos, cfg, completar_con_ia=con_ia, modelo=modelo_l, esfuerzo=esfuerzo_l)
        except (ValueError, UnicodeDecodeError) as e:
            st.error(f"No pude leer el archivo: {e}")
        except ia.IAError as e:
            st.error(str(e))
    items = st.session_state.get("lote")
    if items:
        st.table(pd.DataFrame([{"nº": i.ep.get("number", ""), "origen": i.origen, "tema": i.ep.get("theme", ""),
                                "palabras": ", ".join(w.get("word", "") for w in i.ep.get("words", [])),
                                "estado": i.estado, "detalle": " | ".join(i.errores + i.avisos)} for i in items]))
        validos = [i for i in items if not i.errores]
        abrir = st.selectbox("Episodio a revisar", [""] + [f"{i.ep.get('number')} · {i.origen}" for i in items])
        if abrir:
            st.button("Abrir en el formulario", on_click=abrir_de_lote,
                      args=(next(i.ep for i in items if f"{i.ep.get('number')} · {i.origen}" == abrir),))
        st.divider()
        c = st.columns(3)
        musica_l = c[0].toggle("Música de fondo", value=bool(cfg["musica"].get("activa", True)), key="lote_musica")
        tipo_l = c[1].radio("Tipo", ["Prueba", "Final"], horizontal=True, key="lote_tipo")
        if c[2].button(f"Guardar y renderizar los {len(validos)} aprobados", type="primary", disabled=not validos):
            lote.guardar(validos)
            barra = st.progress(0.0)
            caja = st.empty()
            for k, it in enumerate(validos):
                ep_l = dict(it.ep)
                ep_l["out_name"] = nombre_archivo(ep_l)
                destino = (os.path.join(carpeta_final(ep_l, cfg), ep_l["out_name"]) if tipo_l == "Final"
                           else os.path.join(PREVIEW_DIR, ep_l["out_name"].replace(".mp4", "_prueba.mp4")))
                caja.info(f"Renderizando {k + 1} de {len(validos)}: episodio {ep_l['number']}…")
                try:
                    render(ep_l, cfg, destino, musica=musica_l, final=(tipo_l == "Final"))
                    st.success(f"Ep. {ep_l['number']}: {destino}")
                except Exception as e:   # un episodio malo no detiene el resto
                    st.error(f"Ep. {ep_l['number']} falló: {e}")
                barra.progress((k + 1) / len(validos))
            caja.empty()
        elif validos:
            c[2].caption("Los episodios con ERROR no se guardan ni se renderizan.")

# ---------------------------------------------------------------------- calendario y configuración
with tab_cal:
    ajustes_ui.tab_calendario(cfg, ep)

with tab_cfg:
    ajustes_ui.tab_config(cfg, ep)

with tab_tt:
    tiktok_ui.tab_tiktok(cfg, ep)
