"""Testes automatizados completos do servidor local e banco SQLite do DEX0199.

Executa contra servidores reais em porta efemera com bancos temporarios,
sem warnings e sem deixar arquivos temporarios no repositorio.
    python -B server/test_server.py
"""

import http.client
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from urllib.error import HTTPError
from urllib.request import Request, urlopen

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import servicos as S  # noqa: E402
from db import Banco, backup_automatico  # noqa: E402
from dex_server import CONFIG_PADRAO, criar_servidor  # noqa: E402

KEY = "chave-teste"


class TestDEX0199(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "teste.db")
        self.banco = Banco(self.db_path)
        self.banco.inicializar(demo=True)
        cfg = dict(CONFIG_PADRAO, host="127.0.0.1", porta=0, api_key=KEY, rate_limit=False)
        self.srv = criar_servidor(cfg, self.banco)
        self.porta = self.srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.porta}"
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()
        self.admin_cookie = self.login_admin("admin", "admin")

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.banco.close()
        self.tmpdir.cleanup()

    def req_full(self, metodo, path, body=None, headers=None, raw_body=None, content_type="application/json"):
        h = dict(headers or {})
        data = None
        if raw_body is not None:
            data = raw_body
            if content_type is not None and "Content-Type" not in h:
                h["Content-Type"] = content_type
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            if "Content-Type" not in h:
                h["Content-Type"] = content_type
        r = Request(self.base + path, data=data, headers=h, method=metodo)
        try:
            with urlopen(r, timeout=5) as resp:
                raw = resp.read()
                hdrs = dict(resp.headers.items())
                set_cookies = resp.headers.get_all("Set-Cookie") or []
                return resp.status, raw, hdrs, set_cookies
        except HTTPError as e:
            try:
                raw = e.read()
                hdrs = dict(e.headers.items())
                set_cookies = e.headers.get_all("Set-Cookie") or []
                return e.code, raw, hdrs, set_cookies
            finally:
                e.close()

    def req(self, metodo, path, body=None, headers=None, raw_body=None, content_type="application/json"):
        st, raw, _, _ = self.req_full(metodo, path, body=body, headers=headers,
                                      raw_body=raw_body, content_type=content_type)
        if not raw:
            return st, {}
        try:
            return st, json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return st, {"raw": raw}

    def login_admin(self, usuario="admin", senha="admin"):
        st, raw, _, cookies = self.req_full(
            "POST", "/api/admin/auth/login",
            body={"usuario": usuario, "senha": senha},
            headers={"X-Requested-With": "DEX0199"},
        )
        self.assertEqual(st, 200, raw)
        for ck in cookies:
            if ck.startswith("dex_admin_session="):
                return ck.split(";", 1)[0]
        self.fail("Cookie dex_admin_session nao retornado no login admin")

    def kh(self, token=None, disp="cyd-01", escola_id=None):
        h = {"X-Api-Key": KEY, "X-Dispositivo": disp}
        if token:
            h["X-Sessao"] = token
        if escola_id is not None:
            h["X-Escola-Id"] = str(escola_id)
        return h

    def ah(self, cookie=None, csrf=True):
        h = {"Cookie": cookie or self.admin_cookie}
        if csrf:
            h["X-Requested-With"] = "DEX0199"
        return h

    def login(self, tag="4D:87:4E:07", disp="cyd-01", escola_id=None):
        st, d = self.req("POST", "/api/kiosk/login", {"tag": tag}, self.kh(disp=disp, escola_id=escola_id))
        self.assertEqual(st, 200, d)
        return d

    # ------------------------------------------------------------------
    # 01 - Ping, seguranca HTTP, CSP, 405, 415 e fuzzing
    # ------------------------------------------------------------------
    def test_01_ping_seguranca_http_csp_e_fuzzing(self):
        st, raw, hdrs, _ = self.req_full("GET", "/api/ping")
        self.assertEqual(st, 200)
        self.assertTrue(json.loads(raw)["ok"])
        self.assertEqual(hdrs.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(hdrs.get("X-Frame-Options"), "DENY")
        self.assertEqual(hdrs.get("Referrer-Policy"), "no-referrer")
        self.assertNotIn("Access-Control-Allow-Origin", hdrs)

        # HTML servido com CSP estrito e zero handlers inline (SEC-04 / FE-01)
        st, html_bytes, hdrs, _ = self.req_full("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn("script-src 'self'", hdrs.get("Content-Security-Policy", ""))
        html = html_bytes.decode("utf-8")
        _, js_bytes, _, _ = self.req_full("GET", "/static/app.js")
        js = js_bytes.decode("utf-8")
        for proibido in ("onclick=", "onchange=", "oninput=", "onsubmit="):
            self.assertNotIn(proibido, html.lower(), f"Inline handler em index.html: {proibido}")
            self.assertNotIn(proibido, js.lower(), f"Inline handler em app.js: {proibido}")

        # Painel exige cookie (sem WWW-Authenticate Basic)
        st, _, hdrs, _ = self.req_full("GET", "/api/admin/resumo")
        self.assertEqual(st, 401)
        self.assertNotIn("WWW-Authenticate", hdrs)

        # ?key= na query string e rejeitado (BE-17)
        st, _ = self.req("GET", f"/api/kiosk/ping?key={KEY}")
        self.assertEqual(st, 401)

        # Metodo errado -> 405 com Allow
        st, _, hdrs, _ = self.req_full("DELETE", "/api/ping")
        self.assertEqual(st, 405)
        self.assertIn("GET", hdrs.get("Allow", ""))

        # Form-urlencoded rejeitado com 415 (SEC-10 / BE-07)
        st, _ = self.req("POST", "/api/kiosk/login", raw_body=b"tag=4D:87:4E:07",
                         headers=self.kh(), content_type="application/x-www-form-urlencoded")
        self.assertEqual(st, 415)

        # Fuzzing: UTF-8 invalido e JSON nao-objeto -> 400
        st, _ = self.req("POST", "/api/kiosk/login", raw_body=b"\xff\xfe", headers=self.kh())
        self.assertEqual(st, 400)
        st, _ = self.req("POST", "/api/kiosk/login", raw_body=b"[1,2,3]", headers=self.kh())
        self.assertEqual(st, 400)

        # Fuzzing: Content-Length invalido via socket/http.client -> 400
        conn_http = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        try:
            conn_http.putrequest("POST", "/api/kiosk/login")
            conn_http.putheader("Host", f"127.0.0.1:{self.porta}")
            conn_http.putheader("X-Api-Key", KEY)
            conn_http.putheader("Content-Type", "application/json")
            conn_http.putheader("Content-Length", "abc")
            conn_http.endheaders()
            resp = conn_http.getresponse()
            resp.read()
            self.assertEqual(resp.status, 400)
        finally:
            conn_http.close()

        # Autenticacao ANTES de ler corpo (SEC-12): sem API key + form-urlencoded retorna 401, nao 415
        st, _ = self.req("POST", "/api/kiosk/login", raw_body=b"a=1",
                         content_type="application/x-www-form-urlencoded")
        self.assertEqual(st, 401)

    # ------------------------------------------------------------------
    # 02 - Auth Admin (cookie HttpOnly, scrypt, CSRF, troca senha, rate limit)
    # ------------------------------------------------------------------
    def test_02_auth_admin_cookie_scrypt_csrf_e_rate_limit(self):
        # Login sem header anti-CSRF / Origin -> 403
        st, _ = self.req("POST", "/api/admin/auth/login", {"usuario": "admin", "senha": "admin"})
        self.assertEqual(st, 403)

        # Verifica atributo HttpOnly; SameSite=Strict no Set-Cookie e hash scrypt no banco
        st, _, _, cookies = self.req_full(
            "POST", "/api/admin/auth/login",
            body={"usuario": "admin", "senha": "admin"},
            headers={"X-Requested-With": "DEX0199"},
        )
        self.assertEqual(st, 200)
        ck2 = cookies[0]
        self.assertIn("HttpOnly", ck2)
        self.assertIn("SameSite=Strict", ck2)
        ck2_val = ck2.split(";", 1)[0]

        conn = self.banco.conectar()
        try:
            h = conn.execute("SELECT senha_hash FROM admin_conta WHERE usuario = 'admin'").fetchone()[0]
            self.assertTrue(h.startswith("scrypt$"))
        finally:
            conn.close()

        # /me funciona e sinaliza trocar_senha=True
        st, me = self.req("GET", "/api/admin/auth/me", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertTrue(me["admin"]["trocar_senha"])

        # Mutacao admin sem anti-CSRF -> 403
        st, _ = self.req("POST", "/api/admin/leitura", {"codigo": "DEX-0001"}, headers=self.ah(csrf=False))
        self.assertEqual(st, 403)

        # Mutacao admin com Origin same-origin (sem X-Requested-With) -> 200
        h_orig = {"Cookie": self.admin_cookie, "Origin": f"http://127.0.0.1:{self.porta}"}
        st, _ = self.req("POST", "/api/admin/leitura", {"codigo": "DEX-0001", "consumida": True}, headers=h_orig)
        self.assertEqual(st, 200)

        # Alterar senha invalida a 2a sessao antiga (ck2) e mantem a atual
        st, d = self.req("POST", "/api/admin/auth/senha",
                         {"senha_atual": "admin", "senha_nova": "novaSenha123!"}, headers=self.ah())
        self.assertEqual(st, 200, d)
        st, me2 = self.req("GET", "/api/admin/auth/me", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertFalse(me2["admin"]["trocar_senha"])
        st, _ = self.req("GET", "/api/admin/auth/me", headers=self.ah(cookie=ck2_val))
        self.assertEqual(st, 401)

        # Logout revoga cookie atual
        st, _ = self.req("POST", "/api/admin/auth/logout", {}, headers=self.ah())
        self.assertEqual(st, 200)
        st, _ = self.req("GET", "/api/admin/resumo", headers=self.ah())
        self.assertEqual(st, 401)

        # Rate limiter em servidor dedicado (login <= 3/min)
        cfg_rl = dict(CONFIG_PADRAO, host="127.0.0.1", porta=0, api_key=KEY,
                      rate_limit=True, rate_limit_login=3, rate_limit_geral=100)
        srv_rl = criar_servidor(cfg_rl, self.banco)
        th_rl = threading.Thread(target=srv_rl.serve_forever, daemon=True)
        th_rl.start()
        try:
            url_rl = f"http://127.0.0.1:{srv_rl.server_address[1]}/api/admin/auth/login"
            codigos = []
            for _ in range(4):
                r = Request(url_rl, data=json.dumps({"usuario": "admin", "senha": "errada"}).encode(),
                            headers={"Content-Type": "application/json", "X-Requested-With": "DEX0199"}, method="POST")
                try:
                    with urlopen(r, timeout=5) as resp:
                        codigos.append(resp.status)
                except HTTPError as e:
                    codigos.append(e.code)
                    e.close()
            self.assertEqual(codigos, [401, 401, 401, 429])
        finally:
            srv_rl.shutdown()
            srv_rl.server_close()

    # ------------------------------------------------------------------
    # 03 - Login kiosk, normalizacao UID (BE-12) e vinculo dispositivo (SEC-16)
    # ------------------------------------------------------------------
    def test_03_login_kiosk_normalizacao_e_dispositivo(self):
        # BE-12: UID 4/7/10 bytes normaliza; "2026" NAO vira "20:26"
        self.assertEqual(S.normalizar_uid("4d874e07"), "4D:87:4E:07")
        self.assertEqual(S.normalizar_uid("04a1b2c3d4e5f6"), "04:A1:B2:C3:D4:E5:F6")
        self.assertEqual(S.normalizar_uid("2026"), "2026")
        self.assertEqual(S.normalizar_uid("DEX-0001"), "DEX-0001")

        # Cracha invalido
        st, _ = self.req("POST", "/api/kiosk/login", {"tag": "FF:FF:FF:FF"}, self.kh())
        self.assertEqual(st, 403)

        # Login professor com UID sem dois-pontos
        d = self.login("4d874e07", disp="cyd-01")
        self.assertEqual(d["perfil"], "PROFESSOR")
        tok = d["token"]

        # Mesmo dispositivo OK
        st, s = self.req("GET", "/api/kiosk/sessao", headers=self.kh(tok, disp="cyd-01"))
        self.assertEqual(st, 200)
        self.assertEqual(s["usuario"]["tipo"], "docente")

        # Outro dispositivo rejeitado (SEC-16)
        st, _ = self.req("GET", "/api/kiosk/sessao", headers=self.kh(tok, disp="cyd-02"))
        self.assertEqual(st, 401)

        # Logout revoga token
        st, _ = self.req("POST", "/api/kiosk/logout", {}, self.kh(tok, disp="cyd-01"))
        self.assertEqual(st, 200)
        st, _ = self.req("GET", "/api/kiosk/sessao", headers=self.kh(tok, disp="cyd-01"))
        self.assertEqual(st, 401)

    # ------------------------------------------------------------------
    # 04 - Camera fila leituras, consumida e protecao XSS em codigos (SEC-04)
    # ------------------------------------------------------------------
    def test_04_camera_leituras_consumida_e_xss(self):
        # Bloqueio XSS/metacaracteres em codigos (SEC-04)
        for cod_ruim in ("<script>alert(1)</script>", "DEX' OR 1=1", "A\nB", "x" * 65):
            st, _ = self.req("POST", "/api/camera/leitura", {"codigo": cod_ruim, "origem": "qr"}, self.kh(disp="s3-01"))
            self.assertEqual(st, 400, cod_ruim)

        # Leitura normal + deduplicacao 2s
        st, d = self.req("POST", "/api/camera/leitura",
                         {"codigo": "DEX-0001", "origem": "qr", "dispositivo": "s3-01"},
                         self.kh(disp="s3-01"))
        self.assertEqual(st, 200)
        st, d2 = self.req("POST", "/api/camera/leitura",
                          {"codigo": "DEX-0001", "origem": "qr", "dispositivo": "s3-01"},
                          self.kh(disp="s3-01"))
        self.assertTrue(d2.get("duplicada"))

        # Kiosk consome leitura
        st, r = self.req("GET", "/api/kiosk/leitura", headers=self.kh())
        self.assertEqual(st, 200)
        self.assertEqual(r["codigo"], "DEX-0001")

        # Leitura com consumida=True nao entra na fila pendente
        st, dc = self.req("POST", "/api/camera/leitura",
                          {"codigo": "DEX-0002", "origem": "qr", "consumida": True},
                          self.kh(disp="s3-01"))
        self.assertEqual(st, 200)
        self.assertTrue(dc["consumida"])
        st, r2 = self.req("GET", "/api/kiosk/leitura", headers=self.kh())
        self.assertIsNone(r2["codigo"])

    # ------------------------------------------------------------------
    # 05 - Aula, turma_beneficiario, feedback OPCIONAL (POL-11) e DB-08/BE-14
    # ------------------------------------------------------------------
    def test_05_aula_feedback_opcional_turma_e_reabertura(self):
        tok_prof = self.login("4D:87:4E:07")["token"]

        # Emprestimo bancada sem aula -> 409
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada"},
                         self.kh(tok_prof))
        self.assertEqual(st, 409)

        # Inicia aula e empresta com turma_beneficiario opcional
        st, d = self.req("POST", "/api/kiosk/aula/iniciar", {}, self.kh(tok_prof))
        self.assertEqual(st, 200)
        aula_id = d["aula"]["id"]

        st, d = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada",
                          "turma_beneficiario": "2o Ano B - Bancada 3"},
                         self.kh(tok_prof))
        self.assertEqual(st, 200, d)
        self.assertEqual(d["turma_beneficiario"], "2o Ano B - Bancada 3")

        st, emps = self.req("GET", "/api/admin/emprestimos", headers=self.ah())
        self.assertEqual(emps["emprestimos"][0]["turma_beneficiario"], "2o Ano B - Bancada 3")

        # Tentar encerrar com pendencia sem decisao -> 409
        st, d = self.req("POST", "/api/kiosk/aula/encerrar", {}, self.kh(tok_prof))
        self.assertEqual(st, 409)
        self.assertEqual(d["pendencias"], 1)

        # Devolver e encerrar SEM feedback (feedback opcional! POL-11) -> 200!
        st, d = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada"},
                         self.kh(tok_prof))
        self.assertEqual(st, 200)
        self.assertEqual(d["acao"], "devolvido")

        st, d = self.req("POST", "/api/kiosk/aula/encerrar", {}, self.kh(tok_prof))
        self.assertEqual(st, 200, d)
        self.assertEqual(d["decisao"], "sem_pendencia")

        # Trigger bloqueia reabrir aula encerrada (DB-08)
        conn = self.banco.conectar()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE experiencia SET status = 'aberta' WHERE id = ?", (aula_id,))
        finally:
            conn.close()

        # 2a aula com feedback + comentario + verificar BE-14 (sem duplicar linhas com 2 feedbacks)
        st, d = self.req("POST", "/api/kiosk/aula/iniciar", {}, self.kh(tok_prof))
        aula2_id = d["aula"]["id"]
        st, d = self.req("POST", "/api/kiosk/aula/encerrar",
                         {"feedback": 5, "comentario": "Turma muito engajada"}, self.kh(tok_prof))
        self.assertEqual(st, 200, d)

        conn = self.banco.conectar()
        try:
            conn.execute(
                """INSERT INTO feedback (uuid, pesquisa_id, usuario_id, experiencia_id, opcao_id, comentario, data)
                   VALUES ('fb-extra', 1, 3, ?, 4, 'Feedback extra', datetime('now','localtime'))""",
                (aula2_id,))
        finally:
            conn.close()

        st, aulas = self.req("GET", "/api/admin/aulas", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertEqual(aulas["total"], 2)
        self.assertEqual(len(aulas["aulas"]), 2)

    # ------------------------------------------------------------------
    # 06 - Monitor RBAC (POL-03 / SEC-11), alerta DB-01, revogacao BE-18/19
    # ------------------------------------------------------------------
    def test_06_monitor_rbac_alerta_db01_e_revogacao(self):
        tok_prof = self.login("4D:87:4E:07")["token"]
        tok_mon = self.login("C0:3E:35:5C")["token"]

        self.req("POST", "/api/kiosk/aula/iniciar", {}, self.kh(tok_prof))

        # Monitor sem autorizacao: nao pode cadastrar, nem iniciar conferencia, nem CASA
        st, _ = self.req("POST", "/api/kiosk/cadastrar",
                         {"codigo": "AA:BB:CC:DD", "origem": "nfc", "tipo_id": 1}, self.kh(tok_mon))
        self.assertEqual(st, 403)
        st, _ = self.req("POST", "/api/kiosk/conferencia/iniciar", {}, self.kh(tok_mon))
        self.assertEqual(st, 403)
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa"}, self.kh(tok_mon))
        self.assertEqual(st, 403)

        # Monitor sem autorizacao faz BANCADA -> alerta automatico na auditoria
        st, d = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0002", "origem": "qr", "modalidade": "bancada"}, self.kh(tok_mon))
        self.assertEqual(st, 200, d)
        self.assertTrue(d["alerta"])

        # Monitor nao pode auto-baixar proprio emprestimo via ocorrencia (SEC-11)
        st, _ = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-0002", "origem": "qr", "tipo": "danificado"}, self.kh(tok_mon))
        self.assertEqual(st, 403)

        # Reconhecer alerta grava em auditoria_reconhecimento (SEC-13)
        st, aud = self.req("GET", "/api/admin/auditoria?alertas=1", headers=self.ah())
        alerta_id = next(a["id"] for a in aud["auditoria"] if a["evento"] == "emprestimo_sem_autorizacao")
        st, _ = self.req("POST", f"/api/admin/auditoria/{alerta_id}/reconhecer",
                         {"justificativa": "Confirmado com docente"}, headers=self.ah())
        self.assertEqual(st, 200)
        conn = self.banco.conectar()
        try:
            rec = conn.execute("SELECT * FROM auditoria_reconhecimento WHERE auditoria_id = ?", (alerta_id,)).fetchone()
            self.assertIsNotNone(rec)
            self.assertEqual(rec["justificativa"], "Confirmado com docente")
        finally:
            conn.close()

        # DB-01: Monitor sem autorizacao offline com relogio_confiavel=0 e data antiga (2020)
        st, r = self.req("POST", "/api/sync/lote", {
            "dispositivo": "cyd-01",
            "eventos": [{
                "uuid": "ev-db01-old-clock",
                "op": "movimentar",
                "data": "2020-05-01 10:00:00",
                "relogio_confiavel": 0,
                "usuario_tag": "C0:3E:35:5C",
                "payload": {"codigo": "DEX-0003", "origem": "qr", "modalidade": "bancada", "operacao": "emprestar"},
            }],
        }, self.kh())
        self.assertEqual(st, 200, r)
        self.assertEqual(r["aplicados"], 1, r)

        # Professor autoriza monitor -> CASA e cadastro passam a funcionar
        st, _ = self.req("POST", "/api/kiosk/aula/autorizar", {"tag": "C0:3E:35:5C"}, self.kh(tok_prof))
        self.assertEqual(st, 200)
        st, d = self.req("POST", "/api/kiosk/cadastrar",
                         {"codigo": "11:22:33:44", "origem": "nfc", "tipo_id": 1}, self.kh(tok_mon))
        self.assertEqual(st, 200, d)

        # Encerrar aula (devolver_depois) revoga autorizacao do monitor (BE-19)
        st, _ = self.req("POST", "/api/kiosk/aula/encerrar", {"decisao": "devolver_depois"}, self.kh(tok_prof))
        self.assertEqual(st, 200)
        st, _ = self.req("POST", "/api/kiosk/cadastrar",
                         {"codigo": "22:33:44:55", "origem": "nfc", "tipo_id": 1}, self.kh(tok_mon))
        self.assertEqual(st, 403)

    # ------------------------------------------------------------------
    # 07 - Modalidade CASA (BE-02), permite_casa=0 e bloqueio por atraso
    # ------------------------------------------------------------------
    def test_07_modalidade_casa_permite_casa_e_atrasado(self):
        tok_prof = self.login("4D:87:4E:07")["token"]
        self.req("POST", "/api/kiosk/aula/iniciar", {}, self.kh(tok_prof))

        # Multimetro #1 (DEX-0005) tem permite_casa=0 -> bloqueado em CASA, liberado em BANCADA
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0005", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))
        self.assertEqual(st, 403)
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0005", "origem": "qr", "modalidade": "bancada"}, self.kh(tok_prof))
        self.assertEqual(st, 200)

        # Emprestimo CASA com aula aberta -> experiencia_id DEVE ser NULL (BE-02)
        st, d = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0001", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))
        self.assertEqual(st, 200, d)
        conn = self.banco.conectar()
        try:
            emp = conn.execute("SELECT * FROM emprestimo_aberto WHERE item_fisico_id = 1").fetchone()
            self.assertIsNone(emp["experiencia_id"])
            # Forca atraso no emprestimo CASA
            passado = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
            conn.execute("UPDATE emprestimo_aberto SET prazo_devolucao = ? WHERE id = ?", (passado, emp["id"]))
        finally:
            conn.close()

        # Com atraso aberto, novo emprestimo CASA e bloqueado (403)
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))
        self.assertEqual(st, 403)

    # ------------------------------------------------------------------
    # 08 - removido_pendente (BE-03), ocorrencias FIFO (DB-02/03), DB-05/07, BE-09/13/15
    # ------------------------------------------------------------------
    def test_08_removido_pendente_ocorrencias_fifo_e_integridade(self):
        tok_prof = self.login("4D:87:4E:07")["token"]
        tok_mon = self.login("C0:3E:35:5C")["token"]

        # BE-03: empresta DEX-0002 -> remove (removido_pendente) -> 2a remocao 409 -> devolucao vira removido
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))
        self.assertEqual(st, 200)
        st, _ = self.req("DELETE", "/api/admin/itens/2", headers=self.ah())
        self.assertEqual(st, 200)
        st, _ = self.req("DELETE", "/api/admin/itens/2", headers=self.ah())
        self.assertEqual(st, 409)
        # DB-05: ocorrencia em removido_pendente bloqueada
        st, _ = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-0002", "origem": "qr", "tipo": "danificado"}, self.kh(tok_prof))
        self.assertEqual(st, 409)
        # Devolucao aceita removido_pendente e finaliza como removido
        st, d = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))
        self.assertEqual(st, 200, d)
        st, cons = self.req("GET", "/api/kiosk/consulta?codigo=DEX-0002", headers=self.kh(tok_prof))
        self.assertEqual(cons["item"]["estado"], "removido")

        # baixa_ocorrencia (nao mascara como devolucao!) + monitor bloqueado em 'encontrado'
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0003", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))
        self.assertEqual(st, 200)
        st, d = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-0003", "origem": "qr", "tipo": "perdido"}, self.kh(tok_prof))
        self.assertEqual(st, 200, d)
        st, hist = self.req("GET", "/api/admin/historico?tipo=baixa_ocorrencia", headers=self.ah())
        self.assertEqual(hist["total"], 1)

        st, _ = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-0003", "origem": "qr", "tipo": "encontrado"}, self.kh(tok_mon))
        self.assertEqual(st, 403)
        st, d = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-0003", "origem": "qr", "tipo": "encontrado"}, self.kh(tok_prof))
        self.assertEqual(st, 200, d)
        self.assertEqual(d["estado"], "disponivel")

        # DB-02 / DB-03: abatimento FIFO exato por quantidade
        st, o1 = self.req("POST", "/api/kiosk/ocorrencia",
                          {"codigo": "DEX-CX-JUMP", "origem": "qr", "tipo": "perdido", "quantidade": 5},
                          self.kh(tok_prof))
        self.assertEqual(st, 200)
        st, o2 = self.req("POST", "/api/kiosk/ocorrencia",
                          {"codigo": "DEX-CX-JUMP", "origem": "qr", "tipo": "furto", "quantidade": 3},
                          self.kh(tok_prof))
        self.assertEqual(st, 200)
        # Tentar encontrar 9 (saldo perdido aberto = 8) -> 409
        st, _ = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-CX-JUMP", "origem": "qr", "tipo": "encontrado", "quantidade": 9},
                         self.kh(tok_prof))
        self.assertEqual(st, 409)
        # Encontrar 6 -> o1 fica 5/5 resolvida, o2 fica 1/3 parcial, estoque = 198/200
        st, _ = self.req("POST", "/api/kiosk/ocorrencia",
                         {"codigo": "DEX-CX-JUMP", "origem": "qr", "tipo": "encontrado", "quantidade": 6},
                         self.kh(tok_prof))
        self.assertEqual(st, 200)
        conn = self.banco.conectar()
        try:
            r1 = conn.execute("SELECT * FROM ocorrencia WHERE id = ?", (o1["ocorrencia_id"],)).fetchone()
            r2 = conn.execute("SELECT * FROM ocorrencia WHERE id = ?", (o2["ocorrencia_id"],)).fetchone()
            t_j = conn.execute("SELECT qntd_disponivel FROM item_tipo WHERE codigo = 'DEX-CX-JUMP'").fetchone()
            self.assertEqual((r1["quantidade_resolvida"], r1["status_resolucao"], r1["resolucao"]),
                             (5, "resolvida", "Item encontrado"))
            self.assertIsNotNone(r1["resolvida_por"])
            self.assertEqual((r2["quantidade_resolvida"], r2["status_resolucao"]), (1, "parcial"))
            self.assertEqual(t_j["qntd_disponivel"], 198)

            # DB-07: trigger bloqueia movimentacao/ocorrencia por quantidade em tipo individual (id=1)
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    """INSERT INTO movimentacao_quantidade (uuid, item_tipo_id, tipo, quantidade, usuario_id, data)
                       VALUES ('mv-bad', 1, 'emprestimo', 1, 2, datetime('now','localtime'))""")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    """INSERT INTO ocorrencia (uuid, item_tipo_id, quantidade, tipo, registrado_por, data)
                       VALUES ('oc-bad', 1, 1, 'perdido', 2, datetime('now','localtime'))""")
        finally:
            conn.close()

        # BE-09: item com 2 ocorrencias abertas so volta a disponivel quando ambas forem resolvidas
        st, oa = self.req("POST", "/api/kiosk/ocorrencia",
                          {"codigo": "DEX-0004", "origem": "qr", "tipo": "danificado"}, self.kh(tok_prof))
        st, ob = self.req("POST", "/api/kiosk/ocorrencia",
                          {"codigo": "DEX-0004", "origem": "qr", "tipo": "outro"}, self.kh(tok_prof))
        st, _ = self.req("POST", f"/api/admin/ocorrencias/{oa['ocorrencia_id']}/resolver",
                         {"acao": "retornar", "texto": "Teste 1"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, cons = self.req("GET", "/api/kiosk/consulta?codigo=DEX-0004", headers=self.kh(tok_prof))
        self.assertEqual(cons["item"]["estado"], "manutencao")
        st, _ = self.req("POST", f"/api/admin/ocorrencias/{ob['ocorrencia_id']}/resolver",
                         {"acao": "retornar", "texto": "Teste 2"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, cons = self.req("GET", "/api/kiosk/consulta?codigo=DEX-0004", headers=self.kh(tok_prof))
        self.assertEqual(cons["item"]["estado"], "disponivel")

        # BE-13: atualizar_item sem observacao preserva observacao; BE-15: salvar_tipo gera ajuste_inventario
        st, _ = self.req("PUT", "/api/admin/itens/1", {"observacao": "Cabo azul"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, _ = self.req("PUT", "/api/admin/itens/1", {"rotulo": "Arduino Uno #1 (Lab)"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, its = self.req("GET", "/api/admin/itens?busca=Arduino%20Uno%20%231", headers=self.ah())
        self.assertEqual(its["itens"][0]["observacao"], "Cabo azul")

        st, _ = self.req("PUT", "/api/admin/tipos/6",
                         {"nome": "Resistores (unid.)", "controla_quantidade": True, "codigo": "DEX-CX-RES",
                          "qntd_total": 500, "qntd_disponivel": 450, "permite_casa": True, "ativo": True},
                         headers=self.ah())
        self.assertEqual(st, 200)
        conn = self.banco.conectar()
        try:
            aj = conn.execute(
                "SELECT * FROM movimentacao_quantidade WHERE item_tipo_id = 6 AND tipo = 'ajuste_inventario'"
            ).fetchone()
            self.assertIsNotNone(aj)
            self.assertEqual(aj["quantidade"], 450)
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 09 - Imutabilidade de registro (SEC-13) e sanidade temporal (DB-04/SEC-09)
    # ------------------------------------------------------------------
    def test_09_imutabilidade_registro_e_sanidade_temporal(self):
        tok_prof = self.login("4D:87:4E:07")["token"]
        self.req("POST", "/api/kiosk/movimentar",
                 {"codigo": "DEX-0001", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))

        conn = self.banco.conectar()
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE registro SET observacao = 'adulterado' WHERE id = 1")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM registro WHERE id = 1")
            # Data futura 2099 bloqueada SEMPRE, mesmo com relogio_confiavel = 0 (SEC-09)
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    """INSERT INTO registro (uuid, tipo, data, item_fisico_id, usuario_id, relogio_confiavel)
                       VALUES ('reg-2099', 'cadastro', '2099-12-31 23:59:59', 1, 2, 0)""")
            # Data -200 dias aceita com relogio_confiavel = 1 (ferias escolares - DB-04)
            d200 = (datetime.now() - timedelta(days=200)).strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """INSERT INTO registro (uuid, tipo, data, item_fisico_id, usuario_id, relogio_confiavel)
                   VALUES ('reg-200d', 'cadastro', ?, 1, 2, 1)""", (d200,))
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # 10 - Sync snapshot ETag/304 (FW-11), ascii_para_display (SYNC-01) e case-insensitive (SYNC-02)
    # ------------------------------------------------------------------
    def test_10_sync_snapshot_etag_304_e_ascii(self):
        st, raw, hdrs, _ = self.req_full("GET", "/api/sync/snapshot", headers=self.kh())
        self.assertEqual(st, 200)
        etag = hdrs.get("ETag")
        self.assertTrue(etag)
        snap = json.loads(raw)
        self.assertIn("config", snap)
        self.assertIn("conferencia", snap)
        self.assertTrue(all("casa" in t for t in snap["tipos"]))
        self.assertTrue(all("tem_atraso" in u for u in snap["usuarios"]))

        # Requisicao com If-None-Match igual -> 304 Not Modified
        h304 = self.kh()
        h304["If-None-Match"] = etag
        st2, raw2, hdrs2, _ = self.req_full("GET", "/api/sync/snapshot", headers=h304)
        self.assertEqual(st2, 304)
        self.assertEqual(raw2, b"")
        self.assertEqual(hdrs2.get("ETag"), etag)

        # Modifica estado -> ETag muda e retorna 200
        tok_prof = self.login("4D:87:4E:07")["token"]
        self.req("POST", "/api/kiosk/movimentar",
                 {"codigo": "dex-0001", "origem": "qr", "modalidade": "casa"}, self.kh(tok_prof))  # SYNC-02 lowercase!
        st3, raw3, hdrs3, _ = self.req_full("GET", "/api/sync/snapshot", headers=h304)
        self.assertEqual(st3, 200)
        self.assertNotEqual(hdrs3.get("ETag"), etag)

        # SYNC-01: ascii_para_display limpa display mas preserva codigos intactos
        amostra = {"nome": "João Programação", "qr": "COD-ÇÃO-1", "nfc": "4D:87:4E:07", "msg": "Empréstimo concluído"}
        conv = S.ascii_para_display(amostra)
        self.assertEqual(conv["nome"], "Joao Programacao")
        self.assertEqual(conv["msg"], "Emprestimo concluido")
        self.assertEqual(conv["qr"], "COD-ÇÃO-1")

    # ------------------------------------------------------------------
    # 11 - Sync lote: limite 50, quarentena (SEC-01), ordenacao mista, devolucao_expressa
    # ------------------------------------------------------------------
    def test_11_sync_lote_quarentena_ordenacao_e_devolucao_expressa(self):
        # Mais de 50 eventos -> 400 (BE-08)
        st, _ = self.req("POST", "/api/sync/lote",
                         {"dispositivo": "cyd-01", "eventos": [{"uuid": f"u-{i}", "op": "aula_iniciar"} for i in range(51)]},
                         self.kh())
        self.assertEqual(st, 400)

        t1 = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        t2 = (datetime.now() - timedelta(minutes=8)).strftime("%Y-%m-%d %H:%M:%S")
        t3 = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
        t4 = (datetime.now() - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")

        lote = {
            "dispositivo": "cyd-01",
            "eventos": [
                # Confiavel fora de ordem: ev-2 chega antes de ev-1 mas t1 < t2
                {"uuid": "ev-2", "op": "movimentar", "data": t2, "relogio_confiavel": 1,
                 "usuario_tag": "4D:87:4E:07",
                 "payload": {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada", "operacao": "emprestar"}},
                {"uuid": "ev-1", "op": "aula_iniciar", "data": t1, "relogio_confiavel": 1,
                 "usuario_tag": "4D:87:4E:07", "payload": {}},
                # Devolucao expressa sem usuario_tag
                {"uuid": "ev-3", "op": "devolucao_expressa", "data": t3, "relogio_confiavel": 1,
                 "usuario_tag": "", "payload": {"codigo": "DEX-0001", "origem": "qr"}},
                # Encerramento SEM feedback (opcional!)
                {"uuid": "ev-4", "op": "aula_encerrar", "data": t4, "relogio_confiavel": 1,
                 "usuario_tag": "4D:87:4E:07", "payload": {"decisao": "sem_pendencia"}},
                # SEC-01: cracha invalido / PAINEL-WEB NUNCA cai em admin -> vai para sync_quarentena!
                {"uuid": "ev-quar-1", "op": "movimentar", "data": t4, "relogio_confiavel": 1,
                 "usuario_tag": "PAINEL-WEB",
                 "payload": {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"}},
                {"uuid": "ev-quar-2", "op": "movimentar", "data": t4, "relogio_confiavel": 1,
                 "usuario_tag": "DE:AD:BE:EF",
                 "payload": {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"}},
                # SEC-09: data 2099 com relogio_confiavel=0 -> conflito sem travar o lote
                {"uuid": "ev-2099", "op": "movimentar", "data": "2099-01-01 00:00:00", "relogio_confiavel": 0,
                 "usuario_tag": "4D:87:4E:07",
                 "payload": {"codigo": "DEX-0003", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"}},
                # Malformado sem op -> devolvido em rejeitados e confirmados
                {"uuid": "ev-sem-op", "op": "", "data": t4, "relogio_confiavel": 1, "usuario_tag": "4D:87:4E:07"},
            ],
        }
        st, r = self.req("POST", "/api/sync/lote", lote, self.kh())
        self.assertEqual(st, 200, r)
        self.assertEqual(r["aplicados"], 4, r)
        self.assertEqual(r["quarentena"], 2, r)
        self.assertEqual(r["conflitos"], 1, r)
        self.assertEqual(len(r["rejeitados"]), 1, r)

        # DEX-0002 NAO pode ter sido emprestado pelos eventos em quarentena!
        tok_prof = self.login("4D:87:4E:07")["token"]
        st, c2 = self.req("GET", "/api/kiosk/consulta?codigo=DEX-0002", headers=self.kh(tok_prof))
        self.assertEqual(c2["item"]["estado"], "disponivel")

        # Quarentena visivel e resolvivel no painel
        st, qlist = self.req("GET", "/api/admin/quarentena?abertas=1", headers=self.ah())
        self.assertEqual(qlist["total"], 2)
        st, _ = self.req("POST", f"/api/admin/quarentena/{qlist['quarentena'][0]['id']}/resolver",
                         {"resolucao": "Verificado"}, headers=self.ah())
        self.assertEqual(st, 200)

        # BE-01: Eventos com relogio_confiavel=0 preservam ordem causal mesmo se data do 2o for menor!
        lote_causal = {
            "dispositivo": "cyd-01",
            "eventos": [
                {"uuid": "ev-c-1", "op": "movimentar", "data": "2020-05-10 12:00:00", "relogio_confiavel": 0,
                 "usuario_tag": "4D:87:4E:07",
                 "payload": {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"}},
                {"uuid": "ev-c-2", "op": "movimentar", "data": "2020-01-01 08:00:00", "relogio_confiavel": 0,
                 "usuario_tag": "4D:87:4E:07",
                 "payload": {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "devolver"}},
            ],
        }
        st, rc = self.req("POST", "/api/sync/lote", lote_causal, self.kh())
        self.assertEqual(st, 200, rc)
        self.assertEqual(rc["aplicados"], 2, rc)

    # ------------------------------------------------------------------
    # 12 - Concorrencia multi-thread (sync_lote, movimentar, resolver_ocorrencia)
    # ------------------------------------------------------------------
    def test_12_concorrencia_multithread(self):
        # A) 8 threads enviando o MESMO uuid no sync_lote simultaneamente (BE-04)
        t_ev = (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")
        lote = {
            "dispositivo": "cyd-01",
            "eventos": [{
                "uuid": "ev-race-uuid",
                "op": "movimentar",
                "data": t_ev,
                "relogio_confiavel": 1,
                "usuario_tag": "4D:87:4E:07",
                "payload": {"codigo": "DEX-0001", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"},
            }],
        }
        bar = threading.Barrier(8)
        resultados = []
        lock = threading.Lock()

        def worker_sync():
            bar.wait()
            st, r = self.req("POST", "/api/sync/lote", lote, self.kh())
            with lock:
                resultados.append((st, r))

        threads = [threading.Thread(target=worker_sync) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertTrue(all(st == 200 for st, _ in resultados), resultados)
        self.assertEqual(sum(r["aplicados"] for _, r in resultados), 1, resultados)
        self.assertEqual(sum(r["duplicados"] for _, r in resultados), 7, resultados)

        # B) 6 threads tentando emprestar o MESMO item DEX-0002 (BE-06)
        tok_prof = self.login("4D:87:4E:07")["token"]
        bar2 = threading.Barrier(6)
        res_emp = []

        def worker_emp():
            bar2.wait()
            st, _ = self.req("POST", "/api/kiosk/movimentar",
                             {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"},
                             self.kh(tok_prof))
            with lock:
                res_emp.append(st)

        threads = [threading.Thread(target=worker_emp) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(res_emp.count(200), 1, res_emp)
        self.assertEqual(res_emp.count(409), 5, res_emp)

        # C) 6 threads tentando resolver a MESMA ocorrencia simultaneamente (BE-06)
        st, oc = self.req("POST", "/api/kiosk/ocorrencia",
                          {"codigo": "DEX-0003", "origem": "qr", "tipo": "danificado"}, self.kh(tok_prof))
        oco_id = oc["ocorrencia_id"]
        bar3 = threading.Barrier(6)
        res_oc = []

        def worker_oc():
            bar3.wait()
            st, _ = self.req("POST", f"/api/admin/ocorrencias/{oco_id}/resolver",
                             {"acao": "retornar"}, headers=self.ah())
            with lock:
                res_oc.append(st)

        threads = [threading.Thread(target=worker_oc) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(res_oc.count(200), 1, res_oc)
        self.assertEqual(res_oc.count(409), 5, res_oc)

    # ------------------------------------------------------------------
    # 13 - Multi-escola DF (isolamento de dados e admin restrito por escola)
    # ------------------------------------------------------------------
    def test_13_multi_escola_df_e_isolamento(self):
        # Superadmin cria 2a escola (CEM-01) e admin restrito a ela
        st, esc = self.req("POST", "/api/admin/escolas",
                           {"codigo": "CEM-01", "nome": "CEM 01 Plano Piloto"}, headers=self.ah())
        self.assertEqual(st, 200, esc)
        esc2 = esc["id"]

        st, _ = self.req("POST", "/api/admin/admins",
                         {"usuario": "gestor_cem01", "nome": "Gestor CEM01", "escola_id": esc2, "senha": "senhaSegura1"},
                         headers=self.ah())
        self.assertEqual(st, 200)

        # Cria tipo e item na escola 2
        ck_e2 = self.login_admin("gestor_cem01", "senhaSegura1")
        st, t2 = self.req("POST", "/api/admin/tipos",
                          {"nome": "Kit Robotica CEM01", "controla_quantidade": False, "permite_casa": True},
                          headers=self.ah(cookie=ck_e2))
        self.assertEqual(st, 200, t2)
        st, _ = self.req("POST", "/api/admin/itens",
                         {"item_tipo_id": t2["id"], "rotulo": "Kit #1", "qr_code": "CEM01-001"},
                         headers=self.ah(cookie=ck_e2))
        self.assertEqual(st, 200)

        # Admin da escola 2 tentando consultar ?escola_id=1 continua isolado na escola 2!
        st, res2 = self.req("GET", "/api/admin/resumo?escola_id=1", headers=self.ah(cookie=ck_e2))
        self.assertEqual(st, 200)
        self.assertEqual(res2["escola"]["id"], esc2)
        self.assertEqual(res2["total_itens"], 1)

        # Admin da escola 2 nao pode criar novas escolas (403)
        st, _ = self.req("POST", "/api/admin/escolas",
                         {"codigo": "CEM-99", "nome": "Outra"}, headers=self.ah(cookie=ck_e2))
        self.assertEqual(st, 403)

        # Isolamento de snapshot e fila de leitura por escola_id (BE-21)
        st, snap1 = self.req("GET", "/api/sync/snapshot", headers=self.kh(escola_id=1))
        st, snap2 = self.req("GET", "/api/sync/snapshot", headers=self.kh(escola_id=esc2))
        self.assertEqual(len(snap1["itens"]), 5)
        self.assertEqual(len(snap2["itens"]), 1)

        self.req("POST", "/api/camera/leitura", {"codigo": "CEM01-001", "origem": "qr"},
                 self.kh(disp="s3-e2", escola_id=esc2))
        st, l1 = self.req("GET", "/api/kiosk/leitura", headers=self.kh(disp="cyd-01", escola_id=1))
        self.assertIsNone(l1["codigo"])
        st, l2 = self.req("GET", "/api/kiosk/leitura", headers=self.kh(disp="cyd-e2", escola_id=esc2))
        self.assertEqual(l2["codigo"], "CEM01-001")

    # ------------------------------------------------------------------
    # 14 - LGPD, CSV anti-formula, backup streaming/auto, :memory: e migracao v2->v4
    # ------------------------------------------------------------------
    def test_14_lgpd_csv_backup_memory_e_migracao_v2_v4(self):
        # LGPD: anonimizar usuario + limpar_dados_antigos
        st, _ = self.req("POST", "/api/admin/usuarios/3/anonimizar", {}, headers=self.ah())
        self.assertEqual(st, 200)
        st, _ = self.req("POST", "/api/kiosk/login", {"tag": "C0:3E:35:5C"}, self.kh())
        self.assertEqual(st, 403)

        # CSV export com protecao contra formula injection
        st, _ = self.req("PUT", "/api/admin/itens/1", {"observacao": "=CMD|' /C calc'!A0"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, csv_raw, hdrs, _ = self.req_full("GET", "/api/admin/exportar/itens.csv", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertIn("text/csv", hdrs.get("Content-Type", ""))
        csv_txt = csv_raw.decode("utf-8-sig")
        self.assertIn("'=CMD|", csv_txt)

        # Backup streaming + backup_automatico com rotacao
        st, bak_raw, _, _ = self.req_full("GET", "/backup.db", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertTrue(bak_raw.startswith(b"SQLite format 3\x00"))

        pasta_bak = os.path.join(self.tmpdir.name, "backups")
        for nome in ("dex0199-auto-20250101.db", "dex0199-auto-20250102.db", "dex0199-auto-20250103.db"):
            os.makedirs(pasta_bak, exist_ok=True)
            with open(os.path.join(pasta_bak, nome), "wb") as f:
                f.write(b"old")
        criado = backup_automatico(self.db_path, pasta_bak, max_manter=2, forcar=True)
        self.assertTrue(os.path.exists(criado))
        self.assertEqual(len(os.listdir(pasta_bak)), 2)

        # DB-09: Banco(":memory:") nao chama abspath e funciona completamente
        bmem = Banco(":memory:")
        self.assertEqual(bmem.caminho, ":memory:")
        self.assertTrue(bmem.inicializar(demo=True))
        cm = bmem.conectar()
        try:
            self.assertEqual(cm.execute("SELECT COUNT(*) FROM item_fisico").fetchone()[0], 5)
            S.limpar_dados_antigos(cm)
        finally:
            cm.close()
            bmem.close()

        # Migracao automatica v2 -> v3 sem perder dados!
        v2_path = os.path.join(self.tmpdir.name, "legado_v2.db")
        c2 = sqlite3.connect(v2_path)
        c2.executescript("""
            CREATE TABLE config (chave TEXT PRIMARY KEY, valor TEXT NOT NULL, atualizado_em TEXT NOT NULL);
            CREATE TABLE escola (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, nome TEXT NOT NULL, codigo TEXT UNIQUE NOT NULL, sincronizado_em TEXT);
            CREATE TABLE item_tipo (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, nome TEXT NOT NULL, codigo TEXT UNIQUE, controla_quantidade INTEGER NOT NULL DEFAULT 0, qntd_total INTEGER NOT NULL DEFAULT 0, qntd_disponivel INTEGER NOT NULL DEFAULT 0, ativo INTEGER NOT NULL DEFAULT 1, escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id), atualizado_em TEXT NOT NULL);
            CREATE TABLE item_fisico (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, item_tipo_id INTEGER NOT NULL REFERENCES item_tipo(id), rotulo TEXT NOT NULL, tag_nfc TEXT UNIQUE, qr_code TEXT UNIQUE, estado TEXT NOT NULL DEFAULT 'disponivel', observacao TEXT, escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id), criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL);
            CREATE TABLE usuario (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, nome TEXT NOT NULL, tipo TEXT NOT NULL, tag_nfc TEXT UNIQUE NOT NULL, ativo INTEGER NOT NULL DEFAULT 1, escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id), criado_em TEXT NOT NULL);
            CREATE TABLE permissao (id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL, chave TEXT NOT NULL);
            CREATE TABLE experiencia (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, nome TEXT NOT NULL, docente_gerador_id INTEGER NOT NULL REFERENCES usuario(id), escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id), data_inicio TEXT NOT NULL, data_fim TEXT, status TEXT NOT NULL DEFAULT 'aberta', qntd_itens_abertos INTEGER NOT NULL DEFAULT 0, decisao_encerramento TEXT, criado_em TEXT NOT NULL);
            CREATE TABLE experiencia_docente (id INTEGER PRIMARY KEY AUTOINCREMENT, experiencia_id INTEGER NOT NULL, usuario_id INTEGER NOT NULL, papel TEXT NOT NULL DEFAULT 'responsavel');
            CREATE TABLE sessao (id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT UNIQUE NOT NULL, usuario_id INTEGER NOT NULL, dispositivo_id TEXT, criada_em TEXT NOT NULL, expira_em TEXT NOT NULL, revogada INTEGER NOT NULL DEFAULT 0, relogio_confiavel INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE autorizacao_sessao (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, monitor_id INTEGER NOT NULL, autorizador_id INTEGER NOT NULL, experiencia_id INTEGER, criada_em TEXT NOT NULL, expira_em TEXT, revogada INTEGER NOT NULL DEFAULT 0, sem_autorizacao INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE inventario_sessao (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, escola_id INTEGER NOT NULL DEFAULT 1, usuario_id INTEGER NOT NULL, iniciada_em TEXT NOT NULL, encerrada_em TEXT, status TEXT NOT NULL DEFAULT 'aberta', total_esperado INTEGER, total_lido INTEGER);
            CREATE TABLE ocorrencia (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, item_fisico_id INTEGER, item_tipo_id INTEGER, quantidade INTEGER NOT NULL DEFAULT 1, quantidade_resolvida INTEGER NOT NULL DEFAULT 0, status_resolucao TEXT NOT NULL DEFAULT 'aberta', experiencia_id INTEGER, tipo TEXT NOT NULL, descricao TEXT, registrado_por INTEGER NOT NULL, data TEXT NOT NULL, resolvida_em TEXT, resolvida_por INTEGER, resolucao TEXT, relogio_confiavel INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE pesquisa (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, titulo TEXT NOT NULL, experiencia_id INTEGER, ativa INTEGER NOT NULL DEFAULT 1, criada_em TEXT NOT NULL);
            CREATE TABLE pesquisa_opcao (id INTEGER PRIMARY KEY AUTOINCREMENT, pesquisa_id INTEGER NOT NULL, rotulo TEXT NOT NULL, valor INTEGER NOT NULL);
            CREATE TABLE feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, pesquisa_id INTEGER NOT NULL, usuario_id INTEGER NOT NULL, experiencia_id INTEGER NOT NULL, opcao_id INTEGER, comentario TEXT, data TEXT NOT NULL, enviado INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE registro (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, tipo TEXT NOT NULL CHECK (tipo IN ('cadastro','remocao','emprestimo','devolucao','ocorrencia','inventario_leitura','inventario_faltante','feedback')), data TEXT NOT NULL, item_fisico_id INTEGER, item_tipo_id INTEGER, quantidade INTEGER, modalidade TEXT, usuario_id INTEGER NOT NULL, autorizador_id INTEGER, experiencia_id INTEGER, ocorrencia_id INTEGER, inventario_sessao_id INTEGER, feedback_id INTEGER, leitor TEXT, dispositivo_id TEXT, relogio_confiavel INTEGER NOT NULL DEFAULT 1, observacao TEXT);
            CREATE TABLE emprestimo_aberto (id INTEGER PRIMARY KEY AUTOINCREMENT, item_fisico_id INTEGER NOT NULL UNIQUE, usuario_id INTEGER NOT NULL, autorizador_id INTEGER, experiencia_id INTEGER, modalidade TEXT NOT NULL, registro_emprestimo_id INTEGER NOT NULL, data_emprestimo TEXT NOT NULL, prazo_devolucao TEXT, relogio_confiavel INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE movimentacao_quantidade (id INTEGER PRIMARY KEY AUTOINCREMENT, uuid TEXT UNIQUE NOT NULL, item_tipo_id INTEGER NOT NULL, tipo TEXT NOT NULL, quantidade INTEGER NOT NULL, modalidade TEXT, usuario_id INTEGER NOT NULL, autorizador_id INTEGER, experiencia_id INTEGER, data TEXT NOT NULL, relogio_confiavel INTEGER NOT NULL DEFAULT 1, observacao TEXT);
            CREATE TABLE auditoria (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL, usuario_id INTEGER, evento TEXT NOT NULL, detalhe TEXT, relogio_confiavel INTEGER NOT NULL DEFAULT 1, enviado_syslog INTEGER NOT NULL DEFAULT 0, alerta_central INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE sync_estado (id INTEGER PRIMARY KEY AUTOINCREMENT, entidade TEXT NOT NULL UNIQUE);
            CREATE TABLE sync_fila (id INTEGER PRIMARY KEY AUTOINCREMENT, entidade TEXT NOT NULL, operacao TEXT NOT NULL);
            CREATE TABLE sync_evento_aplicado (uuid TEXT PRIMARY KEY, dispositivo_id TEXT, op TEXT NOT NULL, data_evento TEXT NOT NULL, aplicado_em TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('ok','conflito')), msg TEXT);
            CREATE TABLE dispositivo (id TEXT PRIMARY KEY, tipo TEXT NOT NULL, ip TEXT, firmware TEXT, ultimo_contato TEXT NOT NULL, info TEXT);
            CREATE TABLE leitura (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL, dispositivo_id TEXT, codigo TEXT NOT NULL, origem TEXT NOT NULL, consumida INTEGER NOT NULL DEFAULT 0, consumida_em TEXT);

            INSERT INTO escola VALUES (1, 'e1', 'Escola Legada', 'LEG01', NULL);
            INSERT INTO config VALUES ('schema_version', '2', '2026-01-01 00:00:00'), ('escola_id', '1', '2026-01-01 00:00:00');
            INSERT INTO usuario VALUES (1, 'u1', 'Painel Web', 'admin', 'PAINEL-WEB', 1, 1, '2026-01-01 00:00:00');
            INSERT INTO usuario VALUES (2, 'u2', 'Prof Legado', 'docente', '4D:87:4E:07', 1, 1, '2026-01-01 00:00:00');
            INSERT INTO item_tipo VALUES (1, 't1', 'Arduino Legado', NULL, 0, 0, 0, 1, 1, '2026-01-01 00:00:00');
            INSERT INTO item_fisico VALUES (1, 'f1', 1, 'Arduino Legado #1', NULL, 'LEG-01', 'emprestado', NULL, 1, '2026-01-01 00:00:00', '2026-01-01 00:00:00');
            INSERT INTO experiencia VALUES (1, 'x1', 'Aula Legada', 2, 1, '2026-01-01 08:00:00', NULL, 'aberta', 1, NULL, '2026-01-01 08:00:00');
            INSERT INTO registro VALUES (1, 'r1', 'emprestimo', '2026-01-01 08:05:00', 1, NULL, NULL, 'casa', 2, 2, 1, NULL, NULL, NULL, 'qr', 'cyd-01', 1, 'Legado');
            -- Bug v2 (BE-02): casa com experiencia_id = 1 deve ser saneado na migracao!
            INSERT INTO emprestimo_aberto VALUES (1, 1, 2, 2, 1, 'casa', 1, '2026-01-01 08:05:00', '2026-01-08 08:05:00', 1);
            INSERT INTO auditoria VALUES (1, '2026-01-01 08:00:00', 2, 'login', NULL, 1, 0, 0);
            INSERT INTO sync_evento_aplicado VALUES ('ev-old', 'cyd-01', 'aula_iniciar', '2026-01-01 08:00:00', '2026-01-01 08:00:01', 'ok', 'OK');
        """)
        c2.close()

        b_mig = Banco(v2_path)
        self.assertFalse(b_mig.inicializar(demo=False))
        cm2 = b_mig.conectar()
        try:
            self.assertEqual(cm2.execute("SELECT valor FROM config WHERE chave = 'schema_version'").fetchone()[0], "4")
            # Dados preservados!
            self.assertEqual(cm2.execute("SELECT rotulo FROM item_fisico WHERE id = 1").fetchone()[0], "Arduino Legado #1")
            self.assertEqual(cm2.execute("SELECT COUNT(*) FROM registro").fetchone()[0], 1)
            self.assertEqual(cm2.execute("SELECT COUNT(*) FROM sync_evento_aplicado").fetchone()[0], 1)
            # Emprestimo casa saneado + contador da experiencia recalculado
            emp_mig = cm2.execute("SELECT experiencia_id FROM emprestimo_aberto WHERE id = 1").fetchone()
            self.assertIsNone(emp_mig["experiencia_id"])
            self.assertEqual(cm2.execute("SELECT qntd_itens_abertos FROM experiencia WHERE id = 1").fetchone()[0], 0)
            # Tabelas mortas removidas e novas tabelas/triggers/views v3+v4 presentes
            tabs = {r[0] for r in cm2.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            for morta in ("permissao", "sync_estado", "sync_fila"):
                self.assertNotIn(morta, tabs)
            for nova in ("admin_conta", "admin_sessao", "auditoria_reconhecimento", "sync_quarentena", "kit_composicao"):
                self.assertIn(nova, tabs)
            vws = {r[0] for r in cm2.execute("SELECT name FROM sqlite_master WHERE type = 'view'")}
            self.assertIn("v_publico_atingido", vws)
            self.assertIn("v_kit_conteudo", vws)
            # Escolas da Rede Mais Ciencia DF (15 escolas + UnB + legada) inseridas via 91_escolas_rede_df.sql
            self.assertGreaterEqual(cm2.execute("SELECT COUNT(*) FROM escola").fetchone()[0], 17)
            with self.assertRaises(sqlite3.IntegrityError):
                cm2.execute("DELETE FROM registro WHERE id = 1")
            self.assertEqual(cm2.execute("PRAGMA foreign_key_check").fetchall(), [])
        finally:
            cm2.close()
            b_mig.close()

    # ------------------------------------------------------------------
    # 15 - Schema v4: Rede DF (15 escolas + UnB), itinerante, kits, consumo, extensao e seed GE1
    # ------------------------------------------------------------------
    def test_15_schema_v4_rede_df_kits_consumo_e_extensao(self):
        # 1) 15 escolas publicas do DF + UnB + LAB01 padrao = 17 registros
        st, esc_res = self.req("GET", "/api/admin/escolas", headers=self.ah())
        self.assertEqual(st, 200, esc_res)
        cods = {e["codigo"]: e for e in esc_res["escolas"]}
        self.assertEqual(len(cods), 17)
        self.assertEqual(cods["UNB-DARCY"]["tipo"], "universidade")
        self.assertEqual(cods["EBIL-TAG"]["regiao_administrativa"], "Taguatinga")
        esc_tag = cods["EBIL-TAG"]["id"]

        # 2) Usuario itinerante da rede (rede=1): bolsista UnB atua na escola de Taguatinga
        st, _ = self.req("POST", "/api/admin/admins",
                         {"usuario": "gestor_ebil", "nome": "Gestor EBIL", "escola_id": esc_tag, "senha": "senhaSegura1"},
                         headers=self.ah())
        self.assertEqual(st, 200)
        ck_tag = self.login_admin("gestor_ebil", "senhaSegura1")

        # Gestor local nao pode criar usuario itinerante (403)
        st, _ = self.req("POST", "/api/admin/usuarios",
                         {"nome": "Tentativa", "tipo": "docente", "tag_nfc": "04:11:22:33:44:55:66", "rede": True},
                         headers=self.ah(cookie=ck_tag))
        self.assertEqual(st, 403)

        # Superadmin cria bolsista itinerante (tag NTAG 7 bytes!)
        st, u_it = self.req("POST", "/api/admin/usuarios",
                            {"nome": "Bolsista UnB", "tipo": "docente", "tag_nfc": "04:AA:BB:CC:DD:EE:01", "rede": True},
                            headers=self.ah())
        self.assertEqual(st, 200, u_it)

        # Bolsista entra no Kiosk da escola EBIL-TAG, aparece no snapshot de la e abre aula la
        st, snap_tag = self.req("GET", "/api/sync/snapshot", headers=self.kh(escola_id=esc_tag))
        self.assertEqual(st, 200)
        self.assertTrue(any(u["tag"] == "04:AA:BB:CC:DD:EE:01" for u in snap_tag["usuarios"]))

        lg = self.login(tag="04:AA:BB:CC:DD:EE:01", disp="cyd-ebil", escola_id=esc_tag)
        self.assertEqual(lg["usuario"]["escola_id"], esc_tag)
        tok_it = lg["token"]

        st, aula_ebil = self.req("POST", "/api/kiosk/aula/iniciar", {}, self.kh(tok_it, disp="cyd-ebil", escola_id=esc_tag))
        self.assertEqual(st, 200, aula_ebil)
        aula_id = aula_ebil["aula"]["id"]

        # 3) Dados de extensao na aula (unboxing + qtd_estudantes) e relatorio de publico atingido
        st, _ = self.req("PUT", f"/api/admin/aulas/{aula_id}",
                         {"tipo_atividade": "unboxing", "qtd_estudantes": 32, "grupo_ge": "GE1"},
                         headers=self.ah(cookie=ck_tag))
        self.assertEqual(st, 200)

        st, rel_esc = self.req("GET", "/api/admin/relatorios/publico", headers=self.ah(cookie=ck_tag))
        self.assertEqual(st, 200, rel_esc)
        self.assertEqual(rel_esc["total_estudantes"], 32)
        self.assertEqual(rel_esc["total_atividades"], 1)

        st, rel_rede = self.req("GET", "/api/admin/relatorios/publico?rede=1", headers=self.ah())
        self.assertEqual(st, 200, rel_rede)
        self.assertEqual(rel_rede["total_estudantes"], 32)

        # 4) Mesmo codigo de caixa por quantidade (GE1-R-220) permitido em escolas distintas, bloqueado na mesma
        tipo_payload = {
            "nome": "Resistor 220R", "codigo": "GE1-R-220", "controla_quantidade": True,
            "permite_casa": True, "qntd_total": 50, "qntd_disponivel": 50,
            "grupo_ge": "GE1", "natureza": "consumivel",
            "especificacao": "Resistor CR25 220 ohm 1/4W",
            "url_referencia": "https://pt.wikiversity.org/wiki/Resistor_de_carbono_CR25_220_ohm",
            "valor_unitario_centavos": 14,
        }
        st, t_e1 = self.req("POST", "/api/admin/tipos", tipo_payload, headers=self.ah())
        self.assertEqual(st, 200, t_e1)
        st, _ = self.req("POST", "/api/admin/tipos", tipo_payload, headers=self.ah())
        self.assertEqual(st, 409)  # mesma escola -> bloqueado
        st, t_e2 = self.req("POST", "/api/admin/tipos", tipo_payload, headers=self.ah(cookie=ck_tag))
        self.assertEqual(st, 200, t_e2)  # outra escola -> permitido!

        # 5) Baixa por consumo pedagogico (reduz total e disponivel, sem gerar ocorrencia)
        st, cons = self.req("POST", f"/api/admin/tipos/{t_e1['id']}/consumo",
                            {"quantidade": 8, "observacao": "Oficina LEDs turma 8A"}, headers=self.ah())
        self.assertEqual(st, 200, cons)
        self.assertEqual(cons["qntd_total"], 42)
        self.assertEqual(cons["qntd_disponivel"], 42)
        # Consumo acima do disponivel falha (trigger)
        st, _ = self.req("POST", f"/api/admin/tipos/{t_e1['id']}/consumo", {"quantidade": 100}, headers=self.ah())
        self.assertEqual(st, 409)

        # 6) Kit (composicao BOM), patrimonio unico e container_id (com protecao anti-ciclo)
        st, t_kit = self.req("POST", "/api/admin/tipos",
                             {"nome": "Kit GE1 Teste", "controla_quantidade": False, "permite_casa": False,
                              "grupo_ge": "GE1", "natureza": "kit"}, headers=self.ah())
        self.assertEqual(st, 200, t_kit)
        st, _ = self.req("POST", f"/api/admin/tipos/{t_kit['id']}/kit",
                         {"componente_tipo_id": t_e1["id"], "caixa": "1", "qtd_padrao": 50}, headers=self.ah())
        self.assertEqual(st, 200)
        st, kinfo = self.req("GET", f"/api/admin/tipos/{t_kit['id']}/kit", headers=self.ah())
        self.assertEqual(st, 200, kinfo)
        self.assertEqual(len(kinfo["componentes"]), 1)
        self.assertEqual(kinfo["valor_estimado_centavos"], 700)  # 50 * 14
        comp_linha_id = kinfo["componentes"][0]["id"]

        st, cx = self.req("POST", "/api/admin/itens",
                          {"item_tipo_id": t_kit["id"], "rotulo": "Kit GE1 #1", "qr_code": "KIT-GE1-01",
                           "numero_patrimonio": "UNB-2026-001"}, headers=self.ah())
        self.assertEqual(st, 200, cx)
        # Patrimonio duplicado -> 409
        st, _ = self.req("PUT", "/api/admin/itens/1", {"numero_patrimonio": "unb-2026-001"}, headers=self.ah())
        self.assertEqual(st, 409)
        # Coloca Arduino #1 (id=1) dentro do Kit GE1 #1 (container_id)
        st, _ = self.req("PUT", "/api/admin/itens/1", {"container_id": cx["item_id"]}, headers=self.ah())
        self.assertEqual(st, 200)
        # Ciclo (Kit dentro de Arduino #1) -> 400
        st, _ = self.req("PUT", f"/api/admin/itens/{cx['item_id']}", {"container_id": 1}, headers=self.ah())
        self.assertEqual(st, 400)
        # Remove linha do kit
        st, _ = self.req("DELETE", f"/api/admin/tipos/{t_kit['id']}/kit/{comp_linha_id}", headers=self.ah())
        self.assertEqual(st, 200)

        # 7) Seed oficial do Kit Basico GE1 (standalone e com demo)
        for com_demo in (False, True):
            bk = Banco(":memory:")
            bk.inicializar(demo=com_demo, kit_ge1=True)
            ck = bk.conectar()
            try:
                n_comp = ck.execute("SELECT COUNT(*) FROM kit_composicao").fetchone()[0]
                self.assertEqual(n_comp, 49)
                self.assertEqual(ck.execute("PRAGMA foreign_key_check").fetchall(), [])
            finally:
                ck.close()
                bk.close()

    # ------------------------------------------------------------------
    # 16 - Regressao da revisao geral (isolamento, atomicidade, SEC-16, triggers)
    # ------------------------------------------------------------------
    def test_16_seguranca_e_regressao_revisao_geral(self):
        st, esc_res = self.req("GET", "/api/admin/escolas", headers=self.ah())
        cods = {e["codigo"]: e for e in esc_res["escolas"]}
        esc_unb = cods["UNB-DARCY"]["id"]
        esc_tag = cods["EBIL-TAG"]["id"]

        # 1) Admin local bloqueado em /backup.db (403), PUT /api/admin/config (403) e sem api_key global
        st, _ = self.req("POST", "/api/admin/admins",
                         {"usuario": "gestor_local_16", "nome": "Gestor Local", "escola_id": esc_tag, "senha": "senhaSegura1"},
                         headers=self.ah())
        self.assertEqual(st, 200)
        ck_loc = self.login_admin("gestor_local_16", "senhaSegura1")

        st, _, _, _ = self.req_full("GET", "/backup.db", headers=self.ah(cookie=ck_loc))
        self.assertEqual(st, 403)
        st, cfg_loc = self.req("GET", "/api/admin/config", headers=self.ah(cookie=ck_loc))
        self.assertEqual(st, 200)
        self.assertNotIn("api_key", cfg_loc)
        self.assertTrue(cfg_loc.get("somente_leitura"))
        st, _ = self.req("PUT", "/api/admin/config", {"prazo_casa_dias": 99}, headers=self.ah(cookie=ck_loc))
        self.assertEqual(st, 403)

        # 2) PUT escola sem metadados v4 preserva tipo e regiao_administrativa
        st, _ = self.req("PUT", f"/api/admin/escolas/{esc_unb}",
                         {"codigo": "UNB-DARCY", "nome": "UnB - Campus Darcy Ribeiro"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, esc_after = self.req("GET", "/api/admin/escolas", headers=self.ah())
        unb_row = [e for e in esc_after["escolas"] if e["id"] == esc_unb][0]
        self.assertEqual(unb_row["tipo"], "universidade")
        self.assertEqual(unb_row["regiao_administrativa"], "Plano Piloto")

        # 3) SEC-16: omitir X-Dispositivo em sessao vinculada a cyd-01 deve retornar 401
        tok_prof = self.login("4D:87:4E:07", disp="cyd-01")["token"]
        st, _ = self.req("GET", "/api/kiosk/sessao", headers={"X-Api-Key": KEY, "X-Sessao": tok_prof})
        self.assertEqual(st, 401)

        # 4) X-Escola-Id inexistente retorna 404 (nao cai silenciosamente para escola 1)
        st, _ = self.req("GET", "/api/sync/snapshot", headers=self.kh(escola_id=99999))
        self.assertEqual(st, 404)

        # 5) Itinerante (rede=1) mantem sessao.escola_id em /api/kiosk/sessao sem reenviar X-Escola-Id
        st, u_it = self.req("POST", "/api/admin/usuarios",
                            {"nome": "Bolsista Itin", "tipo": "docente", "tag_nfc": "04:10:20:30:40:50:60", "rede": True},
                            headers=self.ah())
        self.assertEqual(st, 200, u_it)
        lg = self.login("04:10:20:30:40:50:60", disp="cyd-ebil-16", escola_id=esc_tag)
        st, ses = self.req("GET", "/api/kiosk/sessao", headers=self.kh(lg["token"], disp="cyd-ebil-16"))
        self.assertEqual(st, 200, ses)
        self.assertEqual(ses["usuario"]["escola_id"], esc_tag)

        # 6) criar_item_painel atomico: patrimonio duplicado nao deixa item orfao no banco
        st, _ = self.req("PUT", "/api/admin/itens/1", {"numero_patrimonio": "PAT-UNICO-16"}, headers=self.ah())
        self.assertEqual(st, 200)
        st, _ = self.req("POST", "/api/admin/itens",
                         {"item_tipo_id": 1, "rotulo": "Orfao", "qr_code": "DEX-ORFAO-16",
                          "numero_patrimonio": "PAT-UNICO-16"}, headers=self.ah())
        self.assertEqual(st, 409)
        st, q_orf = self.req("GET", "/api/kiosk/consulta?codigo=DEX-ORFAO-16", headers=self.kh(tok_prof))
        self.assertFalse(q_orf["encontrado"])

        # 7) encerrar_aula com_pendencia em item removido_pendente nao falha e finaliza remocao
        st, _ = self.req("POST", "/api/kiosk/aula/iniciar", {}, self.kh(tok_prof))
        self.assertEqual(st, 200)
        st, _ = self.req("POST", "/api/kiosk/movimentar",
                         {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada", "operacao": "emprestar"},
                         self.kh(tok_prof))
        self.assertEqual(st, 200)
        # cancelar_aula com emprestimo aberto -> 409
        st, aulas_r = self.req("GET", "/api/admin/aulas", headers=self.ah())
        aula_aberta_id = aulas_r["aulas"][0]["id"]
        st, _ = self.req("POST", f"/api/admin/aulas/{aula_aberta_id}/cancelar", {}, headers=self.ah())
        self.assertEqual(st, 409)
        # Marca item como removido_pendente e encerra aula com_pendencia
        st, _ = self.req("DELETE", "/api/admin/itens/1", headers=self.ah())
        self.assertEqual(st, 200)
        st, enc = self.req("POST", "/api/kiosk/aula/encerrar", {"decisao": "com_pendencia"}, self.kh(tok_prof))
        self.assertEqual(st, 200, enc)
        st, c1 = self.req("GET", "/api/kiosk/consulta?codigo=DEX-0001", headers=self.kh(tok_prof))
        self.assertEqual(c1["item"]["estado"], "removido")


if __name__ == "__main__":
    unittest.main(verbosity=2)
