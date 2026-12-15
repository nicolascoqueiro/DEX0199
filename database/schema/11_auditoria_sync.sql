-- =====================================================================
-- 11 - Auditoria, reconhecimentos, idempotencia e quarentena de sync
-- =====================================================================

CREATE TABLE auditoria (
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
);

-- Registro append-only de reconhecimentos de alertas pelo painel web
CREATE TABLE auditoria_reconhecimento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    auditoria_id INTEGER NOT NULL REFERENCES auditoria(id),
    admin_id INTEGER REFERENCES admin_conta(id),
    reconhecido_em TEXT NOT NULL,
    justificativa TEXT
);

-- Registro de eventos offline ja processados (garante idempotencia no sync em lote)
CREATE TABLE sync_evento_aplicado (
    uuid TEXT PRIMARY KEY,
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    dispositivo_id TEXT,
    op TEXT NOT NULL,
    data_evento TEXT NOT NULL,
    aplicado_em TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok','conflito','quarentena')),
    msg TEXT
);

-- Eventos offline suspeitos ou com cracha invalido/inexistente (nunca executam como admin!)
CREATE TABLE sync_quarentena (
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
);
