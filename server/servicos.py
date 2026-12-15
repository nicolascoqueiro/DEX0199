"""Regras de negocio do DEX0199 (terminal, camera, sync offline e painel web).

Todas as funcoes recebem uma conexao SQLite (ver db.Banco.conectar) e
levantam ErroNegocio com mensagem amigavel quando algo nao e permitido.
Varias regras tambem sao garantidas pelos triggers do banco.
"""

import csv
import hashlib
import hmac
import io
import json
import re
import secrets
import sqlite3
import time
import unicodedata
import uuid
from datetime import datetime, timedelta

from db import FORMATO_DATA, agora, transacao

PERFIL = {"docente": "PROFESSOR", "monitor": "MONITOR", "admin": "ADMIN"}
ESTADOS_ITEM = ("disponivel", "emprestado", "manutencao", "perdido", "removido", "removido_pendente")
TIPOS_OCORRENCIA = ("danificado", "perdido", "encontrado", "furto", "outro")
MODALIDADES = ("bancada", "casa")
TAG_PAINEL = "PAINEL-WEB"

MAX_EVENTOS_LOTE = 50
LIMITE_ONLINE_S = 60
JANELA_LEITURA_S = 15
TTL_SESSAO_ABS_MIN = 60
TTL_ADMIN_MIN = 30
TTL_ADMIN_ABS_H = 8

_RE_CODIGO = re.compile(r"^[A-Za-z0-9._:/ -]{1,64}$")
_RE_HEX = re.compile(r"^[0-9A-Fa-f]+$")
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_DUMMY_HASH = "scrypt$16384$8$1$00000000000000000000000000000000$" + ("00" * 32)

# Apenas campos de exibicao perdem acentos para o display ASCII da CYD (SYNC-01).
# Campos de codigo/chave (qr, nfc, cod, tag, uuid, etag, token, estado, tipo, op) NUNCA sao alterados.
CAMPOS_DISPLAY_ASCII = frozenset({
    "nome", "rotulo", "resp", "autorizador", "msg", "docente", "escola_nome",
    "tipo_nome", "responsavel", "descricao", "observacao", "comentario", "detalhe",
    "turma_beneficiario",
})


class ErroNegocio(Exception):
    def __init__(self, msg, status=400, **extra):
        super().__init__(msg)
        self.msg = msg
        self.status = status
        self.extra = extra


class Ctx:
    """Contexto da requisicao: usuario autenticado, escola e dispositivo de origem."""

    def __init__(self, usuario=None, dispositivo=None, sessao_id=None, data_evento=None,
                 relogio_confiavel=1, escola_id=None, admin=None):
        self.usuario = usuario
        self.dispositivo = dispositivo
        self.sessao_id = sessao_id
        self.data_evento = data_evento
        self.relogio_confiavel = 1 if relogio_confiavel else 0
        if escola_id is not None:
            self.escola_id = int(escola_id)
        elif usuario is not None and "escola_id" in usuario.keys():
            self.escola_id = int(usuario["escola_id"] or 1)
        else:
            self.escola_id = 1
        self.admin = admin


# ---------------------------------------------------------------------------
# Utilitarios seguros
# ---------------------------------------------------------------------------

def novo_uuid():
    return str(uuid.uuid4())


def _dt(texto):
    return datetime.strptime(texto, FORMATO_DATA)


def _fmt(d):
    return d.strftime(FORMATO_DATA)


def _data_ctx(ctx):
    """Timestamp efetivo do evento (propaga data offline quando presente - BE-05)."""
    return (ctx.data_evento if ctx and ctx.data_evento else None) or agora()


def _dt_ctx(ctx):
    return _dt(_data_ctx(ctx))


def _escola_ctx(ctx):
    if ctx is not None and ctx.escola_id:
        return int(ctx.escola_id)
    return 1


def _str(valor, max_len=None):
    """Converte valor de entrada para string limpa sem causar AttributeError (HTTP 500)."""
    if valor is None:
        return ""
    if isinstance(valor, (dict, list, bool)):
        raise ErroNegocio("Campo de texto invalido", 400)
    s = str(valor).strip()
    if max_len is not None and len(s) > max_len:
        raise ErroNegocio("Texto excede o limite de %d caracteres" % max_len, 400)
    return s


def _bool(valor, padrao=False):
    if valor is None:
        return padrao
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    s = str(valor).strip().lower()
    if s in ("1", "true", "sim", "on", "yes"):
        return True
    if s in ("0", "false", "nao", "off", "no", ""):
        return False
    return padrao


def para_ascii(valor):
    """Remove acentos (o display do terminal so tem fonte ASCII)."""
    if not isinstance(valor, str):
        return valor
    valor = valor.replace("\u2014", "-").replace("\u2013", "-").replace("\u00ba", "o").replace("\u00aa", "a")
    return unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode("ascii")


def ascii_para_display(obj):
    """Remove acentos APENAS de campos de exibicao, preservando qr/nfc/cod/tag/uuid (SYNC-01)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in CAMPOS_DISPLAY_ASCII and isinstance(v, str):
                out[k] = para_ascii(v)
            elif isinstance(v, (dict, list, tuple)):
                out[k] = ascii_para_display(v)
            else:
                out[k] = v
        return out
    if isinstance(obj, (list, tuple)):
        return [ascii_para_display(v) for v in obj]
    return obj


def ascii_profundo(obj):
    """Alias retrocompativel: delega para ascii_para_display para nao corromper codigos."""
    return ascii_para_display(obj)


def eh_uid_nfc(codigo):
    """Retorna True se o codigo for um UID NFC valido de 4, 7 ou 10 bytes (8, 14 ou 20 hex)."""
    if not isinstance(codigo, str):
        return False
    bruto = re.sub(r"[\s:\-]", "", codigo.strip())
    return bool(bruto and _RE_HEX.fullmatch(bruto) and len(bruto) in (8, 14, 20))


def normalizar_uid(codigo):
    """Normaliza UIDs NFC de 4, 7 ou 10 bytes ('4d874e07' -> '4D:87:4E:07').

    Outros codigos (como '2026' ou 'DEX-0001') permanecem intactos (BE-12).
    """
    c = _str(codigo)
    bruto = re.sub(r"[\s:\-]", "", c)
    if bruto and _RE_HEX.fullmatch(bruto) and len(bruto) in (8, 14, 20):
        b = bruto.upper()
        return ":".join(b[i:i + 2] for i in range(0, len(b), 2))
    return c


def _validar_codigo(codigo, origem="manual"):
    """Valida codigo QR/NFC com allowlist segura (bloqueia XSS/controle - SEC-04)."""
    c = _str(codigo)
    if not c:
        raise ErroNegocio("Codigo vazio", 400)
    if not _RE_CODIGO.fullmatch(c):
        raise ErroNegocio("Codigo contem caracteres invalidos ou excede 64 caracteres", 400)
    if origem == "nfc":
        c = normalizar_uid(c)
    return c


def _validar_data_evento(data_txt):
    """Valida e reformata timestamp com zero-padding 'YYYY-MM-DD HH:MM:SS' (DB-04)."""
    if data_txt is None:
        return None
    if isinstance(data_txt, (dict, list, bool)):
        return None
    s = str(data_txt).strip()
    if not s:
        return None
    try:
        return _fmt(_dt(s))
    except ValueError:
        return None


def linha(row):
    return dict(row) if row is not None else None


def linhas(rows):
    return [dict(r) for r in rows]


def cfg(conn, chave, padrao=None):
    r = conn.execute("SELECT valor FROM config WHERE chave = ?", (chave,)).fetchone()
    return r["valor"] if r and r["valor"] != "" else padrao


def cfg_int(conn, chave, padrao):
    try:
        return int(cfg(conn, chave, padrao))
    except (TypeError, ValueError):
        return padrao


def auditar(conn, usuario_id, evento, detalhe=None, alerta=False, ctx=None, admin_id=None, escola_id=None):
    data_ev = _data_ctx(ctx)
    rel_ok = ctx.relogio_confiavel if ctx else 1
    esc = escola_id if escola_id is not None else _escola_ctx(ctx)
    adm = admin_id if admin_id is not None else (ctx.admin["id"] if ctx and ctx.admin else None)
    conn.execute(
        """INSERT INTO auditoria (data, recebido_em, escola_id, usuario_id, admin_id, evento,
               detalhe, relogio_confiavel, alerta_central)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (data_ev, agora(), int(esc or 1), usuario_id, adm, evento,
         json.dumps(detalhe, ensure_ascii=False) if detalhe is not None else None,
         rel_ok, 1 if alerta else 0))


def usuario_painel(conn):
    r = conn.execute("SELECT * FROM usuario WHERE tag_nfc = ? COLLATE NOCASE", (TAG_PAINEL,)).fetchone()
    if r is None:
        raise ErroNegocio("Usuario tecnico do painel nao encontrado no banco", 500)
    return r


def _origem_valida(origem):
    s = _str(origem).lower() or "manual"
    return s if s in ("qr", "nfc", "manual") else "manual"


def _inserir_registro(conn, ctx, tipo, item_fisico_id=None, item_tipo_id=None, quantidade=None,
                      modalidade=None, autorizador_id=None, experiencia_id=None, ocorrencia_id=None,
                      inventario_sessao_id=None, feedback_id=None, turma_beneficiario=None,
                      leitor=None, observacao=None, usuario_id=None):
    data_reg = _data_ctx(ctx)
    rel_ok = ctx.relogio_confiavel if ctx else 1
    cur = conn.execute(
        """INSERT INTO registro (uuid, tipo, data, recebido_em, item_fisico_id, item_tipo_id, quantidade,
               modalidade, usuario_id, autorizador_id, experiencia_id, ocorrencia_id, inventario_sessao_id,
               feedback_id, turma_beneficiario, leitor, dispositivo_id, relogio_confiavel, observacao)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (novo_uuid(), tipo, data_reg, agora(), item_fisico_id, item_tipo_id, quantidade, modalidade,
         usuario_id if usuario_id is not None else ctx.usuario["id"], autorizador_id, experiencia_id,
         ocorrencia_id, inventario_sessao_id, feedback_id, turma_beneficiario, leitor,
         ctx.dispositivo if ctx else None, rel_ok, observacao))
    return cur.lastrowid


def _tz_offset_s():
    return -time.altzone if time.localtime().tm_isdst > 0 else -time.timezone


def _hash_token(token):
    return hashlib.sha256(str(token).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Autenticacao Admin (scrypt + sessoes HTTP) e Multi-escola (rede DF)
# ---------------------------------------------------------------------------

def hash_senha(senha):
    """Deriva hash de senha com hashlib.scrypt e salt aleatorio de 16 bytes (SEC-02)."""
    if not isinstance(senha, str) or not senha:
        raise ErroNegocio("Senha obrigatoria", 400)
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(senha.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R,
                        p=_SCRYPT_P, dklen=_SCRYPT_DKLEN)
    return "scrypt$%d$%d$%d$%s$%s" % (_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, salt.hex(), dk.hex())


def verificar_senha(senha, senha_hash):
    """Verifica senha contra hash scrypt em tempo constante."""
    if not isinstance(senha, str) or not isinstance(senha_hash, str):
        return False
    partes = senha_hash.split("$")
    if len(partes) != 6 or partes[0] != "scrypt":
        return False
    try:
        n, r, p = int(partes[1]), int(partes[2]), int(partes[3])
        salt = bytes.fromhex(partes[4])
        esperado = bytes.fromhex(partes[5])
        calculado = hashlib.scrypt(senha.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(esperado))
        return hmac.compare_digest(calculado, esperado)
    except (ValueError, TypeError):
        return False


def garantir_admin_inicial(conn, usuario, senha):
    """Garante ao menos uma conta administrativa inicial (superadmin rede DF)."""
    u = _str(usuario, 64) or "admin"
    s = str(senha) if senha is not None else "admin"
    with transacao(conn):
        total = conn.execute("SELECT COUNT(*) FROM admin_conta").fetchone()[0]
        if total == 0:
            trocar = 1 if s == "admin" else 0
            conn.execute(
                """INSERT INTO admin_conta (usuario, nome, senha_hash, escola_id, ativo, trocar_senha, criado_em)
                   VALUES (?,?,?,NULL,1,?,?)""",
                (u, "Administrador", hash_senha(s), trocar, agora()))


def _resumo_admin(row):
    return {
        "id": row["id"],
        "usuario": row["usuario"],
        "nome": row["nome"],
        "escola_id": row["escola_id"],
        "superadmin": row["escola_id"] is None,
        "trocar_senha": bool(row["trocar_senha"]),
    }


def admin_login(conn, usuario, senha, ip=None):
    u_txt = _str(usuario, 64)
    s_txt = str(senha) if isinstance(senha, str) else ""
    conta = conn.execute(
        "SELECT * FROM admin_conta WHERE usuario = ? COLLATE NOCASE", (u_txt,)
    ).fetchone() if u_txt else None

    # Evita enumeracao de usuario por timing
    hash_alvo = conta["senha_hash"] if conta is not None else _DUMMY_HASH
    ok = verificar_senha(s_txt, hash_alvo) and conta is not None and bool(conta["ativo"])

    if not ok:
        with transacao(conn):
            auditar(conn, None, "admin_login_negado", {"usuario": u_txt, "ip": ip},
                    escola_id=(conta["escola_id"] if conta and conta["escola_id"] else 1))
        raise ErroNegocio("Usuario ou senha invalidos", 401)

    token = secrets.token_urlsafe(32)
    now_dt = datetime.now()
    now_s = _fmt(now_dt)
    expira = _fmt(now_dt + timedelta(minutes=TTL_ADMIN_MIN))
    expira_abs = _fmt(now_dt + timedelta(hours=TTL_ADMIN_ABS_H))
    with transacao(conn):
        conn.execute(
            """INSERT INTO admin_sessao (token_hash, admin_id, ip, criada_em, expira_em, expira_absoluta_em)
               VALUES (?,?,?,?,?,?)""",
            (_hash_token(token), conta["id"], ip, now_s, expira, expira_abs))
        auditar(conn, None, "admin_login", {"usuario": conta["usuario"], "ip": ip},
                admin_id=conta["id"], escola_id=(conta["escola_id"] or 1))
    return {"ok": True, "token": token, "admin": _resumo_admin(conta)}


def autenticar_admin_sessao(conn, token):
    """Valida cookie de sessao admin (TTL deslizante + expiracao absoluta)."""
    if not token or not isinstance(token, str):
        return None
    r = conn.execute(
        """SELECT s.id AS sessao_admin_id, s.expira_em, s.expira_absoluta_em, s.revogada,
                  a.id, a.usuario, a.nome, a.escola_id, a.ativo, a.trocar_senha
           FROM admin_sessao s JOIN admin_conta a ON a.id = s.admin_id
           WHERE s.token_hash = ?""", (_hash_token(token),)).fetchone()
    now_s = agora()
    if (r is None or r["revogada"] or not r["ativo"]
            or r["expira_em"] < now_s or r["expira_absoluta_em"] < now_s):
        return None
    now_dt = datetime.now()
    novo_exp_dt = min(now_dt + timedelta(minutes=TTL_ADMIN_MIN), _dt(r["expira_absoluta_em"]))
    # Renova apenas se faltar menos da metade do TTL (evita lock de escrita em todo GET)
    if (_dt(r["expira_em"]) - now_dt) < timedelta(minutes=TTL_ADMIN_MIN / 2):
        conn.execute("UPDATE admin_sessao SET expira_em = ? WHERE id = ?", (_fmt(novo_exp_dt), r["sessao_admin_id"]))
    d = _resumo_admin(r)
    d["sessao_admin_id"] = r["sessao_admin_id"]
    return d


def admin_logout(conn, token):
    if token:
        conn.execute("UPDATE admin_sessao SET revogada = 1 WHERE token_hash = ?", (_hash_token(token),))
    return {"ok": True, "msg": "Sessao encerrada"}


def admin_alterar_senha(conn, admin, senha_atual, senha_nova, token_atual=None):
    if not isinstance(senha_atual, str) or not isinstance(senha_nova, str):
        raise ErroNegocio("Informe a senha atual e a nova senha", 400)
    if len(senha_nova) < 6:
        raise ErroNegocio("A nova senha deve ter pelo menos 6 caracteres", 400)
    if senha_nova == "admin":
        raise ErroNegocio("Escolha uma senha diferente da senha padrao", 400)
    with transacao(conn):
        conta = conn.execute("SELECT * FROM admin_conta WHERE id = ?", (admin["id"],)).fetchone()
        if conta is None or not verificar_senha(senha_atual, conta["senha_hash"]):
            raise ErroNegocio("Senha atual incorreta", 403)
        conn.execute("UPDATE admin_conta SET senha_hash = ?, trocar_senha = 0 WHERE id = ?",
                     (hash_senha(senha_nova), admin["id"]))
        # Revoga todas as outras sessoes antigas deste administrador
        if token_atual:
            conn.execute("UPDATE admin_sessao SET revogada = 1 WHERE admin_id = ? AND token_hash <> ?",
                         (admin["id"], _hash_token(token_atual)))
        else:
            conn.execute("UPDATE admin_sessao SET revogada = 1 WHERE admin_id = ?", (admin["id"],))
        auditar(conn, None, "admin_senha_alterada", {"usuario": conta["usuario"]},
                admin_id=admin["id"], escola_id=(admin["escola_id"] or 1))
    return {"ok": True, "msg": "Senha alterada com sucesso"}


def escola_efetiva(conn, admin, escola_solicitada=None):
    """Determina a escola autorizada para o admin (impede acesso cross-escola)."""
    if admin and admin.get("escola_id") is not None:
        return int(admin["escola_id"])
    if escola_solicitada not in (None, ""):
        try:
            eid = int(escola_solicitada)
        except (TypeError, ValueError):
            raise ErroNegocio("escola_id invalido", 400)
        if conn.execute("SELECT 1 FROM escola WHERE id = ?", (eid,)).fetchone() is None:
            raise ErroNegocio("Escola nao encontrada", 404)
        return eid
    return cfg_int(conn, "escola_id", 1)


def listar_escolas(conn, admin=None):
    if admin and admin.get("escola_id") is not None:
        return linhas(conn.execute("SELECT * FROM escola WHERE id = ?", (admin["escola_id"],)))
    return linhas(conn.execute("SELECT * FROM escola ORDER BY id"))


def salvar_escola(conn, dados, admin, escola_id=None):
    if admin and admin.get("escola_id") is not None:
        raise ErroNegocio("Apenas o superadmin da rede pode gerenciar escolas", 403)
    nome = _str(dados.get("nome"), 120)
    codigo = _validar_codigo(dados.get("codigo"), "manual").upper()
    if not nome:
        raise ErroNegocio("Nome da escola obrigatorio", 400)
    with transacao(conn):
        if escola_id is None:
            tipo_esc = (_str(dados.get("tipo"), 20) or "escola").lower()
            if tipo_esc not in ("escola", "universidade", "laboratorio"):
                raise ErroNegocio("Tipo de escola invalido", 400)
            regiao = _str(dados.get("regiao_administrativa"), 80) or None
            inep = _str(dados.get("codigo_inep"), 20) or None
            cur = conn.execute(
                "INSERT INTO escola (uuid, nome, codigo, tipo, regiao_administrativa, codigo_inep) VALUES (?,?,?,?,?,?)",
                (novo_uuid(), nome, codigo, tipo_esc, regiao, inep))
            escola_id = cur.lastrowid
        else:
            atual = conn.execute("SELECT * FROM escola WHERE id = ?", (escola_id,)).fetchone()
            if atual is None:
                raise ErroNegocio("Escola nao encontrada", 404)
            # Preserva metadados v4 quando chaves forem omitidas no PUT
            if "tipo" in dados and _str(dados.get("tipo")):
                tipo_esc = _str(dados.get("tipo"), 20).lower()
                if tipo_esc not in ("escola", "universidade", "laboratorio"):
                    raise ErroNegocio("Tipo de escola invalido", 400)
            else:
                tipo_esc = atual["tipo"]
            regiao = (_str(dados.get("regiao_administrativa"), 80) or None) if "regiao_administrativa" in dados else atual["regiao_administrativa"]
            inep = (_str(dados.get("codigo_inep"), 20) or None) if "codigo_inep" in dados else atual["codigo_inep"]
            conn.execute(
                "UPDATE escola SET nome = ?, codigo = ?, tipo = ?, regiao_administrativa = ?, codigo_inep = ? WHERE id = ?",
                (nome, codigo, tipo_esc, regiao, inep, escola_id))
        auditar(conn, None, "escola_salva", {"escola_id": escola_id, "nome": nome, "codigo": codigo},
                admin_id=(admin["id"] if admin else None), escola_id=escola_id)
    return {"ok": True, "id": escola_id, "msg": "Escola salva"}


def listar_admins(conn, admin):
    if admin and admin.get("escola_id") is not None:
        raise ErroNegocio("Apenas o superadmin pode gerenciar contas administrativas", 403)
    return linhas(conn.execute(
        """SELECT a.id, a.usuario, a.nome, a.escola_id, a.ativo, a.trocar_senha, a.criado_em,
                  e.nome AS escola_nome
           FROM admin_conta a LEFT JOIN escola e ON e.id = a.escola_id
           ORDER BY a.id"""))


def salvar_admin(conn, dados, admin, conta_id=None):
    if admin and admin.get("escola_id") is not None:
        raise ErroNegocio("Apenas o superadmin pode gerenciar contas administrativas", 403)
    usuario = _str(dados.get("usuario"), 64)
    nome = _str(dados.get("nome"), 120)
    senha = dados.get("senha")
    ativo = 1 if _bool(dados.get("ativo"), True) else 0
    esc_raw = dados.get("escola_id")
    if esc_raw in (None, "", 0, "0"):
        esc_id = None
    elif isinstance(esc_raw, bool):
        raise ErroNegocio("escola_id invalido", 400)
    else:
        try:
            esc_id = int(esc_raw)
        except (TypeError, ValueError):
            raise ErroNegocio("escola_id invalido", 400)
    if not usuario or not nome:
        raise ErroNegocio("Usuario e nome sao obrigatorios", 400)
    if esc_id is not None and conn.execute("SELECT 1 FROM escola WHERE id = ?", (esc_id,)).fetchone() is None:
        raise ErroNegocio("Escola informada nao existe", 404)
    with transacao(conn):
        if conta_id is None:
            if not isinstance(senha, str) or len(senha) < 6:
                raise ErroNegocio("Senha inicial deve ter pelo menos 6 caracteres", 400)
            cur = conn.execute(
                """INSERT INTO admin_conta (usuario, nome, senha_hash, escola_id, ativo, trocar_senha, criado_em)
                   VALUES (?,?,?,?,?,0,?)""",
                (usuario, nome, hash_senha(senha), esc_id, ativo, agora()))
            conta_id = cur.lastrowid
        else:
            if conn.execute("SELECT 1 FROM admin_conta WHERE id = ?", (conta_id,)).fetchone() is None:
                raise ErroNegocio("Conta admin nao encontrada", 404)
            if conta_id == admin["id"] and not ativo:
                raise ErroNegocio("Nao e possivel desativar a propria conta", 400)
            senha_alterada = False
            if isinstance(senha, str) and senha:
                if len(senha) < 6:
                    raise ErroNegocio("Senha deve ter pelo menos 6 caracteres", 400)
                conn.execute(
                    "UPDATE admin_conta SET usuario=?, nome=?, senha_hash=?, escola_id=?, ativo=?, trocar_senha=0 WHERE id=?",
                    (usuario, nome, hash_senha(senha), esc_id, ativo, conta_id))
                senha_alterada = True
            else:
                conn.execute(
                    "UPDATE admin_conta SET usuario=?, nome=?, escola_id=?, ativo=? WHERE id=?",
                    (usuario, nome, esc_id, ativo, conta_id))
            if not ativo or senha_alterada:
                conn.execute("UPDATE admin_sessao SET revogada = 1 WHERE admin_id = ?", (conta_id,))
        auditar(conn, None, "admin_conta_salva", {"conta_id": conta_id, "usuario": usuario, "escola_id": esc_id},
                admin_id=admin["id"], escola_id=(esc_id or 1))
    return {"ok": True, "id": conta_id, "msg": "Conta administrativa salva"}


# ---------------------------------------------------------------------------
# Resolucao de codigos (NFC / QR) - case-insensitive (SYNC-02)
# ---------------------------------------------------------------------------

def resolver_codigo(conn, codigo, escola_id=None):
    """Retorna (tipo, row): tipo em {'fisico','tipo','usuario', None}."""
    c = _str(codigo)
    if not c:
        raise ErroNegocio("Codigo vazio", 400)
    n = normalizar_uid(c)
    esc_sql = " AND f.escola_id = ?" if escola_id is not None else ""
    args_f = (c, n, c, n, escola_id) if escola_id is not None else (c, n, c, n)
    r = conn.execute(
        """SELECT f.*, t.nome AS tipo_nome, t.permite_casa
           FROM item_fisico f JOIN item_tipo t ON t.id = f.item_tipo_id
           WHERE (f.tag_nfc = ? COLLATE NOCASE OR f.tag_nfc = ? COLLATE NOCASE
                  OR f.qr_code = ? COLLATE NOCASE OR f.qr_code = ? COLLATE NOCASE)""" + esc_sql + " LIMIT 1",
        args_f).fetchone()
    if r:
        return "fisico", r

    esc_t = " AND escola_id = ?" if escola_id is not None else ""
    args_t = (c, n, escola_id) if escola_id is not None else (c, n)
    r = conn.execute(
        "SELECT * FROM item_tipo WHERE (codigo = ? COLLATE NOCASE OR codigo = ? COLLATE NOCASE)" + esc_t + " LIMIT 1",
        args_t).fetchone()
    if r:
        return "tipo", r

    esc_u = " AND (escola_id = ? OR rede = 1)" if escola_id is not None else ""
    args_u = (c, n, escola_id) if escola_id is not None else (c, n)
    r = conn.execute(
        "SELECT * FROM usuario WHERE (tag_nfc = ? COLLATE NOCASE OR tag_nfc = ? COLLATE NOCASE)" + esc_u + " LIMIT 1",
        args_u).fetchone()
    if r:
        return "usuario", r
    return None, None


def _emprestimo_do_item(conn, item_id):
    return conn.execute(
        """SELECT e.*, u.nome AS usuario_nome FROM emprestimo_aberto e
           JOIN usuario u ON u.id = e.usuario_id WHERE e.item_fisico_id = ?""",
        (item_id,)).fetchone()


def _descrever_fisico(conn, item):
    d = {"tipo_codigo": "fisico", "id": item["id"], "rotulo": item["rotulo"],
         "tipo_nome": item["tipo_nome"], "estado": item["estado"],
         "permite_casa": int(item["permite_casa"]) if "permite_casa" in item.keys() else 1,
         "tag_nfc": item["tag_nfc"], "qr_code": item["qr_code"]}
    emp = _emprestimo_do_item(conn, item["id"])
    if emp:
        d["emprestimo"] = {"responsavel": emp["usuario_nome"], "modalidade": emp["modalidade"],
                           "turma_beneficiario": emp["turma_beneficiario"],
                           "desde": emp["data_emprestimo"], "prazo": emp["prazo_devolucao"]}
    return d


def _descrever_tipo(t):
    return {"tipo_codigo": "tipo", "id": t["id"], "nome": t["nome"], "codigo": t["codigo"],
            "permite_casa": int(t["permite_casa"]) if "permite_casa" in t.keys() else 1,
            "qntd_total": t["qntd_total"], "qntd_disponivel": t["qntd_disponivel"]}


def consultar(conn, codigo, escola_id=None):
    tipo, row = resolver_codigo(conn, codigo, escola_id=escola_id)
    if tipo == "fisico":
        d = _descrever_fisico(conn, row)
        msg = "%s: %s" % (row["rotulo"], row["estado"].upper())
        if d.get("emprestimo"):
            msg += " (%s, %s)" % (d["emprestimo"]["responsavel"], d["emprestimo"]["modalidade"])
        return {"ok": True, "encontrado": True, "item": d, "msg": msg}
    if tipo == "tipo":
        return {"ok": True, "encontrado": True, "item": _descrever_tipo(row),
                "msg": "%s: %d/%d disponiveis" % (row["nome"], row["qntd_disponivel"], row["qntd_total"])}
    if tipo == "usuario":
        return {"ok": True, "encontrado": True, "item": {"tipo_codigo": "usuario", "nome": row["nome"]},
                "msg": "Cracha de %s" % row["nome"]}
    return {"ok": True, "encontrado": False, "codigo": _str(codigo), "msg": "Codigo nao cadastrado"}


# ---------------------------------------------------------------------------
# Sessao / login Kiosk (SEC-16)
# ---------------------------------------------------------------------------

def login(conn, tag, dispositivo=None, escola_id=None):
    uid = _validar_codigo(tag, "nfc")
    negado = False
    now_dt = datetime.now()
    now_s = _fmt(now_dt)
    with transacao(conn):
        if escola_id is not None:
            # v4: usuarios da rede (rede = 1) sao aceitos em qualquer escola
            u = conn.execute(
                "SELECT * FROM usuario WHERE tag_nfc = ? COLLATE NOCASE AND (escola_id = ? OR rede = 1)",
                (uid, int(escola_id))).fetchone()
        else:
            u = conn.execute("SELECT * FROM usuario WHERE tag_nfc = ? COLLATE NOCASE", (uid,)).fetchone()
        if u is not None and u["rede"] and escola_id is not None:
            esc = int(escola_id)
        else:
            esc = int(u["escola_id"]) if u is not None else int(escola_id or 1)
        conn.execute(
            "INSERT INTO leitura (escola_id, data, dispositivo_id, codigo, origem, consumida, consumida_em) VALUES (?,?,?,?,?,1,?)",
            (esc, now_s, dispositivo, uid, "nfc", now_s))
        if u is None or not u["ativo"] or u["tag_nfc"].upper() == TAG_PAINEL:
            auditar(conn, u["id"] if u else None, "login_negado", {"tag": uid, "dispositivo": dispositivo}, escola_id=esc)
            negado = True
        else:
            ttl = cfg_int(conn, "ttl_sessao_minutos", 5)
            token = secrets.token_hex(16)
            expira = _fmt(now_dt + timedelta(minutes=ttl))
            expira_abs = _fmt(now_dt + timedelta(minutes=max(TTL_SESSAO_ABS_MIN, ttl)))
            # Revoga sessoes anteriores do mesmo usuario no mesmo dispositivo (SEC-16)
            conn.execute(
                "UPDATE sessao SET revogada = 1 WHERE usuario_id = ? AND COALESCE(dispositivo_id,'') = ? AND revogada = 0",
                (u["id"], dispositivo or ""))
            conn.execute(
                """INSERT INTO sessao (token_hash, usuario_id, escola_id, dispositivo_id, criada_em, expira_em, expira_absoluta_em)
                   VALUES (?,?,?,?,?,?,?)""",
                (_hash_token(token), u["id"], esc, dispositivo, now_s, expira, expira_abs))
            auditar(conn, u["id"], "login", {"dispositivo": dispositivo}, escola_id=esc)
    if negado:
        raise ErroNegocio("Cracha nao autorizado", 403, tag=uid)
    return {"ok": True, "msg": "Bem-vindo, %s" % u["nome"], "token": token, "ttl_s": ttl * 60,
            "usuario": {"id": u["id"], "nome": u["nome"], "tipo": u["tipo"], "escola_id": esc},
            "perfil": PERFIL[u["tipo"]], "aula": resumo_aula(conn, u, escola_id=esc)}


def autenticar(conn, token, dispositivo=None, escola_dispositivo=None):
    if not token or not isinstance(token, str):
        raise ErroNegocio("Sessao ausente. Aproxime o cracha.", 401)
    r = conn.execute(
        """SELECT s.id AS sessao_id, s.escola_id AS sessao_escola_id, s.dispositivo_id AS sessao_disp,
                  s.expira_em, s.expira_absoluta_em, s.revogada, u.*
           FROM sessao s JOIN usuario u ON u.id = s.usuario_id
           WHERE s.token_hash = ?""", (_hash_token(token),)).fetchone()
    now_s = agora()
    if r is None or r["revogada"] or r["expira_em"] < now_s or not r["ativo"]:
        raise ErroNegocio("Sessao expirada. Aproxime o cracha novamente.", 401)
    if r["expira_absoluta_em"] and r["expira_absoluta_em"] < now_s:
        raise ErroNegocio("Sessao atingiu o tempo maximo. Aproxime o cracha novamente.", 401)
    # Valida vinculo de dispositivo (SEC-16: nao permite omitir X-Dispositivo!)
    if r["sessao_disp"] and r["sessao_disp"] != dispositivo:
        raise ErroNegocio("Sessao vinculada a outro dispositivo", 401)
    ttl = cfg_int(conn, "ttl_sessao_minutos", 5)
    now_dt = datetime.now()
    novo_exp_dt = now_dt + timedelta(minutes=ttl)
    if r["expira_absoluta_em"]:
        novo_exp_dt = min(novo_exp_dt, _dt(r["expira_absoluta_em"]))
    if (_dt(r["expira_em"]) - now_dt) < timedelta(minutes=ttl / 2):
        conn.execute("UPDATE sessao SET expira_em = ? WHERE id = ?", (_fmt(novo_exp_dt), r["sessao_id"]))
    escola = r["sessao_escola_id"] or r["escola_id"]
    if r["rede"] and escola_dispositivo:
        escola = int(escola_dispositivo)
    return Ctx(usuario=r, dispositivo=dispositivo or r["sessao_disp"], sessao_id=r["sessao_id"],
               escola_id=escola)


def logout(conn, ctx):
    conn.execute("UPDATE sessao SET revogada = 1 WHERE id = ?", (ctx.sessao_id,))
    return {"ok": True, "msg": "Sessao encerrada"}


# ---------------------------------------------------------------------------
# Aulas (experiencias) e autorizacao de monitores
# ---------------------------------------------------------------------------

def _gerencia_aula(u):
    return u["tipo"] in ("docente", "admin")


def aula_aberta_do_docente(conn, usuario_id, escola_id=None):
    if escola_id is not None:
        return conn.execute(
            "SELECT * FROM experiencia WHERE docente_gerador_id = ? AND escola_id = ? AND status = 'aberta' ORDER BY id DESC LIMIT 1",
            (usuario_id, int(escola_id))).fetchone()
    return conn.execute(
        "SELECT * FROM experiencia WHERE docente_gerador_id = ? AND status = 'aberta' ORDER BY id DESC LIMIT 1",
        (usuario_id,)).fetchone()


def aula_aberta_recente(conn, escola_id=1):
    return conn.execute(
        "SELECT * FROM experiencia WHERE status = 'aberta' AND escola_id = ? ORDER BY id DESC LIMIT 1",
        (int(escola_id or 1),)).fetchone()


def autorizacao_ativa(conn, monitor_id, ref_data=None, escola_id=None):
    ref = ref_data or agora()
    if escola_id is not None:
        return conn.execute(
            """SELECT a.*, u.nome AS autorizador_nome FROM autorizacao_sessao a
               JOIN usuario u ON u.id = a.autorizador_id
               WHERE a.monitor_id = ? AND a.escola_id = ? AND a.revogada = 0 AND a.sem_autorizacao = 0
                 AND (a.expira_em IS NULL OR a.expira_em > ?)
               ORDER BY a.id DESC LIMIT 1""", (monitor_id, int(escola_id), ref)).fetchone()
    return conn.execute(
        """SELECT a.*, u.nome AS autorizador_nome FROM autorizacao_sessao a
           JOIN usuario u ON u.id = a.autorizador_id
           WHERE a.monitor_id = ? AND a.revogada = 0 AND a.sem_autorizacao = 0
             AND (a.expira_em IS NULL OR a.expira_em > ?)
           ORDER BY a.id DESC LIMIT 1""", (monitor_id, ref)).fetchone()


def contexto_aula(conn, u, ref_data=None, escola_id=None):
    """(experiencia aberta aplicavel, autorizador_id, autorizacao) do usuario."""
    esc = int(escola_id) if escola_id is not None else int(u["escola_id"])
    if _gerencia_aula(u):
        return aula_aberta_do_docente(conn, u["id"], escola_id=esc), u["id"], None
    aut = autorizacao_ativa(conn, u["id"], ref_data=ref_data, escola_id=esc)
    exp = None
    if aut is not None and aut["experiencia_id"]:
        exp = conn.execute("SELECT * FROM experiencia WHERE id = ? AND escola_id = ? AND status = 'aberta'",
                           (aut["experiencia_id"], esc)).fetchone()
    if exp is None:
        exp = aula_aberta_recente(conn, escola_id=esc)
    return exp, (aut["autorizador_id"] if aut is not None else None), aut


def resumo_aula(conn, u, escola_id=None):
    exp, _, aut = contexto_aula(conn, u, escola_id=escola_id)
    d = {"aberta": exp is not None, "pode_gerenciar": _gerencia_aula(u)}
    if exp is not None:
        d.update({"id": exp["id"], "nome": exp["nome"], "inicio": exp["data_inicio"],
                  "itens_abertos": exp["qntd_itens_abertos"],
                  "minha": exp["docente_gerador_id"] == u["id"]})
    if u["tipo"] == "monitor":
        d["autorizado"] = aut is not None
        d["autorizador"] = aut["autorizador_nome"] if aut is not None else None
        d["autorizacao_expira"] = aut["expira_em"] if aut is not None else None
    else:
        d["autorizado"] = True
    return d


def obter_aula(conn, ctx):
    r = resumo_aula(conn, ctx.usuario, escola_id=_escola_ctx(ctx))
    msg = ("Aula aberta: %s" % r["nome"]) if r["aberta"] else "Nenhuma aula aberta"
    return {"ok": True, "msg": msg, "aula": r}


def iniciar_aula(conn, ctx):
    u = ctx.usuario
    if not _gerencia_aula(u):
        raise ErroNegocio("Apenas professores podem iniciar aulas", 403)
    data_ev = _data_ctx(ctx)
    dt_ev = _dt_ctx(ctx)
    esc = _escola_ctx(ctx)
    with transacao(conn):
        exp = aula_aberta_do_docente(conn, u["id"], escola_id=esc)
        if exp is None:
            nome = "%s - %s" % (u["nome"], dt_ev.strftime("%d/%m/%Y %Hh%M"))
            cur = conn.execute(
                """INSERT INTO experiencia (uuid, nome, docente_gerador_id, escola_id, data_inicio, status, criado_em)
                   VALUES (?,?,?,?,?,'aberta',?)""",
                (novo_uuid(), nome, u["id"], esc, data_ev, data_ev))
            conn.execute("INSERT INTO experiencia_docente (experiencia_id, usuario_id, papel) VALUES (?,?, 'responsavel')",
                         (cur.lastrowid, u["id"]))
            auditar(conn, u["id"], "aula_iniciada", {"experiencia_id": cur.lastrowid}, ctx=ctx)
            msg = "Aula iniciada"
        else:
            msg = "Voce ja tem uma aula aberta"
    r = resumo_aula(conn, u, escola_id=esc)
    return {"ok": True, "msg": msg, "aula": r}


def autorizar_monitor(conn, ctx, tag_monitor):
    u = ctx.usuario
    if not _gerencia_aula(u):
        raise ErroNegocio("Apenas professores podem autorizar monitores", 403)
    uid = _validar_codigo(tag_monitor, "nfc")
    data_ev = _data_ctx(ctx)
    dt_ev = _dt_ctx(ctx)
    esc = _escola_ctx(ctx)
    with transacao(conn):
        m = conn.execute(
            "SELECT * FROM usuario WHERE tag_nfc = ? COLLATE NOCASE AND ativo = 1 AND (escola_id = ? OR rede = 1)",
            (uid, esc)).fetchone()
        if m is None:
            raise ErroNegocio("Cracha nao cadastrado", 404, tag=uid)
        if m["tipo"] != "monitor":
            raise ErroNegocio("%s nao e monitor" % m["nome"], 400)
        horas = cfg_int(conn, "ttl_autorizacao_horas", 2)
        exp = aula_aberta_do_docente(conn, u["id"], escola_id=esc)
        conn.execute("UPDATE autorizacao_sessao SET revogada = 1 WHERE monitor_id = ? AND escola_id = ? AND revogada = 0",
                     (m["id"], esc))
        expira = _fmt(dt_ev + timedelta(hours=horas))
        conn.execute(
            """INSERT INTO autorizacao_sessao (uuid, monitor_id, autorizador_id, escola_id, experiencia_id, criada_em, expira_em)
               VALUES (?,?,?,?,?,?,?)""",
            (novo_uuid(), m["id"], u["id"], esc, exp["id"] if exp is not None else None, data_ev, expira))
        auditar(conn, u["id"], "monitor_autorizado", {"monitor_id": m["id"], "expira_em": expira}, ctx=ctx)
    return {"ok": True, "msg": "%s autorizado por %dh" % (m["nome"], horas),
            "monitor": m["nome"], "expira_em": expira}


def encerrar_aula(conn, ctx, decisao=None, feedback_valor=None, comentario=None):
    u = ctx.usuario
    if not _gerencia_aula(u):
        raise ErroNegocio("Apenas professores podem encerrar aulas", 403)
    decisao_txt = _str(decisao).lower() if decisao is not None else None
    comentario_txt = _str(comentario, 500) or None
    data_ev = _data_ctx(ctx)

    # Transacao antes dos SELECTs decisorios (elimina TOCTOU - BE-06)
    perdidos = 0
    with transacao(conn):
        exp = aula_aberta_do_docente(conn, u["id"], escola_id=_escola_ctx(ctx))
        if exp is None:
            raise ErroNegocio("Nenhuma aula aberta para encerrar", 404)
        pend = conn.execute("SELECT * FROM v_pendencias_experiencia WHERE experiencia_id = ?", (exp["id"],)).fetchall()
        if pend and decisao_txt not in ("devolver_depois", "com_pendencia"):
            raise ErroNegocio("Ha %d item(ns) nao devolvido(s)" % len(pend), 409,
                              pendencias=len(pend), itens=[p["rotulo"] for p in pend[:5]])
        decisao_final = decisao_txt if pend else "sem_pendencia"

        # Feedback pos-aula e OPCIONAL por padrao (POL-11), configuravel em config.feedback_obrigatorio
        fb_obrig = cfg(conn, "feedback_obrigatorio", "0") == "1"
        pesquisa = None
        opcao = None
        if feedback_valor not in (None, ""):
            try:
                valor = int(feedback_valor)
            except (TypeError, ValueError):
                raise ErroNegocio("Feedback invalido (use 1 a 5)", 400)
            pesquisa = conn.execute("SELECT * FROM pesquisa WHERE ativa = 1 ORDER BY id DESC LIMIT 1").fetchone()
            if pesquisa is None:
                raise ErroNegocio("Nenhuma pesquisa de feedback ativa", 500)
            opcao = conn.execute("SELECT * FROM pesquisa_opcao WHERE pesquisa_id = ? AND valor = ?",
                                 (pesquisa["id"], valor)).fetchone()
            if opcao is None:
                raise ErroNegocio("Opcao de feedback invalida", 400)
        elif fb_obrig:
            raise ErroNegocio("Feedback obrigatorio (1 a 5)", 400)

        if decisao_final == "com_pendencia":
            for p in pend:
                emp = _emprestimo_do_item(conn, p["item_fisico_id"])
                if emp is None:
                    continue
                item_row = conn.execute("SELECT estado FROM item_fisico WHERE id = ?", (p["item_fisico_id"],)).fetchone()
                eh_rem_pend = item_row is not None and item_row["estado"] == "removido_pendente"
                # Baixa por ocorrencia (nao mascara como devolucao normal!)
                _inserir_registro(conn, ctx, "baixa_ocorrencia", item_fisico_id=p["item_fisico_id"],
                                  modalidade=emp["modalidade"], experiencia_id=exp["id"],
                                  turma_beneficiario=emp["turma_beneficiario"],
                                  leitor="manual",
                                  observacao="Remocao pendente finalizada no encerramento" if eh_rem_pend else "Encerrado na aula como perdido")
                conn.execute("DELETE FROM emprestimo_aberto WHERE item_fisico_id = ?", (p["item_fisico_id"],))
                if not eh_rem_pend:
                    cur = conn.execute(
                        """INSERT INTO ocorrencia (uuid, item_fisico_id, quantidade, experiencia_id, tipo, descricao,
                               registrado_por, data, relogio_confiavel)
                           VALUES (?,?,1,?,'perdido',?,?,?,?)""",
                        (novo_uuid(), p["item_fisico_id"], exp["id"], "Nao devolvido ao final da aula",
                         u["id"], data_ev, ctx.relogio_confiavel))
                    _inserir_registro(conn, ctx, "ocorrencia", item_fisico_id=p["item_fisico_id"],
                                      experiencia_id=exp["id"], ocorrencia_id=cur.lastrowid, leitor="manual",
                                      observacao="perdido")
                    perdidos += 1

        if opcao is not None and pesquisa is not None:
            cur = conn.execute(
                """INSERT INTO feedback (uuid, pesquisa_id, usuario_id, experiencia_id, opcao_id, comentario, data)
                   VALUES (?,?,?,?,?,?,?)""",
                (novo_uuid(), pesquisa["id"], u["id"], exp["id"], opcao["id"], comentario_txt, data_ev))
            _inserir_registro(conn, ctx, "feedback", experiencia_id=exp["id"], feedback_id=cur.lastrowid,
                              observacao="Humor: %s" % opcao["rotulo"])

        conn.execute(
            "UPDATE experiencia SET status = 'encerrada', data_fim = ?, decisao_encerramento = ? WHERE id = ?",
            (data_ev, decisao_final, exp["id"]))
        # Revoga autorizacoes vinculadas a aula E autorizacoes avulsas do mesmo docente nesta escola (BE-19)
        conn.execute(
            """UPDATE autorizacao_sessao SET revogada = 1
               WHERE revogada = 0 AND (experiencia_id = ? OR (experiencia_id IS NULL AND autorizador_id = ? AND escola_id = ?))""",
            (exp["id"], u["id"], exp["escola_id"]))
        auditar(conn, u["id"], "aula_encerrada",
                {"experiencia_id": exp["id"], "decisao": decisao_final, "com_feedback": opcao is not None}, ctx=ctx)

    msg = "Aula encerrada"
    if decisao_final == "devolver_depois":
        msg += " (%d pendente(s))" % len(pend)
    elif decisao_final == "com_pendencia":
        msg += " (%d perdido(s))" % perdidos
    return {"ok": True, "msg": msg, "decisao": decisao_final, "pendencias": len(pend)}


# ---------------------------------------------------------------------------
# Inventario / cadastro
# ---------------------------------------------------------------------------

def listar_itens_kiosk(conn, pagina=0, tam=5, escola_id=1):
    tam = max(1, min(int(tam), 20))
    pagina = max(0, int(pagina))
    esc = int(escola_id or 1)
    base = """
        SELECT 'fisico' AS k, f.rotulo AS nome, f.estado AS estado,
               COALESCE(u.nome, '') AS detalhe, t.nome AS ordem1, f.rotulo AS ordem2
        FROM item_fisico f JOIN item_tipo t ON t.id = f.item_tipo_id
        LEFT JOIN emprestimo_aberto e ON e.item_fisico_id = f.id
        LEFT JOIN usuario u ON u.id = e.usuario_id
        WHERE f.estado <> 'removido' AND f.escola_id = ?
        UNION ALL
        SELECT 'tipo', t.nome, 'quantidade', t.qntd_disponivel || '/' || t.qntd_total, t.nome, ''
        FROM item_tipo t WHERE t.controla_quantidade = 1 AND t.ativo = 1 AND t.escola_id = ?"""
    total = conn.execute("SELECT COUNT(*) FROM (%s)" % base, (esc, esc)).fetchone()[0]
    rows = conn.execute(
        "SELECT k, nome, estado, detalhe FROM (%s) ORDER BY ordem1, ordem2 LIMIT ? OFFSET ?" % base,
        (esc, esc, tam, pagina * tam)).fetchall()
    return {"ok": True, "total": total, "pagina": pagina, "paginas": max(1, (total + tam - 1) // tam),
            "itens": linhas(rows)}


def listar_tipos_kiosk(conn, pagina=0, tam=4, escola_id=1):
    tam = max(1, min(int(tam), 20))
    pagina = max(0, int(pagina))
    esc = int(escola_id or 1)
    total = conn.execute(
        "SELECT COUNT(*) FROM item_tipo WHERE ativo = 1 AND controla_quantidade = 0 AND escola_id = ?",
        (esc,)).fetchone()[0]
    rows = conn.execute(
        "SELECT id, nome FROM item_tipo WHERE ativo = 1 AND controla_quantidade = 0 AND escola_id = ? ORDER BY nome LIMIT ? OFFSET ?",
        (esc, tam, pagina * tam)).fetchall()
    return {"ok": True, "total": total, "pagina": pagina, "paginas": max(1, (total + tam - 1) // tam),
            "tipos": linhas(rows)}


def _proximo_rotulo(conn, tipo):
    n = conn.execute("SELECT COUNT(*) FROM item_fisico WHERE item_tipo_id = ?", (tipo["id"],)).fetchone()[0] + 1
    while conn.execute("SELECT 1 FROM item_fisico WHERE rotulo = ? AND escola_id = ?",
                       ("%s #%d" % (tipo["nome"], n), tipo["escola_id"])).fetchone():
        n += 1
    return "%s #%d" % (tipo["nome"], n)


def cadastrar_item(conn, ctx, codigo=None, origem="manual", tipo_id=None, rotulo=None,
                   tag_nfc=None, qr_code=None, observacao=None):
    u = ctx.usuario
    origem = _origem_valida(origem)
    data_ev = _data_ctx(ctx)
    esc = _escola_ctx(ctx)

    # RBAC (POL-03 / SEC-11): monitor precisa de autorizacao ativa na escola para cadastrar
    if u["tipo"] == "monitor" and autorizacao_ativa(conn, u["id"], ref_data=data_ev, escola_id=esc) is None:
        raise ErroNegocio("Monitor precisa de autorizacao do professor para cadastrar itens", 403)

    cod_txt = _str(codigo)
    if cod_txt:
        cod_ok = _validar_codigo(cod_txt, origem)
        if origem == "nfc":
            tag_nfc = cod_ok
        else:
            qr_code = cod_ok
    tag_nfc = _validar_codigo(tag_nfc, "nfc") if _str(tag_nfc) else None
    qr_code = _validar_codigo(qr_code, "qr") if _str(qr_code) else None
    obs_txt = _str(observacao, 500) or None
    rotulo_in = _str(rotulo, 120)

    if not tag_nfc and not qr_code:
        raise ErroNegocio("Informe uma tag NFC ou um QR Code", 400)
    try:
        tid = int(tipo_id)
    except (TypeError, ValueError):
        raise ErroNegocio("Tipo de item invalido", 400)

    with transacao(conn):
        for c in (tag_nfc, qr_code):
            if c:
                n = normalizar_uid(c)
                r_f = conn.execute(
                    "SELECT id, escola_id, rotulo FROM item_fisico WHERE tag_nfc = ? COLLATE NOCASE OR tag_nfc = ? COLLATE NOCASE OR qr_code = ? COLLATE NOCASE OR qr_code = ? COLLATE NOCASE LIMIT 1",
                    (c, n, c, n)).fetchone()
                if r_f is not None:
                    msg_dup = ("Ja cadastrado: %s" % r_f["rotulo"]) if r_f["escola_id"] == esc else "Codigo ja cadastrado em outra escola"
                    raise ErroNegocio(msg_dup, 409)
                r_t = conn.execute(
                    "SELECT nome FROM item_tipo WHERE escola_id = ? AND (codigo = ? COLLATE NOCASE OR codigo = ? COLLATE NOCASE) LIMIT 1",
                    (esc, c, n)).fetchone()
                if r_t is not None:
                    raise ErroNegocio("Codigo pertence a caixa %s" % r_t["nome"], 409)
                r_u = conn.execute(
                    "SELECT nome, escola_id FROM usuario WHERE tag_nfc = ? COLLATE NOCASE OR tag_nfc = ? COLLATE NOCASE LIMIT 1",
                    (c, n)).fetchone()
                if r_u is not None:
                    msg_u = ("Codigo e o cracha de %s" % r_u["nome"]) if r_u["escola_id"] == esc else "Codigo ja usado como cracha"
                    raise ErroNegocio(msg_u, 409)
        tipo = conn.execute("SELECT * FROM item_tipo WHERE id = ? AND ativo = 1 AND escola_id = ?",
                            (tid, esc)).fetchone()
        if tipo is None:
            raise ErroNegocio("Tipo de item invalido", 400)
        if tipo["controla_quantidade"]:
            raise ErroNegocio("Tipo controlado por quantidade: ajuste o estoque pelo painel", 400)
        rotulo_final = rotulo_in or _proximo_rotulo(conn, tipo)
        cur = conn.execute(
            """INSERT INTO item_fisico (uuid, item_tipo_id, rotulo, tag_nfc, qr_code, observacao,
                   escola_id, criado_em, atualizado_em)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (novo_uuid(), tipo["id"], rotulo_final, tag_nfc, qr_code, obs_txt, esc, data_ev, data_ev))
        _inserir_registro(conn, ctx, "cadastro", item_fisico_id=cur.lastrowid, leitor=origem)
        if ctx.admin:
            auditar(conn, u["id"], "item_cadastrado", {"item_id": cur.lastrowid, "rotulo": rotulo_final}, ctx=ctx)
    return {"ok": True, "msg": "Cadastrado: %s" % rotulo_final, "item_id": cur.lastrowid, "rotulo": rotulo_final}


# ---------------------------------------------------------------------------
# Emprestimo / devolucao (BE-02, BE-03, BE-06)
# ---------------------------------------------------------------------------

def _tem_atraso(conn, usuario_id, ref_data=None):
    ref = ref_data or agora()
    r = conn.execute(
        "SELECT 1 FROM emprestimo_aberto WHERE usuario_id = ? AND prazo_devolucao IS NOT NULL AND prazo_devolucao < ? LIMIT 1",
        (usuario_id, ref)).fetchone()
    return r is not None


def _regras_emprestimo(conn, u, modalidade, permite_casa=1, exige_aula_bancada=True, ref_data=None, escola_id=None):
    if modalidade not in MODALIDADES:
        raise ErroNegocio("Modalidade invalida (bancada ou casa)", 400)
    exp, autorizador_id, aut = contexto_aula(conn, u, ref_data=ref_data, escola_id=escola_id)
    if modalidade == "bancada":
        if exp is None and exige_aula_bancada:
            if _gerencia_aula(u):
                raise ErroNegocio("Inicie uma aula (menu AULA) para emprestar na bancada", 409)
            raise ErroNegocio("Nenhuma aula aberta. Peca ao professor para iniciar a aula", 409)
        return exp, autorizador_id

    # Modalidade CASA (BE-02): NUNCA vincula a aula aberta!
    if not permite_casa:
        raise ErroNegocio("Este item nao permite emprestimo para casa", 403)
    if u["tipo"] == "monitor" and aut is None:
        raise ErroNegocio("Monitor precisa de autorizacao do professor para emprestimo CASA", 403)
    if cfg(conn, "bloquear_casa_atrasado", "1") == "1" and _tem_atraso(conn, u["id"], ref_data=ref_data):
        raise ErroNegocio("Usuario possui emprestimo atrasado; devolva antes de retirar para casa", 403)
    return None, autorizador_id


def movimentar(conn, ctx, codigo, origem="manual", modalidade="bancada", operacao="auto",
               quantidade=None, turma_beneficiario=None):
    u = ctx.usuario
    origem = _origem_valida(origem)
    operacao = _str(operacao).lower() or "auto"
    if operacao not in ("auto", "emprestar", "devolver"):
        raise ErroNegocio("Operacao invalida (auto, emprestar ou devolver)", 400)
    modalidade = _str(modalidade).lower() or "bancada"
    if modalidade not in MODALIDADES:
        raise ErroNegocio("Modalidade invalida (bancada ou casa)", 400)
    turma = _str(turma_beneficiario, 80) or None
    cod_ok = _validar_codigo(codigo, origem)
    data_ev = _data_ctx(ctx)
    dt_ev = _dt_ctx(ctx)
    esc = _escola_ctx(ctx)

    # Transacao ANTES dos SELECTs decisorios (elimina TOCTOU - BE-06)
    with transacao(conn):
        k, row = resolver_codigo(conn, cod_ok, escola_id=esc)
        if k is None:
            raise ErroNegocio("Item nao cadastrado", 404, codigo=cod_ok)
        if k == "usuario":
            raise ErroNegocio("Isto e um cracha, nao um item", 400)
        if k == "tipo":
            return _movimentar_quantidade(conn, ctx, row, origem, modalidade, operacao, quantidade, turma)

        item = row
        # Aceita devolver tanto 'emprestado' quanto 'removido_pendente' (BE-03)
        if item["estado"] in ("emprestado", "removido_pendente"):
            emp = _emprestimo_do_item(conn, item["id"])
            if operacao == "emprestar":
                raise ErroNegocio("Ja emprestado para %s" % (emp["usuario_nome"] if emp else "?"), 409)
            if emp is None:
                raise ErroNegocio("Estado inconsistente: item sem emprestimo aberto", 409)
            _inserir_registro(conn, ctx, "devolucao", item_fisico_id=item["id"],
                              modalidade=emp["modalidade"], experiencia_id=emp["experiencia_id"],
                              turma_beneficiario=emp["turma_beneficiario"], leitor=origem)
            conn.execute("DELETE FROM emprestimo_aberto WHERE item_fisico_id = ?", (item["id"],))
            return {"ok": True, "acao": "devolvido", "msg": "DEVOLVIDO: %s" % item["rotulo"],
                    "item": item["rotulo"]}

        if item["estado"] != "disponivel":
            nomes = {"manutencao": "em manutencao", "perdido": "marcado como perdido",
                     "removido": "removido do inventario"}
            raise ErroNegocio("%s esta %s" % (item["rotulo"], nomes.get(item["estado"], item["estado"])), 409)
        if operacao == "devolver":
            raise ErroNegocio("%s nao esta emprestado" % item["rotulo"], 409)

        exp, autorizador_id = _regras_emprestimo(
            conn, u, modalidade, permite_casa=int(item["permite_casa"]), ref_data=data_ev, escola_id=esc)
        prazo = None
        if modalidade == "casa":
            prazo = _fmt(dt_ev + timedelta(days=cfg_int(conn, "prazo_casa_dias", 7)))
        exp_id = exp["id"] if (modalidade == "bancada" and exp is not None) else None
        reg_id = _inserir_registro(conn, ctx, "emprestimo", item_fisico_id=item["id"], modalidade=modalidade,
                                   autorizador_id=autorizador_id, experiencia_id=exp_id,
                                   turma_beneficiario=turma, leitor=origem)
        conn.execute(
            """INSERT INTO emprestimo_aberto (item_fisico_id, usuario_id, autorizador_id, experiencia_id,
                   modalidade, registro_emprestimo_id, turma_beneficiario, data_emprestimo, prazo_devolucao,
                   relogio_confiavel)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (item["id"], u["id"], autorizador_id, exp_id, modalidade, reg_id, turma, data_ev, prazo,
             ctx.relogio_confiavel))

    msg = "EMPRESTADO (%s): %s" % (modalidade.upper(), item["rotulo"])
    alerta = u["tipo"] == "monitor" and autorizador_id is None
    if alerta:
        msg += " [sem autorizacao]"
    return {"ok": True, "acao": "emprestado", "msg": msg, "item": item["rotulo"], "prazo": prazo,
            "turma_beneficiario": turma, "alerta": alerta}


def _movimentar_quantidade(conn, ctx, tipo, origem, modalidade, operacao, quantidade, turma=None):
    if operacao not in ("emprestar", "devolver"):
        return {"ok": True, "acao": "precisa_quantidade", "msg": "%s: %d/%d disponiveis" % (
            tipo["nome"], tipo["qntd_disponivel"], tipo["qntd_total"]), "tipo": _descrever_tipo(tipo)}
    try:
        qtd = int(quantidade)
    except (TypeError, ValueError):
        raise ErroNegocio("Quantidade invalida", 400)
    if qtd <= 0:
        raise ErroNegocio("Quantidade deve ser maior que zero", 400)
    u = ctx.usuario
    data_ev = _data_ctx(ctx)
    esc = _escola_ctx(ctx)
    if operacao == "emprestar":
        exp, autorizador_id = _regras_emprestimo(
            conn, u, modalidade, permite_casa=int(tipo["permite_casa"]),
            exige_aula_bancada=False, ref_data=data_ev, escola_id=esc)
        if tipo["qntd_disponivel"] < qtd:
            raise ErroNegocio("So ha %d disponiveis" % tipo["qntd_disponivel"], 409)
    else:
        exp, autorizador_id, _ = contexto_aula(conn, u, ref_data=data_ev, escola_id=esc)
        if modalidade == "casa":
            exp = None
        if tipo["qntd_disponivel"] + qtd > tipo["qntd_total"]:
            raise ErroNegocio("Devolucao excede o total (%d)" % tipo["qntd_total"], 409)
    tipo_mov = "emprestimo" if operacao == "emprestar" else "devolucao"
    exp_id = exp["id"] if (modalidade == "bancada" and exp is not None) else None
    with transacao(conn):
        conn.execute(
            """INSERT INTO movimentacao_quantidade (uuid, item_tipo_id, tipo, quantidade, modalidade, usuario_id,
                   autorizador_id, experiencia_id, data, relogio_confiavel)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (novo_uuid(), tipo["id"], tipo_mov, qtd, modalidade, u["id"], autorizador_id,
             exp_id, data_ev, ctx.relogio_confiavel))
        _inserir_registro(conn, ctx, tipo_mov, item_tipo_id=tipo["id"], quantidade=qtd, modalidade=modalidade,
                          autorizador_id=autorizador_id, experiencia_id=exp_id,
                          turma_beneficiario=turma, leitor=origem)
    novo = conn.execute("SELECT * FROM item_tipo WHERE id = ?", (tipo["id"],)).fetchone()
    acao = "emprestado" if operacao == "emprestar" else "devolvido"
    return {"ok": True, "acao": acao, "msg": "%s %dx %s (%d/%d)" % (
        "EMPRESTADO" if operacao == "emprestar" else "DEVOLVIDO", qtd, tipo["nome"],
        novo["qntd_disponivel"], novo["qntd_total"]), "tipo": _descrever_tipo(novo)}


def devolucao_expressa(conn, ctx, codigo, origem="qr"):
    """Devolve item emprestado/removido_pendente sem exigir cracha (quando habilitado)."""
    if cfg(conn, "devolucao_expressa", "1") != "1":
        raise ErroNegocio("Devolucao expressa desabilitada neste laboratorio", 403)
    origem = _origem_valida(origem)
    cod_ok = _validar_codigo(codigo, origem)
    esc = _escola_ctx(ctx)
    with transacao(conn):
        k, row = resolver_codigo(conn, cod_ok, escola_id=esc)
        if k != "fisico":
            raise ErroNegocio("Devolucao expressa disponivel apenas para itens individuais cadastrados", 404)
        if row["estado"] not in ("emprestado", "removido_pendente"):
            raise ErroNegocio("%s nao esta emprestado" % row["rotulo"], 409)
        emp = _emprestimo_do_item(conn, row["id"])
        if emp is None:
            raise ErroNegocio("%s nao possui emprestimo aberto" % row["rotulo"], 409)
        _inserir_registro(conn, ctx, "devolucao", item_fisico_id=row["id"],
                          modalidade=emp["modalidade"], experiencia_id=emp["experiencia_id"],
                          turma_beneficiario=emp["turma_beneficiario"], leitor=origem,
                          observacao="Devolucao expressa", usuario_id=emp["usuario_id"])
        conn.execute("DELETE FROM emprestimo_aberto WHERE item_fisico_id = ?", (row["id"],))
    return {"ok": True, "acao": "devolvido", "msg": "DEVOLVIDO: %s" % row["rotulo"], "item": row["rotulo"]}


# ---------------------------------------------------------------------------
# Ocorrencias (DB-02, DB-03, DB-05, POL-03, SEC-11, BE-06)
# ---------------------------------------------------------------------------

def registrar_ocorrencia(conn, ctx, codigo, origem="manual", tipo="outro", quantidade=1, descricao=None):
    u = ctx.usuario
    origem = _origem_valida(origem)
    tipo = _str(tipo).lower()
    if tipo not in TIPOS_OCORRENCIA:
        raise ErroNegocio("Tipo de ocorrencia invalido", 400)
    # RBAC (POL-03 / SEC-11): monitor nao pode dar baixa de perda/furto via 'encontrado'
    if tipo == "encontrado" and not _gerencia_aula(u):
        raise ErroNegocio("Apenas professores ou administradores podem registrar item encontrado", 403)
    cod_ok = _validar_codigo(codigo, origem)
    desc_txt = _str(descricao, 500) or None
    data_ev = _data_ctx(ctx)
    esc = _escola_ctx(ctx)
    resolvida = tipo == "encontrado"

    with transacao(conn):
        k, row = resolver_codigo(conn, cod_ok, escola_id=esc)
        if k is None:
            raise ErroNegocio("Item nao cadastrado", 404)
        if k == "usuario":
            raise ErroNegocio("Isto e um cracha, nao um item", 400)
        exp, _, _ = contexto_aula(conn, u, ref_data=data_ev, escola_id=esc)
        exp_id = exp["id"] if exp is not None else None

        if k == "fisico":
            item = row
            if item["estado"] in ("removido", "removido_pendente"):
                raise ErroNegocio("Item removido do inventario", 409)
            if tipo == "encontrado" and item["estado"] != "perdido":
                raise ErroNegocio("%s nao esta marcado como perdido" % item["rotulo"], 409)
            if tipo in ("perdido", "furto") and item["estado"] == "perdido":
                raise ErroNegocio("%s ja esta marcado como perdido" % item["rotulo"], 409)
            emp = _emprestimo_do_item(conn, item["id"])
            if emp is not None and tipo in ("danificado", "perdido", "furto"):
                # Tomador monitor nao pode auto-baixar proprio emprestimo via ocorrencia (SEC-11)
                if emp["usuario_id"] == u["id"] and not _gerencia_aula(u):
                    raise ErroNegocio("Monitor nao pode encerrar o proprio emprestimo por ocorrencia; peca ao professor", 403)
                _inserir_registro(conn, ctx, "baixa_ocorrencia", item_fisico_id=item["id"],
                                  modalidade=emp["modalidade"], experiencia_id=emp["experiencia_id"],
                                  turma_beneficiario=emp["turma_beneficiario"], leitor=origem,
                                  observacao="Emprestimo encerrado por ocorrencia (%s)" % tipo)
                conn.execute("DELETE FROM emprestimo_aberto WHERE item_fisico_id = ?", (item["id"],))
            cur = conn.execute(
                """INSERT INTO ocorrencia (uuid, item_fisico_id, quantidade, quantidade_resolvida, status_resolucao,
                       experiencia_id, tipo, descricao, registrado_por, data, resolvida_em, resolvida_por,
                       resolucao, relogio_confiavel)
                   VALUES (?,?,1,?,?,?,?,?,?,?,?,?,?,?)""",
                (novo_uuid(), item["id"], 1 if resolvida else 0, "resolvida" if resolvida else "aberta",
                 exp_id, tipo, desc_txt, u["id"], data_ev, data_ev if resolvida else None,
                 u["id"] if resolvida else None, "Item encontrado" if resolvida else None,
                 ctx.relogio_confiavel))
            _inserir_registro(conn, ctx, "ocorrencia", item_fisico_id=item["id"], experiencia_id=exp_id,
                              ocorrencia_id=cur.lastrowid, leitor=origem, observacao=tipo)
            novo = conn.execute("SELECT estado FROM item_fisico WHERE id = ?", (item["id"],)).fetchone()
            return {"ok": True, "msg": "Ocorrencia %s: %s (%s)" % (tipo.upper(), item["rotulo"], novo["estado"]),
                    "ocorrencia_id": cur.lastrowid, "estado": novo["estado"]}

        # Ocorrencia por quantidade
        t = row
        if not t["controla_quantidade"]:
            raise ErroNegocio("Tipo de item nao e controlado por quantidade", 400)
        try:
            qtd = int(quantidade if quantidade is not None else 1)
        except (TypeError, ValueError):
            raise ErroNegocio("Quantidade invalida", 400)
        if qtd <= 0:
            raise ErroNegocio("Quantidade deve ser maior que zero", 400)
        if tipo in ("danificado", "perdido", "furto") and t["qntd_disponivel"] < qtd:
            raise ErroNegocio("So ha %d disponiveis" % t["qntd_disponivel"], 409)
        if tipo == "encontrado":
            saldo_perdido = conn.execute(
                """SELECT COALESCE(SUM(quantidade - quantidade_resolvida), 0)
                   FROM ocorrencia
                   WHERE item_tipo_id = ? AND tipo IN ('perdido','furto') AND status_resolucao <> 'resolvida'""",
                (t["id"],)).fetchone()[0]
            if saldo_perdido < qtd:
                raise ErroNegocio("Quantidade encontrada (%d) excede o saldo perdido/furtado aberto (%d)" % (
                    qtd, saldo_perdido), 409)

        cur = conn.execute(
            """INSERT INTO ocorrencia (uuid, item_tipo_id, quantidade, quantidade_resolvida, status_resolucao,
                   experiencia_id, tipo, descricao, registrado_por, data, resolvida_em, resolvida_por,
                   resolucao, relogio_confiavel)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (novo_uuid(), t["id"], qtd, qtd if resolvida else 0, "resolvida" if resolvida else "aberta",
             exp_id, tipo, desc_txt, u["id"], data_ev, data_ev if resolvida else None,
             u["id"] if resolvida else None, "Item encontrado" if resolvida else None,
             ctx.relogio_confiavel))
        oco_id = cur.lastrowid

        # Abatimento FIFO exato das ocorrencias de perda/furto abertas (DB-02 / DB-03)
        if tipo == "encontrado":
            abertas = conn.execute(
                """SELECT id, quantidade, quantidade_resolvida
                   FROM ocorrencia
                   WHERE item_tipo_id = ? AND tipo IN ('perdido','furto')
                     AND status_resolucao <> 'resolvida' AND id <> ?
                   ORDER BY id ASC""",
                (t["id"], oco_id)).fetchall()
            restante = qtd
            for oc in abertas:
                if restante <= 0:
                    break
                falta = oc["quantidade"] - oc["quantidade_resolvida"]
                abater = min(falta, restante)
                nova_res = oc["quantidade_resolvida"] + abater
                novo_st = "resolvida" if nova_res >= oc["quantidade"] else "parcial"
                conn.execute(
                    """UPDATE ocorrencia
                       SET quantidade_resolvida = ?,
                           status_resolucao = ?,
                           resolvida_em = CASE WHEN ? = 'resolvida' THEN ? ELSE resolvida_em END,
                           resolvida_por = CASE WHEN ? = 'resolvida' THEN ? ELSE resolvida_por END,
                           resolucao = CASE WHEN ? = 'resolvida' THEN 'Item encontrado' ELSE resolucao END
                       WHERE id = ?""",
                    (nova_res, novo_st, novo_st, data_ev, novo_st, u["id"], novo_st, oc["id"]))
                restante -= abater

        _inserir_registro(conn, ctx, "ocorrencia", item_tipo_id=t["id"], quantidade=qtd, experiencia_id=exp_id,
                          ocorrencia_id=oco_id, leitor=origem, observacao=tipo)
        novo = conn.execute("SELECT * FROM item_tipo WHERE id = ?", (t["id"],)).fetchone()
    return {"ok": True, "msg": "Ocorrencia %s: %dx %s (%d/%d)" % (
        tipo.upper(), qtd, t["nome"], novo["qntd_disponivel"], novo["qntd_total"]),
        "ocorrencia_id": oco_id}


# ---------------------------------------------------------------------------
# Conferencia de inventario (BE-06, POL-03)
# ---------------------------------------------------------------------------

def _sessao_inventario_aberta(conn, escola_id=1):
    return conn.execute(
        "SELECT * FROM inventario_sessao WHERE status = 'aberta' AND escola_id = ? ORDER BY id DESC LIMIT 1",
        (int(escola_id or 1),)).fetchone()


def status_conferencia(conn, escola_id=1, incluir_lidos_ids=False):
    esc = int(escola_id or 1)
    s = _sessao_inventario_aberta(conn, esc)
    if s is None:
        d = {"ok": True, "aberta": False, "msg": "Nenhuma conferencia aberta"}
        if incluir_lidos_ids:
            d["lidos_ids"] = []
        return d
    tot = conn.execute(
        """SELECT COUNT(*) AS total,
                  SUM(CASE WHEN leitura = 'lido' THEN 1 ELSE 0 END) AS lidos,
                  SUM(CASE WHEN leitura <> 'lido' AND pendencia_emprestimo IS NOT NULL THEN 1 ELSE 0 END) AS emprestados
           FROM v_inventario_conferencia WHERE escola_id = ?""", (esc,)).fetchone()
    faltam = conn.execute(
        """SELECT rotulo FROM v_inventario_conferencia
           WHERE escola_id = ? AND leitura <> 'lido' AND pendencia_emprestimo IS NULL
           ORDER BY tipo_nome, rotulo LIMIT 5""", (esc,)).fetchall()
    total, lidos, emp = tot["total"] or 0, tot["lidos"] or 0, tot["emprestados"] or 0
    res = {"ok": True, "aberta": True, "sessao_id": s["id"], "iniciada_em": s["iniciada_em"],
           "total": total, "lidos": lidos, "emprestados": emp, "faltando": total - lidos - emp,
           "exemplos_faltando": [r["rotulo"] for r in faltam],
           "msg": "Lidos %d de %d" % (lidos, total)}
    if incluir_lidos_ids:
        res["lidos_ids"] = [
            r[0] for r in conn.execute(
                "SELECT DISTINCT item_fisico_id FROM registro WHERE tipo = 'inventario_leitura' AND inventario_sessao_id = ? ORDER BY item_fisico_id",
                (s["id"],)).fetchall()
        ]
    return res


def iniciar_conferencia(conn, ctx):
    u = ctx.usuario
    data_ev = _data_ctx(ctx)
    esc = _escola_ctx(ctx)
    if u["tipo"] == "monitor" and autorizacao_ativa(conn, u["id"], ref_data=data_ev, escola_id=esc) is None:
        raise ErroNegocio("Monitor precisa de autorizacao do professor para iniciar conferencia", 403)
    with transacao(conn):
        if _sessao_inventario_aberta(conn, esc) is None:
            conn.execute("INSERT INTO inventario_sessao (uuid, escola_id, usuario_id, iniciada_em) VALUES (?,?,?,?)",
                         (novo_uuid(), esc, u["id"], data_ev))
            auditar(conn, u["id"], "conferencia_iniciada", ctx=ctx)
    return status_conferencia(conn, esc)


def ler_conferencia(conn, ctx, codigo, origem="manual"):
    origem = _origem_valida(origem)
    cod_ok = _validar_codigo(codigo, origem)
    esc = _escola_ctx(ctx)
    repetido = False
    with transacao(conn):
        s = _sessao_inventario_aberta(conn, esc)
        if s is None:
            raise ErroNegocio("Nenhuma conferencia aberta", 409)
        k, row = resolver_codigo(conn, cod_ok, escola_id=esc)
        if k is None:
            raise ErroNegocio("Codigo nao cadastrado", 404)
        if k != "fisico":
            raise ErroNegocio("Somente itens individuais entram na conferencia", 400)
        if row["estado"] == "perdido":
            raise ErroNegocio("%s esta PERDIDO: registre ocorrencia ENCONTRADO" % row["rotulo"], 409)
        if row["estado"] == "removido":
            raise ErroNegocio("%s foi removido do inventario" % row["rotulo"], 409)
        ja = conn.execute(
            "SELECT 1 FROM registro WHERE tipo = 'inventario_leitura' AND inventario_sessao_id = ? AND item_fisico_id = ?",
            (s["id"], row["id"])).fetchone()
        if ja:
            repetido = True
        else:
            _inserir_registro(conn, ctx, "inventario_leitura", item_fisico_id=row["id"],
                              inventario_sessao_id=s["id"], leitor=origem)
    st = status_conferencia(conn, esc)
    if repetido:
        st["msg"] = "Ja lido: %s (%d/%d)" % (row["rotulo"], st["lidos"], st["total"])
        st["repetido"] = True
    else:
        st["msg"] = "OK %s (%d/%d)" % (row["rotulo"], st["lidos"], st["total"])
    return st


def encerrar_conferencia(conn, ctx):
    u = ctx.usuario
    data_ev = _data_ctx(ctx)
    esc = _escola_ctx(ctx)
    if u["tipo"] == "monitor" and autorizacao_ativa(conn, u["id"], ref_data=data_ev, escola_id=esc) is None:
        raise ErroNegocio("Monitor precisa de autorizacao do professor para encerrar conferencia", 403)
    with transacao(conn):
        s = _sessao_inventario_aberta(conn, esc)
        if s is None:
            raise ErroNegocio("Nenhuma conferencia aberta", 409)
        st = status_conferencia(conn, esc)
        faltantes = conn.execute(
            """SELECT item_fisico_id FROM v_inventario_conferencia
               WHERE escola_id = ? AND leitura <> 'lido' AND pendencia_emprestimo IS NULL""",
            (esc,)).fetchall()
        for f in faltantes:
            _inserir_registro(conn, ctx, "inventario_faltante", item_fisico_id=f["item_fisico_id"],
                              inventario_sessao_id=s["id"], leitor="manual")
        conn.execute(
            "UPDATE inventario_sessao SET status = 'encerrada', encerrada_em = ?, total_esperado = ?, total_lido = ? WHERE id = ?",
            (data_ev, st["total"], st["lidos"], s["id"]))
        auditar(conn, u["id"], "conferencia_encerrada",
                {"sessao_id": s["id"], "lidos": st["lidos"], "total": st["total"], "faltantes": len(faltantes)},
                ctx=ctx)
    return {"ok": True, "aberta": False, "lidos": st["lidos"], "total": st["total"],
            "faltando": len(faltantes), "emprestados": st["emprestados"],
            "msg": "Conferencia encerrada: %d/%d lidos, %d faltando" % (st["lidos"], st["total"], len(faltantes))}


# ---------------------------------------------------------------------------
# Leituras (fila camera/simulador -> terminal) e dispositivos (BE-20, BE-21)
# ---------------------------------------------------------------------------

def registrar_leitura(conn, dispositivo, codigo, origem="qr", consumida=False, escola_id=1):
    origem = _origem_valida(origem)
    cod_ok = _validar_codigo(codigo, origem)
    esc = int(escola_id or 1)
    cons_flag = 1 if _bool(consumida, False) else 0
    now_s = agora()
    limite = _fmt(datetime.now() - timedelta(seconds=2))
    with transacao(conn):
        if not cons_flag:
            dup = conn.execute(
                """SELECT id FROM leitura
                   WHERE escola_id = ? AND codigo = ? COLLATE NOCASE AND consumida = 0
                     AND data >= ? AND COALESCE(dispositivo_id,'') = ?""",
                (esc, cod_ok, limite, dispositivo or "")).fetchone()
            if dup:
                return {"ok": True, "duplicada": True, "id": dup["id"]}
        cur = conn.execute(
            "INSERT INTO leitura (escola_id, data, dispositivo_id, codigo, origem, consumida, consumida_em) VALUES (?,?,?,?,?,?,?)",
            (esc, now_s, dispositivo, cod_ok, origem, cons_flag, now_s if cons_flag else None))
    return {"ok": True, "id": cur.lastrowid, "consumida": bool(cons_flag)}


def proxima_leitura(conn, escola_id=1, dispositivo_id=None):
    """Entrega a leitura pendente mais recente da escola e consome as demais da escola (BE-21)."""
    esc = int(escola_id or 1)
    limite = _fmt(datetime.now() - timedelta(seconds=JANELA_LEITURA_S))
    with transacao(conn):
        if dispositivo_id:
            r = conn.execute(
                """SELECT * FROM leitura
                   WHERE escola_id = ? AND consumida = 0 AND data >= ? AND dispositivo_id = ?
                   ORDER BY id DESC LIMIT 1""", (esc, limite, dispositivo_id)).fetchone()
            conn.execute(
                "UPDATE leitura SET consumida = 1, consumida_em = ? WHERE escola_id = ? AND consumida = 0 AND dispositivo_id = ?",
                (agora(), esc, dispositivo_id))
        else:
            r = conn.execute(
                """SELECT * FROM leitura
                   WHERE escola_id = ? AND consumida = 0 AND data >= ?
                   ORDER BY id DESC LIMIT 1""", (esc, limite)).fetchone()
            conn.execute(
                "UPDATE leitura SET consumida = 1, consumida_em = ? WHERE escola_id = ? AND consumida = 0",
                (agora(), esc))
    if r is None:
        return {"ok": True, "codigo": None}
    return {"ok": True, "codigo": r["codigo"], "origem": r["origem"], "dispositivo": r["dispositivo_id"]}


def obter_dispositivo(conn, dispositivo_id):
    if not dispositivo_id:
        return None
    return conn.execute("SELECT * FROM dispositivo WHERE id = ?", (str(dispositivo_id)[:40],)).fetchone()


def heartbeat(conn, dispositivo_id, tipo="outro", ip=None, firmware=None, info=None, escola_id=1):
    if not dispositivo_id:
        return
    dispositivo_id = _str(dispositivo_id, 40)
    if not dispositivo_id:
        return
    tipo = tipo if tipo in ("kiosk", "camera", "outro") else "outro"
    info_txt = json.dumps(info, ensure_ascii=False) if isinstance(info, (dict, list)) else (_str(info, 2000) or None)
    fw_txt = _str(firmware, 64) or None
    esc = int(escola_id or 1)
    conn.execute(
        """INSERT INTO dispositivo (id, escola_id, tipo, ip, firmware, ultimo_contato, info) VALUES (?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET
               tipo = CASE WHEN excluded.tipo = 'outro' THEN dispositivo.tipo ELSE excluded.tipo END,
               ip = COALESCE(excluded.ip, dispositivo.ip),
               firmware = COALESCE(excluded.firmware, dispositivo.firmware),
               ultimo_contato = excluded.ultimo_contato,
               info = COALESCE(excluded.info, dispositivo.info)""",
        (dispositivo_id, esc, tipo, ip, fw_txt, agora(), info_txt))


# ---------------------------------------------------------------------------
# Painel web (administracao)
# ---------------------------------------------------------------------------

def ctx_painel(conn, escola_id=1, admin=None):
    return Ctx(usuario=usuario_painel(conn), dispositivo="painel", escola_id=escola_id, admin=admin)


def resumo_painel(conn, caminho_db=None, escola_id=1):
    esc = int(escola_id or 1)
    estados = {r["estado"]: r["n"] for r in conn.execute(
        "SELECT estado, COUNT(*) AS n FROM item_fisico WHERE escola_id = ? GROUP BY estado", (esc,))}
    limite_online = _fmt(datetime.now() - timedelta(seconds=LIMITE_ONLINE_S))
    disp = linhas(conn.execute(
        "SELECT id, escola_id, tipo, ip, firmware, ultimo_contato, info, "
        "CASE WHEN ultimo_contato >= ? THEN 1 ELSE 0 END AS online "
        "FROM dispositivo WHERE escola_id = ? ORDER BY id",
        (limite_online, esc)))
    escola = conn.execute("SELECT id, nome, codigo FROM escola WHERE id = ?", (esc,)).fetchone()
    return {
        "ok": True,
        "hora": agora(),
        "escola": linha(escola),
        "banco": caminho_db,
        "itens_por_estado": estados,
        "total_itens": sum(v for k, v in estados.items() if k != "removido"),
        "tipos_quantidade": linhas(conn.execute(
            "SELECT id, nome, qntd_disponivel, qntd_total FROM item_tipo WHERE controla_quantidade = 1 AND ativo = 1 AND escola_id = ? ORDER BY nome",
            (esc,))),
        "emprestimos_abertos": conn.execute(
            "SELECT COUNT(*) FROM v_emprestimos_abertos WHERE escola_id = ?", (esc,)).fetchone()[0],
        "emprestimos_atrasados": conn.execute(
            "SELECT COUNT(*) FROM v_emprestimos_abertos WHERE escola_id = ? AND atrasado = 1", (esc,)).fetchone()[0],
        "aulas_abertas": linhas(conn.execute(
            """SELECT e.id, e.nome, e.data_inicio, e.qntd_itens_abertos, u.nome AS docente
               FROM experiencia e JOIN usuario u ON u.id = e.docente_gerador_id
               WHERE e.status = 'aberta' AND e.escola_id = ?""", (esc,))),
        "ocorrencias_abertas": conn.execute(
            """SELECT COUNT(*) FROM ocorrencia o
               LEFT JOIN item_fisico f ON f.id = o.item_fisico_id
               LEFT JOIN item_tipo t ON t.id = o.item_tipo_id
               WHERE o.status_resolucao <> 'resolvida' AND COALESCE(f.escola_id, t.escola_id, 1) = ?""",
            (esc,)).fetchone()[0],
        "alertas": conn.execute(
            "SELECT COUNT(*) FROM auditoria WHERE alerta_central = 1 AND escola_id = ?", (esc,)).fetchone()[0],
        "quarentena_aberta": conn.execute(
            "SELECT COUNT(*) FROM sync_quarentena WHERE resolvida = 0 AND escola_id = ?", (esc,)).fetchone()[0],
        "conferencia": status_conferencia(conn, esc),
        "dispositivos": disp,
        "ultimas_leituras": linhas(conn.execute(
            """SELECT l.*, u.nome AS usuario_nome, f.rotulo AS item_rotulo, t.nome AS tipo_nome
               FROM leitura l
               LEFT JOIN usuario u ON u.tag_nfc = l.codigo COLLATE NOCASE AND (u.escola_id = l.escola_id OR u.rede = 1)
               LEFT JOIN item_fisico f ON (f.tag_nfc = l.codigo COLLATE NOCASE OR f.qr_code = l.codigo COLLATE NOCASE) AND f.escola_id = l.escola_id
               LEFT JOIN item_tipo t ON t.codigo = l.codigo COLLATE NOCASE AND t.escola_id = l.escola_id
               WHERE l.escola_id = ?
               ORDER BY l.id DESC LIMIT 15""", (esc,))),
    }


# --- usuarios ---

def listar_usuarios(conn, escola_id=1):
    return linhas(conn.execute(
        "SELECT * FROM usuario WHERE tag_nfc <> ? COLLATE NOCASE AND escola_id = ? ORDER BY ativo DESC, nome",
        (TAG_PAINEL, int(escola_id or 1))))


def salvar_usuario(conn, dados, usuario_id=None, escola_id=1, admin=None):
    nome = _str(dados.get("nome"), 120)
    tipo = _str(dados.get("tipo"), 20).lower()
    tag = _validar_codigo(dados.get("tag_nfc"), "nfc")
    ativo = 1 if _bool(dados.get("ativo"), True) else 0
    esc = int(escola_id or 1)
    rede_in = dados.get("rede")
    rede = 1 if _bool(rede_in, False) else 0
    if rede and admin and admin.get("escola_id") is not None:
        raise ErroNegocio("Apenas o superadmin da rede pode criar usuarios itinerantes", 403)
    if not nome:
        raise ErroNegocio("Nome obrigatorio", 400)
    if tipo not in PERFIL:
        raise ErroNegocio("Tipo deve ser docente, monitor ou admin", 400)
    if tag.upper() == TAG_PAINEL:
        raise ErroNegocio("Tag reservada ao sistema", 400)

    with transacao(conn):
        k, row = resolver_codigo(conn, tag)
        if k in ("fisico", "tipo") or (k == "usuario" and row["id"] != usuario_id):
            raise ErroNegocio("Tag ja usada por outro cadastro", 409)
        if usuario_id is None:
            cur = conn.execute(
                "INSERT INTO usuario (uuid, nome, tipo, tag_nfc, ativo, escola_id, criado_em, rede) VALUES (?,?,?,?,?,?,?,?)",
                (novo_uuid(), nome, tipo, tag, ativo, esc, agora(), rede))
            usuario_id = cur.lastrowid
        else:
            atual = conn.execute(
                "SELECT * FROM usuario WHERE id = ? AND tag_nfc <> ? COLLATE NOCASE AND escola_id = ?",
                (usuario_id, TAG_PAINEL, esc)).fetchone()
            if atual is None:
                raise ErroNegocio("Usuario nao encontrado", 404)
            if atual["rede"] and admin and admin.get("escola_id") is not None:
                raise ErroNegocio("Apenas o superadmin da rede pode editar usuarios itinerantes", 403)
            if rede_in is None:
                rede = atual["rede"]
            conn.execute("UPDATE usuario SET nome = ?, tipo = ?, tag_nfc = ?, ativo = ?, rede = ? WHERE id = ?",
                         (nome, tipo, tag, ativo, rede, usuario_id))
            # Revoga sessoes e autorizacoes ao desativar ou mudar perfil (BE-18)
            if not ativo or atual["tipo"] != tipo:
                conn.execute("UPDATE sessao SET revogada = 1 WHERE usuario_id = ?", (usuario_id,))
                conn.execute(
                    "UPDATE autorizacao_sessao SET revogada = 1 WHERE (monitor_id = ? OR autorizador_id = ?) AND revogada = 0",
                    (usuario_id, usuario_id))
        auditar(conn, None, "usuario_salvo", {"usuario_id": usuario_id, "nome": nome, "tipo": tipo, "ativo": ativo},
                admin_id=(admin["id"] if admin else None), escola_id=esc)
    return {"ok": True, "id": usuario_id, "msg": "Usuario salvo"}


def anonimizar_usuario(conn, usuario_id, admin=None, escola_id=None):
    """Anonimiza dados pessoais de usuario (LGPD Art. 18) preservando integridade do log."""
    with transacao(conn):
        sql = "SELECT * FROM usuario WHERE id = ? AND tag_nfc <> ? COLLATE NOCASE"
        args = [usuario_id, TAG_PAINEL]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        u = conn.execute(sql, args).fetchone()
        if u is None:
            raise ErroNegocio("Usuario nao encontrado", 404)
        if u["rede"] and admin and admin.get("escola_id") is not None:
            raise ErroNegocio("Apenas o superadmin da rede pode anonimizar usuarios itinerantes", 403)
        abertos = conn.execute("SELECT COUNT(*) FROM emprestimo_aberto WHERE usuario_id = ?", (usuario_id,)).fetchone()[0]
        if abertos > 0:
            raise ErroNegocio("Usuario possui %d emprestimo(s) em aberto; devolva antes de anonimizar" % abertos, 409)
        tag_anon = "ANON-%d-%s" % (usuario_id, secrets.token_hex(4).upper())
        nome_anon = "Usuario Anonimizado #%d" % usuario_id
        conn.execute("UPDATE usuario SET nome = ?, tag_nfc = ?, ativo = 0 WHERE id = ?",
                     (nome_anon, tag_anon, usuario_id))
        conn.execute("UPDATE sessao SET revogada = 1 WHERE usuario_id = ?", (usuario_id,))
        conn.execute(
            "UPDATE autorizacao_sessao SET revogada = 1 WHERE (monitor_id = ? OR autorizador_id = ?) AND revogada = 0",
            (usuario_id, usuario_id))
        auditar(conn, None, "usuario_anonimizado", {"usuario_id": usuario_id},
                admin_id=(admin["id"] if admin else None), escola_id=u["escola_id"])
    return {"ok": True, "msg": "Usuario anonimizado conforme LGPD"}


# --- tipos ---

def listar_tipos(conn, escola_id=1):
    esc = int(escola_id or 1)
    return linhas(conn.execute(
        """SELECT t.*,
                  (SELECT COUNT(*) FROM item_fisico f WHERE f.item_tipo_id = t.id AND f.estado <> 'removido') AS n_itens,
                  (SELECT COUNT(*) FROM item_fisico f WHERE f.item_tipo_id = t.id AND f.estado = 'disponivel') AS n_disponiveis
           FROM item_tipo t WHERE t.escola_id = ? ORDER BY t.ativo DESC, t.nome""", (esc,)))


def salvar_tipo(conn, dados, tipo_id=None, escola_id=1, admin=None):
    nome = _str(dados.get("nome"), 120)
    if not nome:
        raise ErroNegocio("Nome obrigatorio", 400)
    controla = 1 if _bool(dados.get("controla_quantidade"), False) else 0
    permite_casa = 1 if _bool(dados.get("permite_casa"), True) else 0
    codigo_raw = _str(dados.get("codigo"))
    codigo = _validar_codigo(codigo_raw, "manual") if (controla and codigo_raw) else None
    ativo = 1 if _bool(dados.get("ativo"), True) else 0
    esc = int(escola_id or 1)
    try:
        total = int(dados.get("qntd_total") or 0)
        disp_in = dados.get("qntd_disponivel")
        disp = total if disp_in in (None, "") else int(disp_in)
    except (TypeError, ValueError):
        raise ErroNegocio("Quantidades invalidas", 400)
    if not controla:
        total, disp, codigo = 0, 0, None
    if total < 0 or disp < 0 or disp > total:
        raise ErroNegocio("Quantidade disponivel deve estar entre 0 e o total", 400)
    if controla and not codigo:
        raise ErroNegocio("Informe o codigo (QR/NFC) da caixa para itens por quantidade", 400)
    meta = _metadados_tipo(dados, controla, criacao=(tipo_id is None))

    painel_u = usuario_painel(conn)
    with transacao(conn):
        if codigo:
            k, row = resolver_codigo(conn, codigo, escola_id=esc)
            if k in ("fisico", "usuario") or (k == "tipo" and row["id"] != tipo_id):
                raise ErroNegocio("Codigo ja usado por outro cadastro", 409)
            # Tag de usuario e global: impede coincidir com cracha de outra escola (com normalizacao)
            n_cod = normalizar_uid(codigo)
            if conn.execute(
                "SELECT 1 FROM usuario WHERE tag_nfc = ? COLLATE NOCASE OR tag_nfc = ? COLLATE NOCASE",
                (codigo, n_cod)).fetchone():
                raise ErroNegocio("Codigo ja usado por outro cadastro", 409)
        if tipo_id is None:
            cur = conn.execute(
                """INSERT INTO item_tipo (uuid, nome, codigo, controla_quantidade, permite_casa,
                       qntd_total, qntd_disponivel, ativo, escola_id, atualizado_em)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (novo_uuid(), nome, codigo, controla, permite_casa, total, disp, ativo, esc, agora()))
            tipo_id = cur.lastrowid
            _gravar_metadados_tipo(conn, tipo_id, meta)
            if controla and disp > 0:
                conn.execute(
                    """INSERT INTO movimentacao_quantidade (uuid, item_tipo_id, tipo, quantidade,
                           usuario_id, data, observacao)
                       VALUES (?,?,?,?,?,?,?)""",
                    (novo_uuid(), tipo_id, "ajuste_inventario", disp, painel_u["id"], agora(), "Estoque inicial"))
        else:
            atual = conn.execute("SELECT * FROM item_tipo WHERE id = ? AND escola_id = ?", (tipo_id, esc)).fetchone()
            if atual is None:
                raise ErroNegocio("Tipo nao encontrado", 404)
            if atual["controla_quantidade"] != controla:
                n = conn.execute("SELECT COUNT(*) FROM item_fisico WHERE item_tipo_id = ?", (tipo_id,)).fetchone()[0]
                if n:
                    raise ErroNegocio("Tipo ja possui itens individuais; nao e possivel mudar o modo", 409)
            disp_ant = atual["qntd_disponivel"]
            # Se qntd_total diminuiu abaixo do disponivel atual, ajustamos antes do trigger
            disp_intermediario = min(disp_ant, total) if controla else 0
            conn.execute(
                """UPDATE item_tipo SET nome = ?, codigo = ?, controla_quantidade = ?, permite_casa = ?,
                       qntd_total = ?, qntd_disponivel = ?, ativo = ?, atualizado_em = ? WHERE id = ?""",
                (nome, codigo, controla, permite_casa, total, disp_intermediario if controla else 0, ativo, agora(), tipo_id))
            _gravar_metadados_tipo(conn, tipo_id, meta, atual)
            # Registra ajuste_inventario quando o estoque disponivel muda (BE-15)
            if controla and (disp != disp_ant or disp != disp_intermediario):
                conn.execute(
                    """INSERT INTO movimentacao_quantidade (uuid, item_tipo_id, tipo, quantidade,
                           usuario_id, data, observacao)
                       VALUES (?,?,?,?,?,?,?)""",
                    (novo_uuid(), tipo_id, "ajuste_inventario", disp, painel_u["id"], agora(),
                     "Ajuste pelo painel (%d -> %d)" % (disp_ant, disp)))
        auditar(conn, None, "tipo_salvo",
                {"tipo_id": tipo_id, "nome": nome, "controla_quantidade": controla,
                 "permite_casa": permite_casa, "qntd_total": total, "qntd_disponivel": disp},
                admin_id=(admin["id"] if admin else None), escola_id=esc)
    return {"ok": True, "id": tipo_id, "msg": "Tipo salvo"}


# --- itens ---

def listar_itens(conn, estado=None, tipo_id=None, busca=None, escola_id=1, limit=100, offset=0):
    esc = int(escola_id or 1)
    limit = max(1, min(int(limit or 100), 500))
    offset = max(0, int(offset or 0))
    where = " WHERE f.escola_id = ?"
    args = [esc]
    if estado:
        where += " AND f.estado = ?"
        args.append(_str(estado))
    else:
        where += " AND f.estado <> 'removido'"
    if tipo_id not in (None, ""):
        try:
            where += " AND f.item_tipo_id = ?"
            args.append(int(tipo_id))
        except (TypeError, ValueError):
            raise ErroNegocio("tipo_id invalido", 400)
    busca_txt = _str(busca)
    if busca_txt:
        where += " AND (f.rotulo LIKE ? OR f.tag_nfc LIKE ? OR f.qr_code LIKE ? OR t.nome LIKE ? OR f.observacao LIKE ? OR f.numero_patrimonio LIKE ?)"
        args += ["%" + busca_txt + "%"] * 6

    base = """FROM item_fisico f JOIN item_tipo t ON t.id = f.item_tipo_id
              LEFT JOIN emprestimo_aberto e ON e.item_fisico_id = f.id
              LEFT JOIN usuario u ON u.id = e.usuario_id""" + where
    total = conn.execute("SELECT COUNT(*) " + base, args).fetchone()[0]
    rows = conn.execute(
        """SELECT f.*, t.nome AS tipo_nome, t.permite_casa, e.modalidade, e.turma_beneficiario,
                  e.data_emprestimo, e.prazo_devolucao, u.nome AS responsavel """
        + base + " ORDER BY t.nome, f.rotulo LIMIT ? OFFSET ?",
        args + [limit, offset]).fetchall()
    return {"itens": linhas(rows), "total": total, "limit": limit, "offset": offset}


def criar_item_painel(conn, dados, escola_id=1, admin=None):
    with transacao(conn):
        res = cadastrar_item(conn, ctx_painel(conn, escola_id=escola_id, admin=admin), origem="manual",
                             tipo_id=dados.get("item_tipo_id"), rotulo=dados.get("rotulo"),
                             tag_nfc=dados.get("tag_nfc"), qr_code=dados.get("qr_code"),
                             observacao=dados.get("observacao"))
        if _str(dados.get("numero_patrimonio")) or dados.get("container_id") not in (None, ""):
            item = conn.execute("SELECT * FROM item_fisico WHERE id = ?", (res["item_id"],)).fetchone()
            _gravar_patrimonio_container(conn, item, dados)
    return res


_GRUPOS_GE = tuple("GE%d" % i for i in range(1, 10))
_TIPOS_ATIVIDADE = ("aula_regular", "unboxing", "oficina_rpg", "formacao_docente", "manutencao", "outro")


def _grupo_ge(valor):
    g = _str(valor, 3).upper()
    if not g:
        return None
    if g not in _GRUPOS_GE:
        raise ErroNegocio("Grupo invalido (use GE1 a GE9)", 400)
    return g


def _metadados_tipo(dados, controla, criacao=True):
    """Le campos v4 de item_tipo; chaves ausentes sao preservadas no UPDATE."""
    meta = {}
    if "grupo_ge" in dados:
        meta["grupo_ge"] = _grupo_ge(dados.get("grupo_ge"))
    if "natureza" in dados and _str(dados.get("natureza")):
        nat = _str(dados.get("natureza"), 20).lower()
        if nat not in ("permanente", "consumivel", "kit"):
            raise ErroNegocio("Natureza deve ser permanente, consumivel ou kit", 400)
        meta["natureza"] = nat
    elif criacao and controla:
        meta["natureza"] = "consumivel"
    for campo, lim in (("especificacao", 300), ("url_referencia", 500)):
        if campo in dados:
            meta[campo] = _str(dados.get(campo), lim) or None
    if meta.get("url_referencia") and not re.match(r"^https?://", meta["url_referencia"]):
        raise ErroNegocio("URL de referencia deve comecar com http:// ou https://", 400)
    if "valor_unitario_centavos" in dados:
        v = dados.get("valor_unitario_centavos")
        if v in (None, ""):
            meta["valor_unitario_centavos"] = None
        else:
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise ErroNegocio("Valor unitario invalido", 400)
            if v < 0:
                raise ErroNegocio("Valor unitario invalido", 400)
            meta["valor_unitario_centavos"] = v
    return meta


def _gravar_metadados_tipo(conn, tipo_id, meta, atual=None):
    if not meta:
        return
    cols = sorted(meta)
    conn.execute("UPDATE item_tipo SET %s WHERE id = ?" % ", ".join("%s = ?" % c for c in cols),
                 [meta[c] for c in cols] + [tipo_id])


def _gravar_patrimonio_container(conn, item, dados):
    pat = item["numero_patrimonio"]
    if "numero_patrimonio" in dados:
        pat = _str(dados.get("numero_patrimonio"), 40) or None
        if pat:
            dup = conn.execute("SELECT id FROM item_fisico WHERE numero_patrimonio = ? COLLATE NOCASE AND id <> ?",
                               (pat, item["id"])).fetchone()
            if dup is not None:
                raise ErroNegocio("Patrimonio ja usado por outro item", 409)
    cont = item["container_id"]
    if "container_id" in dados:
        raw = dados.get("container_id")
        if raw in (None, "", 0, "0"):
            cont = None
        else:
            try:
                cont = int(raw)
            except (TypeError, ValueError):
                raise ErroNegocio("Container invalido", 400)
            if cont == item["id"]:
                raise ErroNegocio("Um item nao pode estar dentro de si mesmo", 400)
            c = conn.execute("SELECT id, escola_id, estado, container_id FROM item_fisico WHERE id = ?", (cont,)).fetchone()
            if c is None or c["escola_id"] != item["escola_id"]:
                raise ErroNegocio("Container nao encontrado nesta escola", 404)
            if c["estado"] in ("removido", "removido_pendente"):
                raise ErroNegocio("Container removido nao pode receber itens", 409)
            # Impede ciclos (A dentro de B dentro de A)
            atual, passos = c, 0
            while atual is not None and atual["container_id"] is not None and passos < 16:
                if atual["container_id"] == item["id"]:
                    raise ErroNegocio("Hierarquia de containers ciclica", 400)
                atual = conn.execute("SELECT id, container_id FROM item_fisico WHERE id = ?",
                                     (atual["container_id"],)).fetchone()
                passos += 1
            if atual is not None and atual["container_id"] is not None:
                raise ErroNegocio("Profundidade maxima de containers excedida", 400)
    conn.execute("UPDATE item_fisico SET numero_patrimonio = ?, container_id = ?, atualizado_em = ? WHERE id = ?",
                 (pat, cont, agora(), item["id"]))


# --- v4: consumo, kits, dados de extensao ---

def registrar_consumo(conn, tipo_id, quantidade, observacao=None, escola_id=1, admin=None):
    """Baixa por uso pedagogico normal (sem ocorrencia/alerta) de item por quantidade."""
    esc = int(escola_id or 1)
    try:
        qtd = int(quantidade)
    except (TypeError, ValueError):
        raise ErroNegocio("Quantidade invalida", 400)
    if qtd <= 0:
        raise ErroNegocio("Quantidade deve ser maior que zero", 400)
    obs = _str(observacao, 300) or "Consumo pedagogico"
    painel_u = usuario_painel(conn)
    with transacao(conn):
        t = conn.execute("SELECT * FROM item_tipo WHERE id = ? AND escola_id = ?", (tipo_id, esc)).fetchone()
        if t is None:
            raise ErroNegocio("Tipo nao encontrado", 404)
        if not t["controla_quantidade"]:
            raise ErroNegocio("Consumo so se aplica a itens controlados por quantidade", 400)
        conn.execute(
            """INSERT INTO movimentacao_quantidade (uuid, item_tipo_id, tipo, quantidade, usuario_id, data, observacao)
               VALUES (?,?,'consumo',?,?,?,?)""",
            (novo_uuid(), tipo_id, qtd, painel_u["id"], agora(), obs))
        auditar(conn, None, "consumo_registrado", {"tipo_id": tipo_id, "quantidade": qtd, "obs": obs},
                admin_id=(admin["id"] if admin else None), escola_id=esc)
        novo = conn.execute("SELECT qntd_total, qntd_disponivel FROM item_tipo WHERE id = ?", (tipo_id,)).fetchone()
    return {"ok": True, "msg": "Consumo registrado", "qntd_total": novo[0], "qntd_disponivel": novo[1]}


def listar_kit(conn, kit_tipo_id, escola_id=1):
    esc = int(escola_id or 1)
    kit = conn.execute("SELECT * FROM item_tipo WHERE id = ? AND escola_id = ?", (kit_tipo_id, esc)).fetchone()
    if kit is None:
        raise ErroNegocio("Kit nao encontrado", 404)
    comps = linhas(conn.execute(
        """SELECT k.id, k.caixa, k.qtd_padrao, k.componente_tipo_id, t.nome, t.grupo_ge, t.natureza,
                  t.controla_quantidade, t.valor_unitario_centavos
           FROM kit_composicao k JOIN item_tipo t ON t.id = k.componente_tipo_id
           WHERE k.kit_tipo_id = ? ORDER BY k.caixa, t.nome""", (kit_tipo_id,)))
    total = sum((c["valor_unitario_centavos"] or 0) * c["qtd_padrao"] for c in comps)
    return {"ok": True, "kit": linha(kit), "componentes": comps, "valor_estimado_centavos": total}


def salvar_kit_componente(conn, kit_tipo_id, dados, escola_id=1, admin=None):
    esc = int(escola_id or 1)
    try:
        comp_id = int(dados.get("componente_tipo_id"))
        qtd = int(dados.get("qtd_padrao") or 1)
    except (TypeError, ValueError):
        raise ErroNegocio("Componente ou quantidade invalidos", 400)
    if qtd <= 0:
        raise ErroNegocio("Quantidade deve ser maior que zero", 400)
    caixa = _str(dados.get("caixa"), 20) or None
    with transacao(conn):
        kit = conn.execute("SELECT * FROM item_tipo WHERE id = ? AND escola_id = ?", (kit_tipo_id, esc)).fetchone()
        comp = conn.execute("SELECT * FROM item_tipo WHERE id = ? AND escola_id = ?", (comp_id, esc)).fetchone()
        if kit is None or comp is None:
            raise ErroNegocio("Kit ou componente nao encontrado nesta escola", 404)
        if kit["natureza"] != "kit":
            raise ErroNegocio("O tipo informado nao e um kit (natureza = kit)", 400)
        if comp_id == kit_tipo_id:
            raise ErroNegocio("Um kit nao pode conter a si mesmo", 400)
        existente = conn.execute(
            "SELECT id FROM kit_composicao WHERE kit_tipo_id = ? AND componente_tipo_id = ? AND caixa IS ?",
            (kit_tipo_id, comp_id, caixa)).fetchone()
        if existente:
            conn.execute("UPDATE kit_composicao SET qtd_padrao = ? WHERE id = ?", (qtd, existente[0]))
        else:
            conn.execute("INSERT INTO kit_composicao (kit_tipo_id, componente_tipo_id, caixa, qtd_padrao) VALUES (?,?,?,?)",
                         (kit_tipo_id, comp_id, caixa, qtd))
        auditar(conn, None, "kit_componente_salvo",
                {"kit_tipo_id": kit_tipo_id, "componente_tipo_id": comp_id, "caixa": caixa, "qtd": qtd},
                admin_id=(admin["id"] if admin else None), escola_id=esc)
    return {"ok": True, "msg": "Componente salvo no kit"}


def remover_kit_componente(conn, kit_tipo_id, comp_linha_id, escola_id=1, admin=None):
    esc = int(escola_id or 1)
    with transacao(conn):
        r = conn.execute(
            """DELETE FROM kit_composicao WHERE id = ? AND kit_tipo_id = ?
               AND kit_tipo_id IN (SELECT id FROM item_tipo WHERE escola_id = ?)""",
            (comp_linha_id, kit_tipo_id, esc))
        if r.rowcount == 0:
            raise ErroNegocio("Componente nao encontrado", 404)
        auditar(conn, None, "kit_componente_removido", {"kit_tipo_id": kit_tipo_id, "linha": comp_linha_id},
                admin_id=(admin["id"] if admin else None), escola_id=esc)
    return {"ok": True, "msg": "Componente removido do kit"}


def atualizar_dados_aula(conn, aula_id, dados, escola_id=1, admin=None):
    """Complementa a aula com dados de extensao (tipo de atividade, n. de estudantes, grupo GE)."""
    esc = int(escola_id or 1)
    with transacao(conn):
        a = conn.execute("SELECT * FROM experiencia WHERE id = ? AND escola_id = ?", (aula_id, esc)).fetchone()
        if a is None:
            raise ErroNegocio("Aula nao encontrada", 404)
        tipo_at = a["tipo_atividade"]
        if "tipo_atividade" in dados:
            tipo_at = _str(dados.get("tipo_atividade"), 30).lower() or "aula_regular"
            if tipo_at not in _TIPOS_ATIVIDADE:
                raise ErroNegocio("Tipo de atividade invalido", 400)
        qtd = a["qtd_estudantes"]
        if "qtd_estudantes" in dados:
            raw = dados.get("qtd_estudantes")
            if raw in (None, ""):
                qtd = None
            else:
                try:
                    qtd = int(raw)
                except (TypeError, ValueError):
                    raise ErroNegocio("Quantidade de estudantes invalida", 400)
                if qtd < 0 or qtd > 10000:
                    raise ErroNegocio("Quantidade de estudantes invalida", 400)
        grupo = _grupo_ge(dados.get("grupo_ge")) if "grupo_ge" in dados else a["grupo_ge"]
        conn.execute("UPDATE experiencia SET tipo_atividade = ?, qtd_estudantes = ?, grupo_ge = ? WHERE id = ?",
                     (tipo_at, qtd, grupo, aula_id))
        auditar(conn, None, "aula_dados_extensao",
                {"aula_id": aula_id, "tipo_atividade": tipo_at, "qtd_estudantes": qtd, "grupo_ge": grupo},
                admin_id=(admin["id"] if admin else None), escola_id=esc)
    return {"ok": True, "msg": "Dados da aula atualizados"}


def relatorio_publico(conn, escola_id=None):
    """Resumo de publico atingido; escola_id None = rede inteira (superadmin)."""
    sql = "SELECT * FROM v_publico_atingido"
    args = []
    if escola_id is not None:
        sql += " WHERE escola_id = ?"
        args.append(int(escola_id))
    sql += " ORDER BY mes DESC, escola, tipo_atividade"
    rows = linhas(conn.execute(sql, args))
    return {"ok": True, "linhas": rows,
            "total_atividades": sum(r["qtd_atividades"] for r in rows),
            "total_estudantes": sum(r["qtd_estudantes"] for r in rows)}


def atualizar_item(conn, item_id, dados, escola_id=None, admin=None):
    with transacao(conn):
        sql = "SELECT * FROM item_fisico WHERE id = ?"
        args = [item_id]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        item = conn.execute(sql, args).fetchone()
        if item is None:
            raise ErroNegocio("Item nao encontrado", 404)

        # Preserva rotulo e observacao quando a chave nao e enviada (BE-13)
        if "rotulo" in dados:
            rotulo = _str(dados.get("rotulo"), 120)
            if not rotulo:
                raise ErroNegocio("Rotulo obrigatorio", 400)
        else:
            rotulo = item["rotulo"]

        if "tag_nfc" in dados:
            tag = _validar_codigo(dados.get("tag_nfc"), "nfc") if _str(dados.get("tag_nfc")) else None
        else:
            tag = item["tag_nfc"]

        if "qr_code" in dados:
            qr = _validar_codigo(dados.get("qr_code"), "qr") if _str(dados.get("qr_code")) else None
        else:
            qr = item["qr_code"]

        if "observacao" in dados:
            obs = _str(dados.get("observacao"), 500) or None
        else:
            obs = item["observacao"]

        if not tag and not qr:
            raise ErroNegocio("Informe uma tag NFC ou um QR Code", 400)

        for c in (tag, qr):
            if c:
                n = normalizar_uid(c)
                r_f = conn.execute(
                    "SELECT id FROM item_fisico WHERE id <> ? AND (tag_nfc = ? COLLATE NOCASE OR tag_nfc = ? COLLATE NOCASE OR qr_code = ? COLLATE NOCASE OR qr_code = ? COLLATE NOCASE) LIMIT 1",
                    (item_id, c, n, c, n)).fetchone()
                r_t = conn.execute(
                    "SELECT id FROM item_tipo WHERE escola_id = ? AND (codigo = ? COLLATE NOCASE OR codigo = ? COLLATE NOCASE) LIMIT 1",
                    (item["escola_id"], c, n)).fetchone()
                r_u = conn.execute(
                    "SELECT id FROM usuario WHERE tag_nfc = ? COLLATE NOCASE OR tag_nfc = ? COLLATE NOCASE LIMIT 1",
                    (c, n)).fetchone()
                if r_f or r_t or r_u:
                    raise ErroNegocio("Codigo %s ja usado por outro cadastro" % c, 409)
        conn.execute(
            "UPDATE item_fisico SET rotulo = ?, tag_nfc = ?, qr_code = ?, observacao = ?, atualizado_em = ? WHERE id = ?",
            (rotulo, tag, qr, obs, agora(), item_id))
        if "numero_patrimonio" in dados or "container_id" in dados:
            _gravar_patrimonio_container(conn, item, dados)
        auditar(conn, None, "item_atualizado", {"item_id": item_id, "rotulo": rotulo},
                admin_id=(admin["id"] if admin else None), escola_id=item["escola_id"])
    return {"ok": True, "msg": "Item atualizado"}


def remover_item(conn, item_id, escola_id=None, admin=None):
    with transacao(conn):
        sql = "SELECT * FROM item_fisico WHERE id = ?"
        args = [item_id]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        item = conn.execute(sql, args).fetchone()
        if item is None:
            raise ErroNegocio("Item nao encontrado", 404)
        # Rejeita 2a remocao (BE-03)
        if item["estado"] in ("removido", "removido_pendente"):
            raise ErroNegocio("Item ja esta removido ou marcado para remocao", 409)
        ctx = ctx_painel(conn, escola_id=item["escola_id"], admin=admin)
        novo = "removido_pendente" if item["estado"] == "emprestado" else "removido"
        conn.execute("UPDATE item_fisico SET estado = ?, atualizado_em = ? WHERE id = ?", (novo, agora(), item_id))
        _inserir_registro(conn, ctx, "remocao", item_fisico_id=item_id, leitor="manual",
                          observacao="Removido pelo painel" + (" (aguardando devolucao)" if novo != "removido" else ""))
        auditar(conn, None, "item_removido", {"item_id": item_id, "estado": novo}, ctx=ctx)
    return {"ok": True, "msg": "Item removido" if novo == "removido" else "Item sera removido apos a devolucao"}


def devolver_pelo_painel(conn, item_id, escola_id=None, admin=None):
    with transacao(conn):
        sql = "SELECT * FROM item_fisico WHERE id = ?"
        args = [item_id]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        item = conn.execute(sql, args).fetchone()
        if item is None:
            raise ErroNegocio("Item nao encontrado", 404)
        emp = _emprestimo_do_item(conn, item_id)
        if emp is None:
            raise ErroNegocio("Item nao esta emprestado", 409)
        ctx = ctx_painel(conn, escola_id=item["escola_id"], admin=admin)
        _inserir_registro(conn, ctx, "devolucao", item_fisico_id=item_id, modalidade=emp["modalidade"],
                          experiencia_id=emp["experiencia_id"], turma_beneficiario=emp["turma_beneficiario"],
                          leitor="manual", observacao="Devolucao pelo painel")
        conn.execute("DELETE FROM emprestimo_aberto WHERE item_fisico_id = ?", (item_id,))
        auditar(conn, None, "devolucao_painel", {"item_id": item_id}, ctx=ctx)
    return {"ok": True, "msg": "Devolucao registrada"}


# --- emprestimos, aulas, ocorrencias, historico ---

def listar_emprestimos(conn, escola_id=1):
    return linhas(conn.execute(
        "SELECT * FROM v_emprestimos_abertos WHERE escola_id = ? ORDER BY atrasado DESC, data_emprestimo",
        (int(escola_id or 1),)))


def listar_aulas(conn, limit=50, offset=0, escola_id=1):
    """Lista aulas sem duplicar linhas quando houver multiplos feedbacks (BE-14)."""
    esc = int(escola_id or 1)
    limit = max(1, min(int(limit or 50), 200))
    offset = max(0, int(offset or 0))
    total = conn.execute("SELECT COUNT(*) FROM experiencia WHERE escola_id = ?", (esc,)).fetchone()[0]
    rows = conn.execute(
        """SELECT e.*, u.nome AS docente,
                  (SELECT o.rotulo FROM feedback f JOIN pesquisa_opcao o ON o.id = f.opcao_id
                   WHERE f.experiencia_id = e.id ORDER BY f.id DESC LIMIT 1) AS feedback,
                  (SELECT o.valor FROM feedback f JOIN pesquisa_opcao o ON o.id = f.opcao_id
                   WHERE f.experiencia_id = e.id ORDER BY f.id DESC LIMIT 1) AS feedback_valor,
                  (SELECT f.comentario FROM feedback f
                   WHERE f.experiencia_id = e.id ORDER BY f.id DESC LIMIT 1) AS comentario
           FROM experiencia e JOIN usuario u ON u.id = e.docente_gerador_id
           WHERE e.escola_id = ?
           ORDER BY e.id DESC LIMIT ? OFFSET ?""",
        (esc, limit, offset)).fetchall()
    return {"aulas": linhas(rows), "total": total, "limit": limit, "offset": offset}


def cancelar_aula(conn, aula_id, escola_id=None, admin=None):
    with transacao(conn):
        sql = "SELECT * FROM experiencia WHERE id = ? AND status = 'aberta'"
        args = [aula_id]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        exp = conn.execute(sql, args).fetchone()
        if exp is None:
            raise ErroNegocio("Aula nao encontrada ou ja encerrada", 404)
        abertos = conn.execute("SELECT COUNT(*) FROM emprestimo_aberto WHERE experiencia_id = ?", (aula_id,)).fetchone()[0]
        if abertos > 0:
            raise ErroNegocio("Aula possui %d emprestimo(s) em aberto; devolva antes de cancelar" % abertos, 409)
        conn.execute("UPDATE experiencia SET status = 'cancelada', data_fim = ? WHERE id = ?", (agora(), aula_id))
        conn.execute(
            """UPDATE autorizacao_sessao SET revogada = 1
               WHERE revogada = 0 AND (experiencia_id = ? OR (experiencia_id IS NULL AND autorizador_id = ? AND escola_id = ?))""",
            (aula_id, exp["docente_gerador_id"], exp["escola_id"]))
        auditar(conn, None, "aula_cancelada_painel", {"experiencia_id": aula_id},
                admin_id=(admin["id"] if admin else None), escola_id=exp["escola_id"])
    return {"ok": True, "msg": "Aula cancelada"}


def listar_ocorrencias(conn, somente_abertas=False, escola_id=1, limit=100, offset=0):
    esc = int(escola_id or 1)
    limit = max(1, min(int(limit or 100), 500))
    offset = max(0, int(offset or 0))
    base = """FROM ocorrencia o
              LEFT JOIN item_fisico f ON f.id = o.item_fisico_id
              LEFT JOIN item_tipo t ON t.id = o.item_tipo_id
              JOIN usuario u ON u.id = o.registrado_por
              WHERE COALESCE(f.escola_id, t.escola_id, 1) = ?"""
    args = [esc]
    if somente_abertas:
        base += " AND o.status_resolucao <> 'resolvida'"
    total = conn.execute("SELECT COUNT(*) " + base, args).fetchone()[0]
    rows = conn.execute(
        """SELECT o.*, COALESCE(f.rotulo, t.nome) AS item, f.estado AS item_estado,
                  u.nome AS registrado_por_nome """
        + base + " ORDER BY (o.status_resolucao = 'resolvida'), o.id DESC LIMIT ? OFFSET ?",
        args + [limit, offset]).fetchall()
    return {"ocorrencias": linhas(rows), "total": total, "limit": limit, "offset": offset}


def resolver_ocorrencia(conn, ocorrencia_id, acao, texto=None, escola_id=None, admin=None):
    """acao: 'retornar' (item volta ao estoque) ou 'baixa' (item descartado)."""
    acao = _str(acao).lower()
    if acao not in ("retornar", "baixa"):
        raise ErroNegocio("Acao deve ser 'retornar' ou 'baixa'", 400)
    texto_limpo = _str(texto, 500) or None
    painel = usuario_painel(conn)

    # Transacao antes do SELECT (elimina TOCTOU - BE-06)
    with transacao(conn):
        o = conn.execute(
            """SELECT o.*, COALESCE(f.escola_id, t.escola_id, 1) AS esc_id
               FROM ocorrencia o
               LEFT JOIN item_fisico f ON f.id = o.item_fisico_id
               LEFT JOIN item_tipo t ON t.id = o.item_tipo_id
               WHERE o.id = ?""", (ocorrencia_id,)).fetchone()
        if o is None or (escola_id is not None and int(o["esc_id"]) != int(escola_id)):
            raise ErroNegocio("Ocorrencia nao encontrada", 404)
        if o["status_resolucao"] == "resolvida":
            raise ErroNegocio("Ocorrencia ja resolvida", 409)
        pendente = o["quantidade"] - o["quantidade_resolvida"]
        if o["item_fisico_id"]:
            item = conn.execute("SELECT * FROM item_fisico WHERE id = ?", (o["item_fisico_id"],)).fetchone()
            if item["estado"] in ("manutencao", "perdido"):
                if acao == "retornar":
                    # So retorna para 'disponivel' se nao houver outra ocorrencia aberta no mesmo item (BE-09)
                    outras = conn.execute(
                        """SELECT COUNT(*) FROM ocorrencia
                           WHERE item_fisico_id = ? AND id <> ? AND status_resolucao <> 'resolvida'""",
                        (item["id"], ocorrencia_id)).fetchone()[0]
                    if outras == 0:
                        conn.execute("UPDATE item_fisico SET estado = 'disponivel', atualizado_em = ? WHERE id = ?",
                                     (agora(), item["id"]))
                else:
                    conn.execute("UPDATE item_fisico SET estado = 'removido', atualizado_em = ? WHERE id = ?",
                                 (agora(), item["id"]))
        elif o["tipo"] in ("danificado", "perdido", "furto"):
            if acao == "retornar":
                conn.execute(
                    "UPDATE item_tipo SET qntd_disponivel = MIN(qntd_total, qntd_disponivel + ?), atualizado_em = ? WHERE id = ?",
                    (pendente, agora(), o["item_tipo_id"]))
            else:
                conn.execute(
                    "UPDATE item_tipo SET qntd_total = MAX(qntd_disponivel, qntd_total - ?), atualizado_em = ? WHERE id = ?",
                    (pendente, agora(), o["item_tipo_id"]))
        res_txt = texto_limpo or ("Retornou ao estoque" if acao == "retornar" else "Baixa / descarte")
        conn.execute(
            """UPDATE ocorrencia SET status_resolucao = 'resolvida', quantidade_resolvida = quantidade,
                   resolvida_em = ?, resolvida_por = ?, resolucao = ? WHERE id = ?""",
            (agora(), painel["id"], res_txt, ocorrencia_id))
        auditar(conn, None, "ocorrencia_resolvida",
                {"ocorrencia_id": ocorrencia_id, "acao": acao, "resolucao": res_txt},
                admin_id=(admin["id"] if admin else None), escola_id=o["esc_id"])
    return {"ok": True, "msg": "Ocorrencia resolvida"}


def listar_historico(conn, limit=100, offset=0, tipo=None, busca=None, escola_id=1):
    esc = int(escola_id or 1)
    limit = max(1, min(int(limit or 100), 2000))
    offset = max(0, int(offset or 0))
    base = "FROM v_historico WHERE escola_id = ?"
    args = [esc]
    if tipo:
        base += " AND tipo = ?"
        args.append(_str(tipo))
    busca_txt = _str(busca)
    if busca_txt:
        base += " AND (item LIKE ? OR operador LIKE ? OR observacao LIKE ? OR turma_beneficiario LIKE ?)"
        args += ["%" + busca_txt + "%"] * 4
    total = conn.execute("SELECT COUNT(*) " + base, args).fetchone()[0]
    rows = conn.execute(
        "SELECT * " + base + " ORDER BY data DESC, registro_id DESC LIMIT ? OFFSET ?",
        args + [limit, offset]).fetchall()
    return {"historico": linhas(rows), "total": total, "limit": limit, "offset": offset}


def listar_conferencias(conn, escola_id=1):
    return linhas(conn.execute(
        """SELECT s.*, u.nome AS usuario_nome,
                  (SELECT COUNT(*) FROM registro r WHERE r.inventario_sessao_id = s.id AND r.tipo = 'inventario_faltante') AS faltantes
           FROM inventario_sessao s JOIN usuario u ON u.id = s.usuario_id
           WHERE s.escola_id = ?
           ORDER BY s.id DESC LIMIT 50""", (int(escola_id or 1),)))


def faltantes_conferencia(conn, sessao_id, escola_id=None):
    if escola_id is not None:
        ok = conn.execute("SELECT 1 FROM inventario_sessao WHERE id = ? AND escola_id = ?",
                          (sessao_id, int(escola_id))).fetchone()
        if ok is None:
            raise ErroNegocio("Conferencia nao encontrada", 404)
    return linhas(conn.execute(
        """SELECT f.id, f.rotulo, t.nome AS tipo_nome, f.estado, f.tag_nfc, f.qr_code
           FROM registro r JOIN item_fisico f ON f.id = r.item_fisico_id JOIN item_tipo t ON t.id = f.item_tipo_id
           WHERE r.inventario_sessao_id = ? AND r.tipo = 'inventario_faltante' ORDER BY t.nome, f.rotulo""",
        (sessao_id,)))


def listar_auditoria(conn, somente_alertas=False, limit=100, offset=0, escola_id=1):
    esc = int(escola_id or 1)
    limit = max(1, min(int(limit or 100), 500))
    offset = max(0, int(offset or 0))
    base = """FROM auditoria a
              LEFT JOIN usuario u ON u.id = a.usuario_id
              LEFT JOIN admin_conta adm ON adm.id = a.admin_id
              WHERE a.escola_id = ?"""
    args = [esc]
    if somente_alertas:
        base += " AND a.alerta_central = 1"
    total = conn.execute("SELECT COUNT(*) " + base, args).fetchone()[0]
    rows = conn.execute(
        """SELECT a.*, u.nome AS usuario_nome, adm.usuario AS admin_usuario,
                  (SELECT ar.reconhecido_em FROM auditoria_reconhecimento ar
                   WHERE ar.auditoria_id = a.id ORDER BY ar.id DESC LIMIT 1) AS reconhecido_em,
                  (SELECT ac.usuario FROM auditoria_reconhecimento ar
                   LEFT JOIN admin_conta ac ON ac.id = ar.admin_id
                   WHERE ar.auditoria_id = a.id ORDER BY ar.id DESC LIMIT 1) AS reconhecido_por,
                  (SELECT ar.justificativa FROM auditoria_reconhecimento ar
                   WHERE ar.auditoria_id = a.id ORDER BY ar.id DESC LIMIT 1) AS justificativa """
        + base + " ORDER BY a.id DESC LIMIT ? OFFSET ?",
        args + [limit, offset]).fetchall()
    return {"auditoria": linhas(rows), "total": total, "limit": limit, "offset": offset}


def reconhecer_alerta(conn, auditoria_id, admin=None, justificativa=None, escola_id=None):
    """Registra reconhecimento append-only em auditoria_reconhecimento (SEC-13)."""
    just = _str(justificativa, 500) or None
    with transacao(conn):
        sql = "SELECT * FROM auditoria WHERE id = ?"
        args = [auditoria_id]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        a = conn.execute(sql, args).fetchone()
        if a is None:
            raise ErroNegocio("Registro de auditoria nao encontrado", 404)
        conn.execute(
            """INSERT INTO auditoria_reconhecimento (auditoria_id, admin_id, reconhecido_em, justificativa)
               VALUES (?,?,?,?)""",
            (auditoria_id, admin["id"] if admin else None, agora(), just))
        conn.execute("UPDATE auditoria SET alerta_central = 0 WHERE id = ?", (auditoria_id,))
    return {"ok": True, "msg": "Alerta reconhecido"}


# --- quarentena de sync ---

def listar_quarentena(conn, somente_abertas=True, escola_id=1, limit=100, offset=0):
    esc = int(escola_id or 1)
    limit = max(1, min(int(limit or 100), 500))
    offset = max(0, int(offset or 0))
    base = """FROM sync_quarentena q
              LEFT JOIN admin_conta a ON a.id = q.resolvida_por
              WHERE q.escola_id = ?"""
    args = [esc]
    if somente_abertas:
        base += " AND q.resolvida = 0"
    total = conn.execute("SELECT COUNT(*) " + base, args).fetchone()[0]
    rows = conn.execute(
        "SELECT q.*, a.usuario AS resolvida_por_usuario " + base + " ORDER BY q.resolvida ASC, q.id DESC LIMIT ? OFFSET ?",
        args + [limit, offset]).fetchall()
    return {"quarentena": linhas(rows), "total": total, "limit": limit, "offset": offset}


def resolver_quarentena(conn, quarentena_id, admin=None, resolucao=None, escola_id=None):
    res_txt = _str(resolucao, 500) or "Revisado e resolvido pelo administrador"
    with transacao(conn):
        sql = "SELECT * FROM sync_quarentena WHERE id = ?"
        args = [quarentena_id]
        if escola_id is not None:
            sql += " AND escola_id = ?"
            args.append(int(escola_id))
        q = conn.execute(sql, args).fetchone()
        if q is None:
            raise ErroNegocio("Item de quarentena nao encontrado", 404)
        if q["resolvida"]:
            raise ErroNegocio("Item de quarentena ja resolvido", 409)
        conn.execute(
            "UPDATE sync_quarentena SET resolvida = 1, resolvida_em = ?, resolvida_por = ?, resolucao = ? WHERE id = ?",
            (agora(), admin["id"] if admin else None, res_txt, quarentena_id))
        auditar(conn, None, "quarentena_resolvida",
                {"quarentena_id": quarentena_id, "uuid": q["uuid"], "resolucao": res_txt},
                admin_id=(admin["id"] if admin else None), escola_id=q["escola_id"])
    return {"ok": True, "msg": "Item de quarentena resolvido"}


# --- config ---

CONFIG_INT_EDITAVEL = ("ttl_sessao_minutos", "ttl_autorizacao_horas", "prazo_casa_dias")
CONFIG_BOOL_EDITAVEL = ("devolucao_expressa", "feedback_obrigatorio", "bloquear_casa_atrasado")


def obter_config(conn):
    return {r["chave"]: r["valor"] for r in conn.execute("SELECT chave, valor FROM config ORDER BY chave")}


def salvar_config(conn, dados, admin=None, escola_id=1):
    alterados = {}
    with transacao(conn):
        for chave in CONFIG_INT_EDITAVEL:
            if chave in dados:
                try:
                    v = int(dados[chave])
                except (TypeError, ValueError):
                    raise ErroNegocio("Valor invalido para %s" % chave, 400)
                if v <= 0 or v > 3650:
                    raise ErroNegocio("%s deve estar entre 1 e 3650" % chave, 400)
                conn.execute(
                    "INSERT INTO config (chave, valor, atualizado_em) VALUES (?,?,?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor, atualizado_em=excluded.atualizado_em",
                    (chave, str(v), agora()))
                alterados[chave] = v
        for chave in CONFIG_BOOL_EDITAVEL:
            if chave in dados:
                v = "1" if _bool(dados[chave], False) else "0"
                conn.execute(
                    "INSERT INTO config (chave, valor, atualizado_em) VALUES (?,?,?) "
                    "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor, atualizado_em=excluded.atualizado_em",
                    (chave, v, agora()))
                alterados[chave] = v
        if alterados:
            auditar(conn, None, "config_salva", alterados,
                    admin_id=(admin["id"] if admin else None), escola_id=escola_id)
    return {"ok": True, "msg": "Configuracao salva"}


# --- exportacao CSV segura (anti-formula injection) e limpeza LGPD ---

def _csv_safe(v):
    if v is None:
        return ""
    s = str(v)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def exportar_csv(conn, entidade, escola_id=1):
    """Exporta entidade em CSV UTF-8 com BOM e protecao contra formula injection."""
    esc = int(escola_id or 1)
    ent = _str(entidade).lower()
    if ent == "itens":
        cab = ["ID", "Rotulo", "Tipo", "Tag NFC", "QR Code", "Estado", "Permite Casa", "Responsavel", "Modalidade", "Observacao"]
        rows = conn.execute(
            """SELECT f.id, f.rotulo, t.nome, f.tag_nfc, f.qr_code, f.estado, t.permite_casa,
                      u.nome, e.modalidade, f.observacao
               FROM item_fisico f JOIN item_tipo t ON t.id = f.item_tipo_id
               LEFT JOIN emprestimo_aberto e ON e.item_fisico_id = f.id
               LEFT JOIN usuario u ON u.id = e.usuario_id
               WHERE f.escola_id = ? ORDER BY t.nome, f.rotulo""", (esc,)).fetchall()
    elif ent == "emprestimos":
        cab = ["ID", "Item", "Tipo", "Modalidade", "Responsavel", "Autorizador", "Turma/Equipe", "Aula", "Desde", "Prazo", "Atrasado"]
        rows = conn.execute(
            """SELECT id, rotulo, tipo_nome, modalidade, responsavel, autorizador, turma_beneficiario,
                      experiencia, data_emprestimo, prazo_devolucao, atrasado
               FROM v_emprestimos_abertos WHERE escola_id = ? ORDER BY atrasado DESC, data_emprestimo""", (esc,)).fetchall()
    elif ent == "historico":
        cab = ["ID", "Data Evento", "Recebido Em", "Tipo", "Item", "Qtd", "Modalidade", "Turma/Equipe", "Operador", "Autorizador", "Leitor", "Observacao"]
        rows = conn.execute(
            """SELECT registro_id, data, recebido_em, tipo, item, quantidade, modalidade, turma_beneficiario,
                      operador, autorizador, leitor, observacao
               FROM v_historico WHERE escola_id = ? ORDER BY data DESC, registro_id DESC LIMIT 5000""", (esc,)).fetchall()
    elif ent == "ocorrencias":
        cab = ["ID", "Data", "Item", "Tipo", "Qtd", "Resolvida", "Status", "Registrado Por", "Descricao", "Resolucao"]
        rows = conn.execute(
            """SELECT o.id, o.data, COALESCE(f.rotulo, t.nome), o.tipo, o.quantidade, o.quantidade_resolvida,
                      o.status_resolucao, u.nome, o.descricao, o.resolucao
               FROM ocorrencia o
               LEFT JOIN item_fisico f ON f.id = o.item_fisico_id
               LEFT JOIN item_tipo t ON t.id = o.item_tipo_id
               JOIN usuario u ON u.id = o.registrado_por
               WHERE COALESCE(f.escola_id, t.escola_id, 1) = ? ORDER BY o.id DESC LIMIT 5000""", (esc,)).fetchall()
    elif ent == "aulas":
        cab = ["ID", "Aula", "Docente", "Inicio", "Fim", "Status", "Decisao", "Abertos", "Feedback", "Comentario"]
        rows = [
            (a["id"], a["nome"], a["docente"], a["data_inicio"], a["data_fim"], a["status"],
             a["decisao_encerramento"], a["qntd_itens_abertos"], a["feedback"], a["comentario"])
            for a in listar_aulas(conn, limit=200, offset=0, escola_id=esc)["aulas"]
        ]
    else:
        raise ErroNegocio("Entidade de exportacao invalida", 400)

    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(cab)
    for r in rows:
        w.writerow([_csv_safe(v) for v in r])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def limpar_dados_antigos(conn):
    """Expurga leituras (>7 dias) e sessoes expiradas (>30 dias) para LGPD e saude do banco."""
    lim_leitura = _fmt(datetime.now() - timedelta(days=7))
    lim_sessao = _fmt(datetime.now() - timedelta(days=30))
    with transacao(conn):
        r1 = conn.execute("DELETE FROM leitura WHERE data < ?", (lim_leitura,)).rowcount
        r2 = conn.execute("DELETE FROM sessao WHERE expira_em < ?", (lim_sessao,)).rowcount
        r3 = conn.execute("DELETE FROM admin_sessao WHERE expira_absoluta_em < ?", (lim_sessao,)).rowcount
    return {"leituras_removidas": r1, "sessoes_removidas": r2, "admin_sessoes_removidas": r3}


def mensagem_integridade(exc):
    """Converte erros do SQLite (RAISE/CHECK/UNIQUE) em mensagem amigavel."""
    txt = str(exc)
    if txt.startswith("UNIQUE constraint failed"):
        return "Registro duplicado (%s)" % txt.split(":", 1)[-1].strip()
    if txt.startswith("CHECK constraint failed"):
        return "Valor invalido (%s)" % txt.split(":", 1)[-1].strip()
    if txt.startswith("FOREIGN KEY constraint failed"):
        return "Referencia invalida"
    return txt


# ---------------------------------------------------------------------------
# Sincronizacao offline-first (CYD -> Servidor central)
# ---------------------------------------------------------------------------

def sync_snapshot(conn, escola_id=1):
    """Retorna catalogo compacto da escola para cache local na LittleFS da CYD + ETag deterministico."""
    esc = int(escola_id or 1)
    now_s = agora()
    escola = conn.execute("SELECT id, nome FROM escola WHERE id = ?", (esc,)).fetchone()
    escola_nome = escola["nome"] if escola else "Laboratorio Maker"

    atrasados_ids = {
        r[0] for r in conn.execute(
            "SELECT DISTINCT usuario_id FROM v_emprestimos_abertos WHERE escola_id = ? AND atrasado = 1",
            (esc,)).fetchall()
    }
    usuarios = [
        {"id": r["id"], "nome": r["nome"], "tipo": r["tipo"], "tag": r["tag_nfc"],
         "tem_atraso": 1 if r["id"] in atrasados_ids else 0}
        for r in conn.execute(
            "SELECT id, nome, tipo, tag_nfc FROM usuario WHERE ativo = 1 AND (escola_id = ? OR rede = 1) AND tag_nfc <> ? COLLATE NOCASE ORDER BY id",
            (esc, TAG_PAINEL))
    ]
    tipos = []
    for r in conn.execute("SELECT * FROM item_tipo WHERE ativo = 1 AND escola_id = ? ORDER BY nome", (esc,)):
        d = {"id": r["id"], "nome": r["nome"], "qtd": r["controla_quantidade"], "casa": r["permite_casa"]}
        if r["controla_quantidade"]:
            d["cod"] = r["codigo"] or ""
            d["tot"] = r["qntd_total"]
            d["disp"] = r["qntd_disponivel"]
        tipos.append(d)

    itens = [
        {"id": r["id"], "tipo_id": r["item_tipo_id"], "rotulo": r["rotulo"],
         "nfc": r["tag_nfc"] or "", "qr": r["qr_code"] or "",
         "estado": r["estado"], "resp": r["responsavel"] or "",
         "mod": r["modalidade"] or "", "exp_id": r["experiencia_id"] or 0}
        for r in conn.execute(
            """SELECT f.id, f.item_tipo_id, f.rotulo, f.tag_nfc, f.qr_code, f.estado,
                      u.nome AS responsavel, e.modalidade, e.experiencia_id
               FROM item_fisico f
               LEFT JOIN emprestimo_aberto e ON e.item_fisico_id = f.id
               LEFT JOIN usuario u ON u.id = e.usuario_id
               WHERE f.escola_id = ? AND f.estado <> 'removido'
               ORDER BY f.id""", (esc,))
    ]
    aulas = [
        {"id": r["id"], "docente_id": r["docente_gerador_id"], "nome": r["nome"],
         "itens_abertos": r["qntd_itens_abertos"]}
        for r in conn.execute(
            "SELECT id, docente_gerador_id, nome, qntd_itens_abertos FROM experiencia WHERE escola_id = ? AND status = 'aberta' ORDER BY id DESC",
            (esc,))
    ]
    autorizacoes = [
        {"monitor_id": r["monitor_id"], "autorizador_id": r["autorizador_id"],
         "autorizador": r["autorizador_nome"], "exp_id": r["experiencia_id"] or 0,
         "expira_em": r["expira_em"] or ""}
        for r in conn.execute(
            """SELECT a.monitor_id, a.autorizador_id, a.experiencia_id, a.expira_em, u.nome AS autorizador_nome
               FROM autorizacao_sessao a
               JOIN usuario u ON u.id = a.autorizador_id
               JOIN usuario m ON m.id = a.monitor_id
               WHERE a.escola_id = ? AND a.revogada = 0 AND a.sem_autorizacao = 0
                 AND (a.expira_em IS NULL OR a.expira_em > ?)
               ORDER BY a.id ASC""", (esc, now_s))
    ]
    conf = status_conferencia(conn, esc, incluir_lidos_ids=True)
    conferencia = {
        "aberta": conf["aberta"],
        "sessao_id": conf.get("sessao_id", 0),
        "lidos": conf.get("lidos_ids", []),
    }
    config_snap = {
        "devolucao_expressa": 1 if cfg(conn, "devolucao_expressa", "1") == "1" else 0,
        "feedback_obrigatorio": 1 if cfg(conn, "feedback_obrigatorio", "0") == "1" else 0,
        "bloquear_casa_atrasado": 1 if cfg(conn, "bloquear_casa_atrasado", "1") == "1" else 0,
    }
    ttl_sessao_min = cfg_int(conn, "ttl_sessao_minutos", 5)
    ttl_aut_h = cfg_int(conn, "ttl_autorizacao_horas", 2)
    prazo_casa_dias = cfg_int(conn, "prazo_casa_dias", 7)

    # ETag deterministico baseado APENAS no estado (exclui hora/epoch/tz_offset_s - FW-11)
    estado_para_etag = {
        "escola_id": esc,
        "escola_nome": escola_nome,
        "config": config_snap,
        "ttl_sessao_min": ttl_sessao_min,
        "ttl_aut_h": ttl_aut_h,
        "prazo_casa_dias": prazo_casa_dias,
        "usuarios": usuarios,
        "tipos": tipos,
        "itens": itens,
        "aulas": aulas,
        "autorizacoes": autorizacoes,
        "conferencia": conferencia,
    }
    etag = hashlib.sha256(
        json.dumps(estado_para_etag, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:24]

    return {
        "ok": True,
        "etag": etag,
        "escola_id": esc,
        "escola_nome": escola_nome,
        "hora": now_s,
        "epoch": int(time.time()),
        "tz_offset_s": _tz_offset_s(),
        "ttl_sessao_min": ttl_sessao_min,
        "ttl_aut_h": ttl_aut_h,
        "prazo_casa_dias": prazo_casa_dias,
        "config": config_snap,
        "usuarios": usuarios,
        "tipos": tipos,
        "itens": itens,
        "aulas": aulas,
        "autorizacoes": autorizacoes,
        "conferencia": conferencia,
    }


def _executar_evento_offline(conn, ctx, op, p):
    if op == "devolucao_expressa":
        return devolucao_expressa(conn, ctx, p.get("codigo"), p.get("origem", "qr"))
    if op == "aula_iniciar":
        return iniciar_aula(conn, ctx)
    if op == "aula_autorizar":
        return autorizar_monitor(conn, ctx, p.get("tag"))
    if op == "aula_encerrar":
        return encerrar_aula(conn, ctx, p.get("decisao"), p.get("feedback"), p.get("comentario"))
    if op == "cadastrar":
        return cadastrar_item(conn, ctx, codigo=p.get("codigo"), origem=p.get("origem", "nfc"),
                              tipo_id=p.get("tipo_id"), rotulo=p.get("rotulo"))
    if op == "movimentar":
        return movimentar(conn, ctx, p.get("codigo"), p.get("origem", "nfc"),
                          p.get("modalidade", "bancada"), p.get("operacao", "auto"),
                          p.get("quantidade"), p.get("turma_beneficiario"))
    if op == "ocorrencia":
        return registrar_ocorrencia(conn, ctx, p.get("codigo"), p.get("origem", "nfc"),
                                    p.get("tipo", "outro"), p.get("quantidade", 1), p.get("descricao"))
    if op == "conferencia_iniciar":
        return iniciar_conferencia(conn, ctx)
    if op == "conferencia_ler":
        return ler_conferencia(conn, ctx, p.get("codigo"), p.get("origem", "nfc"))
    if op == "conferencia_encerrar":
        return encerrar_conferencia(conn, ctx)
    raise ErroNegocio("Operacao offline desconhecida: %s" % op, 400)


def _chave_ordenacao_sync(par):
    idx, ev = par
    if not isinstance(ev, dict):
        return (2, 0, "", idx)
    seq = ev.get("seq")
    if isinstance(seq, int) and not isinstance(seq, bool):
        # Quando o dispositivo envia seq monotonico, preserva ordem causal da fila
        return (0, seq, "", idx)
    data_ev = _validar_data_evento(ev.get("data"))
    rel_ok = 1 if (ev.get("relogio_confiavel", 1) in (1, True, "1") and data_ev is not None) else 0
    if rel_ok:
        return (0, 0, data_ev, idx)
    return (1, idx, "", idx)


def _ordenar_lote_sync(eventos):
    """Se todos os eventos trazem seq monotonico do dispositivo, preserva ordem causal (seq);
    caso contrario, ordena eventos confiaveis cronologicamente e nao-confiaveis por ordem de chegada."""
    pares = list(enumerate(eventos))
    dicts = [e for e in eventos if isinstance(e, dict)]
    if dicts and all(isinstance(e.get("seq"), int) and not isinstance(e.get("seq"), bool) for e in dicts):
        return sorted(pares, key=lambda p: (
            0 if isinstance(p[1], dict) else 1,
            p[1].get("seq") if isinstance(p[1], dict) else p[0],
            p[0],
        ))
    return sorted(pares, key=_chave_ordenacao_sync)


def sync_lote(conn, dispositivo, eventos, escola_id=1):
    """Recebe lote de eventos gravados offline pela CYD e aplica com idempotencia atomica.

    * Maximo de 50 eventos por lote (BE-08).
    * Eventos confiaveis em ordem cronologica; nao-confiaveis preservam ordem causal (BE-01).
    * Idempotencia atomica via INSERT OR IGNORE antes de executar (BE-04).
    * ZERO fallback para Painel Web/admin: cracha invalido/ausente vai para sync_quarentena (SEC-01).
    * Suporte a 'devolucao_expressa' sem cracha quando habilitado.
    """
    if not isinstance(eventos, list):
        raise ErroNegocio("Campo 'eventos' deve ser uma lista", 400)
    if len(eventos) > MAX_EVENTOS_LOTE:
        raise ErroNegocio("Maximo de %d eventos por lote" % MAX_EVENTOS_LOTE, 400)

    esc = int(escola_id or 1)
    ordenados = _ordenar_lote_sync(eventos)

    confirmados = []
    rejeitados = []
    aplicados = 0
    duplicados = 0
    conflitos = 0
    quarentena = 0

    for _, ev in ordenados:
        if not isinstance(ev, dict):
            rejeitados.append({"uuid": None, "erro": "Evento malformado"})
            continue
        try:
            ev_uuid = _str(ev.get("uuid"), 128) if not isinstance(ev.get("uuid"), (dict, list, bool)) else ""
            op = _str(ev.get("op"), 64) if not isinstance(ev.get("op"), (dict, list, bool)) else ""
            tag_bruta = ev.get("usuario_tag")
            tag_str = _str(tag_bruta, 64) if not isinstance(tag_bruta, (dict, list, bool)) else ""
        except ErroNegocio as exc:
            rejeitados.append({"uuid": None, "erro": exc.msg})
            continue
        if not ev_uuid:
            rejeitados.append({"uuid": None, "erro": "Evento sem uuid"})
            continue
        if not op:
            rejeitados.append({"uuid": ev_uuid, "erro": "Evento sem operacao (op)"})
            confirmados.append(ev_uuid)
            continue

        data_ev = _validar_data_evento(ev.get("data"))
        rel_ok = 1 if (ev.get("relogio_confiavel", 1) in (1, True, "1") and data_ev is not None) else 0
        data_para_gravar = data_ev or agora()
        payload = ev.get("payload") if isinstance(ev.get("payload"), dict) else {}

        # Transacao atomica por evento com INSERT OR IGNORE primeiro (prova contra race condition!)
        with transacao(conn):
            cur_idemp = conn.execute(
                """INSERT OR IGNORE INTO sync_evento_aplicado
                   (uuid, escola_id, dispositivo_id, op, data_evento, aplicado_em, status, msg)
                   VALUES (?,?,?,?,?,?,'ok','')""",
                (ev_uuid, esc, dispositivo, op, data_para_gravar, agora()))
            if cur_idemp.rowcount == 0:
                confirmados.append(ev_uuid)
                duplicados += 1
                continue

            # Resolve usuario (ZERO fallback para Painel Web / admin! - SEC-01)
            u = None
            erro_quarentena = None
            if op != "devolucao_expressa":
                uid_tag = normalizar_uid(tag_str) if tag_str else ""
                if not uid_tag or uid_tag.upper() == TAG_PAINEL:
                    erro_quarentena = "Cracha ausente ou reservado ao sistema"
                else:
                    u = conn.execute(
                        "SELECT * FROM usuario WHERE tag_nfc = ? COLLATE NOCASE AND (escola_id = ? OR rede = 1)",
                        (uid_tag, esc)).fetchone()
                    if u is None:
                        erro_quarentena = "Cracha nao cadastrado na escola (%s)" % uid_tag
                    elif not u["ativo"]:
                        erro_quarentena = "Cracha desativado (%s)" % u["nome"]

            if erro_quarentena is not None:
                # Evento bloqueado: envia para sync_quarentena + alerta em auditoria
                conn.execute(
                    """INSERT OR IGNORE INTO sync_quarentena
                       (uuid, escola_id, dispositivo_id, op, data_evento, usuario_tag, payload, erro, recebido_em)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (ev_uuid, esc, dispositivo, op, data_para_gravar, tag_str,
                     json.dumps(payload, ensure_ascii=False), erro_quarentena, agora()))
                auditar(conn, u["id"] if u else None, "sync_quarentena",
                        {"uuid": ev_uuid, "op": op, "data": data_para_gravar, "dispositivo": dispositivo,
                         "usuario_tag": tag_str, "erro": erro_quarentena},
                        alerta=True, escola_id=esc)
                conn.execute(
                    "UPDATE sync_evento_aplicado SET status = 'quarentena', msg = ? WHERE uuid = ?",
                    (erro_quarentena, ev_uuid))
                confirmados.append(ev_uuid)
                quarentena += 1
                continue

            ctx = Ctx(usuario=u, dispositivo=dispositivo, data_evento=data_para_gravar,
                      relogio_confiavel=rel_ok, escola_id=esc)

            try:
                # Executa em SAVEPOINT: se falhar, desfaz efeitos parciais sem perder o lock de idempotencia
                with transacao(conn):
                    res = _executar_evento_offline(conn, ctx, op, payload)
                conn.execute(
                    "UPDATE sync_evento_aplicado SET status = 'ok', msg = ? WHERE uuid = ?",
                    (res.get("msg", ""), ev_uuid))
                confirmados.append(ev_uuid)
                aplicados += 1
            except (ErroNegocio, sqlite3.IntegrityError) as exc:
                msg_erro = exc.msg if isinstance(exc, ErroNegocio) else mensagem_integridade(exc)
                # Se a data do evento era futura impossivel, usa agora() na auditoria para nao falhar o trigger
                auditar(conn, u["id"] if u else None, "sync_conflito",
                        {"uuid": ev_uuid, "op": op, "data": data_para_gravar, "dispositivo": dispositivo,
                         "erro": msg_erro, "payload": payload},
                        alerta=True, escola_id=esc)
                conn.execute(
                    "UPDATE sync_evento_aplicado SET status = 'conflito', msg = ? WHERE uuid = ?",
                    (msg_erro, ev_uuid))
                confirmados.append(ev_uuid)
                conflitos += 1

    conn.execute("UPDATE config SET valor = ?, atualizado_em = ? WHERE chave = 'ultima_sync'", (agora(), agora()))
    return {
        "ok": True,
        "confirmados": confirmados,
        "rejeitados": rejeitados,
        "aplicados": aplicados,
        "duplicados": duplicados,
        "conflitos": conflitos,
        "quarentena": quarentena,
        "hora": agora(),
        "epoch": int(time.time()),
        "tz_offset_s": _tz_offset_s(),
    }
