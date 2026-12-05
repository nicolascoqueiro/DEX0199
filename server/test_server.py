"""Testes automatizados do servidor local e banco SQLite do DEX0199.

Executa contra um servidor real em porta efemera com banco temporario.
    python server/test_server.py
"""

import base64
import json
import os
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

_OPENER = build_opener(ProxyHandler({}))

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

from db import Banco  # noqa: E402
from dex_server import CONFIG_PADRAO, criar_servidor  # noqa: E402

KEY = "chave-teste"
BASIC = "Basic " + base64.b64encode(b"admin:admin").decode("ascii")
TAG_PROF = "4D:87:4E:07"
TAG_MON = "C0:3E:35:5C"


class TestDEX0199(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "teste.db")
        self.banco = Banco(self.db_path)
        self.banco.inicializar(demo=True)
        cfg = dict(CONFIG_PADRAO, host="127.0.0.1", porta=0, api_key=KEY)
        self.srv = criar_servidor(cfg, self.banco)
        self.porta = self.srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.porta}"
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()
        self._ev_seq = 0

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmpdir.cleanup()

    def req(self, metodo, path, body=None, headers=None):
        h = dict(headers or {})
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        r = Request(self.base + path, data=data, headers=h, method=metodo)
        try:
            with _OPENER.open(r, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, json.loads(raw) if raw else {}
        except HTTPError as e:
            try:
                raw = e.read().decode("utf-8")
            finally:
                e.close()
            try:
                return e.code, json.loads(raw) if raw else {}
            except ValueError:
                return e.code, {"raw": raw}

    def kh(self, disp="cyd-01"):
        return {"X-Api-Key": KEY, "X-Dispositivo": disp}

    def ah(self):
        return {"Authorization": BASIC}

    def enviar_ev(self, op, payload=None, tag=TAG_PROF, data=None, relogio=1, disp="cyd-01"):
        self._ev_seq += 1
        ev = {
            "uuid": f"t-ev-{self._ev_seq}",
            "op": op,
            "data": data or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "relogio_confiavel": relogio,
            "usuario_tag": tag,
            "payload": payload or {},
        }
        st, r = self.req("POST", "/api/sync/lote", {"dispositivo": disp, "eventos": [ev]}, self.kh(disp))
        self.assertEqual(st, 200, r)
        return r

    def test_01_ping_auth_e_rotas_aposentadas(self):
        st, d = self.req("GET", "/api/ping")
        self.assertEqual(st, 200)
        self.assertTrue(d["ok"])
        # Painel exige Basic Auth
        st, _ = self.req("GET", "/api/admin/resumo")
        self.assertEqual(st, 401)
        st, d = self.req("GET", "/api/admin/resumo", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertEqual(d["total_itens"], 5)
        # Query param ?key= nao e mais aceito
        st, _ = self.req("GET", f"/api/sync/snapshot?key={KEY}")
        self.assertEqual(st, 401)
        # Rotas legadas /api/kiosk/* (exceto /api/kiosk/leitura) aposentadas
        st, _ = self.req("POST", "/api/kiosk/login", {"tag": TAG_PROF}, self.kh())
        self.assertEqual(st, 404)
        st, _ = self.req("POST", "/api/kiosk/movimentar", {}, self.kh())
        self.assertEqual(st, 404)
        # Schema v3 (19 tabelas)
        conn = self.banco.conectar()
        try:
            ver = conn.execute("SELECT valor FROM config WHERE chave = 'schema_version'").fetchone()["valor"]
            self.assertEqual(ver, "3")
            tabelas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
            self.assertEqual(len(tabelas), 19)
            for removida in ("permissao", "sessao", "experiencia_docente", "sync_estado", "sync_fila"):
                self.assertNotIn(removida, tabelas)
        finally:
            conn.close()

    def test_02_camera_fila_leituras_e_apenas_log(self):
        cam_h = self.kh("s3-01")
        # Camera posta leitura (fallback HTTP quando ESP-NOW nao recebeu ACK)
        st, d = self.req("POST", "/api/camera/leitura",
                         {"codigo": "DEX-0001", "origem": "qr", "dispositivo": "s3-01"}, cam_h)
        self.assertEqual(st, 200)
        self.assertTrue(d["ok"])
        # Duplicata dentro de 2s e ignorada
        st, d2 = self.req("POST", "/api/camera/leitura",
                          {"codigo": "DEX-0001", "origem": "qr", "dispositivo": "s3-01"}, cam_h)
        self.assertTrue(d2.get("duplicada"))
        # Kiosk consome leitura
        st, r = self.req("GET", "/api/kiosk/leitura", headers=self.kh())
        self.assertEqual(st, 200)
        self.assertEqual(r["codigo"], "DEX-0001")
        # Segunda chamada nao tem mais leitura pendente
        st, r2 = self.req("GET", "/api/kiosk/leitura", headers=self.kh())
        self.assertIsNone(r2["codigo"])

        # Camera posta leitura com apenas_log=True (ja entregue via ESP-NOW)
        st, d3 = self.req("POST", "/api/camera/leitura",
                          {"codigo": "DEX-0002", "origem": "qr", "dispositivo": "s3-01", "apenas_log": True},
                          cam_h)
        self.assertEqual(st, 200, d3)
        self.assertFalse(d3.get("duplicada", False))
        # Nao deve aparecer na fila de polling do kiosk
        st, r3 = self.req("GET", "/api/kiosk/leitura", headers=self.kh())
        self.assertIsNone(r3["codigo"])
        # Mas deve constar nas ultimas leituras do painel web
        st, res = self.req("GET", "/api/admin/resumo", headers=self.ah())
        self.assertTrue(any(l["codigo"] == "DEX-0002" for l in res["ultimas_leituras"]))

    def test_03_fluxo_completo_aula_emprestimo_casa_e_feedback(self):
        # Emprestimo BANCADA sem aula aberta -> conflito
        r = self.enviar_ev("movimentar", {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada"})
        self.assertEqual(r["conflitos"], 1)

        # Professor inicia aula (UID sem dois-pontos testa normalizacao)
        r = self.enviar_ev("aula_iniciar", {}, tag="4d874e07")
        self.assertEqual(r["aplicados"], 1)

        # Emprestimo BANCADA funciona
        r = self.enviar_ev("movimentar", {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada",
                                          "operacao": "emprestar"})
        self.assertEqual(r["aplicados"], 1)

        # Emprestimo CASA durante aula aberta NAO vincula a experiencia
        r = self.enviar_ev("movimentar", {"codigo": "DEX-0004", "origem": "qr", "modalidade": "casa",
                                          "operacao": "emprestar"})
        self.assertEqual(r["aplicados"], 1)

        # Encerrar aula sem decisao com DEX-0001 (bancada) aberto -> conflito
        r = self.enviar_ev("aula_encerrar", {"feedback": 5})
        self.assertEqual(r["conflitos"], 1)

        # Devolver DEX-0001 (auto-toggle)
        r = self.enviar_ev("movimentar", {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada"})
        self.assertEqual(r["aplicados"], 1)

        # Encerrar aula sem feedback -> conflito
        r = self.enviar_ev("aula_encerrar", {})
        self.assertEqual(r["conflitos"], 1)

        # Encerrar aula com feedback funciona MESMO com DEX-0004 emprestado para CASA!
        r = self.enviar_ev("aula_encerrar", {"feedback": 5})
        self.assertEqual(r["aplicados"], 1)

        st, aulas = self.req("GET", "/api/admin/aulas", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertEqual(aulas["aulas"][0]["status"], "encerrada")
        self.assertEqual(aulas["aulas"][0]["decisao_encerramento"], "sem_pendencia")

    def test_04_monitor_autorizacao_alerta_offline_e_tag_desconhecida(self):
        # Professor abre aula
        self.assertEqual(self.enviar_ev("aula_iniciar")["aplicados"], 1)

        # Tag desconhecida ou vazia deve gerar sync_conflito (jamais escalar para admin!)
        for bad_tag in ("FF:FF:FF:FF", ""):
            r = self.enviar_ev("movimentar",
                               {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"},
                               tag=bad_tag)
            self.assertEqual(r["conflitos"], 1)
            self.assertEqual(r["aplicados"], 0)

        # Monitor SEM autorizacao tenta CASA -> conflito
        r = self.enviar_ev("movimentar",
                           {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"},
                           tag=TAG_MON)
        self.assertEqual(r["conflitos"], 1)

        # Monitor SEM autorizacao faz BANCADA com relogio_confiavel=0 (testa trigger 21_ corrigido!)
        r = self.enviar_ev("movimentar",
                           {"codigo": "DEX-0002", "origem": "qr", "modalidade": "bancada", "operacao": "emprestar"},
                           tag=TAG_MON, relogio=0)
        self.assertEqual(r["aplicados"], 1)

        st, aud = self.req("GET", "/api/admin/auditoria?alertas=1", headers=self.ah())
        self.assertEqual(st, 200)
        self.assertTrue(any(a["evento"] == "emprestimo_sem_autorizacao" for a in aud["auditoria"]))
        self.assertEqual(sum(1 for a in aud["auditoria"] if a["evento"] == "sync_conflito"), 3)

        # Professor autoriza monitor -> CASA agora funciona sem novo alerta
        self.assertEqual(self.enviar_ev("aula_autorizar", {"tag": TAG_MON})["aplicados"], 1)
        r = self.enviar_ev("movimentar",
                           {"codigo": "DEX-0003", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"},
                           tag=TAG_MON)
        self.assertEqual(r["aplicados"], 1)
        st, aud2 = self.req("GET", "/api/admin/auditoria?alertas=1", headers=self.ah())
        self.assertEqual(sum(1 for a in aud2["auditoria"] if a["evento"] == "emprestimo_sem_autorizacao"), 1)

    def test_05_quantidade_cadastro_ocorrencia_conferencia(self):
        # Retirar 10 jumpers e devolver 4
        r = self.enviar_ev("movimentar", {"codigo": "DEX-CX-JUMP", "origem": "qr", "modalidade": "bancada",
                                          "operacao": "emprestar", "quantidade": 10})
        self.assertEqual(r["aplicados"], 1)
        r = self.enviar_ev("movimentar", {"codigo": "DEX-CX-JUMP", "origem": "qr", "modalidade": "bancada",
                                          "operacao": "devolver", "quantidade": 4})
        self.assertEqual(r["aplicados"], 1)
        st, tipos = self.req("GET", "/api/admin/tipos", headers=self.ah())
        jump = next(t for t in tipos["tipos"] if t["codigo"] == "DEX-CX-JUMP")
        self.assertEqual(jump["qntd_disponivel"], 194)

        # Cadastrar novo item fisico via NFC
        r = self.enviar_ev("cadastrar", {"codigo": "11:22:33:44", "origem": "nfc", "tipo_id": 1})
        self.assertEqual(r["aplicados"], 1)
        st, itens = self.req("GET", "/api/admin/itens?busca=11:22:33:44", headers=self.ah())
        self.assertEqual(len(itens["itens"]), 1)
        self.assertIn("Arduino Uno", itens["itens"][0]["rotulo"])

        # Ocorrencia: danificado -> manutencao; resolver no painel -> disponivel
        r = self.enviar_ev("ocorrencia", {"codigo": "11:22:33:44", "origem": "nfc", "tipo": "danificado"})
        self.assertEqual(r["aplicados"], 1)
        st, ocos = self.req("GET", "/api/admin/ocorrencias?abertas=1", headers=self.ah())
        self.assertEqual(len(ocos["ocorrencias"]), 1)
        oco_id = ocos["ocorrencias"][0]["id"]

        st, _ = self.req("POST", f"/api/admin/ocorrencias/{oco_id}/resolver",
                         {"acao": "retornar"}, self.ah())
        self.assertEqual(st, 200)
        st, itens2 = self.req("GET", "/api/admin/itens?busca=11:22:33:44", headers=self.ah())
        self.assertEqual(itens2["itens"][0]["estado"], "disponivel")

        # Conferencia de inventario
        self.assertEqual(self.enviar_ev("conferencia_iniciar")["aplicados"], 1)
        self.assertEqual(self.enviar_ev("conferencia_ler", {"codigo": "DEX-0001", "origem": "qr"})["aplicados"], 1)
        self.assertEqual(self.enviar_ev("conferencia_encerrar")["aplicados"], 1)
        st, confs = self.req("GET", "/api/admin/conferencias", headers=self.ah())
        c = confs["conferencias"][0]
        self.assertEqual(c["total_esperado"], 6)
        self.assertEqual(c["total_lido"], 1)
        self.assertEqual(c["faltantes"], 5)

    def test_06_remocao_pendente_e_encontro_parcial(self):
        # Empresta DEX-0002 para casa e solicita remocao pelo painel -> removido_pendente
        self.assertEqual(
            self.enviar_ev("movimentar", {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa",
                                          "operacao": "emprestar"})["aplicados"], 1)
        st, itens = self.req("GET", "/api/admin/itens?busca=DEX-0002", headers=self.ah())
        item_id = itens["itens"][0]["id"]

        st, _ = self.req("DELETE", f"/api/admin/itens/{item_id}", headers=self.ah())
        self.assertEqual(st, 200)
        st, itens = self.req("GET", "/api/admin/itens?estado=removido_pendente", headers=self.ah())
        self.assertEqual(len(itens["itens"]), 1)

        # Segunda remocao deve ser bloqueada (409)
        st, _ = self.req("DELETE", f"/api/admin/itens/{item_id}", headers=self.ah())
        self.assertEqual(st, 409)

        # Devolucao via sync conclui remocao (removido_pendente -> removido)
        r = self.enviar_ev("movimentar", {"codigo": "DEX-0002", "origem": "qr", "modalidade": "casa",
                                          "operacao": "devolver"})
        self.assertEqual(r["aplicados"], 1)
        st, itens = self.req("GET", "/api/admin/itens?estado=removido", headers=self.ah())
        self.assertTrue(any(i["id"] == item_id for i in itens["itens"]))

        # trg_encontro_parcial: 2 perdas de 2 jumpers; encontrar 1 resolve APENAS a mais antiga
        self.assertEqual(self.enviar_ev("ocorrencia", {"codigo": "DEX-CX-JUMP", "origem": "qr",
                                                       "tipo": "perdido", "quantidade": 2})["aplicados"], 1)
        self.assertEqual(self.enviar_ev("ocorrencia", {"codigo": "DEX-CX-JUMP", "origem": "qr",
                                                       "tipo": "perdido", "quantidade": 2})["aplicados"], 1)
        self.assertEqual(self.enviar_ev("ocorrencia", {"codigo": "DEX-CX-JUMP", "origem": "qr",
                                                       "tipo": "encontrado", "quantidade": 1})["aplicados"], 1)
        conn = self.banco.conectar()
        try:
            perdas = conn.execute(
                "SELECT quantidade_resolvida, status_resolucao FROM ocorrencia WHERE tipo='perdido' ORDER BY id ASC"
            ).fetchall()
        finally:
            conn.close()
        self.assertEqual([(p["quantidade_resolvida"], p["status_resolucao"]) for p in perdas],
                         [(1, "parcial"), (0, "aberta")])

    def test_07_arquivos_estaticos_e_backup(self):
        for path in ("/", "/static/style.css", "/static/app.js", "/backup.db"):
            r = Request(self.base + path, headers=self.ah())
            with _OPENER.open(r, timeout=5) as resp:
                self.assertEqual(resp.status, 200, path)
                data = resp.read()
                self.assertGreater(len(data), 100, path)
                if path == "/backup.db":
                    self.assertTrue(data.startswith(b"SQLite format 3\x00"))

    def test_08_sync_offline_em_lote_e_snapshot(self):
        # 1. Baixar snapshot para cache local da CYD
        st, snap = self.req("GET", "/api/sync/snapshot", headers=self.kh())
        self.assertEqual(st, 200, snap)
        self.assertTrue(snap["ok"])
        self.assertGreaterEqual(len(snap["usuarios"]), 2)
        self.assertEqual(len(snap["itens"]), 5)

        # 2. Enviar lote fora de ordem + item nao-dict (nao deve falhar)
        t1 = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        t2 = (datetime.now() - timedelta(minutes=8)).strftime("%Y-%m-%d %H:%M:%S")
        t3 = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
        t4 = (datetime.now() - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")

        lote = {
            "dispositivo": "cyd-01",
            "eventos": [
                "item-invalido-ignorado",
                {"uuid": "ev-2", "op": "movimentar", "data": t2, "relogio_confiavel": 1,
                 "usuario_tag": TAG_PROF,
                 "payload": {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada", "operacao": "emprestar"}},
                {"uuid": "ev-1", "op": "aula_iniciar", "data": t1, "relogio_confiavel": 1,
                 "usuario_tag": TAG_PROF, "payload": {}},
                {"uuid": "ev-3", "op": "movimentar", "data": t3, "relogio_confiavel": 1,
                 "usuario_tag": TAG_PROF,
                 "payload": {"codigo": "DEX-0001", "origem": "qr", "modalidade": "bancada", "operacao": "devolver"}},
                {"uuid": "ev-4", "op": "aula_encerrar", "data": t4, "relogio_confiavel": 1,
                 "usuario_tag": TAG_PROF,
                 "payload": {"decisao": "sem_pendencia", "feedback": 5}},
                {"uuid": "ev-5", "op": "movimentar", "data": t4, "relogio_confiavel": 0,
                 "usuario_tag": TAG_PROF,
                 "payload": {"codigo": "NAO-EXISTE", "origem": "qr", "modalidade": "casa", "operacao": "emprestar"}},
            ],
        }
        st, r = self.req("POST", "/api/sync/lote", lote, self.kh())
        self.assertEqual(st, 200, r)
        self.assertEqual(r["aplicados"], 4)
        self.assertEqual(r["conflitos"], 1)
        self.assertEqual(len(r["confirmados"]), 5)

        # 3. Reenviar o mesmo lote deve ser 100% idempotente
        st, r2 = self.req("POST", "/api/sync/lote", lote, self.kh())
        self.assertEqual(st, 200, r2)
        self.assertEqual(r2["aplicados"], 0)
        self.assertEqual(r2["duplicados"], 5)

        # 4. Conflito deve aparecer na auditoria
        st, aud = self.req("GET", "/api/admin/auditoria?alertas=1", headers=self.ah())
        self.assertTrue(any(a["evento"] == "sync_conflito" for a in aud["auditoria"]))

        # 5. Dispositivo cyd-01 deve ser classificado como kiosk
        st, res = self.req("GET", "/api/admin/resumo", headers=self.ah())
        cyd = next(d for d in res["dispositivos"] if d["id"] == "cyd-01")
        self.assertEqual(cyd["tipo"], "kiosk")
        self.assertEqual(cyd["online"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
