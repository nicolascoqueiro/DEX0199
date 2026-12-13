# Firmware Terminal Kiosk (`ESP32-2432S028R` / CYD — v3.0)

Firmware universal (um único binário para todas as 15 escolas públicas do DF + UnB, sem precisar recompilar por escola) para o Terminal Kiosk CYD 2.8" com operação **Offline-First**, **Link Serial 1-Fio** vindo da `ESP32-S3-CAM`, **Provisionamento por Portal Cativo (NVS `Preferences`)** e uso completo dos recursos nativos da placa.

## Destaques v3.0
- **Zero recompilação por escola:** toque em **`CFG`** na tela inicial (ou segure o botão **`BOOT` / `GPIO 0`** por 3 s) para abrir a tela de Manutenção com:
  1. **Portal Cativo Wi-Fi (`DEX0199-SETUP` / senha `dex0199setup`, `http://192.168.4.1/`)** para configurar Wi-Fi 1/2, URL do servidor, API Key, Device ID e ID da Escola direto pelo celular;
  2. **Calibração interativa de Touch (4 pontos)** salva na NVS.
- **Link Serial 1-Fio S3 → CYD (`Serial2` no conector `P3` `GPIO 35`, `115200 8N1`):** recebe `$QR` e `$HB` com checksum XOR-8 (`dex_link.h`), eliminando ESP-NOW, split-brain de canal e crosstalk entre totens.
- **Recursos nativos da CYD aproveitados:**
  - Amplificador de áudio onboard **`SC8002B` (`GPIO 26`)**: bipes distintos para sucesso, erro e alerta;
  - LED RGB onboard (`GPIO 4 / 16 / 17`, ativo-LOW): verde (OK), vermelho (erro), azul (sync), âmbar (offline);
  - Backlight PWM (`GPIO 21`, 5 kHz): dimmer automático para 25% após 60 s ocioso;
  - Botão `BOOT` (`GPIO 0`): acesso rápido à manutenção.
- **Blindagem de hardware e dados:**
  - `TFT_eSPI` fixado em **`USE_HSPI_PORT`** em [User_Setup.h](User_Setup.h) (evita conflito com Touch no `VSPI`);
  - Touch `XPT2046` sem IRQ no `GPIO 36` (evita Errata §3.11), mediana de 3 amostras, filtro de pressão `Z ∈ [450, 3800]` e **release-debounce ≥ 80 ms**;
  - Barramento I2C `CN1` (`50 kHz`, timeout `50 ms`) com recovery automático de 9 pulsos em `SCL`;
  - LittleFS com **UUID v4 real (`esp_fill_random`)**, recovery de `.tmp`, anti-poison-pill (`/deadletter.jsonl`), streaming de snapshot + `ETag/304`, e persistência de conferência (`/conferencia.json`).
- **Acessibilidade e sala de aula:** Devolução Expressa na tela inicial (quando habilitada no snapshot), troca rápida de usuário, feedback opcional (`PULAR`), paleta alto-contraste amigável a daltonismo com prefixos `[OK]` / `[ERRO]` / `[!]`.

## Bibliotecas Necessárias (Arduino IDE)
Instale pelo **Gerenciador de Bibliotecas**:
- `TFT_eSPI` (Bodmer)
- `XPT2046_Touchscreen` (Paul Stoffregen)
- `Adafruit PN532` + `Adafruit BusIO`
- `RTClib` (Adafruit)
- `ArduinoJson` (v7 — Benoit Blanchon)

(`WiFi`, `HTTPClient`, `WebServer`, `DNSServer`, `Preferences` e `LittleFS` já acompanham o pacote **esp32 by Espressif Systems** v2.x ou v3.x.)

> **Importante (`TFT_eSPI`):** substitua `Documents\Arduino\libraries\TFT_eSPI\User_Setup.h` pelo arquivo [User_Setup.h](User_Setup.h) desta pasta (contém `#define USE_HSPI_PORT` e bloco opcional para placas `CYD2USB` com `ST7789`).

## Partições (Flash 4 MB — Dual OTA + >1 MB LittleFS)
Esta pasta inclui [partitions.csv](partitions.csv) (`nvs` 20K, `otadata` 8K, `app0` 1472K, `app1` 1472K, `littlefs` 1088K).
- **Board:** `ESP32 Dev Module`
- **Partition Scheme:** `Custom` (usa automaticamente `partitions.csv` na pasta do sketch; alternativamente, `Huge APP (3MB No OTA/1MB SPIFFS)` também funciona graças ao fallback automático de partição no `local_store.h`).

## Pinagem CYD (`ESP32-2432S028R`)

| Conector / Periférico | Pino CYD | Ligação / Função |
| :--- | :--- | :--- |
| Display TFT (`HSPI`) | `IO12/13/14/15/2`, `BL=IO21` | Configurado em [User_Setup.h](User_Setup.h) com `USE_HSPI_PORT` |
| Touch `XPT2046` (`VSPI`) | `CS=IO33`, `MOSI=IO32`, `MISO=IO39`, `CLK=IO25` | Sem `IRQ` no `IO36` (polling filtrado + release-debounce) |
| Conector `CN1` (I2C) | `SDA=IO27`, `SCL=IO22`, `3V3`, `GND` | `PN532 V3 Red` (DIP I2C `1/0`, `0x24`) + `DS3231` (`0x68`) |
| Conector `P3` (UART RX) | `RX=IO35`, `GND` | Recebe `$QR` e `$HB` da `ESP32-S3-CAM` (`115200 8N1`) |
| Áudio onboard (`SC8002B`) | `IO26` | Alto-falante 8Ω / 0.5W no conector speaker da CYD |
| LED RGB onboard | `R=IO4`, `G=IO16`, `B=IO17` | Ativo-LOW (status visual) |
| Botão Manutenção | `IO0` (`BOOT`) | Segurar 3 s abre Manutenção (Portal Wi-Fi / Calibrar Touch) |
