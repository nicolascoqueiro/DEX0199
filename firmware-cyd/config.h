#pragma once

// =====================================================================
// Configuracao do Terminal Kiosk (ESP32-2432S028 / CYD) — Offline-First
// Ajuste os valores abaixo antes de gravar na placa.
//
// IMPORTANTE na Arduino IDE:
//   Board: ESP32 Dev Module
//   Partition Scheme: Huge APP (3MB No OTA/1MB SPIFFS)
//   (garante ~3 MB para firmware + ~900 KB de LittleFS para fila offline)
// =====================================================================

// Rede Wi-Fi principal (escola) e rede secundaria opcional (ex.: hotspot do celular)
#define WIFI_SSID     "SEU_WIFI_AQUI"
#define WIFI_PASS     "SUA_SENHA_AQUI"
#define WIFI_SSID_2   ""
#define WIFI_PASS_2   ""

// Endereco do servidor central (local na escola OU nuvem com https://)
// Exemplos:
//   "http://192.168.1.100:8000"
//   "https://dex0199.seudominio.com"
#define SERVER_URL  "http://192.168.1.100:8000"
#define API_KEY     "dex0199-chave-local"

// Identificador deste terminal no servidor/painel web
#define DEVICE_ID   "cyd-01"
#define FW_VERSION  "2.1.0-offline"

// Calibracao do touchscreen resistivo XPT2046 (padrao CYD em paisagem)
#define TOUCH_MIN_X 200
#define TOUCH_MAX_X 3700
#define TOUCH_MIN_Y 240
#define TOUCH_MAX_Y 3800

// Intervalos (ms)
#define SYNC_INTERVAL_MS      15000   // tenta esvaziar a fila offline a cada 15s quando ha Wi-Fi
#define SNAPSHOT_INTERVAL_MS  60000   // atualiza catalogo do servidor a cada 60s
#define HEARTBEAT_MS          20000
#define ENABLE_WEB_SIMULATOR  1       // 1 = consulta fila /api/kiosk/leitura (simulador web e fallback HTTP)
#define POLL_QR_MS            2000    // polling opcional do simulador web (quando online)
#define WIFI_RETRY_MS         30000   // intervalo para tentar reconectar Wi-Fi quando offline
#define HTTP_TIMEOUT_MS       5000
#define NFC_COOLDOWN_MS       1200
#define MAX_BATCH_EVENTOS     12      // eventos enviados por lote de sincronizacao
