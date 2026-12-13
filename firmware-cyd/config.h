#pragma once

// =====================================================================
// Configuracao Padrao (Fallback) do Terminal Kiosk CYD v3.0
//
// BINARIO UNIVERSAL PARA AS 18 ESCOLAS DO DF (ZERO RECOMPILACAO):
//   Os valores abaixo sao usados APENAS se a memoria NVS ("dex0199")
//   estiver vazia. Em campo, configure Wi-Fi, Servidor, API Key,
//   Device ID, Escola ID e Calibracao de Touch direto pelo Portal Cativo
//   (toque em "CFG" na tela de login ou segure BOOT GPIO 0 por 3 s).
// =====================================================================

// Fallback de rede Wi-Fi (deixe vazio em producao para configurar pelo Portal)
#define WIFI_SSID             ""
#define WIFI_PASS             ""
#define WIFI_SSID_2           ""
#define WIFI_PASS_2           ""

// Fallback de servidor, credenciais e identificacao da escola/terminal
#define SERVER_URL            "http://192.168.1.100:8000"
#define API_KEY               "dex0199-chave-local"
#define DEVICE_ID             "cyd-01"
#define ESCOLA_ID_PADRAO      1
#define FW_VERSION            "3.0.0-uart"

// =====================================================================
// SEGURANCA (PRODUCAO)
// =====================================================================
// 0 = producao (nunca semeia crachas demo publicos na flash - SEC-14)
// 1 = apenas testes de bancada sem servidor
#define DEX_ENABLE_DEMO_SEED   0

// 0 = exige SERVER_CA_CERT valido para URLs https:// (SEC-05)
// 1 = permite TLS sem verificacao de certificado (NAO usar em producao)
#define DEX_ALLOW_INSECURE_TLS 0

// Certificado Root CA em formato PEM para HTTPS validado em nuvem (opcional)
static const char SERVER_CA_CERT[] = "";

// =====================================================================
// PINOS NATIVOS DA CYD (ESP32-2432S028R)
// =====================================================================
#define TFT_BL_PIN            21   // Backlight PWM (LEDC 5 kHz)
#define S3_UART_RX_PIN        35   // Conector P3 (input-only) <- S3 UART TX
#define S3_LINK_BAUD          115200
#define SPEAKER_PIN           26   // Amplificador de audio onboard SC8002B
#define RGB_R_PIN             4    // LED RGB onboard (ativo-LOW)
#define RGB_G_PIN             16   // LED RGB onboard (ativo-LOW)
#define RGB_B_PIN             17   // LED RGB onboard (ativo-LOW)
#define BTN_CONFIG_PIN        0    // Botao BOOT (segurar 3 s abre Manutencao)

// Touchscreen XPT2046 (SPI dedicado VSPI; SEM IRQ no GPIO 36 - ELE-09)
#define XPT2046_MOSI          32
#define XPT2046_MISO          39
#define XPT2046_CLK           25
#define XPT2046_CS            33

// Barramento I2C dedicado no conector CN1 (PN532 0x24 + DS3231 0x68)
#define I2C_SDA               27
#define I2C_SCL               22

// Calibracao inicial de fallback do touch (sobrescrita pela NVS apos calibrar na tela)
#define TOUCH_MIN_X           240
#define TOUCH_MAX_X           3800
#define TOUCH_MIN_Y           240
#define TOUCH_MAX_Y           3800

// Portal Cativo local de provisionamento (sem necessidade de Arduino IDE)
#define SETUP_AP_SSID         "DEX0199-SETUP"
#define SETUP_AP_PASS         "dex0199setup"
#define PORTAL_TIMEOUT_MS     600000UL  // 10 minutos

// Intervalos operacionais (ms)
#define SYNC_INTERVAL_MS      15000UL
#define SNAPSHOT_INTERVAL_MS  60000UL
#define HEARTBEAT_MS          20000UL
#define POLL_QR_MS            1500UL
#define WIFI_RETRY_MS         25000UL
#define HTTP_TIMEOUT_MS       5000U
#define NFC_POLL_MS           150UL     // polling rapido do PN532
#define NFC_COOLDOWN_MS       1200UL    // cooldown apenas para a MESMA tag
#define NFC_RECOVERY_MS       30000UL   // tenta recuperar I2C/PN532 se offline
#define DIM_BACKLIGHT_MS      60000UL   // reduz brilho para 25% apos 60 s ocioso
#define CLOCK_REFRESH_MS      30000UL   // atualiza RTC HH:MM na tela de login
#define MAX_BATCH_EVENTOS     12
