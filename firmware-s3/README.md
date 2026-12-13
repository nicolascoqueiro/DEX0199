# Firmware Estação Óptica (`ESP32-S3-CAM` — v3.0 Link Serial 1-Fio)

Firmware universal (um único binário para todas as 15 escolas públicas do DF + UnB) responsável pela leitura contínua de **QR Codes** na estação óptica `ESP32-S3-CAM` (OV2640 + `quirc` em FPU `float32`) e envio direto à CYD por **1 único fio UART** com checksum XOR-8 (`dex_link.h`).

## Arquitetura v3.0 (Wi-Fi 100% Desligado em Operação)
- **Zero configuração por escola:** sem SSID, sem senha Wi-Fi, sem URL do servidor e sem API Key na S3.
- **Wi-Fi desligado no boot (`WiFi.mode(WIFI_OFF)`):** elimina stream aberto na rede escolar, split-brain de canal, crosstalk entre totens e reduz significativamente aquecimento/consumo.
- **Resolução adaptativa:** captura `GRAYSCALE` em **VGA (640×480)** quando `OPI PSRAM` está habilitada (lê etiquetas de 20–30 mm com ≥3,3 px/módulo) com fallback automático para **QVGA (320×240)** sem PSRAM.
- **Idle throttle por detector de movimento (SAD 16×12):** opera a ~4 FPS (250 ms) parado e acelera instantaneamente para ~15 FPS (30 ms) ao aproximar mão/etiqueta.
- **Auto-recovery da câmera + Watchdog (`esp_task_wdt`):** reinicializa a OV2640 automaticamente após 15 falhas consecutivas de captura.

## Ligação Física com a CYD (2 fios: Sinal + GND)
| ESP32-S3 (`ESP32S3_EYE` / `N16R8`) | XIAO ESP32S3 | CYD (`P3` / `GND`) | Função |
| :--- | :--- | :--- | :--- |
| `GPIO 1` (`S3_UART_TX_PIN`) | `GPIO 43` (`D6`) | `P3 GPIO 35` (`RX`) | Link Serial `115200 8N1` (`$QR` / `$HB`) |
| `GND` | `GND` | `GND` | Referência comum obrigatória |
| `GPIO 2` (`S3_LED_ILLUM_PIN`) | `GPIO 2` (`D1`) | — | LED branco difusor do berço (via resistor/transistor) |
| `GPIO 0` (`BOOT`) | `GPIO 0` (`BOOT`) | — | Segurar 3 s ativa Modo Calibração SoftAP |
| `GPIO 48` (WS2812 RGB) | `GPIO 21` (LED) | — | LED de status (verde = QR lido, azul piscando = calibração) |

## Protocolo Serial (`dex_link.h`)
- **Leitura QR:** `$QR,<seq>,<codigo>*<HH>\n` (payload sanitizado ASCII imprimível, 1..64 bytes, checksum XOR-8 em hex maiúsculo).
- **Heartbeat (a cada 5 s):** `$HB,<cam_ok>,<frames>,<temp_c>*<HH>\n`.

## Modo Calibração de Foco (Manutenção)
1. **Segure o botão `BOOT` (`GPIO 0`) por 3 segundos** (o LED de status passa a piscar rápido em azul).
2. Conecte o celular no SoftAP local **`DEX-CAM-CAL`** (senha **`dexcal0199`**) e acesse **`http://192.168.4.1/`**.
3. Ajuste o foco da lente vendo o preview `/capture` em tempo real e a leitura de teste do QR.
4. Toque em **Concluir e Desligar Wi-Fi** (ou pressione `BOOT` novamente, ou aguarde o timeout automático de **5 minutos**): a S3 volta imediatamente para `WiFi.mode(WIFI_OFF)`.

## Bibliotecas e Configurações na Arduino IDE
- **Biblioteca externa necessária:** apenas `ArduinoJson` (v7 — Benoit Blanchon).
- **Board:** `ESP32S3 Dev Module`
- **PSRAM:** **`OPI PSRAM`** (habilita captura **VGA 640×480** e alocação `quirc` em PSRAM)
- **USB CDC On Boot:** `Enabled`
- **Partition Scheme:** `Default 4MB` ou `Huge APP`
- Se usar outro modelo de placa, selecione em [config.h](config.h) (`CAMERA_MODEL_ESP32S3_EYE`, `CAMERA_MODEL_XIAO_ESP32S3` ou `CAMERA_MODEL_ESP32S3_CAM_LCD`).
