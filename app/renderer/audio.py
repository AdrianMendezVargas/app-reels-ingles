"""Voz (edge-tts o Kokoro) con caché por huella, línea de tiempo, efectos y música sintética."""
from __future__ import annotations

import asyncio
import time
import hashlib
import json
import os
import shutil
import subprocess as sp
import wave

import numpy as np

from .base import SR, AUDIO_DIR, EpisodioError


class Voz:
    def __init__(self, cfg: dict, engine: str | None = None):
        v = cfg["voz"]
        self.engine = engine or v.get("motor", "edge")
        if self.engine not in ("edge", "kokoro"):
            raise ValueError(f"motor de voz desconocido: {self.engine}")
        self.edge_voice = dict(v["voces"])
        self.edge_rate = dict(v["velocidad"])
        k = v.get("kokoro", {})
        self.kokoro_voice = dict(k.get("voces", {"en": "am_fenrir", "es": "em_alex"}))
        self.kokoro_speed = k.get("velocidad", 0.9)
        self.kokoro_url = k.get("url", "http://127.0.0.1:7860/")

    def huella(self, scenes) -> str:
        if self.engine == "edge":
            motor = ["edge", self.edge_voice, self.edge_rate]
        else:
            motor = ["kokoro", self.kokoro_voice, self.kokoro_speed]
        payload = json.dumps([[p for s in scenes for p in s["pieces"]], motor], ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def synth(self, text, lang, path_wav, ff):
        if self.engine == "edge":
            import edge_tts
            mp3 = path_wav + ".mp3"

            if not any(ch.isalnum() for ch in text):
                raise EpisodioError(f"Texto sin nada que leer en voz ({lang}): {text!r}")

            async def _go():
                await edge_tts.Communicate(text, self.edge_voice[lang], rate=self.edge_rate[lang]).save(mp3)
            for intento in range(3):   # el servicio de Microsoft a veces responde sin audio
                try:
                    asyncio.run(_go())
                    break
                except edge_tts.exceptions.NoAudioReceived:
                    if intento == 2:
                        raise EpisodioError(
                            f"edge-tts no devolvió audio para ({lang}, voz {self.edge_voice[lang]}, "
                            f"velocidad {self.edge_rate[lang]}): {text!r}. Revisa el texto, la voz y la velocidad "
                            "en config.json, o tu conexión a internet.")
                    time.sleep(1.5 * (intento + 1))
            sp.run([ff, "-y", "-loglevel", "error", "-i", mp3, "-ac", "1", "-ar", str(SR),
                    "-sample_fmt", "s16", path_wav], check=True)
            os.remove(mp3)
            return {"engine": "edge-tts", "voice": self.edge_voice[lang], "rate": self.edge_rate[lang]}
        from gradio_client import Client
        kc = Client(self.kokoro_url)
        res = kc.predict(voice_name=self.kokoro_voice[lang], text=text, format="wav",
                         speed=self.kokoro_speed, api_name="/generate_tts_with_logs")
        shutil.copy(res[0], path_wav)
        return {"engine": "kokoro", "voice": self.kokoro_voice[lang], "speed": self.kokoro_speed}


def _to_sr(x, sr_in):
    if sr_in == SR:
        return x
    n_out = int(round(len(x) * SR / sr_in))
    return np.interp(np.linspace(0, len(x) - 1, n_out), np.arange(len(x)), x).astype(np.float32)


def trim(x):
    idx = np.where(np.abs(x) > 0.02)[0]
    pad = int(0.03 * SR)
    return x[max(0, idx[0] - pad): idx[-1] + pad] if len(idx) else x


def _leer_wav(path):
    with wave.open(path) as wf:
        sr_in, ch, sw = wf.getframerate(), wf.getnchannels(), wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())
    if sw != 2:
        raise RuntimeError(f"se esperaba wav de 16 bits, llegó de {sw * 8}")
    x = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return _to_sr(x, sr_in)


def audio_dir(numero: str, engine: str) -> str:
    from . import estado
    return os.path.join(AUDIO_DIR, f"audio_{estado.prefijo()}ep{numero}_app_{engine}")


def generar_clips(scenes, voz: Voz, numero: str, ff, log=print) -> dict:
    """Un clip por (idioma, texto). Caché en <contenido>/audio/audio_epNN_app_<motor>/ con huella."""
    d = audio_dir(numero, voz.engine)
    os.makedirs(d, exist_ok=True)
    fp = voz.huella(scenes)
    fp_file = os.path.join(d, "_fingerprint.txt")
    if not (os.path.exists(fp_file) and open(fp_file).read() == fp):
        for f in os.listdir(d):
            os.remove(os.path.join(d, f))
        with open(fp_file, "w") as f:
            f.write(fp)
    clips, n = {}, 0
    for s in scenes:
        for lang, text in s["pieces"]:
            key = (lang, text)
            if key in clips:
                continue
            if lang == "pause":
                clips[key] = np.zeros(int(float(text) * SR), dtype=np.float32)
                continue
            base = os.path.join(d, f"{n:02d}_{lang}")
            wav_p, meta_p = base + ".wav", base + ".json"
            if not (os.path.exists(wav_p) and os.path.exists(meta_p)):
                log(f"voz {lang}: {text}")
                meta = voz.synth(text, lang, wav_p, ff)
                meta.update({"text": text, "lang": lang})
                with open(meta_p, "w", encoding="utf-8") as f:
                    json.dump(meta, f, ensure_ascii=False, indent=2)
            clips[key] = trim(_leer_wav(wav_p))
            n += 1
    return clips


def linea_de_tiempo(scenes, clips, cfg, musica: bool) -> float:
    d = cfg["duraciones"]
    gap, tail = d["gap"], d["cola"]
    beat = 60 / cfg["musica"]["bpm"]
    t0 = 0.0
    for s in scenes:
        s["start"] = t0
        off, s["piece_starts"], s["piece_durs"] = 0.0, [], []
        for lang, text in s["pieces"]:
            s["piece_starts"].append(off)
            s["piece_durs"].append(len(clips[(lang, text)]) / SR)
            off += len(clips[(lang, text)]) / SR + gap
        s["dur"] = max(s["min"], off - gap + tail)
        if musica:   # cada escena dura un número entero de pulsos
            s["dur"] = float(np.ceil(s["dur"] / beat - 1e-6) * beat)
        t0 += s["dur"]
    return t0


def _tone(freq, dur, gain, decay=14.0):
    tt = np.arange(int(dur * SR)) / SR
    return (gain * np.sin(2 * np.pi * freq * tt) * np.exp(-decay * tt)).astype(np.float32)


def _musica(n_samples, total, bpm):
    """Bombo, hi-hat, bajo y acordes (Am F C G). Sintética, sin derechos."""
    beat = 60 / bpm
    mus = np.zeros(n_samples, dtype=np.float32)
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
    acordes = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    for b in range(int(total / beat) + 1):
        at, ch = b * beat, acordes[(b // 4) % 4]
        put(at, kick)
        put(at + beat / 2, hat)
        put(at, nota(ch[0] / 2, beat * 0.45, 0.45, 5))
        put(at + beat / 2, nota(ch[0] / 2, beat * 0.4, 0.30, 7))
        for f in ch:
            put(at + beat / 2, nota(f, beat * 0.5, 0.12, 9))
        put(at + beat * 0.75, nota(ch[b % 3] * 2, beat * 0.3, 0.14, 12))
    return mus


def mezclar(scenes, clips, total, cfg, musica: bool, log=print) -> np.ndarray:
    audio = np.zeros(int((total + 1) * SR), dtype=np.float32)

    def add(at, x):
        i = int(at * SR)
        if i < len(audio):
            audio[i:i + len(x)] += x[:len(audio) - i]

    rng = np.random.default_rng(7)
    for s in scenes:
        for (lang, text), ps in zip(s["pieces"], s["piece_starts"]):
            add(s["start"] + ps, clips[(lang, text)])
        # sonido de transición: silbido, soplido grave o barrido ascendente (rota igual que el efecto visual)
        tipo = s.get("wipe", 0)
        m = int(0.32 * SR)
        env = np.sin(np.linspace(0, np.pi, m)) ** 2
        if tipo == 1:
            noise = np.convolve(rng.standard_normal(m).astype(np.float32), np.ones(40, dtype=np.float32) / 40, mode="same")
            add(s["start"], 0.22 * noise * env / (np.abs(noise).max() + 1e-6))
        elif tipo == 2:
            tc = np.arange(m) / SR
            add(s["start"], (0.10 * np.sin(2 * np.pi * (400 * tc + 1500 * tc ** 2)) * env).astype(np.float32))
        else:
            noise = np.convolve(rng.standard_normal(m).astype(np.float32), np.ones(10, dtype=np.float32) / 10, mode="same")
            add(s["start"], 0.12 * noise * env / (np.abs(noise).max() + 1e-6))

    tt = np.arange(int(0.4 * SR)) / SR
    add(0.0, (0.30 * np.sin(2 * np.pi * (140 * np.exp(-6 * tt) + 40) * tt) * np.exp(-9 * tt)).astype(np.float32))
    for s in scenes:
        if s["kind"] in ("word", "word_l"):
            r, e = s.get("reveal_idx", 1), s.get("ex_idx", 2)
            add(s["start"] + s["piece_starts"][r] + 0.5, _tone(1320, 0.25, 0.10))   # ding: traducción
            add(s["start"] + s["piece_starts"][e], _tone(880, 0.18, 0.07, 20.0))    # tick: ejemplo
        if s["kind"] in ("cta", "hook", "word_l", "reto"):
            for k, (lg, tx) in enumerate(s["pieces"]):
                if lg == "pause":
                    pd = float(tx)
                    for j in range(int(pd)):
                        add(s["start"] + s["piece_starts"][k] + j, _tone(660, 0.12, 0.08, 25.0))
                    add(s["start"] + s["piece_starts"][k] + pd - 0.05, _tone(1320, 0.25, 0.09))

    if musica:
        voz = np.concatenate([c[np.abs(c) > 0.02] for c in clips.values()])
        voz_rms = np.sqrt(np.mean(voz ** 2))
        mus = _musica(len(audio), total, cfg["musica"]["bpm"])
        mus *= voz_rms * 10 ** (-18 / 20) / np.sqrt(np.mean(mus ** 2))   # 18 dB bajo la voz
        mus *= float(cfg["musica"].get("volumen", 1.0))
        env = np.ones_like(mus)
        for s in scenes:   # baja 5 dB más mientras suena inglés
            for (lang, text), ps in zip(s["pieces"], s["piece_starts"]):
                if lang == "en":
                    i = int((s["start"] + ps) * SR)
                    env[i:i + len(clips[(lang, text)])] = 10 ** (-5 / 20)
        k = int(0.15 * SR)
        env = np.convolve(np.pad(env, (k, k), mode="edge"), np.ones(k) / k, mode="same")[k:-k]
        env *= np.clip((total - np.arange(len(env)) / SR) / 0.6, 0, 1)   # salida suave
        audio += (mus * env).astype(np.float32)
        # subida de tensión en la cuenta regresiva y acorde al revelar la respuesta
        pd = float(scenes[0]["pieces"][-1][1])
        tt = np.arange(int(pd * SR)) / SR
        add(scenes[0]["piece_starts"][-1], (0.05 * np.sin(2 * np.pi * (300 * tt + 200 * tt ** 2)) * (tt / pd) ** 2).astype(np.float32))
        w1 = next(sc for sc in scenes if sc["kind"] in ("word", "word_l"))
        for f in (523.25, 659.25, 783.99):
            add(w1["start"] + w1["piece_starts"][w1.get("reveal_idx", 1)] + 0.5, _tone(f, 0.7, 0.07, 5.0))
        log(f"música: {20 * np.log10(np.sqrt(np.mean((mus * env) ** 2)) / voz_rms):.1f} dB respecto a la voz")
    log(f"pico de la mezcla antes de recortar: {np.abs(audio).max():.2f}")
    return np.clip(audio, -1, 1)


def guardar_wav(audio, path):
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())
