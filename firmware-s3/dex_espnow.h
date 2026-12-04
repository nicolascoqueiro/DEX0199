#pragma once
#include <stdint.h>
#include <string.h>

// Protocolo compacto ESP-NOW (S3 -> CYD) para leitura de QR sem depender de Wi-Fi
#define DEX_ESPNOW_MAGIC       0xDE019901UL
#define DEX_ESPNOW_OFFLINE_CH  1

struct __attribute__((packed)) DexQrPacket {
  uint32_t magic;
  uint32_t keyHash;
  uint32_t seq;
  char deviceId[16];
  char codigo[96];
};

static inline uint32_t dexHashKey(const char* key) {
  uint32_t h = 2166136261UL;
  while (key && *key) {
    h ^= (uint8_t)(*key++);
    h *= 16777619UL;
  }
  return h;
}
