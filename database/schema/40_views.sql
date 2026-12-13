-- =====================================================================
-- 40 - Views (sem ORDER BY embutido; com escola_id, recebido_em e turma)
-- =====================================================================

-- Conferencia de inventario (sessao aberta mais recente de cada escola)
CREATE VIEW v_inventario_conferencia AS
SELECT
    i.escola_id,
    i.id AS item_fisico_id,
    i.rotulo,
    i.tag_nfc,
    i.qr_code,
    t.nome AS tipo_nome,
    i.estado,
    CASE WHEN EXISTS (
        SELECT 1 FROM registro r
        WHERE r.item_fisico_id = i.id
          AND r.tipo = 'inventario_leitura'
          AND r.inventario_sessao_id = (
              SELECT id FROM inventario_sessao
              WHERE status = 'aberta' AND escola_id = i.escola_id
              ORDER BY id DESC LIMIT 1)
    ) THEN 'lido' ELSE 'pendente_leitura' END AS leitura,
    CASE WHEN EXISTS (SELECT 1 FROM emprestimo_aberto e WHERE e.item_fisico_id = i.id)
         THEN 'em_emprestimo' END AS pendencia_emprestimo,
    CASE WHEN EXISTS (SELECT 1 FROM ocorrencia o
                      WHERE o.item_fisico_id = i.id AND o.status_resolucao <> 'resolvida')
         THEN 'com_ocorrencia' END AS pendencia_ocorrencia
FROM item_fisico i
JOIN item_tipo t ON t.id = i.item_tipo_id
WHERE i.estado NOT IN ('perdido','removido');

-- Historico unificado (ordenacao feita na consulta)
CREATE VIEW v_historico AS
SELECT
    r.id AS registro_id,
    r.uuid,
    r.tipo,
    r.data,
    r.recebido_em,
    r.relogio_confiavel,
    COALESCE(i.escola_id, t.escola_id, exp.escola_id, u.escola_id, 1) AS escola_id,
    r.item_fisico_id,
    r.item_tipo_id,
    COALESCE(i.rotulo, t.nome) AS item,
    r.quantidade,
    r.modalidade,
    r.turma_beneficiario,
    r.leitor,
    r.dispositivo_id,
    u.nome AS operador,
    a.nome AS autorizador,
    exp.nome AS experiencia,
    r.observacao
FROM registro r
LEFT JOIN item_fisico i ON i.id = r.item_fisico_id
LEFT JOIN item_tipo t ON t.id = r.item_tipo_id
LEFT JOIN usuario u ON u.id = r.usuario_id
LEFT JOIN usuario a ON a.id = r.autorizador_id
LEFT JOIN experiencia exp ON exp.id = r.experiencia_id;

-- Pendencias por experiencia (tela de encerramento de aula)
CREATE VIEW v_pendencias_experiencia AS
SELECT
    i.escola_id,
    e.experiencia_id,
    e.item_fisico_id,
    i.rotulo,
    i.tag_nfc,
    i.qr_code,
    t.nome AS tipo_nome,
    e.modalidade,
    e.turma_beneficiario,
    e.data_emprestimo,
    e.usuario_id,
    e.autorizador_id
FROM emprestimo_aberto e
JOIN item_fisico i ON i.id = e.item_fisico_id
JOIN item_tipo t ON t.id = i.item_tipo_id
WHERE e.experiencia_id IS NOT NULL;

-- Emprestimos em aberto com nomes (painel)
CREATE VIEW v_emprestimos_abertos AS
SELECT
    e.id,
    i.escola_id,
    e.item_fisico_id,
    i.rotulo,
    t.nome AS tipo_nome,
    e.modalidade,
    e.turma_beneficiario,
    e.data_emprestimo,
    e.prazo_devolucao,
    CASE WHEN e.prazo_devolucao IS NOT NULL
              AND e.prazo_devolucao < datetime('now','localtime') THEN 1 ELSE 0 END AS atrasado,
    e.usuario_id,
    u.nome AS responsavel,
    a.nome AS autorizador,
    exp.nome AS experiencia,
    exp.status AS experiencia_status
FROM emprestimo_aberto e
JOIN item_fisico i ON i.id = e.item_fisico_id
JOIN item_tipo t ON t.id = i.item_tipo_id
JOIN usuario u ON u.id = e.usuario_id
LEFT JOIN usuario a ON a.id = e.autorizador_id
LEFT JOIN experiencia exp ON exp.id = e.experiencia_id;


-- v4: publico real atingido (relatorio da acao de extensao no SIGAA)
CREATE VIEW v_publico_atingido AS
SELECT
    e.escola_id,
    es.nome AS escola,
    e.tipo_atividade,
    e.grupo_ge,
    substr(e.data_inicio, 1, 7) AS mes,
    COUNT(*) AS qtd_atividades,
    COALESCE(SUM(e.qtd_estudantes), 0) AS qtd_estudantes
FROM experiencia e
JOIN escola es ON es.id = e.escola_id
WHERE e.status <> 'cancelada'
GROUP BY e.escola_id, es.nome, e.tipo_atividade, e.grupo_ge, substr(e.data_inicio, 1, 7);

-- v4: conferencia de kit (esperado pela composicao x itens fisicos dentro do container)
CREATE VIEW v_kit_conteudo AS
SELECT
    c.escola_id,
    c.id AS container_id,
    c.rotulo AS container,
    f.id AS item_fisico_id,
    f.rotulo,
    f.estado,
    t.nome AS tipo_nome,
    t.grupo_ge
FROM item_fisico c
JOIN item_fisico f ON f.container_id = c.id
JOIN item_tipo t ON t.id = f.item_tipo_id
WHERE c.estado <> 'removido' AND f.estado <> 'removido';
