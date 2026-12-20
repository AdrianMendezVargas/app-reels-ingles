"""Aspecto de la app: CSS común y piezas pequeñas (encabezado, chips, bloque copiable)."""
from __future__ import annotations

import html

import streamlit as st

CSS = """
<style>
.block-container { padding-top: 1.6rem; max-width: 1280px; }
header[data-testid="stHeader"] { background: transparent; }

/* encabezado */
.hero { display:flex; align-items:center; gap:.9rem; padding:1rem 1.25rem; border-radius:16px; margin-bottom:.9rem;
        background: linear-gradient(120deg,#1F2937 0%,#2E3A52 60%,#FF6B35 160%); color:#fff; }
.hero .logo { font-size:2rem; line-height:1; }
.hero h1 { font-size:1.45rem; margin:0; padding:0; color:#fff; letter-spacing:-.01em; }
.hero p { margin:.1rem 0 0; color:#CBD5E1; font-size:.9rem; }
.chips { display:flex; flex-wrap:wrap; gap:.4rem; margin:.1rem 0 1rem; }
.chip { background:#F4F6FA; border:1px solid #E5E7EB; color:#374151; border-radius:999px; padding:.18rem .7rem; font-size:.8rem; }
.chip b { color:#FF6B35; font-weight:600; }

/* pestañas como pastillas */
div[data-testid="stTabs"] [role="tablist"] { gap:.3rem; border-bottom:1px solid #E5E7EB; flex-wrap:wrap; }
div[data-testid="stTabs"] button[role="tab"] { border-radius:10px 10px 0 0; padding:.55rem .95rem; font-weight:500; }
div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] { background:#FFF3EC; color:#E4501A; }

/* tarjetas */
div[data-testid="stVerticalBlockBorderWrapper"] { border-radius:14px; border-color:#E5E7EB; }
.sec-title { font-weight:600; font-size:1.02rem; margin:0 0 .15rem; color:#1F2937; }
.sec-sub { color:#6B7280; font-size:.85rem; margin:0 0 .6rem; }

/* botones */
.stButton > button, .stDownloadButton > button { border-radius:10px; font-weight:500; }
.stButton > button[kind="primary"] { box-shadow:0 1px 2px rgba(255,107,53,.35); }

/* barra lateral */
section[data-testid="stSidebar"] h1, section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 { color:#fff; }
section[data-testid="stSidebar"] [data-testid="stMetricValue"] { color:#FF6B35; }
section[data-testid="stSidebar"] .stButton > button { background:#FF6B35; color:#fff; border:0; }
</style>
"""


def aplicar(serie: str, subtitulo: str = "Crea, revisa, renderiza y publica tus reels") -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f'<div class="hero"><div class="logo">🎬</div><div><h1>{html.escape(serie)}</h1>'
                f'<p>{html.escape(subtitulo)}</p></div></div>', unsafe_allow_html=True)


def chips(items: list[tuple[str, str]]) -> None:
    """Fila de etiquetas «clave valor» con el resumen del episodio abierto."""
    st.markdown('<div class="chips">' + "".join(
        f'<span class="chip">{html.escape(k)} <b>{html.escape(str(v))}</b></span>' for k, v in items if str(v).strip())
        + "</div>", unsafe_allow_html=True)


def seccion(titulo: str, ayuda: str = "") -> None:
    st.markdown(f'<div class="sec-title">{html.escape(titulo)}</div>'
                + (f'<div class="sec-sub">{html.escape(ayuda)}</div>' if ayuda else ""), unsafe_allow_html=True)


def publicacion_copiable(texto: str) -> None:
    """Texto de publicación con botón de copiar (st.code lo trae al pasar el ratón)."""
    st.code(texto, language=None, wrap_lines=True)
