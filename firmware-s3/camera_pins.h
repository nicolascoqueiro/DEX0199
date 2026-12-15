#pragma once

// =====================================================================
// Pinagens de camera e perifericos auxiliares por modelo de ESP32-S3
// Selecione o modelo em firmware-s3/config.h.
// Todos os pinos auxiliares foram escolhidos sem conflitar com camera,
// OPI PSRAM (GPIO 33..37), USB nativa (GPIO 19..20) nem strapping critico.
// =====================================================================

#if defined(CAMERA_MODEL_ESP32S3_EYE)
  // Freenove ESP32-S3-WROOM CAM, ESP32-S3-EYE, ESP32-S3-N16R8-CAM
  #define PWDN_GPIO_NUM          -1
  #define RESET_GPIO_NUM         -1
  #define XCLK_GPIO_NUM          15
  #define SIOD_GPIO_NUM          4
  #define SIOC_GPIO_NUM          5
  #define Y9_GPIO_NUM            16
  #define Y8_GPIO_NUM            17
  #define Y7_GPIO_NUM            18
  #define Y6_GPIO_NUM            12
  #define Y5_GPIO_NUM            10
  #define Y4_GPIO_NUM            8
  #define Y3_GPIO_NUM            9
  #define Y2_GPIO_NUM            11
  #define VSYNC_GPIO_NUM         6
  #define HREF_GPIO_NUM          7
  #define PCLK_GPIO_NUM          13

  // Link UART 1-fio para CYD (P3 GPIO35 RX), LED difusor, BOOT e LED RGB WS2812 onboard
  #define S3_UART_TX_PIN         1
  #define S3_LED_ILLUM_PIN       2
  #define S3_BTN_CAL_PIN         0
  #define STATUS_LED_PIN         48
  #define STATUS_LED_ACTIVE      HIGH
  #define STATUS_LED_IS_NEOPIXEL 1

#elif defined(CAMERA_MODEL_XIAO_ESP32S3)
  // Seeed Studio XIAO ESP32S3 Sense
  #define PWDN_GPIO_NUM          -1
  #define RESET_GPIO_NUM         -1
  #define XCLK_GPIO_NUM          10
  #define SIOD_GPIO_NUM          40
  #define SIOC_GPIO_NUM          39
  #define Y9_GPIO_NUM            48
  #define Y8_GPIO_NUM            11
  #define Y7_GPIO_NUM            12
  #define Y6_GPIO_NUM            14
  #define Y5_GPIO_NUM            16
  #define Y4_GPIO_NUM            18
  #define Y3_GPIO_NUM            17
  #define Y2_GPIO_NUM            15
  #define VSYNC_GPIO_NUM         38
  #define HREF_GPIO_NUM          47
  #define PCLK_GPIO_NUM          13

  // D6=GPIO43 (UART TX), D1=GPIO2 (LED difusor), GPIO0 (BOOT), GPIO21 (LED user ativo-LOW)
  #define S3_UART_TX_PIN         43
  #define S3_LED_ILLUM_PIN       2
  #define S3_BTN_CAL_PIN         0
  #define STATUS_LED_PIN         21
  #define STATUS_LED_ACTIVE      LOW
  #define STATUS_LED_IS_NEOPIXEL 0

#elif defined(CAMERA_MODEL_ESP32S3_CAM_LCD)
  // ESP32-S3-CAM-LCD
  #define PWDN_GPIO_NUM          -1
  #define RESET_GPIO_NUM         -1
  #define XCLK_GPIO_NUM          40
  #define SIOD_GPIO_NUM          17
  #define SIOC_GPIO_NUM          18
  #define Y9_GPIO_NUM            39
  #define Y8_GPIO_NUM            41
  #define Y7_GPIO_NUM            42
  #define Y6_GPIO_NUM            12
  #define Y5_GPIO_NUM            3
  #define Y4_GPIO_NUM            14
  #define Y3_GPIO_NUM            47
  #define Y2_GPIO_NUM            13
  #define VSYNC_GPIO_NUM         21
  #define HREF_GPIO_NUM          38
  #define PCLK_GPIO_NUM          11

  #define S3_UART_TX_PIN         1
  #define S3_LED_ILLUM_PIN       2
  #define S3_BTN_CAL_PIN         0
  #define STATUS_LED_PIN         -1
  #define STATUS_LED_ACTIVE      HIGH
  #define STATUS_LED_IS_NEOPIXEL 0

#else
  #error "Selecione um modelo de camera valido em firmware-s3/config.h"
#endif
