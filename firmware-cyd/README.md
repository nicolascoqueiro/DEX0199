# Firmware do Terminal Kiosk (`ESP32-2432S028R` / CYD — v3.0)

Firmware universal (binário único provisionável sem recompilação por unidade escolar) para o Terminal Kiosk **CYD 2.8"**, com operação **offline-first**, **link serial UART 1-fio** proveniente da `ESP32-S3-CAM`, **provisionamento via Portal Cativo (NVS `Preferences`)** e aproveitamento integral dos periféricos nativos da placa.

## Especificações Técnicas v3.0

- **Provisionamento sem recompilação:** mantenha pressionado o botão físico `BOOT` (`GPIO 0`) por `3 s` para acessar o menu de manutenção com:
  1. **Portal Cativo Wi-Fi (`DEX0199-SETUP`, senha `dex0199setup`, `http://192.168.4.1/`):** configuração de redes Wi-Fi primária/secundária, `SERVER_URL`, `API_KEY`, `DEVICE_ID` e `escola_id`;
  2. **Calibração interativa do touchscreen (4 pontos):** persistida em NVS.
- **Link Serial 1-Fio S3 -> CYD (`Serial2` no conector `P3 / GPIO 35`, `115200 8N1`):** recepção de frames `$QR` e `$HB` validados por checksum XOR-8 ([dex_link.h](dex_link.h)), eliminando ESP-NOW, conflito de canal e *crosstalk*.
- **Periféricos nativos utilizados:**
  - Amplificador de áudio onboard **`SC8002B` (`GPIO 26`)**: geração tonal via `ledcWriteTone` para confirmação, erro e alerta — compatível com **Buzzer Passivo `5 V` (Kit GE1 Caixa 1) + resistor `100 Ω` (Caixa 2)** ou **Mini Alto-Falante `8 Ω / 0,5 W`**;
  - LED RGB onboard (`GPIO 4 / 16 / 17`, ativo-LOW): verde (OK), vermelho (erro), azul (sincronização), âmbar (offline);
  - Backlight PWM (`GPIO 21`, `5 kHz`): atenuação automática para `25%` após `60 s` de inatividade;
  - Botão `BOOT` (`GPIO 0`): acesso físico direto à manutenção.
- **Confiabilidade de hardware e armazenamento:**
  - `TFT_eSPI` configurado em **`USE_HSPI_PORT`** em [User_Setup.h](User_Setup.h) (evita conflito com o controlador Touch no `VSPI`);
  - Touch `XPT2046` sem IRQ no `GPIO 36` (contorna Errata ESP32 §3.11), mediana de 3 amostras, filtro de pressão `Z` em `[450, 3800]` e *release-debounce* `>= 80 ms`;
  - Barramento I2C `CN1` (`50 kHz`, timeout `50 ms`) com rotina automática de recuperação de 9 pulsos em `SCL`;
  - `LittleFS` com **UUID v4 via TRNG (`esp_fill_random`)**, recuperação atômica `.tmp`, quarentena local anti-*poison-pill* (`/deadletter.jsonl`), streaming de snapshot com `ETag/304` e persistência de conferência (`/conferencia.json`).
- **Usabilidade e acessibilidade:** Devolução Expressa na tela inicial (quando habilitada no snapshot), troca rápida de operador, feedback opcional (`PULAR`) e paleta de alto contraste com prefixos textuais `[OK]`, `[ERRO]` e `[!]`.

## Bibliotecas Necessárias (Arduino IDE)

Instale pelo **Gerenciador de Bibliotecas**:
- `TFT_eSPI` (Bodmer)
- `XPT2046_Touchscreen` (Paul Stoffregen)
- `Adafruit PN532` + `Adafruit BusIO`
- `RTClib` (Adafruit)
- `ArduinoJson` (v7 — Benoit Blanchon)

As bibliotecas `WiFi`, `HTTPClient`, `WebServer`, `DNSServer`, `Preferences` e `LittleFS` integram o pacote **esp32 by Espressif Systems** (v2.x ou v3.x).

> **Configuração obrigatória da `TFT_eSPI`:** substitua `Documents\Arduino\libraries\TFT_eSPI\User_Setup.h` pelo arquivo [User_Setup.h](User_Setup.h) desta pasta (inclui `#define USE_HSPI_PORT` e bloco opcional `ST7789_DRIVER` para revisões `CYD2USB`).

## Tabela de Partições (Flash 4 MB — Dual OTA + `> 1 MB` LittleFS)

Esta pasta inclui [partitions.csv](partitions.csv) (`nvs` 20 KB, `otadata` 8 KB, `app0` 1472 KB, `app1` 1472 KB, `littlefs` 1088 KB).
- **Board:** `ESP32 Dev Module`
- **Partition Scheme:** `Custom` (utiliza automaticamente `partitions.csv` na pasta do sketch; alternativamente, `Huge APP (3MB No OTA/1MB SPIFFS)` é suportado pelo fallback automático de partição em [local_store.h](local_store.h)).

## Pinagem CYD (`ESP32-2432S028R`)

| Conector / Periférico | Pino CYD | Ligação / Função |
| :--- | :--- | :--- |
| Display TFT (`HSPI`) | `IO12/13/14/15/2`, `BL=IO21` | Configurado em [User_Setup.h](User_Setup.h) com `USE_HSPI_PORT` |
| Touch `XPT2046` (`VSPI`) | `CS=IO33`, `MOSI=IO32`, `MISO=IO39`, `CLK=IO25` | Sem `IRQ` no `IO36` (polling filtrado + *release-debounce*) |
| Conector `CN1` (I2C) | `SDA=IO27`, `SCL=IO22`, `3V3`, `GND` | `DS3231` (`0x68`, `VCC` em `3V3`, sem `R4`) + `PN532 V3 Red` (DIP I2C `1/0`, `0x24`, `VCC` em `+5V_SYS`) |
| Conector `P3` (UART RX) | `RX=IO35`, `GND` | Recebe `$QR` e `$HB` da `ESP32-S3-CAM` (`115200 8N1`) |
| Conector `P1` (Energia) | `VIN (+5V)`, `GND` | Entrada `+5V_SYS` da placa de proteção (desconectar fonte ao gravar via USB) |
| Áudio onboard (`SC8002B`) | `IO26` (`SPK`) | Buzzer passivo `5 V` (Kit GE1 Caixa 1) + resistor `100 Ω` (Caixa 2), ou alto-falante `8 Ω / 0,5 W` |
| LED RGB onboard | `R=IO4`, `G=IO16`, `B=IO17` | Ativo-LOW (indicação visual de estado) |
| Botão Manutenção | `IO0` (`BOOT`) | Retenção por `3 s` abre Manutenção (Portal Wi-Fi e calibração Touch) |
