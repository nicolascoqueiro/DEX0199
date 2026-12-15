#pragma once
/*
 * DEX0199 - Protocolo Serial 1-Fio v3.0 (ESP32-S3 -> CYD)
 * Link fisico: S3 UART TX -> CYD P3 (GPIO 35 RX), 115200 8N1 + GND comum.
 *
 * Frames ASCII delimitados por '\n' com checksum XOR-8 em hex maiusculo:
 *   QR Code  : $QR,<seq>,<codigo>*<HH>\n
 *   Heartbeat: $HB,<cam_ok>,<frames>,<temp_c>*<HH>\n
 *
 * 100% livre de alocacao dinamica (zero heap / zero Arduino String).
 * Este arquivo deve permanecer IDENTICO em firmware-s3/ e firmware-cyd/.
 */

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DEX_LINK_BAUD_DEFAULT  115200UL
#define DEX_LINK_MAX_CODE      64U
#define DEX_LINK_MAX_LINE      112U

enum DexLinkMsgType {
  DEX_LINK_INVALID = 0,
  DEX_LINK_QR      = 1,
  DEX_LINK_HB      = 2
};

struct DexLinkFrame {
  enum DexLinkMsgType type;
  uint32_t seq;
  char codigo[DEX_LINK_MAX_CODE + 1];
  bool camOk;
  uint32_t frames;
  float tempC;
};

static inline uint8_t dexLinkXor(const char *data, size_t len) {
  uint8_t x = 0;
  if (!data) return 0;
  for (size_t i = 0; i < len; ++i) {
    x ^= (uint8_t)data[i];
  }
  return x;
}

static inline bool dexLinkCharValido(char c) {
  // Allowlist alinhada a _RE_CODIGO do servidor: ^[A-Za-z0-9._:/ -]{1,64}$
  if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) return true;
  if (c == '.' || c == '_' || c == ':' || c == '/' || c == ' ' || c == '-') return true;
  return false;
}

static inline int dexLinkHexVal(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

/*
 * Remove espacos nas extremidades e valida rigorosamente o payload:
 *   - tamanho entre 1 e DEX_LINK_MAX_CODE (64) bytes
 *   - apenas ASCII imprimivel 0x20..0x7E, sem , * < > ' " \r \n
 * Retorna comprimento sanitizado (>0) ou 0 se invalido.
 */
static inline size_t dexLinkSanitizarCodigo(const char *src, size_t srcLen, char *dst, size_t dstCap) {
  if (!src || !dst || dstCap < 2U) return 0;

  size_t start = 0;
  size_t end = srcLen;
  while (start < end && (src[start] == ' ' || src[start] == '\t' || src[start] == '\r' || src[start] == '\n')) {
    start++;
  }
  while (end > start && (src[end - 1] == ' ' || src[end - 1] == '\t' || src[end - 1] == '\r' || src[end - 1] == '\n')) {
    end--;
  }

  size_t len = end - start;
  if (len == 0 || len > DEX_LINK_MAX_CODE || len >= dstCap) {
    dst[0] = '\0';
    return 0;
  }

  for (size_t i = 0; i < len; ++i) {
    char c = src[start + i];
    if (!dexLinkCharValido(c)) {
      dst[0] = '\0';
      return 0;
    }
    dst[i] = c;
  }
  dst[len] = '\0';
  return len;
}

static inline size_t dexLinkFormatarQR(char *outBuf, size_t outCap, uint32_t seq, const char *codigo) {
  if (!outBuf || !codigo || outCap < 16U) return 0;

  char limpo[DEX_LINK_MAX_CODE + 1];
  size_t codLen = dexLinkSanitizarCodigo(codigo, strlen(codigo), limpo, sizeof(limpo));
  if (codLen == 0) {
    outBuf[0] = '\0';
    return 0;
  }

  char corpo[96];
  int corpoLen = snprintf(corpo, sizeof(corpo), "QR,%lu,%s", (unsigned long)seq, limpo);
  if (corpoLen <= 0 || (size_t)corpoLen >= sizeof(corpo)) {
    outBuf[0] = '\0';
    return 0;
  }

  uint8_t crc = dexLinkXor(corpo, (size_t)corpoLen);
  int total = snprintf(outBuf, outCap, "$%s*%02X\n", corpo, (unsigned int)crc);
  if (total <= 0 || (size_t)total >= outCap) {
    outBuf[0] = '\0';
    return 0;
  }
  return (size_t)total;
}

static inline size_t dexLinkFormatarHB(char *outBuf, size_t outCap, bool camOk, uint32_t frames, float tempC) {
  if (!outBuf || outCap < 16U) return 0;

  // Protecao contra NaN/Inf sem depender de <math.h>
  if (!(tempC > -100.0f && tempC < 200.0f)) {
    tempC = 0.0f;
  }

  char corpo[64];
  int corpoLen = snprintf(corpo, sizeof(corpo), "HB,%u,%lu,%.1f",
                          camOk ? 1U : 0U, (unsigned long)frames, (double)tempC);
  if (corpoLen <= 0 || (size_t)corpoLen >= sizeof(corpo)) {
    outBuf[0] = '\0';
    return 0;
  }

  uint8_t crc = dexLinkXor(corpo, (size_t)corpoLen);
  int total = snprintf(outBuf, outCap, "$%s*%02X\n", corpo, (unsigned int)crc);
  if (total <= 0 || (size_t)total >= outCap) {
    outBuf[0] = '\0';
    return 0;
  }
  return (size_t)total;
}

static inline bool dexLinkValidarLinha(const char *linha, struct DexLinkFrame *out) {
  if (!linha || !out) return false;
  memset(out, 0, sizeof(*out));
  out->type = DEX_LINK_INVALID;

  size_t len = strlen(linha);
  while (len > 0 && (linha[len - 1] == '\n' || linha[len - 1] == '\r')) {
    len--;
  }
  if (len < 7U || len >= DEX_LINK_MAX_LINE || linha[0] != '$') {
    return false;
  }

  // O checksum ocupa exatamente os ultimos 3 caracteres: "*HH"
  if (linha[len - 3] != '*') return false;
  int hi = dexLinkHexVal(linha[len - 2]);
  int lo = dexLinkHexVal(linha[len - 1]);
  if (hi < 0 || lo < 0) return false;
  uint8_t crcEsperado = (uint8_t)((hi << 4) | lo);

  const char *corpo = linha + 1;
  size_t corpoLen = len - 4U; // exclui '$' e "*HH"
  if (corpoLen < 3U) return false;

  // Garante que nao ha '*' extra dentro do corpo
  for (size_t i = 0; i < corpoLen; ++i) {
    if (corpo[i] == '*' || corpo[i] == '$') return false;
  }

  if (dexLinkXor(corpo, corpoLen) != crcEsperado) {
    return false;
  }

  // Copia o corpo para buffer local terminado em '\0' para parse sem heap
  char buf[DEX_LINK_MAX_LINE];
  memcpy(buf, corpo, corpoLen);
  buf[corpoLen] = '\0';

  if (strncmp(buf, "QR,", 3) == 0) {
    const char *pSeq = buf + 3;
    const char *virg = strchr(pSeq, ',');
    if (!virg || virg == pSeq || *pSeq < '0' || *pSeq > '9') return false;

    char *endSeq = NULL;
    unsigned long seqVal = strtoul(pSeq, &endSeq, 10);
    if (endSeq != virg) return false;

    const char *pCod = virg + 1;
    size_t pCodLen = strlen(pCod);
    if (dexLinkSanitizarCodigo(pCod, pCodLen, out->codigo, sizeof(out->codigo)) == 0) {
      return false;
    }
    // Rejeita se o codigo original possuia espacos nao trimados nas pontas ou chars extras
    if (strlen(out->codigo) != pCodLen) return false;

    out->seq = (uint32_t)seqVal;
    out->type = DEX_LINK_QR;
    return true;
  }

  if (strncmp(buf, "HB,", 3) == 0) {
    const char *p1 = buf + 3;
    const char *v1 = strchr(p1, ',');
    if (!v1 || v1 == p1 || *p1 < '0' || *p1 > '9') return false;

    const char *p2 = v1 + 1;
    const char *v2 = strchr(p2, ',');
    if (!v2 || v2 == p2 || *p2 < '0' || *p2 > '9') return false;

    const char *p3 = v2 + 1;
    if (*p3 == '\0' || strchr(p3, ',') != NULL) return false;

    char *e1 = NULL;
    unsigned long camVal = strtoul(p1, &e1, 10);
    if (e1 != v1 || camVal > 1UL) return false;

    char *e2 = NULL;
    unsigned long frVal = strtoul(p2, &e2, 10);
    if (e2 != v2) return false;

    char *e3 = NULL;
    float tVal = strtof(p3, &e3);
    if (e3 == p3 || *e3 != '\0') return false;

    out->camOk = (camVal == 1UL);
    out->frames = (uint32_t)frVal;
    out->tempC = tVal;
    out->type = DEX_LINK_HB;
    return true;
  }

  return false;
}
