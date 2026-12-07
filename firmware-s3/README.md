# Firmware Estação Óptica (`ESP32-S3` com Câmera)

Firmware responsável pela leitura contínua de **QR Codes** na estação óptica `ESP32-S3`, persistência local offline (*Store-and-Forward*) e envio automático dos códigos lidos para o servidor local ou remoto do **DEX0199**, que os repassa ao Terminal Kiosk (`CYD`).

---

## Características Principais

- **Decodificador `quirc` embutido** em `src/quirc/`: não exige instalação de bibliotecas externas de QR Code.
- **Arquitetura Dual-Core FreeRTOS:**
  - **Core 0 (`qr_task`):** captura frames em escala de cinza QVGA (`320×240`) e executa a decodificação `quirc` sem bloqueios de rede.
  - **Core 1 (`sync_task` + WebServer):** gerencia o envio assíncrono ao servidor e a interface web de diagnóstico.
- **Operação Offline com Fila Persistente (`sync_middleware.h/cpp`):**
  - Toda leitura é gravada imediatamente na Flash interna (`LittleFS`) em `/offline_queue.jsonl` antes de tentar o envio.
  - Caso o Wi-Fi ou o servidor caia, as operações ficam armazenadas e são drenadas em ordem cronológica (FIFO) assim que a conexão retornar.
- **Transporte HTTPS com Fallback Automático para HTTP (`http_transport.h/cpp`):**
  - Prioriza conexão segura `HTTPS` (`SERVER_HTTPS_PORT`) e, em caso de falha de socket/TLS, cai automaticamente para `HTTP` (`SERVER_PORT`) quando habilitado.
- **Sincronização de Relógio via NTP + Fallback de DNS (`ntp_time.h/cpp`):**
  - Prioriza servidor NTP entregue pelo DHCP da rede (Opção 42), com fallback para servidor NTP padrão e DNS padrão (`8.8.8.8` / `1.1.1.1`) caso o roteador não forneça DNS.
- **Debouncing Inteligente (`QR_COOLDOWN_MS`):** evita leituras duplicadas enquanto a etiqueta permanece diante da lente.
- **Página Web de Diagnóstico e Foco:** acesse `http://<IP_DA_S3>/` no navegador para visualizar o stream `/capture` e o JSON completo em `/api/status`.

---

## Estrutura de Módulos

- `firmware-s3.ino`: ponto principal de integração entre câmera, leitura QR, fila local, transporte HTTP/HTTPS e NTP.
- `config.h`: configurações de rede, servidor, pinagem e flags `#define` para habilitar/desabilitar módulos em testes.
- `camera_pins.h`: mapeamento de pinos para os modelos suportados de `ESP32-S3`.
- `qr_reader.h / qr_reader.cpp`: encapsulamento do `quirc`, normalização de contraste e controle de *cooldown*.
- `sync_middleware.h / sync_middleware.cpp`: fila persistente em `LittleFS` (*Write-Ahead Log* / Outbox).
- `http_transport.h / http_transport.cpp`: cliente HTTP/HTTPS com suporte a fallback e TLS.
- `ntp_time.h / ntp_time.cpp`: gerenciamento de fuso horário, NTP via DHCP/fallback e DNS padrão.

---

## Bibliotecas Necessárias (Arduino IDE)

Instale apenas:
- `ArduinoJson` (v7 — Benoit Blanchon)

(`esp_camera.h`, `WiFi.h`, `HTTPClient.h`, `WiFiClientSecure.h`, `WebServer.h` e `LittleFS.h` já fazem parte do pacote oficial **esp32 by Espressif Systems**.)

---

## Configuração Antes do Upload (`config.h`)

Edite [config.h](config.h) antes de gravar na placa:

### 1. Flags de Teste e Funcionalidades (`1` = habilitado, `0` = desabilitado)
| Flag | Descrição |
| :--- | :--- |
| `ENABLE_NTP` | Habilita a sincronização de data/hora via SNTP. |
| `ENABLE_FALLBACK_DNS` | Aplica `DEFAULT_DNS_PRIMARY` / `SECONDARY` caso o DHCP não forneça DNS. |
| `ENABLE_SERVER_SYNC` | Habilita a tarefa de envio da fila local para o servidor externo (desative para testar apenas gravação offline). |
| `ENABLE_HTTPS_FIRST` | Tenta conectar primeiro via `HTTPS` na porta `SERVER_HTTPS_PORT`. |
| `ENABLE_HTTP_FALLBACK` | Se o `HTTPS` falhar por erro de rede/TLS, tenta automaticamente via `HTTP` na `SERVER_PORT`. |
| `HTTPS_ALLOW_INSECURE` | `1` ignora validação de certificado CA (ideal para testes/certificado autoassinado); `0` exige certificado válido. |

### 2. Rede, NTP e Servidor
- **Wi-Fi (DHCP):** `WIFI_SSID` e `WIFI_PASS` (a placa obtém IP, gateway e máscara automaticamente via DHCP).
- **NTP & DNS:** `DEFAULT_NTP_SERVER` (`"pool.ntp.org"`), `NTP_TIMEZONE` (`"BRT3"`), `DEFAULT_DNS_PRIMARY` (`"8.8.8.8"`) e `DEFAULT_DNS_SECONDARY` (`"1.1.1.1"`).
- **Servidor:**
  - `SERVER_HOST`: IP local (ex.: `"192.168.1.100"`) ou domínio na internet (ex.: `"api.seudominio.com.br"`).
  - `SERVER_PORT`: porta HTTP (padrão `8000` local ou `80` web).
  - `SERVER_HTTPS_PORT`: porta HTTPS (padrão `443`).
  - `API_KEY` e `DEVICE_ID`.
- **Sincronização Offline:** `SYNC_RETRY_MS` (intervalo em ms entre tentativas de drenar a fila pendente).

### 3. Modelo da Placa `ESP32-S3`
Deixe descomentado apenas o modelo correspondente à sua placa:
- `CAMERA_MODEL_ESP32S3_EYE` (padrão — Freenove ESP32-S3-WROOM CAM, ESP32-S3-EYE e módulos N16R8-CAM);
- `CAMERA_MODEL_XIAO_ESP32S3` (Seeed Studio XIAO ESP32S3 Sense);
- `CAMERA_MODEL_ESP32S3_CAM_LCD`.

---

## Configurações Recomendadas na Arduino IDE
- **Board:** `ESP32S3 Dev Module`
- **PSRAM:** `OPI PSRAM` (se sua placa possuir PSRAM de 8MB, como N16R8; caso não possua, `Disabled` também funciona)
- **USB CDC On Boot:** `Enabled` (para visualizar os logs no Monitor Serial pela USB nativa)
- **Partition Scheme:** `Huge APP (3MB No OTA/1MB SPIFFS)` ou `Default 4MB with spiffs` (necessário reservar partição de sistema de arquivos para o `LittleFS` da fila offline)

---

## Integração com o Servidor Python (`dex_server.py`)

### Endpoints Utilizados
1. **`POST /api/camera/leitura`** — enviado a cada QR Code decodificado (ou drenado da fila offline):
   ```json
   {
     "dispositivo": "s3-01",
     "codigo": "CONTEUDO_DO_QR",
     "origem": "qr",
     "event_id": "18492014",
     "offline_delay_ms": 0
   }
   ```
2. **`POST /api/dispositivos/heartbeat`** — enviado a cada `15s` para manter o status online no painel web.

### Melhorias Recomendadas no Servidor Python (Opcional / Compatível)
O firmware **já funciona** com o servidor atual sem alterações obrigatórias (desde que o endpoint ignore campos extras no JSON). Porém, para aproveitar 100% da consistência offline no `dex_server.py`:
- **Idempotência por `event_id`:** salvar `(dispositivo, event_id)` com restrição `UNIQUE` no SQLite. Assim, se o servidor gravar uma leitura mas a resposta `HTTP 200` se perder na rede e o ESP32 reenviar o item da fila, o servidor responde `200 OK` sem duplicar o registro.
- **Cálculo de Timestamp Real:** usar `offline_delay_ms` (diferença entre o momento da leitura e o momento da sincronização) subtraído do horário de recebimento no servidor para reconstruir o instante exato em que o QR foi lido offline.
- **Endpoint em Lote (`Batch`) *(futuro)*:** caso o dispositivo passe meses/anos desconectado acumulando milhares de leituras, um endpoint `POST /api/camera/leitura/batch` acelera a drenagem da fila na reconexão.