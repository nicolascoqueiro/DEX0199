-- =====================================================================
-- 13 - Composicao padrao de kits (BOM) - v4
-- Um item_tipo com natureza = 'kit' (ex.: "Kit Basico Robotica GE1")
-- lista os tipos de componente esperados em cada caixa. Usado como
-- checklist na conferencia/devolucao - o estoque real continua em
-- item_fisico (container_id) e item_tipo (quantidade).
-- =====================================================================

CREATE TABLE kit_composicao (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kit_tipo_id INTEGER NOT NULL REFERENCES item_tipo(id),
    componente_tipo_id INTEGER NOT NULL REFERENCES item_tipo(id),
    caixa TEXT,                           -- ex.: '1', '2', '3' (caixa fisica do kit)
    qtd_padrao INTEGER NOT NULL CHECK (qtd_padrao > 0),
    CHECK (kit_tipo_id <> componente_tipo_id),
    UNIQUE (kit_tipo_id, componente_tipo_id, caixa)
);
