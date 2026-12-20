"""Envío de reels a TikTok como BORRADOR (Content Posting API, modo inbox/upload).

El video llega a la bandeja de TikTok (notificación en el móvil) y lo publicas tú con un toque.
No publica directo, así que no necesita la auditoría de TikTok. Solo usa el alcance `video.upload`.

Flujo:
  1. url_autorizacion()          -> abres la URL, autorizas, TikTok redirige a tu redirect_uri con ?code=...
  2. canjear_codigo(code)        -> guarda access/refresh token en app/tiktok_tokens.json (no va al repo)
  3. token_valido()              -> renueva el access token solo (dura 2 h; el refresh token 180 días)
  4. enviar_borrador(ruta_mp4)   -> init + subida por trozos; devuelve el publish_id
  5. estado_publicacion(id)      -> consulta el estado del envío

Credenciales (nunca en el repo): variables de entorno TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET y
TIKTOK_REDIRECT_URI, o el archivo local app/tiktok_credenciales.json (ignorado por git).

Desde la terminal (carpeta app):
    python tiktok.py enviar-hoy        # envía los reels de las carpetas con fecha <= hoy aún no enviados
    python tiktok.py enviar ruta.mp4   # envía un reel
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import http.server
import json
import os
import secrets
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from config import APP_DIR, ROOT_DIR, load_config

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"
SCOPE = "video.upload"

CRED_PATH = os.path.join(APP_DIR, "tiktok_credenciales.json")
TOKENS_PATH = os.path.join(APP_DIR, "tiktok_tokens.json")
ENVIADOS_PATH = os.path.join(APP_DIR, "tiktok_enviados.json")

MB = 1024 * 1024
CHUNK = 10 * MB          # trozos de 10 MB; el resto menor de 5 MB se une al último trozo
MIN_CHUNK = 5 * MB
MARGEN_RENOVAR_S = 300   # renovar si faltan menos de 5 min


class TikTokError(RuntimeError):
    pass


# ---------------------------------------------------------------- utilidades
def _leer_json(path: str, defecto):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def _guardar_json(path: str, data) -> None:
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def _http(method: str, url: str, headers: dict, data: bytes | None = None, timeout: int = 120):
    """(status, headers, body_bytes). Los errores HTTP devuelven su código en vez de lanzar."""
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()
    except urllib.error.URLError as e:
        raise TikTokError(f"no se pudo conectar con TikTok: {e.reason}")


def _json_http(method: str, url: str, headers: dict, data: bytes | None = None) -> dict:
    status, _, body = _http(method, url, headers, data)
    try:
        out = json.loads(body.decode("utf-8") or "{}")
    except ValueError:
        raise TikTokError(f"respuesta inesperada de TikTok (HTTP {status})")
    err = out.get("error")
    if isinstance(err, dict) and err.get("code") not in (None, "ok"):
        raise TikTokError(f"TikTok: {err.get('code')} - {err.get('message', '')} (log_id {err.get('log_id', '')})")
    if isinstance(err, str) and err:       # el endpoint OAuth responde {"error": "...", "error_description": "..."}
        raise TikTokError(f"TikTok: {err} - {out.get('error_description', '')}")
    if status >= 400:
        raise TikTokError(f"TikTok respondió HTTP {status}")
    return out


# ---------------------------------------------------------------- credenciales
def credenciales() -> dict:
    """client_key, client_secret y redirect_uri: entorno primero, luego archivo local."""
    f = _leer_json(CRED_PATH, {})
    c = {
        "client_key": os.environ.get("TIKTOK_CLIENT_KEY") or f.get("client_key", ""),
        "client_secret": os.environ.get("TIKTOK_CLIENT_SECRET") or f.get("client_secret", ""),
        "redirect_uri": os.environ.get("TIKTOK_REDIRECT_URI") or f.get("redirect_uri", ""),
    }
    return {k: str(v).strip() for k, v in c.items()}


def guardar_credenciales(client_key: str, client_secret: str, redirect_uri: str) -> None:
    _guardar_json(CRED_PATH, {"client_key": client_key.strip(), "client_secret": client_secret.strip(),
                              "redirect_uri": redirect_uri.strip()})


def _exigir_credenciales() -> dict:
    c = credenciales()
    faltan = [k for k, v in c.items() if not v]
    if faltan:
        raise TikTokError("faltan credenciales de TikTok: " + ", ".join(faltan))
    return c


# ---------------------------------------------------------------- OAuth
def es_loopback(uri: str) -> bool:
    """True si la redirect URI es de tipo «app de escritorio»: http://localhost:PUERTO o http://127.0.0.1:PUERTO."""
    u = urllib.parse.urlparse(uri)
    return u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1") and u.port is not None


def nuevo_verifier() -> str:
    return secrets.token_urlsafe(64)[:96]      # 43-128 caracteres permitidos por PKCE


def _challenge(verifier: str) -> str:
    # TikTok pide SHA-256 en HEXADECIMAL (no base64url como el RFC 7636).
    return hashlib.sha256(verifier.encode()).hexdigest()


def url_autorizacion(state: str | None = None, verifier: str | None = None) -> tuple[str, str]:
    """(url, state). Con redirect URI de escritorio (localhost) hay que pasar un verifier PKCE
    (nuevo_verifier()) y guardarlo para canjear_codigo."""
    c = _exigir_credenciales()
    state = state or secrets.token_urlsafe(16)
    p = {"client_key": c["client_key"], "scope": SCOPE, "response_type": "code",
         "redirect_uri": c["redirect_uri"], "state": state}
    if es_loopback(c["redirect_uri"]):
        if not verifier:
            raise TikTokError("con redirect URI de localhost hace falta un verifier PKCE")
        p.update(code_challenge=_challenge(verifier), code_challenge_method="S256")
    return f"{AUTH_URL}?{urllib.parse.urlencode(p)}", state


def esperar_callback(redirect_uri: str, state: str, timeout: int = 180) -> str:
    """Abre un servidor local de un solo uso en la redirect URI y devuelve el code cuando TikTok redirige."""
    u = urllib.parse.urlparse(redirect_uri)
    resultado: dict = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            g = urllib.parse.urlparse(self.path)
            if g.path.rstrip("/") != u.path.rstrip("/"):
                self.send_response(404)
                self.end_headers()
                return
            resultado["url"] = redirect_uri.split("?")[0] + "?" + g.query
            ok = "code=" in g.query
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(("<meta charset=utf-8><h2>%s</h2><p>Ya puedes cerrar esta pestaña y volver a la app.</p>"
                              % ("Cuenta autorizada" if ok else "TikTok no autorizó la cuenta")).encode())

        def log_message(self, *a):
            pass

    try:
        srv = http.server.HTTPServer((u.hostname, u.port), H)
    except OSError as e:
        raise TikTokError(f"no pude abrir {u.hostname}:{u.port} para recibir la respuesta de TikTok: {e}")
    srv.timeout = 1
    fin = time.time() + timeout
    try:
        while "url" not in resultado and time.time() < fin:
            srv.handle_request()
    finally:
        srv.server_close()
    if "url" not in resultado:
        raise TikTokError("se acabó el tiempo esperando la autorización de TikTok")
    return extraer_codigo(resultado["url"], state)


def extraer_codigo(texto: str, state_esperado: str | None = None) -> str:
    """Acepta la URL completa a la que redirigió TikTok (o solo el código) y devuelve el code."""
    texto = texto.strip()
    if "code=" not in texto and "error=" not in texto:
        return urllib.parse.unquote(texto)       # pegaron solo el código
    q = urllib.parse.parse_qs(urllib.parse.urlparse(texto).query)
    if "error" in q:
        raise TikTokError(f"TikTok rechazó la autorización: {q['error'][0]} {q.get('error_description', [''])[0]}")
    if state_esperado and q.get("state", [""])[0] != state_esperado:
        raise TikTokError("el parámetro state no coincide: vuelve a iniciar la autorización")
    if "code" not in q:
        raise TikTokError("la URL pegada no trae ?code=")
    return q["code"][0]


def _pedir_token(params: dict) -> dict:
    body = urllib.parse.urlencode(params).encode()
    r = _json_http("POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded",
                                        "Cache-Control": "no-cache"}, body)
    if "access_token" not in r:
        raise TikTokError("TikTok no devolvió access_token")
    ahora = int(time.time())
    return {
        "access_token": r["access_token"], "refresh_token": r.get("refresh_token", ""),
        "open_id": r.get("open_id", ""), "scope": r.get("scope", ""),
        "expira": ahora + int(r.get("expires_in", 7200)),
        "refresh_expira": ahora + int(r.get("refresh_expires_in", 180 * 86400)),
    }


def canjear_codigo(code: str, verifier: str | None = None) -> dict:
    c = _exigir_credenciales()
    p = {"client_key": c["client_key"], "client_secret": c["client_secret"], "code": code,
         "grant_type": "authorization_code", "redirect_uri": c["redirect_uri"]}
    if verifier:
        p["code_verifier"] = verifier
    t = _pedir_token(p)
    _guardar_json(TOKENS_PATH, t)
    return t


def renovar() -> dict:
    c = _exigir_credenciales()
    t = _leer_json(TOKENS_PATH, {})
    if not t.get("refresh_token"):
        raise TikTokError("no hay sesión de TikTok: autoriza la cuenta primero")
    if t.get("refresh_expira", 0) <= time.time():
        raise TikTokError("la autorización de TikTok caducó (180 días): autoriza de nuevo")
    nuevo = _pedir_token({"client_key": c["client_key"], "client_secret": c["client_secret"],
                          "grant_type": "refresh_token", "refresh_token": t["refresh_token"]})
    if not nuevo["refresh_token"]:
        nuevo["refresh_token"] = t["refresh_token"]
    _guardar_json(TOKENS_PATH, nuevo)        # el refresh token rota: siempre se guarda el nuevo
    return nuevo


def token_valido() -> str:
    t = _leer_json(TOKENS_PATH, {})
    if not t.get("access_token"):
        raise TikTokError("no hay sesión de TikTok: autoriza la cuenta primero")
    if t.get("expira", 0) - time.time() < MARGEN_RENOVAR_S:
        t = renovar()
    return t["access_token"]


def estado_sesion() -> dict:
    """Para la interfaz: {'conectado': bool, 'refresh_expira': date|None}."""
    t = _leer_json(TOKENS_PATH, {})
    ok = bool(t.get("refresh_token")) and t.get("refresh_expira", 0) > time.time()
    return {"conectado": ok,
            "refresh_expira": _dt.date.fromtimestamp(t["refresh_expira"]) if ok else None}


def cerrar_sesion() -> None:
    try:
        os.remove(TOKENS_PATH)
    except OSError:
        pass


# ---------------------------------------------------------------- envío
def plan_trozos(tamano: int) -> tuple[int, int]:
    """(chunk_size, total_chunk_count) según las reglas de TikTok: <5 MB en un solo trozo;
    si no, trozos de 10 MB y el resto (<10 MB) se une al último."""
    if tamano <= 0:
        raise TikTokError("el video está vacío")
    if tamano < MIN_CHUNK:
        return tamano, 1
    return CHUNK, max(1, tamano // CHUNK)


def enviar_borrador(ruta: str, token: str | None = None) -> str:
    """Sube el mp4 a la bandeja de TikTok. Devuelve el publish_id."""
    if not os.path.isfile(ruta):
        raise TikTokError(f"no existe el video: {ruta}")
    tamano = os.path.getsize(ruta)
    chunk, total = plan_trozos(tamano)
    token = token or token_valido()
    r = _json_http("POST", INIT_URL,
                   {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
                   json.dumps({"source_info": {"source": "FILE_UPLOAD", "video_size": tamano,
                                               "chunk_size": chunk, "total_chunk_count": total}}).encode())
    d = r.get("data") or {}
    url, pid = d.get("upload_url"), d.get("publish_id")
    if not url or not pid:
        raise TikTokError("TikTok no devolvió upload_url/publish_id")
    with open(ruta, "rb") as f:
        for i in range(total):
            ini = i * chunk
            fin = tamano - 1 if i == total - 1 else ini + chunk - 1   # el último lleva el resto
            datos = f.read(fin - ini + 1)
            status, _, body = _http("PUT", url, {
                "Content-Type": "video/mp4", "Content-Length": str(len(datos)),
                "Content-Range": f"bytes {ini}-{fin}/{tamano}"}, datos, timeout=600)
            esperado = 201 if i == total - 1 else 206
            if status not in (esperado, 200, 201, 206):
                raise TikTokError(f"falló la subida del trozo {i + 1}/{total} (HTTP {status})")
    return pid


def estado_publicacion(publish_id: str, token: str | None = None) -> dict:
    token = token or token_valido()
    r = _json_http("POST", STATUS_URL, {"Authorization": f"Bearer {token}",
                                        "Content-Type": "application/json; charset=UTF-8"},
                   json.dumps({"publish_id": publish_id}).encode())
    return r.get("data") or {}


ESTADOS_FINALES = ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED")


def esperar_estado(publish_id: str, token: str | None = None, timeout: int = 45, pausa: float = 3.0) -> dict:
    """Consulta el estado hasta que sea final o se acabe el tiempo. Devuelve el dict de TikTok
    (status: PROCESSING_UPLOAD, PROCESSING_DOWNLOAD, SEND_TO_USER_INBOX, PUBLISH_COMPLETE o FAILED;
    fail_reason si falló)."""
    token = token or token_valido()
    fin = time.time() + timeout
    d: dict = {}
    while True:
        d = estado_publicacion(publish_id, token)
        if d.get("status") in ESTADOS_FINALES or time.time() >= fin:
            return d
        time.sleep(pausa)


def enviar_y_verificar(ruta: str, token: str | None = None) -> tuple[str, dict]:
    """Envía el borrador, espera el estado de TikTok y solo lo registra como enviado si no falló."""
    token = token or token_valido()
    pid = enviar_borrador(ruta, token)
    d = esperar_estado(pid, token)
    if d.get("status") == "FAILED":
        raise TikTokError(f"TikTok rechazó el video: {d.get('fail_reason', 'sin motivo')}")
    marcar_enviado(ruta, pid)
    return pid, d


# ---------------------------------------------------------------- registro y calendario
def enviados() -> dict:
    """{ruta relativa a Videos: {'publish_id', 'fecha'}}"""
    return _leer_json(ENVIADOS_PATH, {})


def _clave(ruta: str) -> str:
    return os.path.relpath(ruta, ROOT_DIR).replace("\\", "/")


def marcar_enviado(ruta: str, publish_id: str) -> None:
    e = enviados()
    e[_clave(ruta)] = {"publish_id": publish_id, "fecha": _dt.datetime.now().isoformat(timespec="seconds")}
    _guardar_json(ENVIADOS_PATH, e)


def ya_enviado(ruta: str) -> bool:
    return _clave(ruta) in enviados()


def videos_del_calendario(cfg: dict | None = None, root: str | None = None,
                          hasta: _dt.date | None = None, solo_hoy: bool = False) -> list[dict]:
    """Reels de las carpetas por fecha (según formato_carpeta) con fecha <= hasta (hoy por defecto),
    en orden de fecha y nombre. Con solo_hoy, únicamente la carpeta de hoy.
    Cada entrada: fecha, ruta, nombre, enviado."""
    cfg = cfg or load_config()
    root = root or ROOT_DIR
    hoy = hasta or _dt.date.today()
    formato = cfg["calendario"]["formato_carpeta"]
    out = []
    if not os.path.isdir(root):
        return out
    for nombre in sorted(os.listdir(root)):
        carpeta = os.path.join(root, nombre)
        if not os.path.isdir(carpeta):
            continue
        try:
            d = _dt.datetime.strptime(nombre, formato).date()
        except ValueError:
            continue
        if d > hoy or (solo_hoy and d != hoy):
            continue
        for f in sorted(os.listdir(carpeta)):
            if f.lower().endswith(".mp4"):
                ruta = os.path.join(carpeta, f)
                out.append({"fecha": d, "ruta": ruta, "nombre": f, "enviado": ya_enviado(ruta)})
    return out


def enviar_pendientes(cfg: dict | None = None, solo_hoy: bool = False, log=print,
                      root: str | None = None) -> tuple[int, list[str]]:
    """Envía como borrador los reels vencidos aún no enviados. (enviados, errores).
    Se detiene en el primer error de sesión; los demás errores se anotan y sigue."""
    ok, errores = 0, []
    token = token_valido()
    for v in videos_del_calendario(cfg, root=root, solo_hoy=solo_hoy):
        if v["enviado"]:
            continue
        try:
            pid, _ = enviar_y_verificar(v["ruta"], token)
        except TikTokError as e:
            errores.append(f"{v['nombre']}: {e}")
            log(f"✗ {v['nombre']}: {e}")
            continue
        ok += 1
        log(f"✓ {v['nombre']} -> borrador ({pid})")
        time.sleep(11)    # el endpoint admite 6 solicitudes por minuto por usuario
    return ok, errores


def main(argv: list[str]) -> int:
    try:
        if len(argv) >= 2 and argv[1] == "enviar-hoy":
            ok, err = enviar_pendientes()
            print(f"{ok} enviados, {len(err)} con error")
            return 1 if err else 0
        if len(argv) >= 3 and argv[1] == "enviar":
            pid, d = enviar_y_verificar(argv[2])
            print("borrador enviado:", pid, d.get("status", ""))
            return 0
    except TikTokError as e:
        print("Error:", e)
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
