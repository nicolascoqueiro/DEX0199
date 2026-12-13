"""Acesso ao banco SQLite local do DEX0199.

O esquema e montado a partir dos arquivos ``database/schema/*.sql`` (aplicados
em ordem alfabetica) na primeira execucao. Opcionalmente aplica
``database/seeds/demo.sql`` com dados de demonstracao.

Tambem oferece:
  * transacoes aninhadas via SAVEPOINT (transacao);
  * migracao automatica sem perda de dados (migrar_se_necessario);
  * backup consistente com rotacao diaria (backup_automatico).
"""

import glob
import itertools
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime

RAIZ_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR_SCHEMA = os.path.join(RAIZ_REPO, "database", "schema")
SEED_DEMO = os.path.join(RAIZ_REPO, "database", "seeds", "demo.sql")
SEED_KIT_GE1 = os.path.join(RAIZ_REPO, "database", "seeds", "kit_ge1.sql")

FORMATO_DATA = "%Y-%m-%d %H:%M:%S"
SCHEMA_VERSION_ATUAL = 4

_sp_counter = itertools.count(1)


def agora():
    """Data/hora local no formato usado em todo o banco."""
    return datetime.now().strftime(FORMATO_DATA)


def caminho_padrao_db():
    """Local padrao do banco.

    No Windows o banco fica em %LOCALAPPDATA%\\DEX0199 para evitar que o
    OneDrive/Dropbox sincronize o arquivo enquanto ele esta aberto (o que
    corrompe bancos SQLite). Nos demais sistemas fica em server/dados/.
    """
    local = os.environ.get("LOCALAPPDATA")
    if os.name == "nt" and local:
        return os.path.join(local, "DEX0199", "dex0199.db")
    return os.path.join(RAIZ_REPO, "server", "dados", "dex0199.db")


def pasta_backups_padrao(caminho_db):
    """Pasta padrao para backups automaticos diarios."""
    if caminho_db == ":memory:":
        return None
    pasta_db = os.path.dirname(os.path.abspath(caminho_db))
    return os.path.join(pasta_db, "backups")


def _ler_sql(caminho):
    with open(caminho, "r", encoding="utf-8-sig") as f:
        return f.read()


def _aplicar_pragmas(conn):
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA temp_store = MEMORY")


def _colunas(conn, tabela):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % tabela).fetchall()}


def _tabelas(conn):
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}


def _sql_tabela(conn, tabela):
    r = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (tabela,)).fetchone()
    return r[0] if r and r[0] else ""


def _executar_script_sem_transacao(conn, sql):
    """Executa multiplos comandos SQL em conexao com isolation_level=None."""
    # sqlite3.Connection.executescript() faz COMMIT implicito antes; usamos cuidadosamente fora de transacao.
    conn.executescript(sql)


def _add_coluna(conn, tabela, coluna, ddl):
    if coluna not in _colunas(conn, tabela):
        conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (tabela, coluna, ddl))


_CHECK_GE = ("CHECK ({c} IS NULL OR {c} IN "
             "('GE1','GE2','GE3','GE4','GE5','GE6','GE7','GE8','GE9'))")


def _migrar_v4(conn):
    """Passos idempotentes v1/v2/v3 -> v4 (executados dentro da transacao de migracao)."""
    # escola: garante COLLATE NOCASE, CHECK(trim) e colunas v4
    sql_esc = _sql_tabela(conn, "escola")
    cols_esc = _colunas(conn, "escola")
    if "COLLATE NOCASE" not in sql_esc or "tipo" not in cols_esc:
        conn.execute("""
            CREATE TABLE escola_v4 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                nome TEXT NOT NULL CHECK (trim(nome) <> ''),
                codigo TEXT UNIQUE NOT NULL COLLATE NOCASE CHECK (trim(codigo) <> ''),
                sincronizado_em TEXT,
                tipo TEXT NOT NULL DEFAULT 'escola'
                    CHECK (tipo IN ('escola','universidade','laboratorio')),
                regiao_administrativa TEXT,
                codigo_inep TEXT
            )
        """)
        tipo_expr = "tipo" if "tipo" in cols_esc else "CASE WHEN id = 1 AND codigo = 'LAB01' THEN 'laboratorio' ELSE 'escola' END"
        ra_expr = "regiao_administrativa" if "regiao_administrativa" in cols_esc else "NULL"
        inep_expr = "codigo_inep" if "codigo_inep" in cols_esc else "NULL"
        conn.execute(f"""
            INSERT INTO escola_v4 (id, uuid, nome, codigo, sincronizado_em, tipo, regiao_administrativa, codigo_inep)
            SELECT id, uuid, nome, codigo, sincronizado_em, {tipo_expr}, {ra_expr}, {inep_expr}
            FROM escola
        """)
        conn.execute("DROP TABLE escola")
        conn.execute("ALTER TABLE escola_v4 RENAME TO escola")
    else:
        _add_coluna(conn, "escola", "regiao_administrativa", "TEXT")
        _add_coluna(conn, "escola", "codigo_inep", "TEXT")
        conn.execute("UPDATE escola SET tipo = 'laboratorio' WHERE id = 1 AND codigo = 'LAB01'")

    # item_tipo: adiciona colunas v4 e troca codigo UNIQUE global por UNIQUE(escola_id, codigo)
    sql_tipo = _sql_tabela(conn, "item_tipo")
    cols_tipo = _colunas(conn, "item_tipo")
    if "grupo_ge" not in cols_tipo or "UNIQUE (escola_id, codigo)" not in sql_tipo:
        conn.execute("""
            CREATE TABLE item_tipo_v4 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                nome TEXT NOT NULL CHECK (trim(nome) <> ''),
                codigo TEXT COLLATE NOCASE CHECK (codigo IS NULL OR trim(codigo) <> ''),
                controla_quantidade INTEGER NOT NULL DEFAULT 0 CHECK (controla_quantidade IN (0,1)),
                permite_casa INTEGER NOT NULL DEFAULT 1 CHECK (permite_casa IN (0,1)),
                qntd_total INTEGER NOT NULL DEFAULT 0 CHECK (qntd_total >= 0),
                qntd_disponivel INTEGER NOT NULL DEFAULT 0 CHECK (qntd_disponivel >= 0),
                ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
                escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                atualizado_em TEXT NOT NULL,
                grupo_ge TEXT CHECK (grupo_ge IS NULL OR grupo_ge IN
                    ('GE1','GE2','GE3','GE4','GE5','GE6','GE7','GE8','GE9')),
                natureza TEXT NOT NULL DEFAULT 'permanente'
                    CHECK (natureza IN ('permanente','consumivel','kit')),
                especificacao TEXT,
                url_referencia TEXT,
                valor_unitario_centavos INTEGER CHECK (valor_unitario_centavos IS NULL OR valor_unitario_centavos >= 0),
                UNIQUE (escola_id, codigo),
                CHECK (qntd_disponivel <= qntd_total),
                CHECK (controla_quantidade = 0 OR (codigo IS NOT NULL AND trim(codigo) <> ''))
            )
        """)
        ge_expr = "grupo_ge" if "grupo_ge" in cols_tipo else "NULL"
        nat_expr = ("natureza" if "natureza" in cols_tipo
                    else "CASE WHEN controla_quantidade = 1 THEN 'consumivel' ELSE 'permanente' END")
        esp_expr = "especificacao" if "especificacao" in cols_tipo else "NULL"
        url_expr = "url_referencia" if "url_referencia" in cols_tipo else "NULL"
        val_expr = "valor_unitario_centavos" if "valor_unitario_centavos" in cols_tipo else "NULL"
        conn.execute(f"""
            INSERT INTO item_tipo_v4 (
                id, uuid, nome, codigo, controla_quantidade, permite_casa,
                qntd_total, qntd_disponivel, ativo, escola_id, atualizado_em,
                grupo_ge, natureza, especificacao, url_referencia, valor_unitario_centavos
            )
            SELECT
                id, uuid, nome, codigo, controla_quantidade, permite_casa,
                qntd_total, qntd_disponivel, ativo, escola_id, atualizado_em,
                {ge_expr}, {nat_expr}, {esp_expr}, {url_expr}, {val_expr}
            FROM item_tipo
        """)
        conn.execute("DROP TABLE item_tipo")
        conn.execute("ALTER TABLE item_tipo_v4 RENAME TO item_tipo")

    # item_fisico: garante COLLATE NOCASE, CHECK(trim) e colunas v4 (patrimonio + container_id)
    sql_fis = _sql_tabela(conn, "item_fisico")
    cols_fis = _colunas(conn, "item_fisico")
    if "COLLATE NOCASE" not in sql_fis:
        conn.execute("""
            CREATE TABLE item_fisico_v4 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                item_tipo_id INTEGER NOT NULL REFERENCES item_tipo(id),
                rotulo TEXT NOT NULL CHECK (trim(rotulo) <> ''),
                tag_nfc TEXT UNIQUE COLLATE NOCASE CHECK (tag_nfc IS NULL OR trim(tag_nfc) <> ''),
                qr_code TEXT UNIQUE COLLATE NOCASE CHECK (qr_code IS NULL OR trim(qr_code) <> ''),
                estado TEXT NOT NULL DEFAULT 'disponivel'
                    CHECK (estado IN ('disponivel','emprestado','manutencao','perdido','removido','removido_pendente')),
                observacao TEXT,
                escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                criado_em TEXT NOT NULL,
                atualizado_em TEXT NOT NULL,
                numero_patrimonio TEXT UNIQUE COLLATE NOCASE
                    CHECK (numero_patrimonio IS NULL OR trim(numero_patrimonio) <> ''),
                container_id INTEGER REFERENCES item_fisico(id),
                CHECK (tag_nfc IS NOT NULL OR qr_code IS NOT NULL),
                CHECK (container_id IS NULL OR container_id <> id)
            )
        """)
        pat_expr = "numero_patrimonio" if "numero_patrimonio" in cols_fis else "NULL"
        cont_expr = "container_id" if "container_id" in cols_fis else "NULL"
        conn.execute(f"""
            INSERT INTO item_fisico_v4 (
                id, uuid, item_tipo_id, rotulo, tag_nfc, qr_code, estado, observacao,
                escola_id, criado_em, atualizado_em, numero_patrimonio, container_id
            )
            SELECT
                id, uuid, item_tipo_id, rotulo, tag_nfc, qr_code, estado, observacao,
                escola_id, criado_em, atualizado_em, {pat_expr}, {cont_expr}
            FROM item_fisico
        """)
        conn.execute("DROP TABLE item_fisico")
        conn.execute("ALTER TABLE item_fisico_v4 RENAME TO item_fisico")
    else:
        _add_coluna(conn, "item_fisico", "numero_patrimonio",
                    "TEXT COLLATE NOCASE CHECK (numero_patrimonio IS NULL OR trim(numero_patrimonio) <> '')")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_item_fisico_patrimonio ON item_fisico(numero_patrimonio)")
        _add_coluna(conn, "item_fisico", "container_id",
                    "INTEGER REFERENCES item_fisico(id) CHECK (container_id IS NULL OR container_id <> id)")

    # usuario: garante COLLATE NOCASE, CHECK(trim) e coluna rede
    sql_usr = _sql_tabela(conn, "usuario")
    cols_usr = _colunas(conn, "usuario")
    if "COLLATE NOCASE" not in sql_usr:
        conn.execute("""
            CREATE TABLE usuario_v4 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                nome TEXT NOT NULL CHECK (trim(nome) <> ''),
                tipo TEXT NOT NULL CHECK (tipo IN ('docente','monitor','admin')),
                tag_nfc TEXT UNIQUE NOT NULL COLLATE NOCASE CHECK (trim(tag_nfc) <> ''),
                ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
                escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                criado_em TEXT NOT NULL,
                rede INTEGER NOT NULL DEFAULT 0 CHECK (rede IN (0,1))
            )
        """)
        rede_expr = "rede" if "rede" in cols_usr else "0"
        conn.execute(f"""
            INSERT INTO usuario_v4 (id, uuid, nome, tipo, tag_nfc, ativo, escola_id, criado_em, rede)
            SELECT id, uuid, nome, tipo, tag_nfc, ativo, escola_id, criado_em, {rede_expr}
            FROM usuario
        """)
        conn.execute("DROP TABLE usuario")
        conn.execute("ALTER TABLE usuario_v4 RENAME TO usuario")
    else:
        _add_coluna(conn, "usuario", "rede", "INTEGER NOT NULL DEFAULT 0 CHECK (rede IN (0,1))")

    # sessao e autorizacao_sessao: persistem escola_id para usuarios itinerantes (rede = 1)
    if "escola_id" not in _colunas(conn, "sessao"):
        conn.execute("ALTER TABLE sessao ADD COLUMN escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id)")
        conn.execute("""
            UPDATE sessao SET escola_id = COALESCE(
                (SELECT d.escola_id FROM dispositivo d WHERE d.id = sessao.dispositivo_id),
                (SELECT u.escola_id FROM usuario u WHERE u.id = sessao.usuario_id),
                1
            )
        """)
    if "escola_id" not in _colunas(conn, "autorizacao_sessao"):
        conn.execute("ALTER TABLE autorizacao_sessao ADD COLUMN escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id)")
        conn.execute("""
            UPDATE autorizacao_sessao SET escola_id = COALESCE(
                (SELECT e.escola_id FROM experiencia e WHERE e.id = autorizacao_sessao.experiencia_id),
                (SELECT u.escola_id FROM usuario u WHERE u.id = autorizacao_sessao.autorizador_id),
                1
            )
        """)

    # auditoria: garante DEFAULT (datetime('now','localtime')) em recebido_em (corrige migracao v2)
    sql_aud = _sql_tabela(conn, "auditoria")
    if "datetime('now','localtime')" not in sql_aud:
        cols_aud = _colunas(conn, "auditoria")
        conn.execute("""
            CREATE TABLE auditoria_v4 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT NOT NULL,
                recebido_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                usuario_id INTEGER REFERENCES usuario(id),
                admin_id INTEGER REFERENCES admin_conta(id),
                evento TEXT NOT NULL,
                detalhe TEXT,
                relogio_confiavel INTEGER NOT NULL DEFAULT 1 CHECK (relogio_confiavel IN (0,1)),
                enviado_syslog INTEGER NOT NULL DEFAULT 0 CHECK (enviado_syslog IN (0,1)),
                alerta_central INTEGER NOT NULL DEFAULT 0 CHECK (alerta_central IN (0,1))
            )
        """)
        rec_expr = "CASE WHEN recebido_em = '' THEN data ELSE recebido_em END" if "recebido_em" in cols_aud else "data"
        esc_a = "escola_id" if "escola_id" in cols_aud else "1"
        adm_a = "admin_id" if "admin_id" in cols_aud else "NULL"
        conn.execute(f"""
            INSERT INTO auditoria_v4 (
                id, data, recebido_em, escola_id, usuario_id, admin_id,
                evento, detalhe, relogio_confiavel, enviado_syslog, alerta_central
            )
            SELECT
                id, data, {rec_expr}, {esc_a}, usuario_id, {adm_a},
                evento, detalhe, relogio_confiavel, enviado_syslog, alerta_central
            FROM auditoria
        """)
        conn.execute("DROP TABLE auditoria")
        conn.execute("ALTER TABLE auditoria_v4 RENAME TO auditoria")

    _add_coluna(conn, "experiencia", "tipo_atividade",
                "TEXT NOT NULL DEFAULT 'aula_regular' CHECK (tipo_atividade IN "
                "('aula_regular','unboxing','oficina_rpg','formacao_docente','manutencao','outro'))")
    _add_coluna(conn, "experiencia", "qtd_estudantes",
                "INTEGER CHECK (qtd_estudantes IS NULL OR qtd_estudantes >= 0)")
    _add_coluna(conn, "experiencia", "grupo_ge", "TEXT " + _CHECK_GE.format(c="grupo_ge"))

    if "kit_composicao" not in _tabelas(conn):
        ddl_kit = _ler_sql(os.path.join(DIR_SCHEMA, "13_kit_composicao.sql"))
        conn.execute(ddl_kit[ddl_kit.index("CREATE TABLE"):].split(";")[0])

    # movimentacao_quantidade: novo tipo 'consumo' exige recriar a tabela (CHECK)
    if "'consumo'" not in _sql_tabela(conn, "movimentacao_quantidade"):
        conn.execute("ALTER TABLE movimentacao_quantidade RENAME TO movimentacao_quantidade_v3")
        ddl = _ler_sql(os.path.join(DIR_SCHEMA, "10_movimentacao_quantidade.sql"))
        conn.execute(ddl[ddl.index("CREATE TABLE"):].split(";")[0])
        conn.execute("""
            INSERT INTO movimentacao_quantidade
                (id, uuid, item_tipo_id, tipo, quantidade, modalidade, usuario_id, autorizador_id,
                 experiencia_id, data, relogio_confiavel, observacao)
            SELECT id, uuid, item_tipo_id, tipo, quantidade, modalidade, usuario_id, autorizador_id,
                   experiencia_id, data, relogio_confiavel, observacao
            FROM movimentacao_quantidade_v3
        """)
        conn.execute("DROP TABLE movimentacao_quantidade_v3")


def migrar_se_necessario(conn):
    """Atualiza automaticamente bancos com schema_version < 4 sem apagar dados.

    Retorna True se alguma migracao foi aplicada, False caso ja esteja atualizado.
    """
    tabels = _tabelas(conn)
    if "config" not in tabels:
        return False

    r = conn.execute("SELECT valor FROM config WHERE chave = 'schema_version'").fetchone()
    try:
        versao = int(r[0]) if r else 1
    except (TypeError, ValueError):
        versao = 1

    if versao >= SCHEMA_VERSION_ATUAL:
        return False

    # SQLite exige desabilitar foreign_keys fora de transacao para recriar tabelas referenciadas
    if conn.in_transaction:
        conn.execute("COMMIT")
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("BEGIN IMMEDIATE")

        # 1. Dropar triggers e views antigos antes de alterar tabelas
        for (trg,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
            conn.execute('DROP TRIGGER IF EXISTS "%s"' % trg.replace('"', '""'))
        for (vw,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'view'").fetchall():
            conn.execute('DROP VIEW IF EXISTS "%s"' % vw.replace('"', '""'))

        # 2. item_tipo: permite_casa
        if "item_tipo" in tabels and "permite_casa" not in _colunas(conn, "item_tipo"):
            conn.execute(
                "ALTER TABLE item_tipo ADD COLUMN permite_casa INTEGER NOT NULL DEFAULT 1 CHECK (permite_casa IN (0,1))"
            )

        # 3. sessao: expira_absoluta_em
        if "sessao" in tabels and "expira_absoluta_em" not in _colunas(conn, "sessao"):
            conn.execute("ALTER TABLE sessao ADD COLUMN expira_absoluta_em TEXT")

        # 4. admin_conta e admin_sessao
        conn.execute("""
            CREATE TABLE IF NOT EXISTS admin_conta (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT UNIQUE NOT NULL COLLATE NOCASE CHECK (trim(usuario) <> ''),
                nome TEXT NOT NULL CHECK (trim(nome) <> ''),
                senha_hash TEXT NOT NULL,
                escola_id INTEGER REFERENCES escola(id),
                ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
                trocar_senha INTEGER NOT NULL DEFAULT 0 CHECK (trocar_senha IN (0,1)),
                criado_em TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS admin_sessao (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_hash TEXT UNIQUE NOT NULL,
                admin_id INTEGER NOT NULL REFERENCES admin_conta(id),
                ip TEXT,
                criada_em TEXT NOT NULL,
                expira_em TEXT NOT NULL,
                expira_absoluta_em TEXT NOT NULL,
                revogada INTEGER NOT NULL DEFAULT 0 CHECK (revogada IN (0,1))
            )
        """)

        # 5. registro: recriar com baixa_ocorrencia, recebido_em e turma_beneficiario
        sql_reg = _sql_tabela(conn, "registro")
        cols_reg = _colunas(conn, "registro")
        if ("baixa_ocorrencia" not in sql_reg
                or "recebido_em" not in cols_reg
                or "turma_beneficiario" not in cols_reg):
            conn.execute("""
                CREATE TABLE registro_v3 (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    uuid TEXT UNIQUE NOT NULL,
                    tipo TEXT NOT NULL CHECK (tipo IN (
                        'cadastro','remocao',
                        'emprestimo','devolucao','baixa_ocorrencia',
                        'ocorrencia','inventario_leitura','inventario_faltante',
                        'feedback'
                    )),
                    data TEXT NOT NULL,
                    recebido_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                    item_fisico_id INTEGER REFERENCES item_fisico(id),
                    item_tipo_id INTEGER REFERENCES item_tipo(id),
                    quantidade INTEGER CHECK (quantidade IS NULL OR quantidade > 0),
                    modalidade TEXT CHECK (modalidade IN ('bancada','casa') OR modalidade IS NULL),
                    usuario_id INTEGER NOT NULL REFERENCES usuario(id),
                    autorizador_id INTEGER REFERENCES usuario(id),
                    experiencia_id INTEGER REFERENCES experiencia(id),
                    ocorrencia_id INTEGER REFERENCES ocorrencia(id),
                    inventario_sessao_id INTEGER REFERENCES inventario_sessao(id),
                    feedback_id INTEGER REFERENCES feedback(id),
                    turma_beneficiario TEXT,
                    leitor TEXT CHECK (leitor IN ('qr','nfc','manual')),
                    dispositivo_id TEXT,
                    relogio_confiavel INTEGER NOT NULL DEFAULT 1 CHECK (relogio_confiavel IN (0,1)),
                    observacao TEXT,
                    CHECK (
                        (item_fisico_id IS NOT NULL AND item_tipo_id IS NULL) OR
                        (item_fisico_id IS NULL AND item_tipo_id IS NOT NULL) OR
                        (item_fisico_id IS NULL AND item_tipo_id IS NULL AND tipo IN ('feedback'))
                    )
                )
            """)
            recebido_expr = "recebido_em" if "recebido_em" in cols_reg else "data"
            turma_expr = "turma_beneficiario" if "turma_beneficiario" in cols_reg else "NULL"
            conn.execute(f"""
                INSERT INTO registro_v3 (
                    id, uuid, tipo, data, recebido_em, item_fisico_id, item_tipo_id,
                    quantidade, modalidade, usuario_id, autorizador_id, experiencia_id,
                    ocorrencia_id, inventario_sessao_id, feedback_id, turma_beneficiario,
                    leitor, dispositivo_id, relogio_confiavel, observacao
                )
                SELECT
                    id, uuid, tipo, data, {recebido_expr}, item_fisico_id, item_tipo_id,
                    CASE WHEN quantidade IS NOT NULL AND quantidade <= 0 THEN NULL ELSE quantidade END,
                    modalidade, usuario_id, autorizador_id, experiencia_id,
                    ocorrencia_id, inventario_sessao_id, feedback_id, {turma_expr},
                    leitor, dispositivo_id, relogio_confiavel, observacao
                FROM registro
            """)
            conn.execute("DROP TABLE registro")
            conn.execute("ALTER TABLE registro_v3 RENAME TO registro")

        # 6. emprestimo_aberto: turma_beneficiario + CHECK casa sem experiencia_id
        sql_emp = _sql_tabela(conn, "emprestimo_aberto")
        cols_emp = _colunas(conn, "emprestimo_aberto")
        if "turma_beneficiario" not in cols_emp or "modalidade = 'casa' AND experiencia_id IS NULL" not in sql_emp:
            conn.execute("UPDATE emprestimo_aberto SET experiencia_id = NULL WHERE modalidade = 'casa'")
            conn.execute("""
                CREATE TABLE emprestimo_aberto_v3 (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_fisico_id INTEGER NOT NULL UNIQUE REFERENCES item_fisico(id),
                    usuario_id INTEGER NOT NULL REFERENCES usuario(id),
                    autorizador_id INTEGER REFERENCES usuario(id),
                    experiencia_id INTEGER REFERENCES experiencia(id),
                    modalidade TEXT NOT NULL CHECK (modalidade IN ('bancada','casa')),
                    registro_emprestimo_id INTEGER NOT NULL REFERENCES registro(id),
                    turma_beneficiario TEXT,
                    data_emprestimo TEXT NOT NULL,
                    prazo_devolucao TEXT,
                    relogio_confiavel INTEGER NOT NULL DEFAULT 1 CHECK (relogio_confiavel IN (0,1)),
                    CHECK ((modalidade = 'casa' AND experiencia_id IS NULL) OR (modalidade = 'bancada'))
                )
            """)
            turma_emp_expr = "turma_beneficiario" if "turma_beneficiario" in cols_emp else "NULL"
            conn.execute(f"""
                INSERT INTO emprestimo_aberto_v3 (
                    id, item_fisico_id, usuario_id, autorizador_id, experiencia_id, modalidade,
                    registro_emprestimo_id, turma_beneficiario, data_emprestimo, prazo_devolucao,
                    relogio_confiavel
                )
                SELECT
                    id, item_fisico_id, usuario_id, autorizador_id,
                    CASE WHEN modalidade = 'casa' THEN NULL ELSE experiencia_id END,
                    modalidade, registro_emprestimo_id, {turma_emp_expr}, data_emprestimo,
                    prazo_devolucao, relogio_confiavel
                FROM emprestimo_aberto
            """)
            conn.execute("DROP TABLE emprestimo_aberto")
            conn.execute("ALTER TABLE emprestimo_aberto_v3 RENAME TO emprestimo_aberto")
            conn.execute("""
                UPDATE experiencia
                SET qntd_itens_abertos = (
                    SELECT COUNT(*) FROM emprestimo_aberto e WHERE e.experiencia_id = experiencia.id
                )
            """)

        # 7. auditoria + auditoria_reconhecimento + sync_evento_aplicado + sync_quarentena
        cols_aud = _colunas(conn, "auditoria")
        if "recebido_em" not in cols_aud:
            conn.execute("ALTER TABLE auditoria ADD COLUMN recebido_em TEXT NOT NULL DEFAULT ''")
            conn.execute("UPDATE auditoria SET recebido_em = data WHERE recebido_em = ''")
        if "escola_id" not in cols_aud:
            conn.execute("ALTER TABLE auditoria ADD COLUMN escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id)")
        if "admin_id" not in cols_aud:
            conn.execute("ALTER TABLE auditoria ADD COLUMN admin_id INTEGER REFERENCES admin_conta(id)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS auditoria_reconhecimento (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                auditoria_id INTEGER NOT NULL REFERENCES auditoria(id),
                admin_id INTEGER REFERENCES admin_conta(id),
                reconhecido_em TEXT NOT NULL,
                justificativa TEXT
            )
        """)

        if "sync_evento_aplicado" in tabels:
            sql_sea = _sql_tabela(conn, "sync_evento_aplicado")
            cols_sea = _colunas(conn, "sync_evento_aplicado")
            if "quarentena" not in sql_sea or "escola_id" not in cols_sea:
                conn.execute("""
                    CREATE TABLE sync_evento_aplicado_v3 (
                        uuid TEXT PRIMARY KEY,
                        escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                        dispositivo_id TEXT,
                        op TEXT NOT NULL,
                        data_evento TEXT NOT NULL,
                        aplicado_em TEXT NOT NULL,
                        status TEXT NOT NULL CHECK (status IN ('ok','conflito','quarentena')),
                        msg TEXT
                    )
                """)
                esc_expr = "escola_id" if "escola_id" in cols_sea else "1"
                conn.execute(f"""
                    INSERT INTO sync_evento_aplicado_v3 (uuid, escola_id, dispositivo_id, op, data_evento, aplicado_em, status, msg)
                    SELECT uuid, {esc_expr}, dispositivo_id, op, data_evento, aplicado_em, status, msg
                    FROM sync_evento_aplicado
                """)
                conn.execute("DROP TABLE sync_evento_aplicado")
                conn.execute("ALTER TABLE sync_evento_aplicado_v3 RENAME TO sync_evento_aplicado")
        else:
            conn.execute("""
                CREATE TABLE sync_evento_aplicado (
                    uuid TEXT PRIMARY KEY,
                    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                    dispositivo_id TEXT,
                    op TEXT NOT NULL,
                    data_evento TEXT NOT NULL,
                    aplicado_em TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('ok','conflito','quarentena')),
                    msg TEXT
                )
            """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS sync_quarentena (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                uuid TEXT UNIQUE NOT NULL,
                escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
                dispositivo_id TEXT,
                op TEXT,
                data_evento TEXT,
                usuario_tag TEXT,
                payload TEXT,
                erro TEXT NOT NULL,
                recebido_em TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                resolvida INTEGER NOT NULL DEFAULT 0 CHECK (resolvida IN (0,1)),
                resolvida_em TEXT,
                resolvida_por INTEGER REFERENCES admin_conta(id),
                resolucao TEXT
            )
        """)

        # 8. dispositivo e leitura: escola_id e api_key_hash
        if "dispositivo" in tabels:
            cols_disp = _colunas(conn, "dispositivo")
            if "escola_id" not in cols_disp:
                conn.execute("ALTER TABLE dispositivo ADD COLUMN escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id)")
            if "api_key_hash" not in cols_disp:
                conn.execute("ALTER TABLE dispositivo ADD COLUMN api_key_hash TEXT")

        if "leitura" in tabels and "escola_id" not in _colunas(conn, "leitura"):
            conn.execute("ALTER TABLE leitura ADD COLUMN escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id)")

        # 9. Remover tabelas mortas nao usadas
        conn.execute("DROP TABLE IF EXISTS permissao")
        conn.execute("DROP TABLE IF EXISTS sync_estado")
        conn.execute("DROP TABLE IF EXISTS sync_fila")

        # 9b. v4 - Rede Mais Ciencia: taxonomia GE, kits, usuarios itinerantes, consumo
        _migrar_v4(conn)

        # 10. Novas chaves de config (schema_version so e gravada apos passos 11 e 12!)
        now = agora()
        for chave, valor in (
            ("devolucao_expressa", "1"),
            ("feedback_obrigatorio", "0"),
            ("bloquear_casa_atrasado", "1"),
        ):
            conn.execute(
                "INSERT OR IGNORE INTO config (chave, valor, atualizado_em) VALUES (?,?,?)",
                (chave, valor, now),
            )
        conn.execute("COMMIT")

        # 11. Recriar triggers, indices, views e escolas da rede
        scripts = []
        for padrao in ("2*.sql", "30_indices.sql", "40_views.sql", "91_*.sql"):
            for arq in sorted(glob.glob(os.path.join(DIR_SCHEMA, padrao))):
                sql = _ler_sql(arq)
                if os.path.basename(arq) == "30_indices.sql":
                    sql = sql.replace("CREATE UNIQUE INDEX ", "CREATE UNIQUE INDEX IF NOT EXISTS ")
                    sql = sql.replace("CREATE INDEX ", "CREATE INDEX IF NOT EXISTS ")
                scripts.append(sql)
        if scripts:
            _executar_script_sem_transacao(conn, "BEGIN;\n" + "\n".join(scripts) + "\nCOMMIT;")

        # 12. Verificar integridade referencial
        conn.execute("PRAGMA foreign_keys = ON")
        fk_erros = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_erros:
            raise RuntimeError("Erro de integridade referencial apos migracao: %r" % (fk_erros[:5],))

        # 13. Somente apos tudo concluir com sucesso, grava schema_version = SCHEMA_VERSION_ATUAL
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "INSERT INTO config (chave, valor, atualizado_em) VALUES ('schema_version', ?, ?) "
            "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor, atualizado_em = excluded.atualizado_em",
            (str(SCHEMA_VERSION_ATUAL), agora()),
        )
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        conn.execute("PRAGMA foreign_keys = ON")
        raise

    return True


def backup_automatico(caminho_db, pasta_backups=None, max_manter=7, forcar=False):
    """Cria backup consistente diario via SQLite Online Backup API com rotacao.

    Retorna o caminho do backup criado (ou ja existente hoje), ou None para ':memory:'.
    """
    if not caminho_db or caminho_db == ":memory:" or not os.path.exists(caminho_db):
        return None
    pasta = pasta_backups or pasta_backups_padrao(caminho_db)
    if not pasta:
        return None
    os.makedirs(pasta, exist_ok=True)

    nome = "dex0199-auto-%s.db" % datetime.now().strftime("%Y%m%d")
    destino = os.path.join(pasta, nome)
    if os.path.exists(destino) and not forcar:
        return destino

    fd, tmp = tempfile.mkstemp(prefix=".bak-", suffix=".db", dir=pasta)
    os.close(fd)
    origem = sqlite3.connect(caminho_db, timeout=15)
    alvo = sqlite3.connect(tmp)
    try:
        origem.backup(alvo)
    except BaseException:
        alvo.close()
        origem.close()
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    alvo.close()
    origem.close()
    os.replace(tmp, destino)

    # Rotacao: mantem apenas os N mais recentes
    existentes = sorted(glob.glob(os.path.join(pasta, "dex0199-auto-*.db")), reverse=True)
    for antigo in existentes[max(1, int(max_manter)):]:
        try:
            os.remove(antigo)
        except OSError:
            pass
    return destino


class Banco:
    def __init__(self, caminho):
        self._em_memoria = (caminho == ":memory:")
        self.caminho = ":memory:" if self._em_memoria else os.path.abspath(caminho)
        self._mem_uri = ("file:dexmem_%d?mode=memory&cache=shared" % id(self)) if self._em_memoria else None
        self._mem_anchor = None

    def conectar(self):
        if self._em_memoria:
            conn = sqlite3.connect(self._mem_uri, uri=True, timeout=15,
                                   isolation_level=None, check_same_thread=False)
        else:
            conn = sqlite3.connect(self.caminho, timeout=15, isolation_level=None,
                                   check_same_thread=False)
        conn.row_factory = sqlite3.Row
        _aplicar_pragmas(conn)
        return conn

    def close(self):
        """Fecha a conexao ancora caso este Banco esteja em ':memory:'."""
        if self._mem_anchor is not None:
            try:
                self._mem_anchor.close()
            finally:
                self._mem_anchor = None

    def existe(self):
        if self._em_memoria:
            if self._mem_anchor is None:
                return False
            r = self._mem_anchor.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'config'"
            ).fetchone()
            return r is not None
        return os.path.exists(self.caminho) and os.path.getsize(self.caminho) > 0

    def inicializar(self, demo=True, reset=False, kit_ge1=False):
        """Cria o banco se necessario, garante WAL e migra se schema_version < 4.

        Retorna True se foi criado agora.
        """
        if self._em_memoria:
            if reset and self._mem_anchor is not None:
                self.close()
            if self.existe():
                conn = self.conectar()
                try:
                    migrar_se_necessario(conn)
                finally:
                    conn.close()
                return False
            self._mem_anchor = sqlite3.connect(self._mem_uri, uri=True, timeout=15,
                                               isolation_level=None, check_same_thread=False)
            self._mem_anchor.row_factory = sqlite3.Row
            _aplicar_pragmas(self._mem_anchor)
            self._aplicar_schema(self._mem_anchor, demo=demo, kit_ge1=kit_ge1)
            return True

        pasta = os.path.dirname(self.caminho)
        if pasta:
            os.makedirs(pasta, exist_ok=True)
        if reset:
            for sufixo in ("", "-wal", "-shm"):
                if os.path.exists(self.caminho + sufixo):
                    os.remove(self.caminho + sufixo)
        if self.existe():
            conn = self.conectar()
            try:
                conn.execute("PRAGMA journal_mode = WAL")
                migrar_se_necessario(conn)
            finally:
                conn.close()
            return False

        conn = sqlite3.connect(self.caminho, timeout=15)
        try:
            _aplicar_pragmas(conn)
            self._aplicar_schema(conn, demo=demo, kit_ge1=kit_ge1)
            conn.execute("PRAGMA journal_mode = WAL")
        except Exception:
            conn.close()
            for sufixo in ("", "-wal", "-shm"):
                if os.path.exists(self.caminho + sufixo):
                    os.remove(self.caminho + sufixo)
            raise
        conn.close()
        return True

    def _aplicar_schema(self, conn, demo=True, kit_ge1=False):
        arquivos = sorted(glob.glob(os.path.join(DIR_SCHEMA, "*.sql")))
        if not arquivos:
            raise RuntimeError("Nenhum arquivo de esquema encontrado em " + DIR_SCHEMA)
        partes = [_ler_sql(a) for a in arquivos]
        if demo and os.path.exists(SEED_DEMO):
            partes.append(_ler_sql(SEED_DEMO))
        if kit_ge1 and os.path.exists(SEED_KIT_GE1):
            partes.append(_ler_sql(SEED_KIT_GE1))
        script = "BEGIN;\n" + "\n".join(partes) + "\nCOMMIT;"
        conn.executescript(script)

    def backup_para(self, destino):
        origem = self.conectar()
        alvo = sqlite3.connect(destino)
        try:
            origem.backup(alvo)
        finally:
            alvo.close()
            origem.close()


@contextmanager
def transacao(conn):
    """Transacao explicita com bloqueio de escrita imediato e suporte a SAVEPOINT aninhado."""
    if conn.in_transaction:
        sp = "sp_%d" % next(_sp_counter)
        conn.execute("SAVEPOINT " + sp)
        try:
            yield conn
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK TO SAVEPOINT " + sp)
                conn.execute("RELEASE SAVEPOINT " + sp)
            raise
        else:
            if conn.in_transaction:
                conn.execute("RELEASE SAVEPOINT " + sp)
    else:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        else:
            if conn.in_transaction:
                conn.execute("COMMIT")
