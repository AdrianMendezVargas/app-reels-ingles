"""Renderizador de reels (formato quiz aprobado), usable desde la app y desde la línea de comandos.

    from renderer import check, render
    res = check(ep, cfg)                 # errores, avisos, problemas de layout y fotogramas
    out = render(ep, cfg, "x.mp4", musica=True, final=False)

Port de _build/render_reel_v2.py sin estado global: cada llamada trabaja con su episodio
y su configuración. Los scripts de _build no se tocan.
"""
from __future__ import annotations

import os
import re
import subprocess as sp
import tempfile
import unicodedata
from dataclasses import dataclass, field

from . import audio as _audio
from . import estado as _estado
from .base import FPS, H, W, EpisodioError, Estilo, ROOT_DIR, PREVIEW_DIR
from .dibujo import Lienzo
from .escenas import construir, duracion_minima, etiqueta, normalizar

__all__ = ["check", "render", "nombre_archivo", "carpeta_final", "EpisodioError", "ResultadoCheck"]


@dataclass
class ResultadoCheck:
    errores: list = field(default_factory=list)   # estado: no se puede renderizar como final
    avisos: list = field(default_factory=list)
    layout: list = field(default_factory=list)    # textos fuera de zona o encimados: no se renderiza
    frames: list = field(default_factory=list)    # (etiqueta, PIL.Image) estado final de cada escena

    @property
    def ok(self):
        return not (self.errores or self.layout)


def nombre_archivo(ep: dict) -> str:
    """reel_NN_<palabras>.mp4, como los videos existentes."""
    partes = []
    for w in ep["words"]:
        s = unicodedata.normalize("NFKD", w["word"].lower()).encode("ascii", "ignore").decode()
        s = re.sub(r"^to ", "", s)
        partes.append(re.sub(r"[^a-z0-9]+", "_", s).strip("_"))
    return f"reel_{str(ep['number']).zfill(2)}_{'_'.join(p for p in partes if p)}.mp4"


def carpeta_final(ep: dict, cfg: dict) -> str:
    """Carpeta por fecha del video final: la que ya lo tiene, o la que asigna el calendario."""
    import glob
    nombre = ep.get("out_name") or nombre_archivo(ep)
    for p in glob.glob(os.path.join(ROOT_DIR, "*", nombre)):
        if os.path.basename(os.path.dirname(p)) != "videos descartados":
            return os.path.dirname(p)
    try:
        from calendario import programar
        return programar([{"numero": str(ep["number"])}], cfg)[0]["carpeta"]
    except ImportError:   # sin calendario: carpeta Videos
        return ROOT_DIR


def _preparar(ep, cfg):
    ep = normalizar(ep)
    ep.setdefault("out_name", nombre_archivo(ep))
    st = Estilo.desde_config(cfg)
    scenes = construir(ep, cfg)
    return ep, scenes, Lienzo(ep, scenes, st)


def check(ep: dict, cfg: dict, frames: bool = False, validar_estado: bool = True) -> ResultadoCheck:
    """Equivale a --check: valida contra estado.json y revisa el layout del estado final de cada escena."""
    res = ResultadoCheck()
    _estado.configurar(cfg)
    try:
        ep, scenes, lz = _preparar(ep, cfg)
    except EpisodioError as e:
        res.errores.append(str(e))
        return res
    if validar_estado:
        res.errores, res.avisos = _estado.validar(ep)
    import ganchos
    res.avisos += sum(ganchos.revisar(ep), [])
    res.layout, res.frames = lz.layout_check(keep_frames=frames)
    if ep.get("formato") == "largo":
        lo, hi = cfg["duraciones"]["largo_objetivo"]
        minimo = duracion_minima(scenes)
        if minimo > hi:
            res.avisos.append(f"formato largo: solo las duraciones mínimas ya suman {minimo:.0f} s (objetivo {lo}-{hi} s)")
    return res


def render(ep: dict, cfg: dict, out: str | None = None, *, musica: bool | None = None,
           final: bool = False, engine: str | None = None, log=print, progreso=None) -> dict:
    """Genera el MP4. final=True actualiza estado.json; si no, es una prueba.

    out: ruta del MP4. Por defecto, prueba en <contenido>/preview/ y final en la carpeta del día (calendario).
    progreso(frac) se llama durante la codificación (0..1).
    """
    import imageio_ffmpeg

    res = check(ep, cfg, validar_estado=final)
    for m in res.avisos:
        log("AVISO: " + m)
    if not res.ok:
        raise EpisodioError("\n".join(res.errores + res.layout))
    ep, scenes, lz = _preparar(ep, cfg)
    if musica is None:
        musica = bool(cfg["musica"].get("activa", True))
    if out is None:
        out = os.path.join(carpeta_final(ep, cfg) if final else PREVIEW_DIR, ep["out_name"])
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    voz = _audio.Voz(cfg, engine)
    clips = _audio.generar_clips(scenes, voz, ep["number"], ff, log=log)
    total = _audio.linea_de_tiempo(scenes, clips, cfg, musica)
    lz.total = total
    # voz del gancho: de la primera a la última pieza hablada (sin la pausa del quiz)
    h = scenes[0]
    habl = [i for i, (lg, _) in enumerate(h["pieces"]) if lg != "pause"]
    hook_voz = h["piece_starts"][habl[-1]] + h["piece_durs"][habl[-1]] if habl else 0.0
    if hook_voz > 3.0:
        log(f"AVISO: el gancho dura {hook_voz:.2f} s de voz (máximo 3 s)")
    if ep.get("formato") == "largo":
        lo, hi = cfg["duraciones"]["largo_objetivo"]
        if not lo <= total <= hi:
            log(f"AVISO: el video dura {total:.1f} s y el formato largo pide {lo}-{hi} s")
    mezcla = _audio.mezclar(scenes, clips, total, cfg, musica, log=log)

    fd, mix = tempfile.mkstemp(suffix=".wav", prefix="_mix_")
    os.close(fd)
    try:
        _audio.guardar_wav(mezcla, mix)
        n_frames = int(round(total * FPS))
        cmd = [ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", mix, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
               "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}", "-movflags", "+faststart", out]
        with tempfile.TemporaryFile() as errf:
            p = sp.Popen(cmd, stdin=sp.PIPE, stderr=errf)
            try:
                for f in range(n_frames):
                    p.stdin.write(lz.frame_at(f / FPS).tobytes())
                    if progreso and f % 15 == 0:
                        progreso(f / n_frames)
            finally:
                p.stdin.close()
            rc = p.wait()
            errf.seek(0)
            err = errf.read().decode(errors="ignore")
    finally:
        if os.path.exists(mix):
            os.remove(mix)
    if rc != 0:
        raise RuntimeError("ffmpeg falló:\n" + err[-2000:])
    if progreso:
        progreso(1.0)

    escenas = [(etiqueta(s), round(s["start"], 2), round(s["dur"], 2)) for s in scenes]
    log("escenas: " + " | ".join(f"{e} {a:.2f}+{d:.2f}" for e, a, d in escenas))
    log(f"TOTAL {total:.2f}s  ->  {out}")
    if final:
        _estado.guardar(ep, os.path.basename(out))
        log("estado.json actualizado")
    return {"out": out, "total": total, "gancho_voz": hook_voz, "escenas": escenas, "musica": musica}
