-- =====================================================================
-- 20 - Triggers de emprestimo / devolucao e imutabilidade de registro
-- =====================================================================

-- So empresta item 'disponivel', em aula 'aberta' (se vinculada) e respeitando permite_casa
CREATE TRIGGER trg_emprestimo_so_se_disponivel
BEFORE INSERT ON emprestimo_aberto
BEGIN
    SELECT RAISE(ABORT, 'Item não está disponível para empréstimo')
    WHERE (SELECT estado FROM item_fisico WHERE id = NEW.item_fisico_id) <> 'disponivel';

    SELECT RAISE(ABORT, 'Experiência não está aberta para empréstimo')
    WHERE NEW.experiencia_id IS NOT NULL
      AND (SELECT status FROM experiencia WHERE id = NEW.experiencia_id) <> 'aberta';

    SELECT RAISE(ABORT, 'Este tipo de item não permite empréstimo para casa')
    WHERE NEW.modalidade = 'casa'
      AND (SELECT t.permite_casa
           FROM item_fisico f JOIN item_tipo t ON t.id = f.item_tipo_id
           WHERE f.id = NEW.item_fisico_id) = 0;
END;

-- Ao emprestar: item passa a 'emprestado'
CREATE TRIGGER trg_emprestimo_atualiza_estado
AFTER INSERT ON emprestimo_aberto
BEGIN
    UPDATE item_fisico SET estado = 'emprestado', atualizado_em = NEW.data_emprestimo
    WHERE id = NEW.item_fisico_id;
END;

-- Ao devolver (DELETE do emprestimo aberto): item volta a 'disponivel'
-- (ou vira 'removido' se havia sido marcado como removido_pendente)
CREATE TRIGGER trg_devolucao_atualiza_estado
AFTER DELETE ON emprestimo_aberto
BEGIN
    UPDATE item_fisico
    SET estado = CASE WHEN estado = 'removido_pendente' THEN 'removido' ELSE 'disponivel' END,
        atualizado_em = datetime('now','localtime')
    WHERE id = OLD.item_fisico_id;
END;

-- Contador de itens em aberto por experiencia
CREATE TRIGGER trg_emprestimo_incrementa_qntd
AFTER INSERT ON emprestimo_aberto
WHEN NEW.experiencia_id IS NOT NULL
BEGIN
    UPDATE experiencia
    SET qntd_itens_abertos = qntd_itens_abertos + 1
    WHERE id = NEW.experiencia_id;
END;

CREATE TRIGGER trg_devolucao_decrementa_qntd
AFTER DELETE ON emprestimo_aberto
WHEN OLD.experiencia_id IS NOT NULL
BEGIN
    UPDATE experiencia
    SET qntd_itens_abertos = MAX(qntd_itens_abertos - 1, 0)
    WHERE id = OLD.experiencia_id;
END;

CREATE TRIGGER trg_emprestimo_atualiza_exp
AFTER UPDATE OF experiencia_id ON emprestimo_aberto
WHEN OLD.experiencia_id IS NOT NEW.experiencia_id
BEGIN
    UPDATE experiencia
    SET qntd_itens_abertos = MAX(qntd_itens_abertos - 1, 0)
    WHERE id = OLD.experiencia_id;
    UPDATE experiencia
    SET qntd_itens_abertos = qntd_itens_abertos + 1
    WHERE id = NEW.experiencia_id;
END;

-- Item com emprestimo aberto nao pode ser apagado fisicamente
CREATE TRIGGER trg_bloqueia_delete_item_emprestado
BEFORE DELETE ON item_fisico
WHEN (SELECT COUNT(*) FROM emprestimo_aberto WHERE item_fisico_id = OLD.id) > 0
BEGIN
    SELECT RAISE(ABORT, 'Item em empréstimo aberto não pode ser removido; marque removido_pendente');
END;

-- Log de movimentacoes (registro) e estritamente imutavel (append-only, SEC-13)
CREATE TRIGGER trg_registro_imutavel_update
BEFORE UPDATE ON registro
BEGIN
    SELECT RAISE(ABORT, 'Registro e imutavel');
END;

CREATE TRIGGER trg_registro_imutavel_delete
BEFORE DELETE ON registro
BEGIN
    SELECT RAISE(ABORT, 'Registro e imutavel');
END;
