-- =====================================================================
-- 04 - Sessoes de login (kiosk e painel web) e autorizacao de monitores
-- =====================================================================

-- Sessao de login no terminal. Guardamos apenas o hash SHA-256 do token.
CREATE TABLE sessao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT UNIQUE NOT NULL,
    usuario_id INTEGER NOT NULL REFERENCES usuario(id),
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    dispositivo_id TEXT,
    criada_em TEXT NOT NULL,
    expira_em TEXT NOT NULL,              -- renovado a cada requisicao (TTL deslizante)
    expira_absoluta_em TEXT,              -- limite maximo da sessao
    revogada INTEGER NOT NULL DEFAULT 0 CHECK (revogada IN (0,1)),
    relogio_confiavel INTEGER NOT NULL DEFAULT 1 CHECK (relogio_confiavel IN (0,1))
);

-- Autorizacao de monitor por professor (valida por ttl_autorizacao_horas)
CREATE TABLE autorizacao_sessao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT UNIQUE NOT NULL,
    monitor_id INTEGER NOT NULL REFERENCES usuario(id),
    autorizador_id INTEGER NOT NULL REFERENCES usuario(id),
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    experiencia_id INTEGER REFERENCES experiencia(id),
    criada_em TEXT NOT NULL,
    expira_em TEXT,                       -- NULL = sem tempo definido
    revogada INTEGER NOT NULL DEFAULT 0 CHECK (revogada IN (0,1)),
    sem_autorizacao INTEGER NOT NULL DEFAULT 0 CHECK (sem_autorizacao IN (0,1))
);

-- Contas administrativas do painel web (senhas derivadas com scrypt)
CREATE TABLE admin_conta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario TEXT UNIQUE NOT NULL COLLATE NOCASE CHECK (trim(usuario) <> ''),
    nome TEXT NOT NULL CHECK (trim(nome) <> ''),
    senha_hash TEXT NOT NULL,
    escola_id INTEGER REFERENCES escola(id), -- NULL = superadmin rede DF
    ativo INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1)),
    trocar_senha INTEGER NOT NULL DEFAULT 0 CHECK (trocar_senha IN (0,1)),
    criado_em TEXT NOT NULL
);

-- Sessoes HTTP do painel web (cookie HttpOnly; hash SHA-256 do token)
CREATE TABLE admin_sessao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token_hash TEXT UNIQUE NOT NULL,
    admin_id INTEGER NOT NULL REFERENCES admin_conta(id),
    ip TEXT,
    criada_em TEXT NOT NULL,
    expira_em TEXT NOT NULL,
    expira_absoluta_em TEXT NOT NULL,
    revogada INTEGER NOT NULL DEFAULT 0 CHECK (revogada IN (0,1))
);
