"""Pestañas «Calendario» y «Configuración» de la app (fase 3).

Se usan desde app.py:  ajustes_ui.tab_calendario(cfg, ep)  y  ajustes_ui.tab_config(cfg, ep)
"""
from __future__ import annotations

import copy
import datetime as dt
import os

import pandas as pd
import streamlit as st

import calendario
import config as C
from renderer import check
from renderer.base import ROOT_DIR

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
NOMBRES_COLOR = {"fondo": "Fondo", "texto": "Texto sobre tarjeta", "acento": "Acento", "gris": "Gris (secundario)",
                 "tarjeta": "Tarjeta", "amarillo": "Amarillo (resaltado)", "verde": "Verde (acierto)",
                 "blanco": "Blanco"}


# ---------------------------------------------------------------------- calendario
def tab_calendario(cfg: dict, ep: dict | None = None):
    cal = cfg["calendario"]
    st.caption(f"**{cal['videos_por_dia']} videos por día**. Cámbialo en «7. Configuración». "
               "Aquí ves cómo se repartirían los episodios guardados que aún no son finales; "
               "el render *Final* usa este mismo calendario para elegir la carpeta del día.")
    pend = calendario.episodios_pendientes()
    extra = st.number_input("Episodios de ejemplo extra (para ver más días)", 0, 60, 0, key="cal_extra",
                            help="Solo para imaginar el calendario; no crea nada.")
    eps = list(pend) + [{"number": f"··{i + 1}"} for i in range(int(extra))]
    if not eps:
        st.info("No hay episodios guardados pendientes. Guarda uno en «1. Formulario» o sube un lote, "
                "o agrega episodios de ejemplo arriba.")
        return
    try:
        plan = calendario.programar(eps, cfg)
    except Exception as e:   # carpeta Videos ilegible, config rara
        st.error(f"No pude calcular el calendario: {e}")
        return
    tabla = pd.DataFrame([{
        "fecha": p["fecha"].isoformat(), "día": DIAS[p["fecha"].weekday()], "orden del día": p["orden_dia"],
        "episodio": p["episodio"].get("number", ""), "tema": p["episodio"].get("theme", ""),
        "palabras": ", ".join(w["word"] for w in p["episodio"].get("words", [])),
        "carpeta": os.path.relpath(p["carpeta"], ROOT_DIR)} for p in plan])
    st.table(tabla)
    dias = calendario.resumen_por_dia(plan)
    st.write(f"**{len(plan)}** videos en **{len(dias)}** días: del {min(dias).isoformat()} al {max(dias).isoformat()}.")
    st.download_button("Descargar calendario (CSV)", calendario.a_csv(plan, cfg).encode("utf-8-sig"),
                       "calendario.csv", "text/csv")


# ---------------------------------------------------------------------- configuración
def _rgb_input(etiqueta: str, valor, key: str):
    return C.hex_a_rgb(st.color_picker(etiqueta, C.rgb_a_hex(valor), key=key))


def _formulario(cfg: dict) -> dict:
    """Dibuja los controles y devuelve la config nueva (aún sin guardar)."""
    n = copy.deepcopy(cfg)
    with st.expander("Serie", expanded=True):
        s = n["serie"]
        c = st.columns(2)
        s["nombre"] = c[0].text_input("Nombre de la serie", s["nombre"], key="cf_nombre")
        s["encabezado"] = c[1].text_input("Encabezado del video", s["encabezado"], key="cf_enc",
                                          help="Usa {numero} para el número del episodio.")
        tags = st.text_input("Hashtags (separados por espacios)", " ".join(s["hashtags"]), key="cf_tags")
        s["hashtags"] = [t if t.startswith("#") else "#" + t for t in tags.split()]
        c = st.columns([2, 1])
        cod = c[0].selectbox("Idioma que se enseña", list(C.IDIOMAS), key="cf_idioma",
                             index=list(C.IDIOMAS).index(s["idioma_objetivo"]) if s["idioma_objetivo"] in C.IDIOMAS else 0,
                             format_func=lambda k: C.IDIOMAS[k]["nombre"],
                             help="Cambia la voz «en» (la del idioma que se enseña) y la materia. El público sigue siendo hispanohablante.")
        if cod != s["idioma_objetivo"]:
            n = C.aplicar_idioma(n, cod)
            s = n["serie"]
            st.info(f"Idioma: {C.IDIOMAS[cod]['nombre']}. Se cambió la voz; revisa el nombre de la serie, el encabezado y los hashtags, "
                    "y usa un historial propio (abajo) para no mezclar sus palabras con las de inglés.")
        s["estado"] = st.text_input(
            "Historial de palabras de esta serie (vacío = _build/estado.json, el de inglés)", s["estado"], key="cf_estado",
            help="Otra materia o idioma usa su propio archivo, p. ej. _build/estado_frances.json. Los episodios y el audio "
                 "de esa serie llevan su prefijo, así no se mezclan.")
        c = st.columns(3)
        s["materia"] = c[0].text_input("Materia", s["materia"], key=f"cf_materia_{cod}")
        s["idioma_base"] = c[1].text_input("Idioma del público (código)", s["idioma_base"], key="cf_lb")

    with st.expander("Calendario de publicación", expanded=True):
        cal = n["calendario"]
        c = st.columns(3)
        cal["videos_por_dia"] = int(c[0].number_input("Videos por día", 1, 20, cal["videos_por_dia"], key="cf_vpd"))
        usa_fecha = c[1].toggle("Fecha de inicio fija", value=bool(cal["fecha_inicio"]), key="cf_usa_fecha",
                                help="Apagado = empieza mañana.")
        if usa_fecha:
            ini = dt.date.fromisoformat(cal["fecha_inicio"]) if cal["fecha_inicio"] else dt.date.today() + dt.timedelta(days=1)
            cal["fecha_inicio"] = c[2].date_input("Primer día", ini, key="cf_fecha").isoformat()
        else:
            cal["fecha_inicio"] = ""
        sel = st.multiselect("Días en que se publica", range(7), default=cal["dias_semana"],
                             format_func=lambda d: DIAS[d], key="cf_dias")
        cal["dias_semana"] = sorted(sel)
        c = st.columns(2)
        cal["formato_carpeta"] = c[0].text_input("Nombre de la carpeta del día", cal["formato_carpeta"], key="cf_fmt",
                                                 help="Formato de fecha: %Y-%m-%d → 2026-12-21")
        cal["orden_episodios"] = c[1].selectbox(
            "Orden de los episodios", ["numero", "como_llegan"], key="cf_orden",
            index=["numero", "como_llegan"].index(cal["orden_episodios"]),
            format_func={"numero": "por número", "como_llegan": "como llegan"}.get)
        cal["continuar_desde_existentes"] = st.checkbox(
            "Seguir después de la última carpeta por fecha que ya existe", cal["continuar_desde_existentes"], key="cf_cont")
        cal["completar_ultimo_dia"] = st.checkbox(
            "Completar el último día si tiene menos videos de los configurados", cal["completar_ultimo_dia"], key="cf_comp")

    with st.expander("Voz"):
        v = n["voz"]
        v["motor"] = st.radio("Motor", ["edge", "kokoro"], index=["edge", "kokoro"].index(v["motor"]), horizontal=True,
                              key="cf_motor", help="edge: servicio de Microsoft (internet). kokoro: servidor local.")
        c = st.columns(2)
        for col, lang, nombre in ((c[0], "en", C.IDIOMAS.get(n["serie"]["idioma_objetivo"], {}).get("nombre", "idioma que se enseña")), (c[1], "es", "español")):
            v["voces"][lang] = col.text_input(f"Voz en {nombre}", v["voces"][lang], key=f"cf_voz_{lang}_{n['serie']['idioma_objetivo']}")
            v["velocidad"][lang] = col.text_input(f"Velocidad en {nombre}", v["velocidad"][lang], key=f"cf_vel_{lang}",
                                                  help="Por ejemplo +0% o +10%")
        if v["motor"] == "kokoro":
            k = v["kokoro"]
            c = st.columns(3)
            k["voces"]["en"] = c[0].text_input("Kokoro: voz del idioma que se enseña", k["voces"]["en"],
                                               key=f"cf_k_en_{n['serie']['idioma_objetivo']}")
            k["voces"]["es"] = c[1].text_input("Kokoro: voz en español", k["voces"]["es"], key="cf_k_es")
            k["velocidad"] = c[2].number_input("Kokoro: velocidad", 0.5, 1.5, float(k["velocidad"]), 0.05, key="cf_k_vel")
            k["url"] = st.text_input("Kokoro: dirección del servidor", k["url"], key="cf_k_url")

    with st.expander("Música"):
        m = n["musica"]
        c = st.columns(3)
        m["activa"] = c[0].toggle("Música de fondo por defecto", m["activa"], key="cf_mus",
                                  help="En la pestaña Render se puede cambiar video por video.")
        m["volumen"] = c[1].slider("Volumen (1.0 = formato aprobado)", 0.0, 2.0, float(m["volumen"]), 0.05, key="cf_mvol")
        m["bpm"] = c[2].number_input("Ritmo (BPM)", 60, 180, int(m["bpm"]), key="cf_bpm")

    with st.expander("Duraciones"):
        d = n["duraciones"]
        etiquetas = {"gancho": "Gancho", "pausa_quiz": "Pausa del quiz", "palabra": "Cada palabra", "cta": "CTA",
                     "pausa_cta": "Pausa del CTA", "promesa": "Promesa", "gap": "Silencio entre voces", "cola": "Cola final"}
        cols = st.columns(4)
        for i, (k, et) in enumerate(etiquetas.items()):
            d[k] = cols[i % 4].number_input(f"{et} (s)", 0.0, 30.0, float(d[k]), 0.05, key=f"cf_d_{k}")
        st.caption("Objetivo del formato corto: 27-30 s. Si cambias estas duraciones, el total del video cambia.")

    with st.expander("Colores y estilo"):
        e = n["estilo"]
        cols = st.columns(4)
        for i, k in enumerate(C.COLORES_ESTILO):
            with cols[i % 4]:
                e[k] = _rgb_input(NOMBRES_COLOR[k], e[k], f"cf_c_{k}")
        st.write("Colores de las escenas de palabras (en orden)")
        n_col = int(st.number_input("Cantidad de colores", 1, 8, len(e["colores_escena"]), key="cf_ncol"))
        actual = list(e["colores_escena"]) + [[255, 255, 255]] * n_col
        e["colores_escena"] = []
        cols = st.columns(4)
        for i in range(n_col):
            with cols[i % 4]:
                e["colores_escena"].append(_rgb_input(f"Escena {i + 1}", actual[i], f"cf_ce_{i}"))
        e["fuente"] = st.text_input("Archivo de fuente (.ttf)", e["fuente"], key="cf_fuente")
        if not os.path.exists(e["fuente"]):
            st.warning("Esa fuente no existe en este equipo: el video no se podrá generar.")
        z = e["zona_segura"]
        c = st.columns(3)
        z["x_min"] = int(c[0].number_input("Zona segura: x mínimo", 0, 1079, int(z["x_min"]), key="cf_zx0"))
        z["x_max"] = int(c[1].number_input("Zona segura: x máximo", 1, 1080, int(z["x_max"]), key="cf_zx1"))
        z["y_max"] = int(c[2].number_input("Zona segura: y máximo", 1, 1920, int(z["y_max"]), key="cf_zy"))
    return n


def _vista_estilo(n: dict, ep: dict | None):
    st.subheader("Vista previa del estilo")
    if not ep or not ep.get("words"):
        st.caption("Llena el formulario (o abre un episodio) para ver cómo queda el estilo.")
        return
    try:
        r = check(ep, n, frames=True, validar_estado=False)
    except Exception as ex:
        st.warning(f"No pude dibujar la vista previa: {ex}")
        return
    for m in r.errores + r.layout:
        st.error(m)
    if r.frames:
        cols = st.columns(len(r.frames))
        for col, (lab, img) in zip(cols, r.frames):
            col.image(img.resize((270, 480)), caption=lab)


def tab_config(cfg: dict, ep: dict | None = None):
    st.caption("Todo se guarda en `app\\config.json`. Los cambios no se aplican hasta pulsar «Guardar». "
               "La vista previa de abajo usa los valores que estás editando.")
    nueva = _formulario(cfg)
    try:
        C.validate(copy.deepcopy(nueva))
        error = None
    except C.ConfigError as e:
        error = str(e)
    except Exception as e:
        error = f"Valor no válido: {e}"
    if error:
        st.error(error)
    c = st.columns([1, 1, 3])
    if c[0].button("Guardar", type="primary", disabled=bool(error), key="cf_guardar"):
        C.save_config(nueva)
        st.session_state.cfg_guardada = True
        st.rerun()
    if c[1].button("Restaurar valores originales", key="cf_reset"):
        C.reset_config()
        for k in [k for k in st.session_state if str(k).startswith("cf_")]:
            del st.session_state[k]
        st.session_state.cfg_guardada = True
        st.rerun()
    if st.session_state.pop("cfg_guardada", False):
        c[2].success("Configuración guardada.")
    if not error:
        _vista_estilo(nueva, ep)
