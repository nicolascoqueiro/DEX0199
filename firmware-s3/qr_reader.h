#pragma once

#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <stddef.h>
#include <stdint.h>

struct quirc;
struct quirc_code;
struct quirc_data;

struct QrReadResult
{
  bool found = false;
  bool valid = false;
  bool isNew = false;
  String payload = "";
  int version = 0;
  int eccLevel = 0;
  unsigned long decodeMs = 0;
  String error = "";
};

struct QrReaderStats
{
  bool ready = false;
  unsigned long framesProcessed = 0;
  unsigned long codesDetected = 0;
  unsigned long codesDecoded = 0;
  unsigned long lastDecodeMs = 0;
  String lastCode = "";
  String lastError = "";
};

class QrReader
{
public:
  QrReader();
  ~QrReader();

  QrReader(const QrReader &) = delete;
  QrReader &operator=(const QrReader &) = delete;

  bool begin(int width, int height, unsigned long cooldownMs = 2500);
  void end();
  bool isReady() const;

  void resetCooldown();
  QrReadResult decodeGrayscale(const uint8_t *grayBuf, size_t len, int width, int height);
  QrReaderStats stats() const;

private:
  bool tryDecodeCurrent(QrReadResult &out);
  void stretchContrast(const uint8_t *src, uint8_t *dst, size_t count) const;

  struct quirc *ctx_ = nullptr;
  struct quirc_code *codeBuf_ = nullptr;
  struct quirc_data *dataBuf_ = nullptr;

  int width_ = 0;
  int height_ = 0;
  unsigned long cooldownMs_ = 2500;

  SemaphoreHandle_t statsMutex_ = nullptr;
  unsigned long framesProcessed_ = 0;
  unsigned long codesDetected_ = 0;
  unsigned long codesDecoded_ = 0;
  unsigned long lastDecodeMs_ = 0;
  unsigned long lastEmitMs_ = 0;
  String lastCode_ = "";
  String lastError_ = "";
};
