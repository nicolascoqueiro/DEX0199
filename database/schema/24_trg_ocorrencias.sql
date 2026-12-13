-- =====================================================================
-- 24 - Ocorrencias: efeitos sobre itens individuais e por quantidade
-- Corrige DB-02, DB-03, DB-05, DB-07.
-- Nota: abatimento FIFO de 'encontrado' por quantidade e feito em
-- transacao na camada de servico (servicos.py).
-- =====================================================================

-- Bloqueia ocorrencia em item removido/removido_pendente e dano/perda em item ja perdido (DB-05)
CREATE TRIGGER trg_ocorrencia_bloqueia_removido
BEFORE INSERT ON ocorrencia
WHEN NEW.item_fisico_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Não é possível registrar ocorrência em item removido')
    WHERE (SELECT estado FROM item_fisico WHERE id = NEW.item_fisico_id) IN ('removido', 'removido_pendente');

    SELECT RAISE(ABORT, 'Item já está marcado como perdido; registre como encontrado antes de nova ocorrência')
    WHERE NEW.tipo IN ('danificado', 'perdido', 'furto')
      AND (SELECT estado FROM item_fisico WHERE id = NEW.item_fisico_id) = 'perdido';
END;

-- 'encontrado' so faz sentido para item individual que esta 'perdido'
CREATE TRIGGER trg_ocorrencia_encontrado_valida
BEFORE INSERT ON ocorrencia
WHEN NEW.tipo = 'encontrado' AND NEW.item_fisico_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Só é possível registrar como encontrado um item marcado como perdido')
    WHERE (SELECT estado FROM item_fisico WHERE id = NEW.item_fisico_id) <> 'perdido';
END;

-- Item individual com emprestimo aberto precisa ter o emprestimo encerrado
-- antes de virar manutencao/perdido (feito pela aplicacao com registro 'baixa_ocorrencia')
CREATE TRIGGER trg_ocorrencia_exige_emprestimo_fechado
BEFORE INSERT ON ocorrencia
WHEN NEW.item_fisico_id IS NOT NULL AND NEW.tipo IN ('danificado','perdido','furto')
BEGIN
    SELECT RAISE(ABORT, 'Encerre o empréstimo aberto antes de registrar a ocorrência')
    WHERE (SELECT COUNT(*) FROM emprestimo_aberto WHERE item_fisico_id = NEW.item_fisico_id) > 0;
END;

-- Atualiza o estado do item individual (nunca ressuscita item removido - DB-05)
CREATE TRIGGER trg_ocorrencia_individual_atualiza_item
AFTER INSERT ON ocorrencia
WHEN NEW.item_fisico_id IS NOT NULL
BEGIN
    UPDATE item_fisico
    SET estado = CASE NEW.tipo
        WHEN 'danificado' THEN 'manutencao'
        WHEN 'perdido' THEN 'perdido'
        WHEN 'encontrado' THEN 'disponivel'
        WHEN 'furto' THEN 'perdido'
        ELSE estado
    END,
    atualizado_em = NEW.data
    WHERE id = NEW.item_fisico_id
      AND estado NOT IN ('removido', 'removido_pendente');
END;

-- Item individual encontrado resolve as ocorrencias de perda abertas
CREATE TRIGGER trg_encontro_individual
AFTER INSERT ON ocorrencia
WHEN NEW.tipo = 'encontrado' AND NEW.item_fisico_id IS NOT NULL
BEGIN
    UPDATE ocorrencia
    SET quantidade_resolvida = quantidade,
        status_resolucao = 'resolvida',
        resolvida_em = NEW.data,
        resolvida_por = NEW.registrado_por,
        resolucao = 'Item encontrado'
    WHERE item_fisico_id = NEW.item_fisico_id
      AND tipo IN ('perdido','furto')
      AND status_resolucao <> 'resolvida'
      AND id <> NEW.id;

    UPDATE ocorrencia
    SET quantidade_resolvida = quantidade,
        status_resolucao = 'resolvida',
        resolvida_em = COALESCE(resolvida_em, NEW.data),
        resolvida_por = COALESCE(resolvida_por, NEW.registrado_por)
    WHERE id = NEW.id AND status_resolucao <> 'resolvida';
END;

-- Ocorrencias por quantidade exigem controla_quantidade = 1 (DB-07)
CREATE TRIGGER trg_ocorrencia_quantidade_tipo_valida
BEFORE INSERT ON ocorrencia
WHEN NEW.item_tipo_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Tipo de item não é controlado por quantidade')
    WHERE (SELECT controla_quantidade FROM item_tipo WHERE id = NEW.item_tipo_id) <> 1;
END;

-- Valida saldo disponivel para danificado/perdido/furto por quantidade
CREATE TRIGGER trg_ocorrencia_quantidade_valida
BEFORE INSERT ON ocorrencia
WHEN NEW.item_tipo_id IS NOT NULL AND NEW.tipo IN ('danificado','perdido','furto')
BEGIN
    SELECT RAISE(ABORT, 'Quantidade da ocorrência maior que a disponível em estoque')
    WHERE (SELECT qntd_disponivel FROM item_tipo WHERE id = NEW.item_tipo_id) < NEW.quantidade;
END;

-- Valida saldo perdido/furtado em aberto para 'encontrado' por quantidade (DB-02/DB-03)
CREATE TRIGGER trg_ocorrencia_encontrado_quantidade_valida
BEFORE INSERT ON ocorrencia
WHEN NEW.item_tipo_id IS NOT NULL AND NEW.tipo = 'encontrado'
BEGIN
    SELECT RAISE(ABORT, 'Quantidade encontrada excede o saldo perdido/furtado em aberto')
    WHERE COALESCE((
        SELECT SUM(quantidade - quantidade_resolvida)
        FROM ocorrencia
        WHERE item_tipo_id = NEW.item_tipo_id
          AND tipo IN ('perdido', 'furto')
          AND status_resolucao <> 'resolvida'
    ), 0) < NEW.quantidade;
END;

-- Atualiza o estoque de itens controlados por quantidade
CREATE TRIGGER trg_ocorrencia_quantidade_atualiza_tipo
AFTER INSERT ON ocorrencia
WHEN NEW.item_tipo_id IS NOT NULL
BEGIN
    UPDATE item_tipo
    SET qntd_disponivel = CASE NEW.tipo
        WHEN 'danificado' THEN qntd_disponivel - NEW.quantidade
        WHEN 'perdido' THEN qntd_disponivel - NEW.quantidade
        WHEN 'furto' THEN qntd_disponivel - NEW.quantidade
        WHEN 'encontrado' THEN MIN(qntd_total, qntd_disponivel + NEW.quantidade)
        ELSE qntd_disponivel
    END,
    atualizado_em = NEW.data
    WHERE id = NEW.item_tipo_id;
END;
