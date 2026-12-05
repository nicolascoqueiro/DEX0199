# Firmware Estação Óptica (`ESP32-S3` com Câmera) — v2.1 Offline-First

Firmware responsável pela leitura contínua de **QR Codes** na estação óptica `ESP32-S3` e envio **direto para o Terminal Kiosk (`CYD`) via rádio ESP-NOW bidirecional com ACK** — operando **100% offline** (sem Wi-Fi, roteador ou internet). Quando conectada ao Wi-Fi, também envia log/fallback ao servidor, `heartbeat` e serve uma página web de foco/diagnóstico em `http://<IP_DA_S3>/`.

> [!CAUTION]
> **Segurança elétrica ao gravar:** **SEMPRE desconecte a fonte `12V` (Jack P4) e desligue a chave `KCD1` das pilhas** antes de plugar o cabo USB-C no computador pela fenda lateral do braço.

## Características
- **Transporte primário ESP-NOW com ACK (`dex_espnow.h`):** envia `DexQrPacket` e aguarda `DexAckPacket` (`13 bytes`, timeout inicial `120 ms`). Se estiver sem Wi-Fi e não receber ACK, realiza **varredura automática de canais** (`1, 6, 11, 2..13`, `70 ms` por canal) até localizar a CYD e trava nesse canal.
- **Zero QR duplicado (`apenas_log`):** quando há Wi-Fi, envia `POST <SERVER_URL>/api/camera/leitura` com `"apenas_log": okRadio` — se a CYD já confirmou via ESP-NOW, o servidor grava apenas para histórico no painel web (não reenfileira no Kiosk); se o ACK falhou, entra na fila HTTP como **fallback automático**.
- **Decodificador `quirc` embutido** em `src/quirc/`: zero bibliotecas externas de QR Code.
- **Dual-core FreeRTOS protegido por mutex:** captura em escala de cinza **QVGA (`320×240`)** e decodificação QR em tarefa dedicada (`24 KB` de stack) no **Core 0**, enquanto `WebServer`, `heartbeat` e reconexão Wi-Fi rodam no **Core 1** — com `camMutex` (câmera) e `wifiMutex` (rádio/canais).
- **Debouncing inteligente (`QR_COOLDOWN_MS = 2500`):** evita reenvio contínuo enquanto a etiqueta permanece sob a lente.
- **Página web de diagnóstico (`http://<IP_DA_S3>/`):** preview em tempo real (`/capture`), status JSON (`/api/status`), contador **`ESP-NOW TX/ACK`** e botão *Re-ler mesmo QR* (`POST /api/qr/reset`).

## Bibliotecas Necessárias (Arduino IDE)

Instale apenas:
- `ArduinoJson` (v7 — Benoit Blanchon)

Os demais cabeçalhos são nativos do pacote oficial **esp32 by Espressif Systems**: `WiFi.h`, `WiFiClientSecure.h`, `HTTPClient.h`, `WebServer.h`, `esp_now.h`, `esp_wifi.h`, `esp_idf_version.h`, `esp_camera.h` e `img_converters.h`.

## Configuração (`config.h`)

Edite [config.h](config.h) antes do upload:
1. Configure `WIFI_SSID`, `WIFI_PASS` (opcionalmente `WIFI_SSID_2`/`WIFI_PASS_2` como fallback; se deixados vazios ou `"SEU_WIFI_AQUI"`, opera 100% offline sem tentar Wi-Fi), **`SERVER_URL`** (ex.: `"http://192.168.1.100:8000"` ou `"https://..."`, **sem `/` no final**) e `API_KEY` (deve ser **idêntica** à da CYD e do servidor para o hash ESP-NOW bater!).
2. Deixe descomentado **apenas um** modelo de placa em `config.h` (pinagens em [camera_pins.h](camera_pins.h)):
   - `CAMERA_MODEL_ESP32S3_EYE` *(padrão — Freenove ESP32-S3-WROOM CAM, ESP32-S3-EYE e clones N16R8)*;
   - `CAMERA_MODEL_XIAO_ESP32S3` *(Seeed Studio XIAO ESP32S3 Sense)*;
   - `CAMERA_MODEL_ESP32S3_CAM_LCD`.
3. Ajuste **`STATUS_LED_PIN`** e **`STATUS_LED_ACTIVE`** conforme sua placa (`-1` desativa):
   - **Freenove / ESP32-S3-EYE / N16R8:** `GPIO 2` (`HIGH`) *(padrão)*;
   - **XIAO ESP32S3 Sense:** `GPIO 21` (`LOW`, LED onboard amarelo invertido);
   - **ESP32-S3-CAM-LCD:** conferir serigrafia da placa (ou usar `-1`).
4. Intervalos padrão: `QR_COOLDOWN_MS = 2500`, `HEARTBEAT_MS = 20000`, `WIFI_RETRY_MS = 30000`, `HTTP_TIMEOUT_MS = 2000`.

## Configurações Obrigatórias na Arduino IDE
- **Board:** `ESP32S3 Dev Module`
- **PSRAM:** **`OPI PSRAM`** *(obrigatório em módulos 8 MB octal como N16R8/Freenove; sem PSRAM a captura usa apenas 1 framebuffer em DRAM e o `quirc` pode falhar por falta de memória)*
- **Partition Scheme:** **`Huge APP (3MB No OTA/1MB SPIFFS)`** *(obrigatório/recomendado — garante folga para `esp_camera` + `WiFiClientSecure` + `quirc`)*
- **USB CDC On Boot:** **`Enabled`** *(necessário para visualizar logs no Monitor Serial pela porta USB nativa)*

## Feedback do LED de Status
- **1 piscada longa (`150 ms`) no boot:** Wi-Fi conectado.
- **2 piscadas rápidas (`60 ms`):** QR lido e entregue (ACK ESP-NOW ou fallback HTTP `200`).
- **4 piscadas rápidas (`40 ms`):** QR lido, mas sem ACK da CYD e sem conexão com o servidor.

Alimentação no totem v0.3: apenas **2 fios (`C09: 5.00V` e `C10: GND`, 22 AWG, `36 cm`)** subindo pelo interior do mastro (`T3 → T4`) — detalhes em [docs/hardware/cabos_e_conexoes.md](../docs/hardware/cabos_e_conexoes.md).
