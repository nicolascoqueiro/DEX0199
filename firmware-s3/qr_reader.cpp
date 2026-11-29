#include "qr_reader.h"

#include <stdlib.h>
#include <string.h>

extern "C"
{
#include "src/quirc/quirc.h"
}

static void *allocZeroed(size_t size)
{
#if defined(ESP32)
  if (psramFound())
  {
    void *ptr = ps_calloc(1, size);
    if (ptr != nullptr)
    {
      return ptr;
    }
  }
#endif
  return calloc(1, size);
}

QrReader::QrReader()
{
  statsMutex_ = xSemaphoreCreateMutex();
}

QrReader::~QrReader()
{
  end();
  if (statsMutex_ != nullptr)
  {
    vSemaphoreDelete(statsMutex_);
    statsMutex_ = nullptr;
  }
}

bool QrReader::begin(int width, int height, unsigned long cooldownMs)
{
  if (width <= 0 || height <= 0)
  {
    return false;
  }

  end();
  cooldownMs_ = cooldownMs;

  ctx_ = quirc_new();
  if (ctx_ == nullptr)
  {
    return false;
  }

  if (quirc_resize(ctx_, width, height) < 0)
  {
    end();
    return false;
  }

  codeBuf_ = static_cast<struct quirc_code *>(allocZeroed(sizeof(struct quirc_code)));
  dataBuf_ = static_cast<struct quirc_data *>(allocZeroed(sizeof(struct quirc_data)));
  if (codeBuf_ == nullptr || dataBuf_ == nullptr)
  {
    end();
    return false;
  }

  width_ = width;
  height_ = height;
  return true;
}

void QrReader::end()
{
  if (ctx_ != nullptr)
  {
    quirc_destroy(ctx_);
    ctx_ = nullptr;
  }
  if (codeBuf_ != nullptr)
  {
    free(codeBuf_);
    codeBuf_ = nullptr;
  }
  if (dataBuf_ != nullptr)
  {
    free(dataBuf_);
    dataBuf_ = nullptr;
  }
  width_ = 0;
  height_ = 0;
}

bool QrReader::isReady() const
{
  return ctx_ != nullptr && codeBuf_ != nullptr && dataBuf_ != nullptr;
}

void QrReader::resetCooldown()
{
  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE)
  {
    lastEmitMs_ = 0;
    lastCode_ = "";
    xSemaphoreGive(statsMutex_);
  }
}

void QrReader::stretchContrast(const uint8_t *src, uint8_t *dst, size_t count) const
{
  uint8_t minVal = 255;
  uint8_t maxVal = 0;

  // Amostragem rapida (passo 4) para encontrar min/max sem pesar na CPU
  for (size_t i = 0; i < count; i += 4)
  {
    uint8_t v = src[i];
    if (v < minVal)
      minVal = v;
    if (v > maxVal)
      maxVal = v;
  }

  if (maxVal <= minVal + 20)
  {
    memcpy(dst, src, count);
    return;
  }

  const uint32_t range = static_cast<uint32_t>(maxVal - minVal);
  for (size_t i = 0; i < count; ++i)
  {
    int v = static_cast<int>(src[i]) - static_cast<int>(minVal);
    if (v < 0)
      v = 0;
    uint32_t scaled = (static_cast<uint32_t>(v) * 255U) / range;
    dst[i] = (scaled > 255U) ? 255 : static_cast<uint8_t>(scaled);
  }
}

bool QrReader::tryDecodeCurrent(QrReadResult &out)
{
  const int count = quirc_count(ctx_);
  if (count <= 0)
  {
    return false;
  }

  out.found = true;
  for (int i = 0; i < count; ++i)
  {
    quirc_extract(ctx_, i, codeBuf_);
    quirc_decode_error_t err = quirc_decode(codeBuf_, dataBuf_);
    if (err != QUIRC_SUCCESS)
    {
      // Tenta decodificar espelhado (caso vflip/hmirror esteja invertido)
      quirc_flip(codeBuf_);
      err = quirc_decode(codeBuf_, dataBuf_);
    }

    if (err == QUIRC_SUCCESS)
    {
      String payload;
      payload.reserve(dataBuf_->payload_len + 1);
      for (int j = 0; j < dataBuf_->payload_len; ++j)
      {
        payload += static_cast<char>(dataBuf_->payload[j]);
      }
      payload.trim();

      if (payload.length() > 0)
      {
        out.valid = true;
        out.payload = payload;
        out.version = dataBuf_->version;
        out.eccLevel = dataBuf_->ecc_level;
        out.error = "";
        return true;
      }
    }
    else
    {
      out.error = quirc_strerror(err);
    }
  }
  return false;
}

QrReadResult QrReader::decodeGrayscale(const uint8_t *grayBuf, size_t len, int width, int height)
{
  QrReadResult res;
  const unsigned long t0 = millis();

  if (!isReady() || grayBuf == nullptr || width <= 0 || height <= 0)
  {
    res.error = "Modulo QR nao inicializado";
    return res;
  }

  const size_t expected = static_cast<size_t>(width) * static_cast<size_t>(height);
  if (len < expected)
  {
    res.error = "Buffer de imagem menor que o esperado";
    return res;
  }

  if (width != width_ || height != height_)
  {
    if (!begin(width, height, cooldownMs_))
    {
      res.error = "Falha ao redimensionar buffer quirc";
      return res;
    }
  }

  int qw = 0;
  int qh = 0;
  uint8_t *dst = quirc_begin(ctx_, &qw, &qh);
  if (dst == nullptr || qw != width || qh != height)
  {
    res.error = "Buffer interno quirc indisponivel";
    return res;
  }

  // Alterna frames normais e frames com contraste normalizado (1 passada por frame = sem perda de FPS)
  const bool usarContraste = (framesProcessed_ & 1U) != 0;
  if (usarContraste)
  {
    stretchContrast(grayBuf, dst, expected);
  }
  else
  {
    memcpy(dst, grayBuf, expected);
  }
  quirc_end(ctx_);

  bool decoded = tryDecodeCurrent(res);

  // Se detectou um padrao QR mas falhou no decode, tenta o modo complementar neste mesmo frame
  if (!decoded && res.found)
  {
    dst = quirc_begin(ctx_, &qw, &qh);
    if (dst != nullptr && qw == width && qh == height)
    {
      if (usarContraste)
      {
        memcpy(dst, grayBuf, expected);
      }
      else
      {
        stretchContrast(grayBuf, dst, expected);
      }
      quirc_end(ctx_);
      decoded = tryDecodeCurrent(res);
    }
  }

  res.decodeMs = millis() - t0;

  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE)
  {
    framesProcessed_++;
    lastDecodeMs_ = res.decodeMs;
    if (res.found)
    {
      codesDetected_++;
    }
    if (res.valid)
    {
      const unsigned long now = millis();
      if (res.payload != lastCode_ || lastEmitMs_ == 0 || (now - lastEmitMs_ >= cooldownMs_))
      {
        res.isNew = true;
        lastCode_ = res.payload;
        lastEmitMs_ = now;
        codesDecoded_++;
      }
      lastError_ = "";
    }
    else if (res.error.length() > 0)
    {
      lastError_ = res.error;
    }
    xSemaphoreGive(statsMutex_);
  }

  return res;
}

QrReaderStats QrReader::stats() const
{
  QrReaderStats st;
  st.ready = isReady();

  if (statsMutex_ && xSemaphoreTake(statsMutex_, pdMS_TO_TICKS(50)) == pdTRUE)
  {
    st.framesProcessed = framesProcessed_;
    st.codesDetected = codesDetected_;
    st.codesDecoded = codesDecoded_;
    st.lastDecodeMs = lastDecodeMs_;
    st.lastCode = lastCode_;
    st.lastError = lastError_;
    xSemaphoreGive(statsMutex_);
  }

  return st;
}
