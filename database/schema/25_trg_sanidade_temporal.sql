-- =====================================================================
-- 25 - Sanidade temporal (DB-04 + SEC-09)
-- Bloqueia datas futuras impossiveis (> +1 dia) SEMPRE, mesmo quando
-- relogio_confiavel = 0 (impede ataque de log-pinning em 2099).
-- Quando relogio_confiavel = 1, aceita ate 365 dias no passado (ferias).
-- =====================================================================

CREATE TRIGGER trg_data_sanidade_registro
BEFORE INSERT ON registro
WHEN NEW.data NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
  OR NEW.data > datetime('now','localtime','+1 day')
  OR (NEW.relogio_confiavel = 1 AND NEW.data < datetime('now','localtime','-365 days'))
BEGIN
    SELECT RAISE(ABORT, 'Data fora da janela de sanidade — verifique RTC/NTP');
END;

CREATE TRIGGER trg_data_sanidade_auditoria
BEFORE INSERT ON auditoria
WHEN NEW.data NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
  OR NEW.data > datetime('now','localtime','+1 day')
  OR (NEW.relogio_confiavel = 1 AND NEW.data < datetime('now','localtime','-365 days'))
BEGIN
    SELECT RAISE(ABORT, 'Data fora da janela de sanidade — verifique RTC/NTP');
END;

CREATE TRIGGER trg_data_sanidade_mov_qtd
BEFORE INSERT ON movimentacao_quantidade
WHEN NEW.data NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
  OR NEW.data > datetime('now','localtime','+1 day')
  OR (NEW.relogio_confiavel = 1 AND NEW.data < datetime('now','localtime','-365 days'))
BEGIN
    SELECT RAISE(ABORT, 'Data fora da janela de sanidade — verifique RTC/NTP');
END;

CREATE TRIGGER trg_data_sanidade_ocorrencia
BEFORE INSERT ON ocorrencia
WHEN NEW.data NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'
  OR NEW.data > datetime('now','localtime','+1 day')
  OR (NEW.relogio_confiavel = 1 AND NEW.data < datetime('now','localtime','-365 days'))
BEGIN
    SELECT RAISE(ABORT, 'Data fora da janela de sanidade — verifique RTC/NTP');
END;
