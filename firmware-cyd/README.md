# Firmware Terminal Kiosk (`ESP32-2432S028` / CYD) — v2.1 Offline-First

Firmware responsável pela interface touchscreen (`2.8"`), leitura de crachás e tags NFC (`PN532`), relógio de precisão (`DS3231`), recepção direta de QR Codes da câmera `ESP32-S3` via **ESP-NOW bidirecional com ACK**, persistência offline em **`LittleFS`** e sincronização automática (`HTTP` local ou `HTTPS` na nuvem) com o servidor do **DEX0199**.

> [!CAUTION]
> **Segurança elétrica ao gravar:** **SEMPRE desconecte a fonte `12V` (Jack P4) e desligue a chave `KCD1` das pilhas** antes de conectar o cabo USB ao computador. Nunca alimente a CYD simultaneamente pelo Buck `MP1584EN` (`P1: VIN`) e pela porta USB do PC.

## Bibliotecas Necessárias (Arduino IDE)

Instale pelo **Gerenciador de Bibliotecas**:
- `TFT_eSPI` (Bodmer)
- `XPT2046_Touchscreen` (Paul Stoffregen)
- `Adafruit PN532` + `Adafruit BusIO`
- `RTClib` (Adafruit)
- `ArduinoJson` (v7 — Benoit Blanchon)

> **Importante (`TFT_eSPI`):** substitua `Documents\Arduino\libraries\TFT_eSPI\User_Setup.h` pelo arquivo [User_Setup.h](User_Setup.h) deste diretório. Ele já foi enxugado para carregar apenas `LOAD_GLCD` (a única fonte usada pelo firmware), economizando espaço em flash.

## Configuração (`config.h`)

Edite [config.h](config.h) antes do upload:

| Constante | Padrão | Descrição |
| :--- | :--- | :--- |
| `WIFI_SSID` / `WIFI_PASS` | `"SEU_WIFI_AQUI"` | Rede Wi-Fi principal (escola). Se vazia ou placeholder, o terminal opera 100% offline sem tentar conectar. |
| `WIFI_SSID_2` / `WIFI_PASS_2` | `""` | Rede Wi-Fi secundária opcional (ex.: hotspot do celular para sync de emergência). |
| `SERVER_URL` | `"http://192.168.1.100:8000"` | URL do servidor local ou na nuvem (`https://...`), **sem `/` no final** (barras finais são removidas automaticamente). |
| `API_KEY` | `"dex0199-chave-local"` | Chave compartilhada com o servidor (`X-Api-Key`) e com o hash do protocolo `ESP-NOW` (`dex_espnow.h`). |
| `DEVICE_ID` / `FW_VERSION` | `"cyd-01"` / `"2.1.0-offline"` | Identificador e versão reportados no painel web. |
| `TOUCH_MIN_X/MAX_X` · `TOUCH_MIN_Y/MAX_Y` | `200..3700` · `240..3800` | Calibração do touchscreen resistivo `XPT2046` em paisagem (`rotation = 1`). |
| `ENABLE_WEB_SIMULATOR` | `1` | `1` habilita polling de `GET /api/kiosk/leitura` (simulador web e fallback HTTP quando online); `0` desativa totalmente. |
| `POLL_QR_MS` | `2000` | Intervalo (ms) do polling opcional do simulador web. |
| `SYNC_INTERVAL_MS` / `SNAPSHOT_INTERVAL_MS` | `15000` / `60000` | Intervalos de envio da fila offline e atualização do catálogo local. |
| `HEARTBEAT_MS` / `WIFI_RETRY_MS` | `20000` / `30000` | Intervalos de heartbeat e tentativa de reconexão Wi-Fi. |
| `HTTP_TIMEOUT_MS` / `NFC_COOLDOWN_MS` | `5000` / `1200` | Timeout HTTP e debounce da leitura NFC. |
| `MAX_BATCH_EVENTOS` | `12` | Máximo de eventos enviados por lote em `POST /api/sync/lote`. |

### Configurações na Arduino IDE (Obrigatórias)
- **Board:** `ESP32 Dev Module`
- **Partition Scheme:** **`Huge APP (3MB No OTA/1MB SPIFFS)`** — garante ~3 MB para firmware e ~900 KB de `LittleFS` na flash interna. *(Se `LittleFS` falhar no boot, a tela exibe um aviso vermelho explícito.)*

## Armazenamento Offline (`LittleFS` — `local_store.h`)
- `/catalogo.json` — cópia local de usuários, tipos, itens, aulas e autorizações (semeado automaticamente com os mesmos dados de `demo.sql` no primeiro boot offline).
- `/fila.jsonl` — fila persistente de eventos pendentes (1 JSON por linha, com UUID + `esp_random()` e timestamp do `DS3231` ou estimado). Linhas JSON corrompidas são descartadas com segurança para evitar *poison pill*.
- `/meta.json` — contador de sequência (`seq`), último `epoch` e `tz` sincronizados.
- **Escrita atômica:** todas as gravações usam arquivos `.tmp` + `LittleFS.rename` (com fallback e recuperação automática de `.tmp` no boot em caso de queda de energia).

## Modo Offline-First, ESP-NOW e Cabeçalho
- **ESP-NOW com ACK (`dex_espnow.h`):** recebe `DexQrPacket` da `ESP32-S3` e responde imediatamente `DexAckPacket` (`13 bytes`) com o canal atual (`1` quando offline, ou canal do roteador quando conectado ao Wi-Fi).
- **Deduplicação QR:** ignora repetições do mesmo código QR por **`15 s`** (alinhado a `JANELA_LEITURA_S = 15` no servidor).
- **Cabeçalho (`desenharCabecalho`):**
  - Na tela `MENU PRINCIPAL`, o canto direito exibe o botão **`SAIR`** (o status `ON`/`OFF`, `P:N` e `AULA:ON/OFF` aparece na barra logo abaixo do cabeçalho).
  - Nas demais telas, o canto direito exibe a pílula **`PEND:N`** (quando há eventos na fila) ou **`ONLINE`** (`servidorOK` somente para respostas HTTP `2xx`) / **`OFFLINE`**.

## Pinagem Completa

> Guia ilustrado dos 20 cabos (`C01`–`C20`) e trilhas 3D em [docs/hardware/cabos_e_conexoes.md](../docs/hardware/cabos_e_conexoes.md).

### Alimentação Externa (Conector `P1` — JST 4 pinos `1.25 mm`)
*Confira sempre a serigrafia no verso do seu lote da CYD antes de plugar!*

| Pino CYD (`P1`) | Cabo (v0.3) | Origem |
| :--- | :---: | :--- |
| `VIN` (`5V`) | `C07` | Placa de energia — Borne `5V_OUT` (`5.00V` regulado pelo `MP1584EN`) |
| `GND` | `C08` | Placa de energia — Borne `GND` |
| `RX` / `TX` | — | Livres |

### Display TFT (`ILI9341_2_DRIVER` — SPI interno, `User_Setup.h`)
| Pino CYD | Função | Pino CYD | Função |
| :--- | :--- | :--- | :--- |
| `IO15` | `TFT_CS` | `IO13` | `TFT_MOSI` |
| `IO02` | `TFT_DC` | `IO12` | `TFT_MISO` |
| `IO14` | `TFT_SCLK` | `IO21` | `TFT_BL` (backlight) |

### Touchscreen (`XPT2046` — SPI dedicado interno `VSPI`)
| Pino CYD | Função | Pino CYD | Função |
| :--- | :--- | :--- | :--- |
| `IO33` | `XPT2046_CS` | `IO32` | `XPT2046_MOSI` |
| `IO36` | `XPT2046_IRQ` | `IO39` | `XPT2046_MISO` |
| `IO25` | `XPT2046_CLK` | | |

### Barramento I2C Externo (Conector `CN1` — `PN532` + `DS3231` opcional)
Configure as chaves DIP do **PN532 V3 Red** para modo **I2C** (`CH1 = 1/ON`, `CH2 = 0/OFF`).

> [!WARNING]
> **Alimente o `DS3231` (`ZS-042`) SEMPRE em `3.3V`!** Ligá-lo em `5V` com pilha `CR2032` comum (não recarregável) pode causar sobrecarga e estufamento da bateria.

| Pino CYD (`CN1`) | PN532 V3 (`0x24`) | DS3231 (`0x68`, opcional) | Função |
| :--- | :--- | :--- | :--- |
| `3V3` | `VCC` | `VCC` (**3.3V!**) | Alimentação `3.3V` |
| `GND` | `GND` | `GND` | Terra comum |
| `IO27` | `SDA / TXD` | `SDA` | Dados I2C (`TwoWire(1)`) |
| `IO22` | `SCL / RXD` | `SCL` | Clock I2C (`TwoWire(1)`) |

## Telas e Fluxos no Terminal

1. **Login por Crachá NFC (local):** valida o UID **no cache local `/catalogo.json` (`LittleFS`)**, exibe o perfil (`PROFESSOR`, `MONITOR` ou `ADMIN`) e renova o TTL deslizante (`ttl_sessao_min`) a cada toque ou leitura. Crachás não cadastrados exibem o UID na tela para cadastro no **Painel Web** (o botão **SINCRONIZAR** força envio da fila e download do snapshot).
2. **Empréstimo / Devolução:** modalidades `BANCADA` (vinculada à aula aberta) e `CASA` (exige autorização para monitores — inclusive em itens por quantidade). Lê NFC ou QR (`ESP-NOW`) e alterna automaticamente entre emprestar e devolver (incluindo devolução de `removido_pendente` → `removido`). Caixas por quantidade abrem o seletor (`-5`, `-1`, `+1`, `+5`).
3. **Gestão de Aula:** docente/admin inicia aula, autoriza monitores por crachá NFC e encerra definindo pendências e nota de feedback (`1` a `5`).
4. **Inventário & Consulta:** lista paginada do cache local (incluindo badge `[REMP]` para `removido_pendente`); aproximar NFC/QR consulta o item.
5. **Cadastrar Item (local → fila):** seleciona o tipo individual, lê NFC ou QR, atualiza `/catalogo.json` e **enfileira o evento `cadastrar` em `/fila.jsonl`** para sincronização com o servidor.
6. **Ocorrências:** registra `DANIFICADO`, `PERDIDO`, `ENCONTRADO` ou `FURTO` via NFC/QR (bloqueando `perdido`/`furto` repetido e item já `removido`).
7. **Conferência de Inventário:** inicia sessão, conta itens lidos (deduplicados por ID/código único, ignorando `perdido`/`removido` e abatendo `emprestado` lido) e encerra enfileirando para o relatório do painel web. *(Nota: o estado parcial de uma conferência em andamento é **volátil em RAM**; se a CYD reiniciar antes de tocar em `ENCERRAR`, inicie novamente.)*
