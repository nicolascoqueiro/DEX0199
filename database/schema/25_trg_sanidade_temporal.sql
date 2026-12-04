-- =====================================================================
-- 25 - Sanidade temporal: rejeita datas absurdas (RTC/NTP desajustado)
-- Permite eventos offline antigos (ate 90 dias) e eventos com
-- relogio_confiavel = 0 (quando o RTC nao estava ajustado).
-- =====================================================================

CREATE TRIGGER trg_data_sanidade_registro
BEFORE INSERT ON registro
WHEN NEW.relogio_confiavel = 1
  AND (NEW.data > datetime('now','localtime','+1 day')
       OR NEW.data < datetime('now','localtime','-90 days'))
BEGIN
    SELECT RAISE(ABORT, 'Data fora da janela de sanidade — verifique RTC/NTP');
END;

CREATE TRIGGER trg_data_sanidade_auditoria
BEFORE INSERT ON auditoria
WHEN NEW.relogio_confiavel = 1
  AND (NEW.data > datetime('now','localtime','+1 day')
       OR NEW.data < datetime('now','localtime','-90 days'))
BEGIN
    SELECT RAISE(ABORT, 'Data fora da janela de sanidade — verifique RTC/NTP');
END;
