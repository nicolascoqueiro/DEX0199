-- =====================================================================
-- 30 - Indices (simples e compostos - DB-11)
-- =====================================================================

CREATE INDEX idx_item_fisico_estado ON item_fisico(estado);
CREATE INDEX idx_item_fisico_tipo ON item_fisico(item_tipo_id);
CREATE INDEX idx_item_fisico_escola ON item_fisico(escola_id, estado);
CREATE INDEX idx_item_tipo_escola ON item_tipo(escola_id, ativo);
CREATE INDEX idx_usuario_escola ON usuario(escola_id, ativo);
CREATE INDEX idx_usuario_rede ON usuario(rede, ativo);
CREATE INDEX idx_item_fisico_container ON item_fisico(container_id);
CREATE INDEX idx_item_tipo_grupo ON item_tipo(escola_id, grupo_ge);
CREATE INDEX idx_kit_composicao_kit ON kit_composicao(kit_tipo_id);
CREATE UNIQUE INDEX idx_kit_composicao_unico ON kit_composicao(kit_tipo_id, componente_tipo_id, COALESCE(caixa, ''));
CREATE INDEX idx_experiencia_escola_tipo ON experiencia(escola_id, tipo_atividade);
CREATE INDEX idx_autorizacao_escola ON autorizacao_sessao(escola_id, monitor_id, revogada);

CREATE INDEX idx_registro_data ON registro(data);
CREATE INDEX idx_registro_tipo ON registro(tipo);
CREATE INDEX idx_registro_item ON registro(item_fisico_id);
CREATE INDEX idx_registro_experiencia ON registro(experiencia_id);
CREATE INDEX idx_registro_inventario ON registro(inventario_sessao_id);
CREATE INDEX idx_registro_inv_item ON registro(tipo, inventario_sessao_id, item_fisico_id);
CREATE INDEX idx_registro_tipo_data ON registro(tipo, data DESC, id DESC);

CREATE INDEX idx_ocorrencia_status ON ocorrencia(status_resolucao);
CREATE INDEX idx_ocorrencia_item ON ocorrencia(item_fisico_id);
CREATE INDEX idx_ocorrencia_tipo_status ON ocorrencia(item_tipo_id, status_resolucao);

CREATE INDEX idx_emprestimo_experiencia ON emprestimo_aberto(experiencia_id);
CREATE INDEX idx_experiencia_status ON experiencia(status);
CREATE INDEX idx_experiencia_docente_status ON experiencia(docente_gerador_id, status);

CREATE INDEX idx_sessao_usuario ON sessao(usuario_id);
CREATE INDEX idx_admin_sessao_admin ON admin_sessao(admin_id, revogada);

CREATE INDEX idx_autorizacao_ativa ON autorizacao_sessao(monitor_id, revogada, sem_autorizacao, expira_em);
CREATE INDEX idx_autorizacao_exp ON autorizacao_sessao(experiencia_id);

CREATE INDEX idx_mov_qtd_tipo_data ON movimentacao_quantidade(item_tipo_id, data);
CREATE INDEX idx_mov_qtd_exp ON movimentacao_quantidade(experiencia_id);

CREATE INDEX idx_auditoria_enviado ON auditoria(enviado_syslog);
CREATE INDEX idx_auditoria_alerta ON auditoria(alerta_central);
CREATE INDEX idx_auditoria_escola_alerta ON auditoria(escola_id, alerta_central);
CREATE INDEX idx_auditoria_rec_aud ON auditoria_reconhecimento(auditoria_id);

CREATE INDEX idx_sync_quarentena_escola ON sync_quarentena(escola_id, resolvida);
CREATE INDEX idx_leitura_pendente ON leitura(consumida, id);
CREATE INDEX idx_leitura_escola_pendente ON leitura(escola_id, consumida, id);
