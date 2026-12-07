#pragma once

#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

struct SyncStats {
  bool fsReady = false;
  uint32_t pendingCount = 0;
  uint32_t totalQueued = 0;
  uint32_t totalSynced = 0;
  unsigned long lastHttpStatus = 0;
  String lastError = "";
};

using SyncSendCallback = bool (*)(const String &path, const String &jsonBody, int &outHttpCode, String &outResp);
class SyncMiddleware {
public:
  SyncMiddleware();
  ~SyncMiddleware();

  bool begin(SyncSendCallback sendFn = nullptr);
  
  // Registra a leitura no banco interno (LittleFS) e sinaliza envio imediato
  bool registrarLeitura(const String &codigo, const String &origem = "qr");

  // Processa a fila pendente enviando ao servidor externo (chamar em task dedicada)
  void processarFila();

  // Forca tentativa imediata de sincronizacao
  void triggerSyncNow();

  // Limpa registros pendentes (uso administrativo/diagnostico)
  bool limparFila();

  SyncStats stats() const;

private:
  struct PendingOp {
    uint64_t eventId = 0;
    String codigo = "";
    String origem = "";
    unsigned long uptimeMs = 0;
  };
  
  SyncSendCallback sendFn_ = nullptr;

  bool appendToDiskLocked(const PendingOp &op);
  bool readNextFromDiskLocked(PendingOp &outOp);
  bool popFirstFromDiskLocked();
  uint32_t countLinesLocked();
  bool postToServer(const PendingOp &op, int &outHttpCode, String &outResp);

  SemaphoreHandle_t fsMutex_ = nullptr;
  bool fsReady_ = false;

  uint32_t pendingCount_ = 0;
  uint32_t totalQueued_ = 0;
  uint32_t totalSynced_ = 0;
  uint64_t nextEventSeq_ = 1;
  unsigned long lastHttpStatus_ = 0;
  unsigned long lastAttemptMs_ = 0;
  bool syncRequested_ = false;
  String lastError_ = "";
};
