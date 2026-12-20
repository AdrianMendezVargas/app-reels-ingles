"""Pestaña «TikTok»: conectar la cuenta, enviar un reel como borrador y enviar según el calendario."""
from __future__ import annotations

import os
import webbrowser

import streamlit as st

import tiktok
from renderer.base import ROOT_DIR


def tab_tiktok(cfg: dict, ep: dict | None = None):
    st.caption("Los reels llegan a tu **bandeja de borradores de TikTok** (te avisa en el móvil) y los "
               "publicas tú con un toque. No hace falta la auditoría de TikTok. Guía en «app/README.md».")

    # ------------------------------------------------ credenciales
    c = tiktok.credenciales()
    with st.expander("1. Credenciales de la app de TikTok", expanded=not all(c.values())):
        st.caption("Salen de developers.tiktok.com. Se guardan solo en tu PC (app/tiktok_credenciales.json, "
                   "ignorado por git) o en las variables TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET y TIKTOK_REDIRECT_URI.")
        k = st.text_input("Client key", c["client_key"], key="tt_key")
        s = st.text_input("Client secret", c["client_secret"], type="password", key="tt_secret")
        r = st.text_input("Redirect URI (https)", c["redirect_uri"], key="tt_redirect")
        if st.button("Guardar credenciales"):
            tiktok.guardar_credenciales(k, s, r)
            st.success("Guardadas.")
            st.rerun()

    # ------------------------------------------------ sesión
    st.subheader("2. Autorizar tu cuenta")
    ses = tiktok.estado_sesion()
    if ses["conectado"]:
        st.success(f"Cuenta conectada (la autorización dura hasta {ses['refresh_expira']}; se renueva sola al enviar).")
        if st.button("Desconectar"):
            tiktok.cerrar_sesion()
            st.rerun()
    elif not all(tiktok.credenciales().values()):
        st.info("Completa las credenciales primero.")
    elif tiktok.es_loopback(tiktok.credenciales()["redirect_uri"]):
        st.caption("Tu Redirect URI es de localhost: al pulsar, se abre TikTok y la app recibe la respuesta sola.")
        if st.button("Autorizar con TikTok"):
            verifier = tiktok.nuevo_verifier()
            try:
                url, state = tiktok.url_autorizacion(verifier=verifier)
                st.markdown(f"Si no se abrió solo: [abrir TikTok y autorizar]({url})")
                webbrowser.open(url)
                with st.spinner("Esperando que autorices en TikTok (3 min máx.)…"):
                    code = tiktok.esperar_callback(tiktok.credenciales()["redirect_uri"], state)
                    tiktok.canjear_codigo(code, verifier)
                st.rerun()
            except tiktok.TikTokError as e:
                st.error(str(e))
    else:
        if st.button("Generar enlace de autorización"):
            url, state = tiktok.url_autorizacion()
            st.session_state.tt_url, st.session_state.tt_state = url, state
        if st.session_state.get("tt_url"):
            st.markdown(f"[Abrir TikTok y autorizar]({st.session_state.tt_url})")
            st.caption("Tras autorizar, TikTok te lleva a tu Redirect URI con `?code=...` en la barra de direcciones. "
                       "Copia esa URL completa y pégala aquí (aunque la página no cargue).")
            pegado = st.text_input("URL de vuelta (o solo el code)", key="tt_pegado")
            if st.button("Conectar") and pegado.strip():
                try:
                    code = tiktok.extraer_codigo(pegado, st.session_state.get("tt_state"))
                    tiktok.canjear_codigo(code)
                    st.session_state.pop("tt_url", None)
                    st.rerun()
                except tiktok.TikTokError as e:
                    st.error(str(e))

    if not ses["conectado"]:
        return

    # ------------------------------------------------ envío manual
    st.subheader("3. Enviar un reel")
    vids = tiktok.videos_del_calendario(cfg, hasta=None)
    todos = []
    if os.path.isdir(ROOT_DIR):
        for d in sorted(os.listdir(ROOT_DIR), reverse=True):
            p = os.path.join(ROOT_DIR, d)
            if os.path.isdir(p) and d != "videos descartados":
                todos += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith(".mp4")]
    if not todos:
        st.info("Aún no hay videos finales en las carpetas por fecha.")
    else:
        ruta = st.selectbox("Video", todos, format_func=lambda p: os.path.relpath(p, ROOT_DIR)
                            + ("  ✓ ya enviado" if tiktok.ya_enviado(p) else ""))
        if st.button("Enviar como borrador a TikTok"):
            try:
                with st.spinner("Subiendo y esperando la respuesta de TikTok…"):
                    pid, d = tiktok.enviar_y_verificar(ruta)
                st.success(f"TikTok respondió: {d.get('status', 'sin estado')} (id {pid}). "
                           "Mira en el móvil: Bandeja de entrada, Notificaciones del sistema.")
            except tiktok.TikTokError as e:
                st.error(str(e))

    reg = tiktok.enviados()
    if reg and st.button("Consultar el estado de los últimos envíos"):
        try:
            token = tiktok.token_valido()
            for k, v in list(reg.items())[-5:]:
                try:
                    d = tiktok.estado_publicacion(v["publish_id"], token)
                    st.write(f"{k}: **{d.get('status', '?')}** {d.get('fail_reason', '')}")
                except tiktok.TikTokError as e:
                    st.write(f"{k}: {e}")
        except tiktok.TikTokError as e:
            st.error(str(e))

    # ------------------------------------------------ calendario
    st.subheader("4. Enviar según el calendario")
    pend = [v for v in vids if not v["enviado"]]
    st.write(f"Reels de las carpetas con fecha de hoy o anterior que aún no se enviaron: **{len(pend)}**.")
    if pend:
        st.table([{"fecha": v["fecha"].isoformat(), "video": v["nombre"]} for v in pend])
        c1, c2 = st.columns(2)
        solo_hoy = c1.button("Enviar solo los de hoy")
        todos_p = c2.button("Enviar todos los pendientes")
        if solo_hoy or todos_p:
            lineas = []
            with st.spinner("Enviando (hay una pausa entre videos por el límite de TikTok)…"):
                try:
                    ok, err = tiktok.enviar_pendientes(cfg, solo_hoy=solo_hoy, log=lineas.append)
                except tiktok.TikTokError as e:
                    ok, err = 0, [str(e)]
            st.write(f"{ok} enviados, {len(err)} con error")
            for l in lineas + [e for e in err if e not in " ".join(lineas)]:
                st.write(l)
    st.caption("Para automatizarlo sin abrir la app: programa en el Programador de tareas de Windows "
               "`python tiktok.py enviar-hoy` (carpeta app) una vez al día.")
