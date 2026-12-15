#define USER_SETUP_INFO "CYD_ESP32_2432S028_v3"

// Compatibilidade com arduino-esp32 >= 4.0 (ESP-IDF 6 removeu VSPI_HOST/HSPI_HOST)
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 4)
  #ifndef VSPI_HOST
    #define VSPI_HOST SPI3_HOST
  #endif
  #ifndef HSPI_HOST
    #define HSPI_HOST SPI2_HOST
  #endif
#endif

// =====================================================================
// DRIVER DO DISPLAY (deixe APENAS UM bloco ativo)
// =====================================================================
// Padrao: CYD 2.8" 1-USB (micro-USB) com controlador ILI9341
#define ILI9341_2_DRIVER

// Caso sua placa seja o lote CYD2USB (USB-C + micro-USB) com controlador ST7789,
// comente ILI9341_2_DRIVER acima e descomente as 3 linhas abaixo:
// #define ST7789_DRIVER
// #define TFT_RGB_ORDER TFT_BGR
// #define TFT_INVERSION_ON

#define TFT_WIDTH  240
#define TFT_HEIGHT 320

// CRITICO (ELE-01 / FW-02): obriga o TFT_eSPI a usar HSPI (SPI2),
// liberando o barramento VSPI (SPI3) exclusivamente para o Touch XPT2046!
#define USE_HSPI_PORT

#define TFT_MISO 12
#define TFT_MOSI 13
#define TFT_SCLK 14
#define TFT_CS   15
#define TFT_DC    2
#define TFT_RST  -1
#define TFT_BL   21

#define TFT_BACKLIGHT_ON HIGH

// Fontes enxutas (LOAD_FONT6/7/8 e SMOOTH_FONT removidas para caber dual-OTA)
#define LOAD_GLCD
#define LOAD_FONT2
#define LOAD_FONT4
#define LOAD_GFXFF

#define SPI_FREQUENCY       40000000
#define SPI_READ_FREQUENCY  20000000
#define SPI_TOUCH_FREQUENCY  2500000
