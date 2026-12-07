#pragma once

// =====================================================================
// Flags de Teste / Funcionalidades (1 = habilitado, 0 = desabilitado)
// =====================================================================
#define ENABLE_NTP           1
#define ENABLE_FALLBACK_DNS  1
#define ENABLE_SERVER_SYNC   1

// =====================================================================
// HTTPS com fallback para HTTP (1 = habilitado, 0 = desabilitado)
// =====================================================================
#define ENABLE_HTTPS_FIRST      1
#define ENABLE_HTTP_FALLBACK    1
#define HTTPS_ALLOW_INSECURE    1     // 1 = ignora validacao CA (teste rapido); 0 = exige certificado valido

// =====================================================================
// Configuracao da Estacao Optica (ESP32-S3 com Camera)
// Ajuste os valores abaixo antes de gravar na placa.
// =====================================================================

// Rede Wi-Fi (a mesma rede onde esta rodando o servidor Python)
#define WIFI_SSID   "SEU_WIFI_AQUI"
#define WIFI_PASS   "SUA_SENHA_AQUI"

// Parametros padrao de NTP e DNS (usados quando nao ha retorno via DHCP)
#define DEFAULT_NTP_SERVER   "pool.ntp.org"
#define NTP_TIMEZONE         "BRT3"       // Brasilia (UTC-3, sem horario de verao)
#define DEFAULT_DNS_PRIMARY  "8.8.8.8"
#define DEFAULT_DNS_SECONDARY "1.1.1.1"

// Endereco do PC/servidor rodando `python server/dex_server.py`
#define SERVER_HOST "192.168.1.100"
#define SERVER_PORT 8000
#define SERVER_HTTPS_PORT 443
#define API_KEY     "dex0199-chave-local"

// Identificador desta camera no painel web
#define DEVICE_ID   "s3-01"
#define FW_VERSION  "1.0.0"

// =====================================================================
// Modelo da placa ESP32-S3 com camera (deixe APENAS UM descomentado)
// =====================================================================
#define CAMERA_MODEL_ESP32S3_EYE        // Freenove ESP32-S3-WROOM CAM / ESP32-S3-EYE / clones N16R8
// #define CAMERA_MODEL_XIAO_ESP32S3    // Seeed Studio XIAO ESP32S3 Sense
// #define CAMERA_MODEL_ESP32S3_CAM_LCD // ESP32-S3-CAM-LCD

// LED de feedback visual ao ler um QR Code (-1 desativa)
#define STATUS_LED_PIN     2
#define STATUS_LED_ACTIVE  HIGH

// Tempo minimo (ms) para reenviar o mesmo QR Code consecutivo
#define QR_COOLDOWN_MS     2500
#define HEARTBEAT_MS       15000
#define HTTP_TIMEOUT_MS    4000

// Intervalo (ms) entre tentativas de sincronizar a fila offline quando o servidor voltar
#define SYNC_RETRY_MS      5000
