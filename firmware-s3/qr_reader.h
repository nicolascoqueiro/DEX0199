#pragma once

#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <stddef.h>
#include <stdint.h>

struct quirc;
struct quirc_code;
struct quirc_data;

struct QrReadResult {
  bool found = false;
  bool valid = false;
  bool isNew = false;
  bool motion = false;
  String payload = "";
  int version = 0;
  int eccLevel = 0;
  unsigned long decodeMs = 0;
  String error = "";
};

struct QrReaderStats {
  bool ready = false;
  int width = 0;
  int height = 0;
  unsigned long framesProcessed = 0;
  unsigned long codesDetected = 0;
  unsigned long codesDecoded = 0;
  unsigned long lastDecodeMs = 0;
  bool motionActive = false;
  String lastCode = "";
  String lastError = "";
};

class QrReader {
public:
  QrReader();
  ~QrReader();

  QrReader(const QrReader &) = delete;
  QrReader &operator=(const QrReader &) = delete;

  bool begin(int width, int height, unsigned long cooldownMs = 2200);
  void end();
  bool isReady() const;

  void resetCooldown();

  // Copia direto de grayBuf -> quirc_begin() e calcula movimento SAD (16x12),
  // permitindo devolver o framebuffer da camera em <2 ms antes de decodificar.
  bool loadFrame(const uint8_t *grayBuf, size_t len, int width, int height, bool &motionDetected);
  QrReadResult decodeLoadedFrame(bool motionDetected);

  // Atalho de chamada unica: copia direto para quirc_begin() e decodifica.
  QrReadResult decodeGrayscale(const uint8_t *grayBuf, size_t len, int width, int height);

  QrReaderStats stats() const;

private:
  bool tryDecodeCurrent(QrReadResult &out);
  void stretchContrast(const uint8_t *src, uint8_t *dst, size_t count) const;
  bool detectarMovimentoSad(const uint8_t *grayBuf, int width, int height);

  struct quirc *ctx_ = nullptr;
  struct quirc_code *codeBuf_ = nullptr;
  struct quirc_data *dataBuf_ = nullptr;

  int width_ = 0;
  int height_ = 0;
  unsigned long cooldownMs_ = 2200;
  bool frameLoaded_ = false;
  unsigned long frameStartMs_ = 0;

  // Subamostragem 16x12 (192 pontos) para detector de movimento SAD (idle throttle)
  static constexpr int SAD_COLS = 16;
  static constexpr int SAD_ROWS = 12;
  static constexpr int SAD_PIXELS = SAD_COLS * SAD_ROWS;
  uint8_t prevThumb_[SAD_PIXELS] = {0};
  bool hasPrevThumb_ = false;
  unsigned long lastMotionMs_ = 0;

  mutable SemaphoreHandle_t statsMutex_ = nullptr;
  unsigned long framesProcessed_ = 0;
  unsigned long codesDetected_ = 0;
  unsigned long codesDecoded_ = 0;
  unsigned long lastDecodeMs_ = 0;
  bool hasEmitted_ = false;
  unsigned long lastEmitMs_ = 0;
  bool motionActive_ = false;
  String lastCode_ = "";
  String lastError_ = "";
};
