#!/usr/bin/env python3
"""Servidor local do DEX0199 - Sistema de Inventario e Gestao Maker.

Usa apenas a biblioteca padrao do Python (3.8+): nao precisa de pip install.

    python server/dex_server.py                # inicia na porta 8000
    python server/dex_server.py --reset        # apaga e recria o banco (com dados demo)
    python server/dex_server.py --sem-demo     # cria o banco sem dados de demonstracao

Funcoes:
  * API JSON para o terminal (ESP32 CYD) e para a estacao optica (ESP32-S3);
  * sincronizacao offline-first com ETag (304) e quarentena de seguranca;
  * painel web de administracao em http://<ip-do-pc>:8000/ com cookie HttpOnly;
  * banco SQLite local montado a partir de database/schema/*.sql com migracao automatica.
"""

import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import socket
import sqlite3
import ssl
import sys
import tempfile
import threading
import time
import traceback
from collections import deque
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import servicos as S  # noqa: E402
from db import Banco, agora, backup_automatico, caminho_padrao_db  # noqa: E402

VERSAO = "2.0.0"
DIR_STATIC = os.path.join(AQUI, "static")
ARQ_CONFIG = os.path.join(AQUI, "config.json")
COOKIE_ADMIN = "dex_admin_session"
CSP_HTML = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

CONFIG_PADRAO = {
    "host": "0.0.0.0",
    "porta": 8000,
    "api_key": "dex0199-chave-local",
    "admin_usuario": "admin",
    "admin_senha": "admin",
    "db": "",
    "tls_cert": "",
    "tls_key": "",
    "backup_dir": "",
    "backup_manter": 7,
    "rate_limit": True,
    "rate_limit_geral": 240,
    "rate_limit_login": 20,
}


def carregar_config():
    cfg = dict(CONFIG_PADRAO)
    if os.path.exists(ARQ_CONFIG):
        with open(ARQ_CONFIG, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    for chave, padrao in CONFIG_PADRAO.items():
        env = os.environ.get("DEX_" + chave.upper())
        if env is not None and env != "":
            if isinstance(padrao, bool):
                cfg[chave] = env.lower() in ("1", "true", "sim", "on")
            elif isinstance(padrao, int):
                cfg[chave] = int(env)
            else:
                cfg[chave] = env
    return cfg


# ---------------------------------------------------------------------------
# Rate Limiter em memoria por IP (janela deslizante de 60s)
# ---------------------------------------------------------------------------

class RateLimiter:
    def __init__(self, janela_s=60):
        self.janela_s = janela_s
        self._lock = threading.Lock()
        self._hits = {}
        self._ult_limpeza = time.monotonic()

    def permitir(self, bucket, ip, limite):
        if limite <= 0:
            return True, 0
        agora_m = time.monotonic()
        chave = (bucket, ip)
        with self._lock:
            if agora_m - self._ult_limpeza > 120:
                corte = agora_m - self.janela_s
                for k in list(self._hits.keys()):
                    q = self._hits[k]
                    while q and q[0] <= corte:
                        q.popleft()
                    if not q:
                        del self._hits[k]
                self._ult_limpeza = agora_m
            q = self._hits.get(chave)
            if q is None:
                q = deque()
                self._hits[chave] = q
            corte = agora_m - self.janela_s
            while q and q[0] <= corte:
                q.popleft()
            if len(q) >= limite:
                retry = max(1, int(self.janela_s - (agora_m - q[0])) + 1)
                return False, retry
            q.append(agora_m)
            return True, 0


# ---------------------------------------------------------------------------
# Resposta customizada (ETag/304, CSV, Set-Cookie)
# ---------------------------------------------------------------------------

class Resposta:
    def __init__(self, dados=None, status=200, headers=None, raw_bytes=None, content_type=None):
        self.dados = dados
        self.status = status
        self.headers = list(headers or [])
        self.raw_bytes = raw_bytes
        self.content_type = content_type


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------
# Niveis de acesso:
#   publico      - sem autenticacao
#   dispositivo  - header X-Api-Key (ESP32)
#   sessao       - X-Api-Key + X-Sessao (token devolvido no login do cracha)
#   admin_login  - endpoint de login admin (com anti-CSRF + rate limit estrito)
#   admin_logout - encerra sessao admin (com anti-CSRF)
#   admin        - cookie HttpOnly de admin_sessao (+ anti-CSRF em mutacoes)

ROTAS = []


def rota(metodo, padrao, acesso):
    def deco(fn):
        ROTAS.append((metodo, re.compile("^" + padrao + "$"), acesso, fn))
        return fn
    return deco


def _int(q, chave, padrao):
    try:
        return int(q.get(chave, [padrao])[0])
    except (TypeError, ValueError):
        return padrao


def _q(q, chave, padrao=None):
    return q.get(chave, [padrao])[0]


def _escola_admin(h, conn, ctx, q):
    sol = _q(q, "escola_id") or h.headers.get("X-Escola-Id")
    return S.escola_efetiva(conn, ctx.admin, sol)


def _etag_bate(if_none_match, etag_valor):
    if not if_none_match:
        return False
    for parte in if_none_match.split(","):
        p = parte.strip()
        if p == "*":
            return True
        if p.startswith("W/"):
            p = p[2:].strip()
        p = p.strip('"')
        if p == etag_valor:
            return True
    return False


# ---- publico / dispositivos ----

@rota("GET", "/api/ping", "publico")
def r_ping(h, conn, ctx, q, corpo, m):
    return {"ok": True, "servidor": "DEX0199", "versao": VERSAO, "hora": agora(), "epoch": int(time.time()),
            "tz_offset_s": S._tz_offset_s()}


@rota("POST", "/api/dispositivos/heartbeat", "dispositivo")
def r_heartbeat(h, conn, ctx, q, corpo, m):
    esc = ctx.escola_id
    if corpo.get("escola_id") not in (None, "") and not h.headers.get("X-Escola-Id") and not ctx.dispositivo:
        try:
            eid = int(corpo.get("escola_id"))
            if conn.execute("SELECT 1 FROM escola WHERE id = ?", (eid,)).fetchone():
                esc = eid
        except (TypeError, ValueError):
            pass
    disp_id = ctx.dispositivo or corpo.get("id")
    S.heartbeat(conn, disp_id, corpo.get("tipo", "outro"),
                corpo.get("ip") or h.client_address[0], corpo.get("firmware"), corpo.get("info"),
                escola_id=esc)
    return {"ok": True, "hora": agora(), "epoch": int(time.time())}


@rota("POST", "/api/camera/leitura", "dispositivo")
def r_camera_leitura(h, conn, ctx, q, corpo, m):
    disp = ctx.dispositivo or corpo.get("dispositivo") or "camera"
    S.heartbeat(conn, disp, "camera", h.client_address[0], escola_id=ctx.escola_id)
    return S.registrar_leitura(conn, disp, corpo.get("codigo"), corpo.get("origem", "qr"),
                               consumida=corpo.get("consumida", False), escola_id=ctx.escola_id)


# ---- sincronizacao offline-first (CYD <-> servidor central) ----

@rota("GET", "/api/sync/snapshot", "dispositivo")
def r_sync_snapshot(h, conn, ctx, q, corpo, m):
    snap = S.sync_snapshot(conn, escola_id=ctx.escola_id)
    etag = snap["etag"]
    etag_hdr = '"%s"' % etag
    if _etag_bate(h.headers.get("If-None-Match"), etag):
        return Resposta(status=304, headers=[("ETag", etag_hdr)], raw_bytes=b"")
    return Resposta(dados=snap, status=200, headers=[("ETag", etag_hdr)])


@rota("POST", "/api/sync/lote", "dispositivo")
def r_sync_lote(h, conn, ctx, q, corpo, m):
    disp = ctx.dispositivo or corpo.get("dispositivo") or "kiosk"
    return S.sync_lote(conn, disp, corpo.get("eventos", []), escola_id=ctx.escola_id)


# ---- terminal (kiosk) ----

@rota("GET", "/api/kiosk/ping", "dispositivo")
def r_k_ping(h, conn, ctx, q, corpo, m):
    return r_ping(h, conn, ctx, q, corpo, m)


@rota("POST", "/api/kiosk/login", "dispositivo")
def r_k_login(h, conn, ctx, q, corpo, m):
    return S.login(conn, corpo.get("tag"), ctx.dispositivo, escola_id=ctx.escola_id)


@rota("POST", "/api/kiosk/devolucao-expressa", "dispositivo")
def r_k_devolucao_expressa(h, conn, ctx, q, corpo, m):
    return S.devolucao_expressa(conn, ctx, corpo.get("codigo"), corpo.get("origem", "qr"))


@rota("GET", "/api/kiosk/leitura", "dispositivo")
def r_k_leitura(h, conn, ctx, q, corpo, m):
    return S.proxima_leitura(conn, escola_id=ctx.escola_id, dispositivo_id=_q(q, "dispositivo"))


@rota("POST", "/api/kiosk/logout", "sessao")
def r_k_logout(h, conn, ctx, q, corpo, m):
    return S.logout(conn, ctx)


@rota("GET", "/api/kiosk/sessao", "sessao")
def r_k_sessao(h, conn, ctx, q, corpo, m):
    u = ctx.usuario
    return {"ok": True, "usuario": {"id": u["id"], "nome": u["nome"], "tipo": u["tipo"], "escola_id": ctx.escola_id},
            "perfil": S.PERFIL[u["tipo"]], "aula": S.resumo_aula(conn, u, escola_id=ctx.escola_id)}


@rota("GET", "/api/kiosk/itens", "sessao")
def r_k_itens(h, conn, ctx, q, corpo, m):
    return S.listar_itens_kiosk(conn, _int(q, "pagina", 0), _int(q, "tam", 5), escola_id=ctx.escola_id)


@rota("GET", "/api/kiosk/tipos", "sessao")
def r_k_tipos(h, conn, ctx, q, corpo, m):
    return S.listar_tipos_kiosk(conn, _int(q, "pagina", 0), _int(q, "tam", 4), escola_id=ctx.escola_id)


@rota("GET", "/api/kiosk/consulta", "sessao")
def r_k_consulta(h, conn, ctx, q, corpo, m):
    return S.consultar(conn, _q(q, "codigo", ""), escola_id=ctx.escola_id)


@rota("POST", "/api/kiosk/cadastrar", "sessao")
def r_k_cadastrar(h, conn, ctx, q, corpo, m):
    return S.cadastrar_item(conn, ctx, codigo=corpo.get("codigo"), origem=corpo.get("origem"),
                            tipo_id=corpo.get("tipo_id"), rotulo=corpo.get("rotulo"))


@rota("POST", "/api/kiosk/movimentar", "sessao")
def r_k_movimentar(h, conn, ctx, q, corpo, m):
    return S.movimentar(conn, ctx, corpo.get("codigo"), corpo.get("origem"), corpo.get("modalidade"),
                        corpo.get("operacao", "auto"), corpo.get("quantidade"), corpo.get("turma_beneficiario"))


@rota("POST", "/api/kiosk/ocorrencia", "sessao")
def r_k_ocorrencia(h, conn, ctx, q, corpo, m):
    return S.registrar_ocorrencia(conn, ctx, corpo.get("codigo"), corpo.get("origem"), corpo.get("tipo"),
                                  corpo.get("quantidade", 1), corpo.get("descricao"))


@rota("GET", "/api/kiosk/aula", "sessao")
def r_k_aula(h, conn, ctx, q, corpo, m):
    return S.obter_aula(conn, ctx)


@rota("POST", "/api/kiosk/aula/iniciar", "sessao")
def r_k_aula_iniciar(h, conn, ctx, q, corpo, m):
    return S.iniciar_aula(conn, ctx)


@rota("POST", "/api/kiosk/aula/autorizar", "sessao")
def r_k_aula_autorizar(h, conn, ctx, q, corpo, m):
    return S.autorizar_monitor(conn, ctx, corpo.get("tag"))


@rota("POST", "/api/kiosk/aula/encerrar", "sessao")
def r_k_aula_encerrar(h, conn, ctx, q, corpo, m):
    return S.encerrar_aula(conn, ctx, corpo.get("decisao"), corpo.get("feedback"), corpo.get("comentario"))


@rota("GET", "/api/kiosk/conferencia", "sessao")
def r_k_conf(h, conn, ctx, q, corpo, m):
    return S.status_conferencia(conn, escola_id=ctx.escola_id)


@rota("POST", "/api/kiosk/conferencia/iniciar", "sessao")
def r_k_conf_iniciar(h, conn, ctx, q, corpo, m):
    return S.iniciar_conferencia(conn, ctx)


@rota("POST", "/api/kiosk/conferencia/ler", "sessao")
def r_k_conf_ler(h, conn, ctx, q, corpo, m):
    return S.ler_conferencia(conn, ctx, corpo.get("codigo"), corpo.get("origem"))


@rota("POST", "/api/kiosk/conferencia/encerrar", "sessao")
def r_k_conf_encerrar(h, conn, ctx, q, corpo, m):
    return S.encerrar_conferencia(conn, ctx)


# ---- autenticacao admin (cookie HttpOnly; SameSite=Strict) ----

@rota("POST", "/api/admin/auth/login", "admin_login")
def r_a_login(h, conn, ctx, q, corpo, m):
    res = S.admin_login(conn, corpo.get("usuario"), corpo.get("senha"), ip=h.client_address[0])
    cookie = "%s=%s; HttpOnly; SameSite=Strict; Path=/" % (COOKIE_ADMIN, res["token"])
    if h.server.tls_ativo:
        cookie += "; Secure"
    return Resposta(
        dados={"ok": True, "admin": res["admin"], "escolas": S.listar_escolas(conn, res["admin"])},
        status=200,
        headers=[("Set-Cookie", cookie)],
    )


@rota("GET", "/api/admin/auth/me", "admin")
def r_a_me(h, conn, ctx, q, corpo, m):
    return {"ok": True, "admin": ctx.admin, "escolas": S.listar_escolas(conn, ctx.admin)}


@rota("POST", "/api/admin/auth/logout", "admin_logout")
def r_a_logout(h, conn, ctx, q, corpo, m):
    S.admin_logout(conn, h._cookie_admin())
    cookie = "%s=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0" % COOKIE_ADMIN
    if h.server.tls_ativo:
        cookie += "; Secure"
    return Resposta(dados={"ok": True, "msg": "Sessao encerrada"}, status=200, headers=[("Set-Cookie", cookie)])


@rota("POST", "/api/admin/auth/senha", "admin")
def r_a_senha(h, conn, ctx, q, corpo, m):
    return S.admin_alterar_senha(conn, ctx.admin, corpo.get("senha_atual"), corpo.get("senha_nova"),
                                 token_atual=h._cookie_admin())


# ---- escolas e contas admin (rede DF) ----

@rota("GET", "/api/admin/escolas", "admin")
def r_a_escolas(h, conn, ctx, q, corpo, m):
    return {"ok": True, "escolas": S.listar_escolas(conn, ctx.admin)}


@rota("POST", "/api/admin/escolas", "admin")
def r_a_escola_nova(h, conn, ctx, q, corpo, m):
    return S.salvar_escola(conn, corpo, ctx.admin)


@rota("PUT", r"/api/admin/escolas/(\d+)", "admin")
def r_a_escola_edit(h, conn, ctx, q, corpo, m):
    return S.salvar_escola(conn, corpo, ctx.admin, int(m.group(1)))


@rota("GET", "/api/admin/admins", "admin")
def r_a_admins(h, conn, ctx, q, corpo, m):
    return {"ok": True, "admins": S.listar_admins(conn, ctx.admin)}


@rota("POST", "/api/admin/admins", "admin")
def r_a_admin_novo(h, conn, ctx, q, corpo, m):
    return S.salvar_admin(conn, corpo, ctx.admin)


@rota("PUT", r"/api/admin/admins/(\d+)", "admin")
def r_a_admin_edit(h, conn, ctx, q, corpo, m):
    return S.salvar_admin(conn, corpo, ctx.admin, int(m.group(1)))


# ---- painel web (admin) ----

@rota("GET", "/api/admin/resumo", "admin")
def r_a_resumo(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.resumo_painel(conn, h.server.banco.caminho, escola_id=esc)


@rota("GET", "/api/admin/usuarios", "admin")
def r_a_usuarios(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return {"ok": True, "usuarios": S.listar_usuarios(conn, escola_id=esc)}


@rota("POST", "/api/admin/usuarios", "admin")
def r_a_usuario_novo(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.salvar_usuario(conn, corpo, escola_id=esc, admin=ctx.admin)


@rota("PUT", r"/api/admin/usuarios/(\d+)", "admin")
def r_a_usuario_edit(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.salvar_usuario(conn, corpo, int(m.group(1)), escola_id=esc, admin=ctx.admin)


@rota("POST", r"/api/admin/usuarios/(\d+)/anonimizar", "admin")
def r_a_usuario_anon(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.anonimizar_usuario(conn, int(m.group(1)), admin=ctx.admin, escola_id=esc)


@rota("GET", "/api/admin/tipos", "admin")
def r_a_tipos(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return {"ok": True, "tipos": S.listar_tipos(conn, escola_id=esc)}


@rota("POST", "/api/admin/tipos", "admin")
def r_a_tipo_novo(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.salvar_tipo(conn, corpo, escola_id=esc, admin=ctx.admin)


@rota("PUT", r"/api/admin/tipos/(\d+)", "admin")
def r_a_tipo_edit(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.salvar_tipo(conn, corpo, int(m.group(1)), escola_id=esc, admin=ctx.admin)


# ---- v4: consumo, composicao de kits, dados de extensao ----

@rota("POST", r"/api/admin/tipos/(\d+)/consumo", "admin")
def r_a_tipo_consumo(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.registrar_consumo(conn, int(m.group(1)), corpo.get("quantidade"), corpo.get("observacao"),
                               escola_id=esc, admin=ctx.admin)


@rota("GET", r"/api/admin/tipos/(\d+)/kit", "admin")
def r_a_kit(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.listar_kit(conn, int(m.group(1)), escola_id=esc)


@rota("POST", r"/api/admin/tipos/(\d+)/kit", "admin")
def r_a_kit_salvar(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.salvar_kit_componente(conn, int(m.group(1)), corpo, escola_id=esc, admin=ctx.admin)


@rota("DELETE", r"/api/admin/tipos/(\d+)/kit/(\d+)", "admin")
def r_a_kit_remover(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.remover_kit_componente(conn, int(m.group(1)), int(m.group(2)), escola_id=esc, admin=ctx.admin)


@rota("PUT", r"/api/admin/aulas/(\d+)", "admin")
def r_a_aula_dados(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.atualizar_dados_aula(conn, int(m.group(1)), corpo, escola_id=esc, admin=ctx.admin)


@rota("GET", "/api/admin/relatorios/publico", "admin")
def r_a_rel_publico(h, conn, ctx, q, corpo, m):
    # Superadmin pode pedir a rede inteira com ?rede=1
    if _q(q, "rede") == "1" and ctx.admin.get("escola_id") is None:
        return S.relatorio_publico(conn, None)
    return S.relatorio_publico(conn, _escola_admin(h, conn, ctx, q))


@rota("GET", "/api/admin/itens", "admin")
def r_a_itens(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    res = S.listar_itens(conn, _q(q, "estado"), _q(q, "tipo_id"), _q(q, "busca"),
                         escola_id=esc, limit=_int(q, "limit", 100), offset=_int(q, "offset", 0))
    return {"ok": True, **res}


@rota("POST", "/api/admin/itens", "admin")
def r_a_item_novo(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.criar_item_painel(conn, corpo, escola_id=esc, admin=ctx.admin)


@rota("PUT", r"/api/admin/itens/(\d+)", "admin")
def r_a_item_edit(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.atualizar_item(conn, int(m.group(1)), corpo, escola_id=esc, admin=ctx.admin)


@rota("DELETE", r"/api/admin/itens/(\d+)", "admin")
def r_a_item_del(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.remover_item(conn, int(m.group(1)), escola_id=esc, admin=ctx.admin)


@rota("POST", r"/api/admin/itens/(\d+)/devolver", "admin")
def r_a_item_devolver(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.devolver_pelo_painel(conn, int(m.group(1)), escola_id=esc, admin=ctx.admin)


@rota("GET", "/api/admin/emprestimos", "admin")
def r_a_emprestimos(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return {"ok": True, "emprestimos": S.listar_emprestimos(conn, escola_id=esc)}


@rota("GET", "/api/admin/aulas", "admin")
def r_a_aulas(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    res = S.listar_aulas(conn, limit=_int(q, "limit", 50), offset=_int(q, "offset", 0), escola_id=esc)
    return {"ok": True, **res}


@rota("POST", r"/api/admin/aulas/(\d+)/cancelar", "admin")
def r_a_aula_cancelar(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.cancelar_aula(conn, int(m.group(1)), escola_id=esc, admin=ctx.admin)


@rota("GET", "/api/admin/ocorrencias", "admin")
def r_a_ocorrencias(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    res = S.listar_ocorrencias(conn, _q(q, "abertas") == "1", escola_id=esc,
                               limit=_int(q, "limit", 100), offset=_int(q, "offset", 0))
    return {"ok": True, **res}


@rota("POST", r"/api/admin/ocorrencias/(\d+)/resolver", "admin")
def r_a_ocorrencia_resolver(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.resolver_ocorrencia(conn, int(m.group(1)), corpo.get("acao"), corpo.get("texto"),
                                 escola_id=esc, admin=ctx.admin)


@rota("GET", "/api/admin/historico", "admin")
def r_a_historico(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    lim = _int(q, "limit", _int(q, "limite", 100))
    res = S.listar_historico(conn, limit=lim, offset=_int(q, "offset", 0),
                             tipo=_q(q, "tipo"), busca=_q(q, "busca"), escola_id=esc)
    return {"ok": True, **res}


@rota("GET", "/api/admin/conferencias", "admin")
def r_a_conferencias(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return {"ok": True, "conferencias": S.listar_conferencias(conn, escola_id=esc)}


@rota("GET", r"/api/admin/conferencias/(\d+)/faltantes", "admin")
def r_a_conf_faltantes(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return {"ok": True, "faltantes": S.faltantes_conferencia(conn, int(m.group(1)), escola_id=esc)}


@rota("GET", "/api/admin/auditoria", "admin")
def r_a_auditoria(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    res = S.listar_auditoria(conn, _q(q, "alertas") == "1",
                             limit=_int(q, "limit", 100), offset=_int(q, "offset", 0), escola_id=esc)
    return {"ok": True, **res}


@rota("POST", r"/api/admin/auditoria/(\d+)/reconhecer", "admin")
def r_a_auditoria_ok(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.reconhecer_alerta(conn, int(m.group(1)), admin=ctx.admin,
                               justificativa=corpo.get("justificativa"), escola_id=esc)


@rota("GET", "/api/admin/quarentena", "admin")
def r_a_quarentena(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    somente_abertas = _q(q, "abertas", "1") != "0"
    res = S.listar_quarentena(conn, somente_abertas=somente_abertas, escola_id=esc,
                              limit=_int(q, "limit", 100), offset=_int(q, "offset", 0))
    return {"ok": True, **res}


@rota("POST", r"/api/admin/quarentena/(\d+)/resolver", "admin")
def r_a_quarentena_resolver(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    return S.resolver_quarentena(conn, int(m.group(1)), admin=ctx.admin,
                                 resolucao=corpo.get("resolucao"), escola_id=esc)


@rota("GET", r"/api/admin/exportar/([a-z]+)\.csv", "admin")
def r_a_exportar_csv(h, conn, ctx, q, corpo, m):
    esc = _escola_admin(h, conn, ctx, q)
    ent = m.group(1)
    dados = S.exportar_csv(conn, ent, escola_id=esc)
    nome = "dex0199-%s-%s.csv" % (ent, time.strftime("%Y%m%d-%H%M%S"))
    return Resposta(
        raw_bytes=dados,
        status=200,
        content_type="text/csv; charset=utf-8",
        headers=[("Content-Disposition", 'attachment; filename="%s"' % nome)],
    )


@rota("GET", "/api/admin/config", "admin")
def r_a_config(h, conn, ctx, q, corpo, m):
    esquema = "https" if h.server.tls_ativo else "http"
    eh_super = ctx.admin.get("escola_id") is None
    resp = {"ok": True, "config": S.obter_config(conn), "somente_leitura": not eh_super,
            "ips": ips_locais(), "porta": h.server.server_address[1], "esquema": esquema}
    if eh_super:
        resp["api_key"] = h.server.cfg["api_key"]
    return resp


@rota("PUT", "/api/admin/config", "admin")
def r_a_config_salvar(h, conn, ctx, q, corpo, m):
    if ctx.admin.get("escola_id") is not None:
        raise S.ErroNegocio("Apenas o superadmin da rede pode alterar configuracoes globais", 403)
    esc = _escola_admin(h, conn, ctx, q)
    return S.salvar_config(conn, corpo, admin=ctx.admin, escola_id=esc)


@rota("POST", "/api/admin/leitura", "admin")
def r_a_simular_leitura(h, conn, ctx, q, corpo, m):
    """Simula uma leitura da camera (util para testar o terminal sem a ESP32-S3)."""
    esc = _escola_admin(h, conn, ctx, q)
    return S.registrar_leitura(conn, "painel", corpo.get("codigo"), corpo.get("origem", "qr"),
                               consumida=corpo.get("consumida", False), escola_id=esc)


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def ips_locais():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    ips.discard("127.0.0.1")
    return sorted(ips)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "DEX0199"
    sys_version = ""
    timeout = 15

    # silencia o polling do terminal no console
    def log_message(self, fmt, *args):
        if getattr(self, "_silencioso", False):
            return
        sys.stderr.write("%s [%s] %s\n" % (self.client_address[0], time.strftime("%H:%M:%S"), fmt % args))

    def do_GET(self):
        self._despachar("GET")

    def do_POST(self):
        self._despachar("POST")

    def do_PUT(self):
        self._despachar("PUT")

    def do_DELETE(self):
        self._despachar("DELETE")

    def do_PATCH(self):
        self._despachar("PATCH")

    def do_HEAD(self):
        self._despachar("HEAD")

    def do_OPTIONS(self):
        self.send_response(405)
        self._cabecalhos_seguranca()
        self.send_header("Allow", "GET, POST, PUT, DELETE")
        self.send_header("Content-Length", "0")
        self.end_headers()

    # --- seguranca e utilitarios de resposta ---

    def _cabecalhos_seguranca(self, eh_html=False):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if eh_html:
            self.send_header("Content-Security-Policy", CSP_HTML)

    def _json(self, status, obj, ascii_only=False, headers=None):
        if ascii_only:
            obj = S.ascii_para_display(obj)
        dados = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        hdrs = headers or []
        tem_etag = any(k.lower() == "etag" for k, _ in hdrs)
        self.send_response(status)
        self._cabecalhos_seguranca()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-cache" if tem_etag else "no-store")
        for k, v in hdrs:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(dados)

    def _raw(self, status, dados, content_type=None, headers=None):
        hdrs = headers or []
        tem_etag = any(k.lower() == "etag" for k, _ in hdrs)
        self.send_response(status)
        self._cabecalhos_seguranca(eh_html=bool(content_type and content_type.startswith("text/html")))
        if content_type:
            self.send_header("Content-Type", content_type)
        if status not in (204, 304):
            self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-cache" if (status == 304 or tem_etag) else "no-store")
        for k, v in hdrs:
            self.send_header(k, v)
        self.end_headers()
        if dados and self.command != "HEAD" and status not in (204, 304):
            self.wfile.write(dados)

    def _arquivo(self, caminho, nome_download=None):
        tipo = mimetypes.guess_type(caminho)[0] or "application/octet-stream"
        eh_html = (tipo == "text/html")
        if tipo.startswith("text/") or tipo in ("application/javascript",):
            tipo += "; charset=utf-8"
        tamanho = os.path.getsize(caminho)
        self.send_response(200)
        self._cabecalhos_seguranca(eh_html=eh_html)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(tamanho))
        self.send_header("Cache-Control", "no-cache" if not nome_download else "no-store")
        if nome_download:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % nome_download)
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(caminho, "rb") as f:
            while True:
                bloco = f.read(65536)
                if not bloco:
                    break
                self.wfile.write(bloco)

    def _cookie_admin(self):
        raw = self.headers.get("Cookie", "")
        if not raw:
            return None
        ck = SimpleCookie()
        try:
            ck.load(raw)
        except Exception:
            return None
        m = ck.get(COOKIE_ADMIN)
        return m.value if m else None

    def _autenticar_admin(self, conn):
        tok = self._cookie_admin()
        return S.autenticar_admin_sessao(conn, tok)

    def _csrf_ok(self):
        """Exige X-Requested-With: DEX0199 ou Origin same-origin em mutacoes /api/admin/*."""
        if self.headers.get("X-Requested-With") == "DEX0199":
            return True
        origin = self.headers.get("Origin")
        host = self.headers.get("Host")
        if origin and host:
            p = urlparse(origin)
            esquema_esp = "https" if self.server.tls_ativo else "http"
            if p.scheme == esquema_esp and p.netloc and p.netloc.lower() == host.lower():
                return True
        return False

    def _api_key_ok(self, conn, dispositivo_id):
        """Aceita APENAS header X-Api-Key (sem ?key= na URL - BE-17). Suporta chave por dispositivo."""
        chave = self.headers.get("X-Api-Key")
        if not chave:
            return False, None
        disp = S.obter_dispositivo(conn, dispositivo_id) if dispositivo_id else None
        if disp is not None and disp["api_key_hash"]:
            h_in = hashlib.sha256(str(chave).encode("utf-8")).hexdigest()
            return hmac.compare_digest(h_in, str(disp["api_key_hash"])), disp
        return hmac.compare_digest(str(chave), str(self.server.cfg["api_key"])), disp

    def _ler_corpo(self):
        cl_hdr = self.headers.get("Content-Length")
        if cl_hdr is None or cl_hdr == "":
            tamanho = 0
        else:
            try:
                tamanho = int(cl_hdr)
            except ValueError:
                raise S.ErroNegocio("Content-Length invalido", 400)
            if tamanho < 0:
                raise S.ErroNegocio("Content-Length invalido", 400)
        if tamanho > 1_000_000:
            raise S.ErroNegocio("Corpo da requisicao muito grande", 413)

        tipo = (self.headers.get("Content-Type") or "").lower()
        # Rejeita application/x-www-form-urlencoded (e nao-JSON com corpo) com HTTP 415 (SEC-10/BE-07)
        if "application/x-www-form-urlencoded" in tipo:
            raise S.ErroNegocio("Content-Type nao suportado; use application/json", 415)
        if tamanho == 0:
            return {}
        if tipo and "application/json" not in tipo:
            raise S.ErroNegocio("Content-Type nao suportado; use application/json", 415)

        bruto = self.rfile.read(tamanho)
        try:
            texto = bruto.decode("utf-8")
        except UnicodeDecodeError:
            raise S.ErroNegocio("Codificacao UTF-8 invalida", 400)
        try:
            dados = json.loads(texto or "{}")
        except ValueError:
            raise S.ErroNegocio("JSON invalido", 400)
        if not isinstance(dados, dict):
            raise S.ErroNegocio("JSON deve ser um objeto", 400)
        return dados

    def _checar_rate_limit(self, bucket, limite):
        if not self.server.cfg.get("rate_limit", True):
            return True
        ok, retry = self.server.limiter.permitir(bucket, self.client_address[0], limite)
        if not ok:
            self._json(429, {"ok": False, "msg": "Muitas requisicoes; aguarde %ds" % retry},
                       headers=[("Retry-After", str(retry))])
            return False
        return True

    # --- despacho ---

    def _despachar(self, metodo):
        url = urlparse(self.path)
        caminho = url.path.rstrip("/") or "/"
        q = parse_qs(url.query)
        kiosk = (caminho.startswith("/api/kiosk") or caminho.startswith("/api/camera")
                 or caminho.startswith("/api/dispositivos") or caminho.startswith("/api/sync"))
        self._silencioso = caminho in ("/api/kiosk/leitura", "/api/dispositivos/heartbeat", "/api/kiosk/ping")

        # Rate limit geral
        if not self._checar_rate_limit("geral", int(self.server.cfg.get("rate_limit_geral", 240))):
            return

        # Arquivos estaticos do painel e download de backup
        if not caminho.startswith("/api/"):
            if metodo != "GET":
                return self._json(405, {"ok": False, "msg": "Metodo nao permitido"}, headers=[("Allow", "GET")])
            if caminho == "/favicon.ico":
                return self._raw(204, b"")
            if caminho == "/":
                return self._arquivo(os.path.join(DIR_STATIC, "index.html"))
            if caminho == "/backup.db":
                return self._backup()
            if caminho.startswith("/static/"):
                rel = caminho[len("/static/"):]
                if "/" not in rel and "\\" not in rel and rel not in ("", ".", ".."):
                    alvo = os.path.join(DIR_STATIC, rel)
                    if os.path.isfile(alvo):
                        return self._arquivo(alvo)
            return self._json(404, {"ok": False, "msg": "Nao encontrado"})

        # Procura rota correspondente (e coleta metodos permitidos para HTTP 405)
        match_rota = None
        metodos_permitidos = []
        for m_rota, regex, acesso, fn in ROTAS:
            m = regex.match(caminho)
            if m:
                metodos_permitidos.append(m_rota)
                if m_rota == metodo:
                    match_rota = (acesso, fn, m)
                    break

        if match_rota is None:
            if metodos_permitidos:
                allow = ", ".join(sorted(set(metodos_permitidos)))
                return self._json(405, {"ok": False, "msg": "Metodo nao permitido"},
                                  ascii_only=kiosk, headers=[("Allow", allow)])
            return self._json(404, {"ok": False, "msg": "Rota nao encontrada"}, ascii_only=kiosk)

        acesso, fn, m = match_rota

        # Rate limit especifico para login administrativo
        if acesso == "admin_login":
            if not self._checar_rate_limit("login", int(self.server.cfg.get("rate_limit_login", 20))):
                return

        conn = None
        try:
            dispositivo = self.headers.get("X-Dispositivo") or None

            # 1) Anti-CSRF ANTES de ler o corpo em qualquer mutacao /api/admin/* (SEC-10/SEC-12)
            if acesso in ("admin", "admin_login", "admin_logout") and metodo in ("POST", "PUT", "DELETE"):
                if not self._csrf_ok():
                    return self._json(403, {"ok": False, "msg": "Requisicao bloqueada por protecao anti-CSRF"})

            conn = self.server.banco.conectar()
            ctx = S.Ctx(dispositivo=dispositivo)

            # 2) Autenticacao ANTES de _ler_corpo() (SEC-12)
            if acesso == "admin":
                admin = self._autenticar_admin(conn)
                if admin is None:
                    return self._json(401, {"ok": False, "msg": "Sessao administrativa ausente ou expirada"})
                ctx.admin = admin
            elif acesso in ("dispositivo", "sessao"):
                ok_key, disp_row = self._api_key_ok(conn, dispositivo)
                if not ok_key:
                    return self._json(401, {"ok": False, "msg": "API key invalida"}, ascii_only=True)
                escola_explicita = None
                if disp_row is not None:
                    ctx.escola_id = int(disp_row["escola_id"])
                    escola_explicita = ctx.escola_id
                elif self.headers.get("X-Escola-Id"):
                    try:
                        eid = int(self.headers.get("X-Escola-Id"))
                    except ValueError:
                        raise S.ErroNegocio("X-Escola-Id invalido", 400)
                    if conn.execute("SELECT 1 FROM escola WHERE id = ?", (eid,)).fetchone() is None:
                        raise S.ErroNegocio("Escola nao encontrada", 404)
                    ctx.escola_id = eid
                    escola_explicita = eid
                if acesso == "sessao":
                    ctx = S.autenticar(conn, self.headers.get("X-Sessao"), dispositivo,
                                       escola_dispositivo=escola_explicita)

            # 3) Leitura e validacao do corpo JSON (apos autenticacao!)
            corpo = self._ler_corpo()

            # 4) Executa a rota (sem heartbeat automatico em GET - BE-16)
            resposta = fn(self, conn, ctx, q, corpo, m)
            if isinstance(resposta, Resposta):
                if resposta.raw_bytes is not None:
                    return self._raw(resposta.status, resposta.raw_bytes,
                                     content_type=resposta.content_type, headers=resposta.headers)
                return self._json(resposta.status, resposta.dados, ascii_only=kiosk, headers=resposta.headers)
            return self._json(200, resposta, ascii_only=kiosk)
        except S.ErroNegocio as e:
            corpo_erro = {"ok": False, "msg": e.msg}
            corpo_erro.update(e.extra)
            return self._json(e.status, corpo_erro, ascii_only=kiosk)
        except sqlite3.IntegrityError as e:
            return self._json(409, {"ok": False, "msg": S.mensagem_integridade(e)}, ascii_only=kiosk)
        except sqlite3.OperationalError:
            traceback.print_exc()
            return self._json(503, {"ok": False, "msg": "Banco de dados temporariamente ocupado"}, ascii_only=kiosk)
        except Exception:
            # Nunca vaza str(e) para o cliente (SEC-17 / BE-11)
            traceback.print_exc()
            return self._json(500, {"ok": False, "msg": "Erro interno do servidor"}, ascii_only=kiosk)
        finally:
            if conn is not None:
                conn.close()

    def _backup(self):
        conn = self.server.banco.conectar()
        try:
            admin = self._autenticar_admin(conn)
            if admin is None:
                return self._json(401, {"ok": False, "msg": "Sessao administrativa ausente ou expirada"})
            if admin.get("escola_id") is not None:
                return self._json(403, {"ok": False, "msg": "Apenas o superadmin da rede pode baixar o backup completo"})
            S.auditar(conn, None, "backup_download", {"ip": self.client_address[0]},
                      admin_id=admin["id"], escola_id=1)
        finally:
            conn.close()

        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            self.server.banco.backup_para(tmp)
            self._arquivo(tmp, "dex0199-backup-%s.db" % time.strftime("%Y%m%d-%H%M%S"))
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, endereco, banco, cfg):
        super().__init__(endereco, Handler)
        self.banco = banco
        self.cfg = cfg
        self.limiter = RateLimiter(janela_s=60)
        self.tls_ativo = False

        # Garante conta admin inicial em admin_conta (hash scrypt)
        conn = self.banco.conectar()
        try:
            S.garantir_admin_inicial(conn, cfg.get("admin_usuario", "admin"), cfg.get("admin_senha", "admin"))
        finally:
            conn.close()

        # TLS opcional
        cert = (cfg.get("tls_cert") or "").strip()
        key = (cfg.get("tls_key") or "").strip()
        if cert and key:
            ctx_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx_tls.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx_tls.load_cert_chain(certfile=cert, keyfile=key)
            self.socket = ctx_tls.wrap_socket(self.socket, server_side=True)
            self.tls_ativo = True


def criar_servidor(cfg, banco):
    return Servidor((cfg["host"], int(cfg["porta"])), banco, cfg)


def _iniciar_manutencao_periodica(banco, cfg, parar_evento):
    """Thread de fundo: backup diario automatico + limpeza LGPD a cada 6 horas."""
    pasta_bak = (cfg.get("backup_dir") or "").strip() or None
    max_manter = int(cfg.get("backup_manter", 7))

    def _ciclo():
        while not parar_evento.is_set():
            try:
                backup_automatico(banco.caminho, pasta_bak, max_manter=max_manter)
                conn = banco.conectar()
                try:
                    S.limpar_dados_antigos(conn)
                finally:
                    conn.close()
            except Exception:
                traceback.print_exc()
            parar_evento.wait(6 * 3600)

    th = threading.Thread(target=_ciclo, name="dex-manutencao", daemon=True)
    th.start()
    return th


def main(argv=None):
    cfg = carregar_config()
    ap = argparse.ArgumentParser(description="Servidor local DEX0199")
    ap.add_argument("--porta", type=int, default=cfg["porta"])
    ap.add_argument("--host", default=cfg["host"])
    ap.add_argument("--db", default=cfg["db"] or caminho_padrao_db(), help="caminho do arquivo SQLite")
    ap.add_argument("--reset", action="store_true", help="apaga e recria o banco")
    ap.add_argument("--sem-demo", action="store_true", help="nao insere dados de demonstracao ao criar o banco")
    ap.add_argument("--kit-ge1", action="store_true", help="carrega catalogo e composicao do Kit Robotica GE1 (escola 1)")
    args = ap.parse_args(argv)
    cfg.update({"porta": args.porta, "host": args.host})

    banco = Banco(args.db)
    criado = banco.inicializar(demo=not args.sem_demo, reset=args.reset, kit_ge1=args.kit_ge1)
    srv = criar_servidor(cfg, banco)

    parar = threading.Event()
    _iniciar_manutencao_periodica(banco, cfg, parar)

    esquema = "https" if srv.tls_ativo else "http"
    print("=" * 64)
    print(" DEX0199 - Servidor local v%s" % VERSAO)
    print("=" * 64)
    print(" Banco SQLite : %s%s" % (banco.caminho, "  (criado agora)" if criado else ""))
    print(" Painel web   : %s://localhost:%d/" % (esquema, args.porta))
    for ip in ips_locais():
        print(' Para a CYD   : #define SERVER_URL "%s://%s:%d"' % (esquema, ip, args.porta))
    print(" API key      : %s" % cfg["api_key"])
    if cfg.get("admin_senha") == "admin":
        print(" AVISO: altere a senha padrao do administrador pelo painel web!")
    print(" Ctrl+C para encerrar.")
    print("=" * 64)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando...")
    finally:
        parar.set()
        srv.server_close()


if __name__ == "__main__":
    main()
