#include "sync_middleware.h"
#include "config.h"

#include <WiFi.h>
#include <ArduinoJson.h>
#include <FS.h>
#include <LittleFS.h>

static const char *QUEUE_FILE = "/offline_queue.jsonl";
static const char *TEMP_FILE  = "/offline_queue.tmp";
static const uint32_t MAX_QUEUE_ITEMS = 2000; // Protecao contra lotacao da Flash

SyncMiddleware::SyncMiddleware() {
  fsMutex_ = xSemaphoreCreateMutex();
}

SyncMiddleware::~SyncMiddleware() {
  if (fsMutex_ != nullptr) {
    vSemaphoreDelete(fsMutex_);
    fsMutex_ = nullptr;
  }
}

bool SyncMiddleware::begin(SyncSendCallback sendFn) {
  if (fsMutex_ == nullptr) return false;

  sendFn_ = sendFn;
  if (xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(1000)) == pdTRUE) {
    if (!LittleFS.begin(true)) { // true = formata automaticamente se corrompido/virgem
      Serial.println("[SYNC] Falha ao montar LittleFS!");
      fsReady_ = false;
      xSemaphoreGive(fsMutex_);
      return false;
    }

    // Limpa eventual arquivo temporario interrompido por queda de energia
    if (LittleFS.exists(TEMP_FILE)) {
      LittleFS.remove(TEMP_FILE);
    }

    fsReady_ = true;
    pendingCount_ = countLinesLocked();
    nextEventSeq_ = (uint64_t)esp_random() << 16 | (pendingCount_ + 1);

    Serial.printf("[SYNC] LittleFS pronto. Operacoes pendentes na Flash: %u\n", pendingCount_);
    xSemaphoreGive(fsMutex_);
    return true;
  }
  return false;
}

uint32_t SyncMiddleware::countLinesLocked() {
  if (!fsReady_ || !LittleFS.exists(QUEUE_FILE)) return 0;

  File f = LittleFS.open(QUEUE_FILE, FILE_READ);
  if (!f) return 0;

  uint32_t count = 0;
  while (f.available()) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (line.length() > 0) {
      count++;
    }
  }
  f.close();
  return count;
}

bool SyncMiddleware::appendToDiskLocked(const PendingOp &op) {
  if (!fsReady_) return false;

  if (pendingCount_ >= MAX_QUEUE_ITEMS) {
    lastError_ = "Fila local cheia (limite atingido)";
    Serial.println("[SYNC] AVISO: Fila offline cheia, descarte preventivo.");
    return false;
  }

  File f = LittleFS.open(QUEUE_FILE, FILE_APPEND);
  if (!f) {
    lastError_ = "Erro ao abrir arquivo de fila para escrita";
    return false;
  }

  JsonDocument doc;
  doc["eid"] = op.eventId;
  doc["cod"] = op.codigo;
  doc["org"] = op.origem;
  doc["up"]  = op.uptimeMs;
  doc["ts"]  = op.timestampEpoch;

  String line;
  serializeJson(doc, line);
  size_t written = f.println(line);
  f.flush();
  f.close();

  if (written == 0) {
    lastError_ = "Falha de escrita na Flash";
    return false;
  }

  pendingCount_++;
  totalQueued_++;
  return true;
}

bool SyncMiddleware::readNextFromDiskLocked(PendingOp &outOp) {
  if (!fsReady_ || !LittleFS.exists(QUEUE_FILE)) return false;

  File f = LittleFS.open(QUEUE_FILE, FILE_READ);
  if (!f) return false;

  bool found = false;
  while (f.available()) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (line.length() == 0) continue;

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, line);
    if (!err) {
      outOp.eventId        = doc["eid"] | 0ULL;
      outOp.codigo         = doc["cod"] | "";
      outOp.origem         = doc["org"] | "qr";
      outOp.uptimeMs       = doc["up"]  | 0UL;
      outOp.timestampEpoch = doc["ts"]  | 0LL;
      found = true;
      break;
    }
  }
  f.close();
  return found;
}

bool SyncMiddleware::popFirstFromDiskLocked() {
  if (!fsReady_ || !LittleFS.exists(QUEUE_FILE)) return false;

  File src = LittleFS.open(QUEUE_FILE, FILE_READ);
  if (!src) return false;

  File dst = LittleFS.open(TEMP_FILE, FILE_WRITE);
  if (!dst) {
    src.close();
    return false;
  }

  bool skippedFirst = false;
  uint32_t remaining = 0;

  while (src.available()) {
    String line = src.readStringUntil('\n');
    line.trim();
    if (line.length() == 0) continue;

    if (!skippedFirst) {
      skippedFirst = true; // Descarta a operacao recem-sincronizada
      continue;
    }

    dst.println(line);
    remaining++;
  }

  dst.flush();
  dst.close();
  src.close();

  LittleFS.remove(QUEUE_FILE);
  if (remaining > 0) {
    LittleFS.rename(TEMP_FILE, QUEUE_FILE);
  } else {
    LittleFS.remove(TEMP_FILE);
  }

  pendingCount_ = remaining;
  return true;
}

bool SyncMiddleware::registrarLeitura(const String &codigo, const String &origem, time_t timestampEpoch) {
  if (!fsReady_ || fsMutex_ == nullptr) return false;

  PendingOp op;
  op.codigo = codigo;
  op.origem = origem;
  op.uptimeMs = millis();
  op.timestampEpoch = (timestampEpoch > 0) ? static_cast<int64_t>(timestampEpoch) : 0LL;

  bool ok = false;
  if (xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(500)) == pdTRUE) {
    op.eventId = nextEventSeq_++;
    ok = appendToDiskLocked(op);
    if (ok) {
      syncRequested_ = true;
      Serial.printf("[SYNC] Salvo no banco local (%u pendentes, ts=%lld): %s\n",
                    pendingCount_, (long long)op.timestampEpoch, codigo.c_str());
    }
    xSemaphoreGive(fsMutex_);
  }
  return ok;
}

bool SyncMiddleware::postToServer(const PendingOp &op, int &outHttpCode, String &outResp) {
  if (WiFi.status() != WL_CONNECTED) {
    outHttpCode = 0;
    outResp = "WiFi desconectado";
    return false;
  }

  JsonDocument payload;
  payload["dispositivo"] = DEVICE_ID;
  payload["codigo"] = op.codigo;
  payload["origem"] = op.origem;
  payload["event_id"] = String((unsigned long)op.eventId);
  payload["offline_delay_ms"] = (millis() >= op.uptimeMs) ? (millis() - op.uptimeMs) : 0;
  if (op.timestampEpoch > 0) {
    payload["timestamp_epoch"] = (long long)op.timestampEpoch;
  }

  String body;
  serializeJson(payload, body);

  if (sendFn_ != nullptr) {
    return sendFn_("/api/camera/leitura", body, outHttpCode, outResp);
  }

  outHttpCode = -1;
  outResp = "Callback de envio nao configurado";
  return false;
}

void SyncMiddleware::processarFila() {
  if (!fsReady_ || fsMutex_ == nullptr) return;

  // Se nao houver rede, nao tenta abrir socket (evita timeout desnecessario)
  if (WiFi.status() != WL_CONNECTED) return;

  unsigned long now = millis();
  bool shouldRun = false;

  if (xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    if (pendingCount_ > 0 && (syncRequested_ || (now - lastAttemptMs_ >= SYNC_RETRY_MS))) {
      shouldRun = true;
      syncRequested_ = false;
      lastAttemptMs_ = now;
    }
    xSemaphoreGive(fsMutex_);
  }

  if (!shouldRun) return;

  // Drena a fila enquanto houver itens e o servidor continuar respondendo 200 OK
  while (WiFi.status() == WL_CONNECTED) {
    PendingOp op;
    bool hasItem = false;

    if (xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(200)) == pdTRUE) {
      hasItem = readNextFromDiskLocked(op);
      xSemaphoreGive(fsMutex_);
    }

    if (!hasItem) break;

    int httpCode = 0;
    String resp = "";
    bool sent = postToServer(op, httpCode, resp);

    if (xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(500)) == pdTRUE) {
      lastHttpStatus_ = (httpCode > 0) ? (unsigned long)httpCode : 0;
      if (sent) {
        popFirstFromDiskLocked();
        totalSynced_++;
        lastError_ = "";
        Serial.printf("[SYNC] Replicado para servidor (%u restantes): %s\n", pendingCount_, op.codigo.c_str());
      } else {
        lastError_ = "HTTP " + String(httpCode) + ": " + resp;
        Serial.printf("[SYNC] Servidor indisponivel (%s). Mantendo %u itens na Flash.\n",
                      lastError_.c_str(), pendingCount_);
        xSemaphoreGive(fsMutex_);
        break; // Interrompe o lote e aguarda proximo ciclo de retry
      }
      xSemaphoreGive(fsMutex_);
    }

    vTaskDelay(pdMS_TO_TICKS(20)); // Pequena pausa entre envios em lote
  }
}

void SyncMiddleware::triggerSyncNow() {
  if (fsMutex_ && xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    syncRequested_ = true;
    xSemaphoreGive(fsMutex_);
  }
}

bool SyncMiddleware::limparFila() {
  if (!fsReady_ || fsMutex_ == nullptr) return false;
  if (xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(500)) == pdTRUE) {
    LittleFS.remove(QUEUE_FILE);
    LittleFS.remove(TEMP_FILE);
    pendingCount_ = 0;
    lastError_ = "";
    xSemaphoreGive(fsMutex_);
    return true;
  }
  return false;
}

SyncStats SyncMiddleware::stats() const {
  SyncStats st;
  if (fsMutex_ && xSemaphoreTake(fsMutex_, pdMS_TO_TICKS(50)) == pdTRUE) {
    st.fsReady = fsReady_;
    st.pendingCount = pendingCount_;
    st.totalQueued = totalQueued_;
    st.totalSynced = totalSynced_;
    st.lastHttpStatus = lastHttpStatus_;
    st.lastError = lastError_;
    xSemaphoreGive(fsMutex_);
  }
  return st;
}
