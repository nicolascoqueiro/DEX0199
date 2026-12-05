-- =====================================================================
-- 04 - Autorizacao temporaria de monitores por professor
-- (Login no terminal v2+ e 100% local via LittleFS; tabela sessao v1 removida)
-- =====================================================================

-- Autorizacao de monitor por professor (valida por ttl_autorizacao_horas)
CREATE TABLE autorizacao_sessao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT UNIQUE NOT NULL,
    monitor_id INTEGER NOT NULL REFERENCES usuario(id),
    autorizador_id INTEGER NOT NULL REFERENCES usuario(id),
    experiencia_id INTEGER REFERENCES experiencia(id),
    criada_em TEXT NOT NULL,
    expira_em TEXT,                       -- NULL = sem tempo definido
    revogada INTEGER NOT NULL DEFAULT 0 CHECK (revogada IN (0,1))
);
