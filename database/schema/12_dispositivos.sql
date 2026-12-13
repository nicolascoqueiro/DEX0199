-- =====================================================================
-- 12 - Dispositivos (ESP32 CYD / ESP32-S3) e fila de leituras
-- Em operacao normal a S3 envia QR por UART (1 fio) para a CYD, que
-- reporta saude da camera no JSON 'info' do heartbeat. A tabela leitura
-- permanece ativa para o simulador web, testes e compatibilidade HTTP.
-- =====================================================================

CREATE TABLE dispositivo (
    id TEXT PRIMARY KEY,                  -- ex.: 'cyd-01', 's3-01'
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    tipo TEXT NOT NULL CHECK (tipo IN ('kiosk','camera','outro')),
    ip TEXT,
    firmware TEXT,
    api_key_hash TEXT,                    -- opcional: chave SHA-256 dedicada por dispositivo/escola
    ultimo_contato TEXT NOT NULL,
    info TEXT                             -- JSON livre (RSSI, heap, camera S3 UART, pendentes, etc.)
);

CREATE TABLE leitura (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    escola_id INTEGER NOT NULL DEFAULT 1 REFERENCES escola(id),
    data TEXT NOT NULL,
    dispositivo_id TEXT,
    codigo TEXT NOT NULL,
    origem TEXT NOT NULL CHECK (origem IN ('qr','nfc','manual')),
    consumida INTEGER NOT NULL DEFAULT 0 CHECK (consumida IN (0,1)),
    consumida_em TEXT
);
