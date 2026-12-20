"""Pruebas del envío a TikTok (sin red: se simulan las llamadas HTTP). Desde app:  python -m unittest discover tests"""
import datetime as dt
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tiktok  # noqa: E402
from config import DEFAULTS  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.patches = [
            mock.patch.object(tiktok, "CRED_PATH", os.path.join(t, "cred.json")),
            mock.patch.object(tiktok, "TOKENS_PATH", os.path.join(t, "tokens.json")),
            mock.patch.object(tiktok, "ENVIADOS_PATH", os.path.join(t, "env.json")),
            mock.patch.object(tiktok, "ROOT_DIR", os.path.join(t, "Videos")),
            mock.patch.dict(os.environ, {"TIKTOK_CLIENT_KEY": "ck", "TIKTOK_CLIENT_SECRET": "cs",
                                         "TIKTOK_REDIRECT_URI": "https://ejemplo.com/cb"}),
        ]
        for p in self.patches:
            p.start()
        os.makedirs(tiktok.ROOT_DIR)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def video(self, carpeta, nombre, tam=1000):
        d = os.path.join(tiktok.ROOT_DIR, carpeta)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, nombre)
        with open(p, "wb") as f:
            f.write(b"x" * tam)
        return p


class TestOAuth(Base):
    def test_url_autorizacion(self):
        url, state = tiktok.url_autorizacion("abc")
        self.assertTrue(url.startswith("https://www.tiktok.com/v2/auth/authorize/?"))
        for parte in ("client_key=ck", "scope=video.upload", "response_type=code", "state=abc",
                      "redirect_uri=https%3A%2F%2Fejemplo.com%2Fcb"):
            self.assertIn(parte, url)
        self.assertNotIn("client_secret", url)

    def test_sin_credenciales(self):
        with mock.patch.dict(os.environ, {"TIKTOK_CLIENT_KEY": ""}):
            with self.assertRaises(tiktok.TikTokError):
                tiktok.url_autorizacion()

    def test_extraer_codigo(self):
        u = "https://ejemplo.com/cb?code=AB%2Acd&scopes=video.upload&state=s1"
        self.assertEqual(tiktok.extraer_codigo(u, "s1"), "AB*cd")
        self.assertEqual(tiktok.extraer_codigo("soloelcodigo"), "soloelcodigo")
        with self.assertRaises(tiktok.TikTokError):
            tiktok.extraer_codigo(u, "otro")
        with self.assertRaises(tiktok.TikTokError):
            tiktok.extraer_codigo("https://x.com/cb?error=access_denied&error_description=no")

    def test_canjear_y_renovar_rota_refresh(self):
        resp = lambda a, r: json.dumps({"access_token": a, "refresh_token": r, "open_id": "o", "scope": "video.upload",
                                        "expires_in": 7200, "refresh_expires_in": 86400}).encode()
        with mock.patch.object(tiktok, "_http", return_value=(200, {}, resp("a1", "r1"))) as h:
            tiktok.canjear_codigo("CODE")
            cuerpo = h.call_args[0][3].decode()
            self.assertIn("grant_type=authorization_code", cuerpo)
            self.assertIn("code=CODE", cuerpo)
        self.assertEqual(tiktok.token_valido(), "a1")          # vigente: no renueva
        t = tiktok._leer_json(tiktok.TOKENS_PATH, {})
        t["expira"] = time.time() - 1
        tiktok._guardar_json(tiktok.TOKENS_PATH, t)
        with mock.patch.object(tiktok, "_http", return_value=(200, {}, resp("a2", "r2"))) as h:
            self.assertEqual(tiktok.token_valido(), "a2")
            self.assertIn("grant_type=refresh_token", h.call_args[0][3].decode())
            self.assertIn("refresh_token=r1", h.call_args[0][3].decode())
        self.assertEqual(tiktok._leer_json(tiktok.TOKENS_PATH, {})["refresh_token"], "r2")

    def test_error_oauth(self):
        body = json.dumps({"error": "invalid_grant", "error_description": "caducó"}).encode()
        with mock.patch.object(tiktok, "_http", return_value=(400, {}, body)):
            with self.assertRaises(tiktok.TikTokError):
                tiktok.canjear_codigo("x")

    def test_sin_sesion(self):
        with self.assertRaises(tiktok.TikTokError):
            tiktok.token_valido()
        self.assertFalse(tiktok.estado_sesion()["conectado"])


class TestLoopback(Base):
    URI = "http://127.0.0.1:8765/callback/"

    def test_es_loopback(self):
        self.assertTrue(tiktok.es_loopback(self.URI))
        self.assertTrue(tiktok.es_loopback("http://localhost:9000/cb"))
        self.assertFalse(tiktok.es_loopback("https://ejemplo.com/cb"))
        self.assertFalse(tiktok.es_loopback("http://127.0.0.1/cb"))     # sin puerto

    def test_url_con_pkce_hex(self):
        import hashlib
        v = tiktok.nuevo_verifier()
        self.assertTrue(43 <= len(v) <= 128)
        with mock.patch.dict(os.environ, {"TIKTOK_REDIRECT_URI": self.URI}):
            url, _ = tiktok.url_autorizacion("s", v)
            self.assertIn("code_challenge=" + hashlib.sha256(v.encode()).hexdigest(), url)
            self.assertIn("code_challenge_method=S256", url)
            with self.assertRaises(tiktok.TikTokError):
                tiktok.url_autorizacion("s")                      # sin verifier

    def test_https_no_lleva_pkce(self):
        url, _ = tiktok.url_autorizacion("s")
        self.assertNotIn("code_challenge", url)

    def test_esperar_callback_recibe_el_code(self):
        import threading
        import urllib.request
        uri = "http://127.0.0.1:18765/callback/"

        def visita():
            time.sleep(0.5)
            urllib.request.urlopen(uri + "?code=XYZ&state=st", timeout=5).read()
        th = threading.Thread(target=visita)
        th.start()
        self.assertEqual(tiktok.esperar_callback(uri, "st", timeout=10), "XYZ")
        th.join()

    def test_canjear_envia_code_verifier(self):
        r = json.dumps({"access_token": "a", "refresh_token": "r"}).encode()
        with mock.patch.object(tiktok, "_http", return_value=(200, {}, r)) as h:
            tiktok.canjear_codigo("C", "VER")
        self.assertIn("code_verifier=VER", h.call_args[0][3].decode())


class TestEnvio(Base):
    def test_plan_trozos(self):
        self.assertEqual(tiktok.plan_trozos(1000), (1000, 1))
        self.assertEqual(tiktok.plan_trozos(5 * tiktok.MB), (tiktok.CHUNK, 1))
        self.assertEqual(tiktok.plan_trozos(25 * tiktok.MB), (tiktok.CHUNK, 2))
        self.assertEqual(tiktok.plan_trozos(30 * tiktok.MB), (tiktok.CHUNK, 3))

    def test_enviar_un_trozo(self):
        p = self.video("2026-12-20", "reel_01_a.mp4", 1000)
        init = json.dumps({"data": {"publish_id": "P1", "upload_url": "https://u/x"}, "error": {"code": "ok"}}).encode()
        llamadas = []

        def http(m, url, h, data=None, timeout=0):
            llamadas.append((m, url, h, data))
            return (200, {}, init) if m == "POST" else (201, {}, b"")
        with mock.patch.object(tiktok, "_http", side_effect=http):
            self.assertEqual(tiktok.enviar_borrador(p, "TOK"), "P1")
        self.assertEqual(llamadas[0][2]["Authorization"], "Bearer TOK")
        self.assertEqual(json.loads(llamadas[0][3])["source_info"],
                         {"source": "FILE_UPLOAD", "video_size": 1000, "chunk_size": 1000, "total_chunk_count": 1})
        self.assertEqual(llamadas[1][2]["Content-Range"], "bytes 0-999/1000")

    def test_ultimo_trozo_lleva_el_resto(self):
        tam = 25 * tiktok.MB
        p = self.video("2026-12-20", "reel_02_b.mp4", tam)
        init = json.dumps({"data": {"publish_id": "P2", "upload_url": "https://u/x"}}).encode()
        rangos = []

        def http(m, url, h, data=None, timeout=0):
            if m == "POST":
                return 200, {}, init
            rangos.append(h["Content-Range"])
            self.assertEqual(len(data), int(h["Content-Length"]))
            return (201 if h["Content-Range"].endswith(f"-{tam - 1}/{tam}") else 206), {}, b""
        with mock.patch.object(tiktok, "_http", side_effect=http):
            tiktok.enviar_borrador(p, "T")
        self.assertEqual(rangos, [f"bytes 0-{10 * tiktok.MB - 1}/{tam}", f"bytes {10 * tiktok.MB}-{tam - 1}/{tam}"])

    def test_error_de_tiktok_en_init(self):
        p = self.video("2026-12-20", "r.mp4")
        body = json.dumps({"error": {"code": "scope_not_authorized", "message": "m", "log_id": "L"}}).encode()
        with mock.patch.object(tiktok, "_http", return_value=(403, {}, body)):
            with self.assertRaisesRegex(tiktok.TikTokError, "scope_not_authorized"):
                tiktok.enviar_borrador(p, "T")


class TestEstado(Base):
    def test_esperar_estado_hasta_final(self):
        r = iter([{"status": "PROCESSING_UPLOAD"}, {"status": "SEND_TO_USER_INBOX"}])
        with mock.patch.object(tiktok, "estado_publicacion", side_effect=lambda *a: next(r)), \
                mock.patch.object(tiktok.time, "sleep"):
            self.assertEqual(tiktok.esperar_estado("P", "T")["status"], "SEND_TO_USER_INBOX")

    def test_fallo_no_se_registra(self):
        p = self.video("2026-12-20", "f.mp4")
        with mock.patch.object(tiktok, "enviar_borrador", return_value="P"), \
                mock.patch.object(tiktok, "esperar_estado", return_value={"status": "FAILED", "fail_reason": "x"}):
            with self.assertRaisesRegex(tiktok.TikTokError, "x"):
                tiktok.enviar_y_verificar(p, "T")
        self.assertFalse(tiktok.ya_enviado(p))

    def test_exito_se_registra(self):
        p = self.video("2026-12-20", "g.mp4")
        with mock.patch.object(tiktok, "enviar_borrador", return_value="P"), \
                mock.patch.object(tiktok, "esperar_estado", return_value={"status": "SEND_TO_USER_INBOX"}):
            tiktok.enviar_y_verificar(p, "T")
        self.assertTrue(tiktok.ya_enviado(p))


class TestCalendario(Base):
    def test_videos_y_pendientes(self):
        a = self.video("2026-12-19", "a.mp4")
        b = self.video("2026-12-20", "b.mp4")
        self.video("2026-12-21", "futuro.mp4")
        self.video("videos descartados", "x.mp4")
        hoy = dt.date(2026, 12, 20)
        tiktok.marcar_enviado(a, "P")
        v = tiktok.videos_del_calendario(DEFAULTS, hasta=hoy)
        self.assertEqual([(x["nombre"], x["enviado"]) for x in v], [("a.mp4", True), ("b.mp4", False)])
        self.assertEqual([x["nombre"] for x in tiktok.videos_del_calendario(DEFAULTS, hasta=hoy, solo_hoy=True)], ["b.mp4"])

    def test_enviar_pendientes_registra_y_sigue_tras_error(self):
        self.video("2026-12-19", "a.mp4")
        self.video("2026-12-19", "b.mp4")
        hoy = dt.date(2026, 12, 20)
        r = iter([tiktok.TikTokError("boom"), "P2"])

        def envia(ruta, token):
            x = next(r)
            if isinstance(x, Exception):
                raise x
            return x
        # versión directa: fijar «hoy» con un reloj simulado
        with mock.patch.object(tiktok, "token_valido", return_value="T"), \
                mock.patch.object(tiktok, "enviar_borrador", side_effect=envia), \
                mock.patch.object(tiktok, "esperar_estado", return_value={"status": "SEND_TO_USER_INBOX"}), \
                mock.patch.object(tiktok.time, "sleep"), \
                mock.patch.object(tiktok._dt, "date", wraps=dt.date) as d:
            d.today.return_value = hoy
            ok, err = tiktok.enviar_pendientes(DEFAULTS, log=lambda *_: None)
        self.assertEqual(ok, 1)
        self.assertEqual(len(err), 1)
        self.assertTrue(tiktok.ya_enviado(os.path.join(tiktok.ROOT_DIR, "2026-12-19", "b.mp4")))
        self.assertFalse(tiktok.ya_enviado(os.path.join(tiktok.ROOT_DIR, "2026-12-19", "a.mp4")))


if __name__ == "__main__":
    unittest.main()
