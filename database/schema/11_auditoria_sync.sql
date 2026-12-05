-- =====================================================================
-- 11 - Auditoria e idempotencia da sincronizacao offline em lote
-- =====================================================================

CREATE TABLE auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data TEXT NOT NULL,
    usuario_id INTEGER REFERENCES usuario(id),
    evento TEXT NOT NULL,
    detalhe TEXT,
    relogio_confiavel INTEGER NOT NULL DEFAULT 1 CHECK (relogio_confiavel IN (0,1)),
    alerta_central INTEGER NOT NULL DEFAULT 0 CHECK (alerta_central IN (0,1))
);

-- Registro de eventos offline ja processados (garante idempotencia no sync em lote)
CREATE TABLE sync_evento_aplicado (
    uuid TEXT PRIMARY KEY,
    dispositivo_id TEXT,
    op TEXT NOT NULL,
    data_evento TEXT NOT NULL,
    aplicado_em TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ok','conflito')),
    msg TEXT
);
