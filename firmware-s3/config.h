#pragma once

// =====================================================================
// Configuracao da Estacao Optica (ESP32-S3-CAM) — Arquitetura Enxuta v3.0
//
// BINARIO UNIVERSAL (ZERO CONFIGURACAO POR UNIDADE ESCOLAR):
//  - Nenhuma configuracao de Wi-Fi, URL do servidor ou API Key na S3.
//  - Wi-Fi permanece 100% DESLIGADO em operacao normal (menos calor/consumo,
//    zero stream aberto na rede escolar, zero crosstalk entre totens).
//  - Envia QR Codes e Heartbeat direto para a CYD por 1 unico fio UART:
//      S3 TX (S3_UART_TX_PIN) -> CYD P3 GPIO 35 (RX) + GND comum (115200 8N1).
//  - Segurar o botao BOOT (GPIO 0) por 3 s abre SoftAP temporario de
//    calibracao de foco (timeout automatico de 5 min -> desliga Wi-Fi).
// =====================================================================

// Modelo da placa ESP32-S3 com camera (deixe APENAS UM descomentado)
#define CAMERA_MODEL_ESP32S3_EYE        // Freenove ESP32-S3-WROOM CAM / ESP32-S3-EYE / N16R8-CAM
// #define CAMERA_MODEL_XIAO_ESP32S3    // Seeed Studio XIAO ESP32S3 Sense
// #define CAMERA_MODEL_ESP32S3_CAM_LCD // ESP32-S3-CAM-LCD

#define FW_VERSION        "3.0.0-uart"

// Link serial 1-fio para a CYD
#define S3_LINK_BAUD      115200
#define S3_HEARTBEAT_MS   5000

// Tempo minimo (ms) para reenviar o mesmo QR Code consecutivo
#define QR_COOLDOWN_MS    2200

// Orientacao optica do sensor no berco (evita quirc_flip redundante)
#define CAM_VFLIP         0
#define CAM_HMIRROR       0

// LED branco difusor para iluminacao estavel do berco (1 = ativo, 0 = desligado)
#define USE_LED_ILLUM     1

// Modo Calibracao de Foco (ativado segurando BOOT por 3 s; timeout 5 min)
#define CAL_AP_SSID       "DEX-CAM-CAL"
#define CAL_AP_PASS       "dexcal0199"
#define CAL_TIMEOUT_MS    300000UL
#define CAL_BTN_HOLD_MS   3000UL
