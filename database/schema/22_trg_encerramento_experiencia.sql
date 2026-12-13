-- =====================================================================
-- 22 - Validacao do encerramento e transicoes de status de experiencia
-- Feedback pos-aula e OPCIONAL (nao trava a troca de turma - POL-11).
-- Bloqueia reabertura/alteracao de aulas ja encerradas ou canceladas (DB-08).
-- =====================================================================

CREATE TRIGGER trg_experiencia_encerramento_valida
BEFORE UPDATE OF status ON experiencia
WHEN NEW.status = 'encerrada' AND OLD.status <> 'encerrada'
BEGIN
    SELECT RAISE(ABORT, 'Experiência cancelada não pode ser encerrada')
    WHERE OLD.status = 'cancelada';

    SELECT RAISE(ABORT, 'Decisão de encerramento não registrada')
    WHERE NEW.decisao_encerramento IS NULL;

    SELECT RAISE(ABORT, 'Experiência tem itens em aberto; devolva ou registre pendência')
    WHERE NEW.decisao_encerramento = 'sem_pendencia'
      AND (SELECT COUNT(*) FROM emprestimo_aberto WHERE experiencia_id = NEW.id) > 0;
END;

CREATE TRIGGER trg_experiencia_cancelamento_valida
BEFORE UPDATE OF status ON experiencia
WHEN NEW.status = 'cancelada' AND OLD.status <> 'cancelada'
BEGIN
    SELECT RAISE(ABORT, 'Experiência com itens em aberto não pode ser cancelada')
    WHERE (SELECT COUNT(*) FROM emprestimo_aberto WHERE experiencia_id = NEW.id) > 0;
END;

CREATE TRIGGER trg_experiencia_bloqueia_reabertura
BEFORE UPDATE OF status ON experiencia
WHEN OLD.status IN ('cancelada', 'encerrada') AND NEW.status <> OLD.status
BEGIN
    SELECT RAISE(ABORT, 'Experiência já finalizada não pode mudar de status');
END;
