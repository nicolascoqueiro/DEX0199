# Firmware da Estação Óptica (`ESP32-S3-CAM` — v3.0 Link Serial 1-Fio)

Firmware universal (binário único sem credenciais gravadas) responsável pela leitura contínua de **QR Codes** na estação óptica `ESP32-S3-CAM` (`OV2640` + biblioteca `quirc` em FPU `float32`) e transmissão direta para a CYD por **link serial UART 1-fio** com validação XOR-8 ([dex_link.h](dex_link.h)).

## Arquitetura v3.0 (Wi-Fi Desligado em Operação Normal)

- **Zero configuração por unidade:** não armazena SSID, senha Wi-Fi, URL de servidor ou API Key.
- **Rádio Wi-Fi desativado no boot (`WiFi.mode(WIFI_OFF)`):** elimina stream de vídeo aberto na rede escolar (conformidade LGPD/ECA), evita interferência entre terminais e reduz consumo e aquecimento.
- **Resolução adaptativa:** captura em escala de cinza (`GRAYSCALE`) em **VGA (`640×480`)** quando `OPI PSRAM` está habilitada (decodificando etiquetas `20–30 mm` com `>= 3,3 px/módulo`), com fallback automático para **QVGA (`320×240`)** na ausência de PSRAM.
- **Controle dinâmico de taxa (*idle throttle* por detector de movimento SAD `16×12`):** opera a `~4 FPS` (`250 ms`) em repouso e acelera para `~15 FPS` (`30 ms`) ao detectar aproximação no berço.
- **Recuperação automática e Watchdog (`esp_task_wdt`):** reinicializa o sensor `OV2640` automaticamente após 15 falhas consecutivas de captura.

## Ligação Física com a CYD e Driver de Iluminação

| ESP32-S3 (`ESP32S3_EYE` / `N16R8`) | Seeed XIAO ESP32S3 | Destino / Circuito | Função |
| :--- | :--- | :--- | :--- |
| `GPIO 1` (`S3_UART_TX_PIN`) | `GPIO 43` (`D6`) | `CYD P3 GPIO 35` (`RX`) | Link Serial `115200 8N1` (`$QR` / `$HB`) |
| `GND` | `GND` | `GND` comum | Referência elétrica obrigatória |
| `GPIO 2` (`S3_LED_ILLUM_PIN`) | `GPIO 2` (`D1`) | `1 kΩ` (Cx 2) -> Base `BC547` (Cx 1) -> `2× LED 5 mm` + `220 Ω` / `150 Ω` em `+5V_SYS` | Acionamento de iluminação oblíqua 45° no berço QR (100% Kit GE1) |
| `GPIO 0` (`BOOT`) | `GPIO 0` (`BOOT`) | Botão físico (janela `+X`) | Retenção por `3 s` ativa o modo de calibração SoftAP |
| `GPIO 48` (WS2812 RGB) | `GPIO 21` (LED) | Onboard | Indicação visual (verde = QR decodificado; azul intermitente = calibração) |

## Protocolo Serial (`dex_link.h`)

- **Leitura QR:** `$QR,<seq>,<codigo>*<HH>\n` (payload ASCII imprimível sanitizado, `1..64` bytes, checksum XOR-8 em hexadecimal maiúsculo).
- **Heartbeat (intervalo de `5 s`):** `$HB,<cam_ok>,<frames>,<temp_c>*<HH>\n`.

## Modo de Calibração de Foco (Manutenção)

1. Mantenha pressionado o botão **`BOOT` (`GPIO 0`) por `3 segundos`** (o LED de status passa a piscar em azul).
2. Conecte um dispositivo ao SoftAP isolado **`DEX-CAM-CAL`** (senha **`dexcal0199`**) e acesse **`http://192.168.4.1/`**.
3. Ajuste manualmente o anel frontal da lente `OV2640` observando o preview `/capture` e a decodificação de teste sobre um QR `25×25 mm` apoiado no berço (`d = 175 mm`).
4. Selecione **Concluir e Desligar Wi-Fi** (ou pressione `BOOT` novamente, ou aguarde o timeout automático de **`5 minutos`**): a placa retorna imediatamente para `WiFi.mode(WIFI_OFF)`.

## Configuração de Compilação na Arduino IDE

- **Biblioteca externa necessária:** `ArduinoJson` (v7 — Benoit Blanchon).
- **Board:** `ESP32S3 Dev Module`
- **PSRAM:** **`OPI PSRAM`** (obrigatório para captura **VGA `640×480`** e alocação de buffers `quirc` em PSRAM)
- **USB CDC On Boot:** `Enabled`
- **Partition Scheme:** `Default 4MB` ou `Huge APP`
- Para seleção de variantes de hardware, ajuste a diretiva ativa em [config.h](config.h) (`CAMERA_MODEL_ESP32S3_EYE`, `CAMERA_MODEL_XIAO_ESP32S3` ou `CAMERA_MODEL_ESP32S3_CAM_LCD`).
