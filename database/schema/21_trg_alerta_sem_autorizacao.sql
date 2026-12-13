-- =====================================================================
-- 21 - Alerta: emprestimo feito por monitor sem autorizacao de professor
-- Propaga relogio_confiavel e escola_id (DB-01).
-- =====================================================================

CREATE TRIGGER trg_alerta_sem_autorizacao
AFTER INSERT ON registro
WHEN NEW.tipo = 'emprestimo'
  AND NEW.autorizador_id IS NULL
  AND (SELECT tipo FROM usuario WHERE id = NEW.usuario_id) = 'monitor'
BEGIN
    INSERT INTO auditoria (data, recebido_em, escola_id, usuario_id, evento, detalhe, relogio_confiavel, alerta_central)
    VALUES (
        NEW.data,
        datetime('now','localtime'),
        COALESCE(
            (SELECT escola_id FROM item_fisico WHERE id = NEW.item_fisico_id),
            (SELECT escola_id FROM item_tipo WHERE id = NEW.item_tipo_id),
            (SELECT escola_id FROM experiencia WHERE id = NEW.experiencia_id),
            (SELECT escola_id FROM usuario WHERE id = NEW.usuario_id),
            1
        ),
        NEW.usuario_id,
        'emprestimo_sem_autorizacao',
        json_object('registro_id', NEW.id, 'item_fisico_id', NEW.item_fisico_id,
                    'item_tipo_id', NEW.item_tipo_id, 'experiencia_id', NEW.experiencia_id),
        NEW.relogio_confiavel,
        1
    );
END;
