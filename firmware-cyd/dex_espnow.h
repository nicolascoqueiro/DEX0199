#pragma once
#include <stdint.h>
#include <string.h>

// Protocolo compacto ESP-NOW bidirecional (S3 -> CYD QR + CYD -> S3 ACK)
// Funciona sem Wi-Fi e permite varredura automatica de canal pela S3.
#define DEX_ESPNOW_MAGIC_QR    0xDE019901UL
#define DEX_ESPNOW_MAGIC_ACK   0xDE019902UL
#define DEX_ESPNOW_OFFLINE_CH  1

struct __attribute__((packed)) DexQrPacket {
  uint32_t magic;
  uint32_t keyHash;
  uint32_t seq;
  uint8_t  channel;
  char     deviceId[16];
  char     codigo[96];
};

struct __attribute__((packed)) DexAckPacket {
  uint32_t magic;
  uint32_t keyHash;
  uint32_t seq;
  uint8_t  channel;
};

static inline uint32_t dexHashKey(const char* key) {
  uint32_t h = 2166136261UL;
  while (key && *key) {
    h ^= (uint8_t)(*key++);
    h *= 16777619UL;
  }
  return h;
}
