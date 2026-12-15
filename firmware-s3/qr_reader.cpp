#include "qr_reader.h"
#include "dex_link.h"

#include <stdlib.h>
#include <string.h>

extern "C" {
#include "src/quirc/quirc.h"
}

static void *allocZeroed(size_t size) {
#if defined(ESP32)
  if (psramFound()) {
    void *ptr = ps_calloc(1, size);
    if (ptr != nullptr) {
      return ptr;
    }
  }
#endif
  return calloc(1, size);
}

QrReader::QrReader() {
  statsMutex_ = xSemaphoreCreateMutex();
}

QrReader::~QrReader() {
  end();
  if (statsMutex_ != nullptr) {
    vSemaphoreDelete(statsMutex_);
    statsMutex_ = nullptr;
  }
}

bool QrReader::begin(int width, int height, unsigned long cooldownMs) {
  if (width <= 0 || height <= 0) {
    return false;
  }

  end();
  cooldownMs_ = cooldownMs;

  ctx_ = quirc_new();
  if (ctx_ == nullptr) {
    return false;
  }

  if (quirc_resize(ctx_, width, height) < 0) {
    end();
    return false;
  }

  codeBuf_ = static_cast<struct quirc_code *>(allocZeroed(sizeof(struct quirc_code)));
  dataBuf_ = static_cast<struct quirc_data *>(allocZeroed(sizeof(struct quirc_data)));
  if (codeBuf_ == nullptr || dataBuf_ == nullptr) {
    end();
    return false;
  }

  width_ = width;
  height_ = height;
  frameLoaded_ = false;
  hasPrevThumb_ = false;
  lastMotionMs_ = millis();

  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    hasEmitted_ = false;
    lastEmitMs_ = 0;
    lastCode_ = "";
    lastError_ = "";
    xSemaphoreGive(statsMutex_);
  }

  return true;
}

void QrReader::end() {
  if (ctx_ != nullptr) {
    quirc_destroy(ctx_);
    ctx_ = nullptr;
  }
  if (codeBuf_ != nullptr) {
    free(codeBuf_);
    codeBuf_ = nullptr;
  }
  if (dataBuf_ != nullptr) {
    free(dataBuf_);
    dataBuf_ = nullptr;
  }
  width_ = 0;
  height_ = 0;
  frameLoaded_ = false;
  hasPrevThumb_ = false;
}

bool QrReader::isReady() const {
  return ctx_ != nullptr && codeBuf_ != nullptr && dataBuf_ != nullptr;
}

void QrReader::resetCooldown() {
  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    hasEmitted_ = false;
    lastEmitMs_ = 0;
    lastCode_ = "";
    xSemaphoreGive(statsMutex_);
  }
}

bool QrReader::detectarMovimentoSad(const uint8_t *grayBuf, int width, int height) {
  if (grayBuf == nullptr || width < SAD_COLS || height < SAD_ROWS) {
    return true;
  }

  const int stepX = width / SAD_COLS;
  const int stepY = height / SAD_ROWS;
  const int offX = stepX / 2;
  const int offY = stepY / 2;

  uint32_t sad = 0;
  int idx = 0;
  for (int r = 0; r < SAD_ROWS; ++r) {
    const uint8_t *rowPtr = grayBuf + (size_t)(offY + r * stepY) * (size_t)width;
    for (int c = 0; c < SAD_COLS; ++c) {
      uint8_t cur = rowPtr[offX + c * stepX];
      if (hasPrevThumb_) {
        int diff = (int)cur - (int)prevThumb_[idx];
        sad += (uint32_t)(diff < 0 ? -diff : diff);
      }
      prevThumb_[idx] = cur;
      idx++;
    }
  }

  unsigned long now = millis();
  if (!hasPrevThumb_) {
    hasPrevThumb_ = true;
    lastMotionMs_ = now;
    return true;
  }

  // Limiar medio >= 6 niveis de cinza (em 0..255) indica mao/etiqueta no berco
  const uint32_t avgDiff = sad / (uint32_t)SAD_PIXELS;
  if (avgDiff >= 6U) {
    lastMotionMs_ = now;
    return true;
  }

  // Mantem modo rapido por 1.5 s apos o ultimo movimento para estabilizacao da mao
  return (now - lastMotionMs_) < 1500UL;
}

void QrReader::stretchContrast(const uint8_t *src, uint8_t *dst, size_t count) const {
  uint8_t minVal = 255;
  uint8_t maxVal = 0;

  // Amostragem rapida (passo 8 em VGA / passo 4 em QVGA)
  const size_t step = (count > 100000U) ? 8U : 4U;
  for (size_t i = 0; i < count; i += step) {
    uint8_t v = src[i];
    if (v < minVal) minVal = v;
    if (v > maxVal) maxVal = v;
  }

  if (maxVal <= minVal + 20) {
    memcpy(dst, src, count);
    return;
  }

  // LUT de 256 bytes: evita divisao por pixel (10x mais rapido em VGA 307 KB!)
  uint8_t lut[256];
  const uint32_t range = static_cast<uint32_t>(maxVal - minVal);
  for (int i = 0; i < 256; ++i) {
    if (i <= minVal) {
      lut[i] = 0;
    } else if (i >= maxVal) {
      lut[i] = 255;
    } else {
      uint32_t scaled = (static_cast<uint32_t>(i - minVal) * 255U) / range;
      lut[i] = (scaled > 255U) ? 255 : static_cast<uint8_t>(scaled);
    }
  }

  for (size_t i = 0; i < count; ++i) {
    dst[i] = lut[src[i]];
  }
}

bool QrReader::tryDecodeCurrent(QrReadResult &out) {
  const int count = quirc_count(ctx_);
  if (count <= 0) {
    return false;
  }

  out.found = true;
  for (int i = 0; i < count; ++i) {
    quirc_extract(ctx_, i, codeBuf_);
    quirc_decode_error_t err = quirc_decode(codeBuf_, dataBuf_);
    if (err != QUIRC_SUCCESS) {
      // Fallback apenas se a orientacao estiver espelhada
      quirc_flip(codeBuf_);
      err = quirc_decode(codeBuf_, dataBuf_);
    }

    if (err == QUIRC_SUCCESS) {
      char limpo[DEX_LINK_MAX_CODE + 1];
      size_t cleanLen = dexLinkSanitizarCodigo(
          reinterpret_cast<const char *>(dataBuf_->payload),
          static_cast<size_t>(dataBuf_->payload_len),
          limpo, sizeof(limpo));

      if (cleanLen > 0) {
        out.valid = true;
        out.payload = String(limpo);
        out.version = dataBuf_->version;
        out.eccLevel = dataBuf_->ecc_level;
        out.error = "";
        return true;
      } else {
        out.error = "Payload QR rejeitado (caractere proibido ou >64 bytes)";
      }
    } else {
      out.error = quirc_strerror(err);
    }
  }
  return false;
}

bool QrReader::loadFrame(const uint8_t *grayBuf, size_t len, int width, int height, bool &motionDetected) {
  frameLoaded_ = false;
  motionDetected = false;

  if (!isReady() || grayBuf == nullptr || width <= 0 || height <= 0) {
    return false;
  }

  const size_t expected = static_cast<size_t>(width) * static_cast<size_t>(height);
  if (len < expected) {
    return false;
  }

  if (width != width_ || height != height_) {
    if (!begin(width, height, cooldownMs_)) {
      return false;
    }
  }

  frameStartMs_ = millis();
  motionDetected = detectarMovimentoSad(grayBuf, width, height);

  unsigned long frameIdx = 0;
  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(20)) == pdTRUE) {
    frameIdx = framesProcessed_;
    xSemaphoreGive(statsMutex_);
  }

  int qw = 0;
  int qh = 0;
  uint8_t *dst = quirc_begin(ctx_, &qw, &qh);
  if (dst == nullptr || qw != width || qh != height) {
    return false;
  }

  // Copia direta para quirc_begin() sem framebuffer intermediario.
  // Alterna frames normais e frames com contraste normalizado (via LUT 256B).
  if ((frameIdx & 1UL) != 0UL) {
    stretchContrast(grayBuf, dst, expected);
  } else {
    memcpy(dst, grayBuf, expected);
  }

  frameLoaded_ = true;
  return true;
}

QrReadResult QrReader::decodeLoadedFrame(bool motionDetected) {
  QrReadResult res;
  res.motion = motionDetected;

  if (!isReady() || !frameLoaded_) {
    res.error = "Frame nao carregado";
    return res;
  }
  frameLoaded_ = false;

  quirc_end(ctx_);
  tryDecodeCurrent(res);
  res.decodeMs = millis() - frameStartMs_;

  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    framesProcessed_++;
    lastDecodeMs_ = res.decodeMs;
    motionActive_ = motionDetected;
    if (res.found) {
      codesDetected_++;
    }
    if (res.valid) {
      const unsigned long now = millis();
      if (!hasEmitted_ || res.payload != lastCode_ || (now - lastEmitMs_ >= cooldownMs_)) {
        res.isNew = true;
        hasEmitted_ = true;
        lastCode_ = res.payload;
        lastEmitMs_ = now;
        codesDecoded_++;
      }
      lastError_ = "";
    } else if (res.error.length() > 0) {
      lastError_ = res.error;
    }
    xSemaphoreGive(statsMutex_);
  }

  return res;
}

QrReadResult QrReader::decodeGrayscale(const uint8_t *grayBuf, size_t len, int width, int height) {
  bool motion = false;
  if (!loadFrame(grayBuf, len, width, height, motion)) {
    QrReadResult res;
    res.error = isReady() ? "Buffer de imagem invalido" : "Modulo QR nao inicializado";
    return res;
  }
  return decodeLoadedFrame(motion);
}

QrReaderStats QrReader::stats() const {
  QrReaderStats st;
  st.ready = isReady();
  st.width = width_;
  st.height = height_;

  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    st.framesProcessed = framesProcessed_;
    st.codesDetected = codesDetected_;
    st.codesDecoded = codesDecoded_;
    st.lastDecodeMs = lastDecodeMs_;
    st.motionActive = motionActive_;
    st.lastCode = lastCode_;
    st.lastError = lastError_;
    xSemaphoreGive(statsMutex_);
  }

  return st;
}
