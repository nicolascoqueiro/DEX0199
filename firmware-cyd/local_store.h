#pragma once
/*
 * Armazenamento local offline-first em LittleFS (flash interna da CYD).
 *
 * Arquivos:
 *   /catalogo.json -> copia local de usuarios, tipos, itens, aulas e autorizacoes
 *   /fila.jsonl    -> fila persistente de eventos pendentes (1 JSON por linha)
 *   /meta.json     -> contador de sequencia e ultimo horario sincronizado
 */

#include <Arduino.h>
#include <FS.h>
#include <LittleFS.h>
#include <ArduinoJson.h>
#include <RTClib.h>
#include <esp_system.h>

static const char* PATH_CATALOGO     = "/catalogo.json";
static const char* PATH_CATALOGO_TMP = "/catalogo.tmp";
static const char* PATH_FILA         = "/fila.jsonl";
static const char* PATH_FILA_TMP     = "/fila.tmp";
static const char* PATH_META         = "/meta.json";
static const char* PATH_META_TMP     = "/meta.tmp";

struct LocalStore {
  bool fsOK = false;
  JsonDocument catalogo;
  uint32_t seq = 0;
  uint32_t pendentes = 0;
  long lastEpoch = 1796000000L; // fallback caso nunca tenha sincronizado nem tenha RTC
  long tzOffsetS = -10800L;     // BRT (-03:00) padrao
  unsigned long lastEpochMillis = 0;

  static void recuperarTmp(const char* dest, const char* tmp) {
    if (!LittleFS.exists(dest) && LittleFS.exists(tmp)) {
      LittleFS.rename(tmp, dest);
    } else if (LittleFS.exists(dest) && LittleFS.exists(tmp)) {
      LittleFS.remove(tmp);
    }
  }

  static bool substituirArquivo(const char* tmp, const char* dest) {
    // Tenta rename direto (atomico no LittleFS POSIX); fallback para cores antigos
    if (LittleFS.rename(tmp, dest)) return true;
    LittleFS.remove(dest);
    return LittleFS.rename(tmp, dest);
  }

  bool begin() {
    fsOK = LittleFS.begin(true);
    if (!fsOK) {
      Serial.println("[FS] Erro ao montar LittleFS!");
      return false;
    }
    recuperarTmp(PATH_META, PATH_META_TMP);
    recuperarTmp(PATH_CATALOGO, PATH_CATALOGO_TMP);
    recuperarTmp(PATH_FILA, PATH_FILA_TMP);
    carregarMeta();
    if (!carregarCatalogo()) {
      semearCatalogoPadrao();
      salvarCatalogo();
    }
    recontarPendentes();
    Serial.printf("[FS] LittleFS OK (%u/%u bytes) | Pendentes: %u\n",
                  (unsigned)LittleFS.usedBytes(), (unsigned)LittleFS.totalBytes(), pendentes);
    return true;
  }

  void carregarMeta() {
    if (!LittleFS.exists(PATH_META)) return;
    fs::File f = LittleFS.open(PATH_META, "r");
    if (!f) return;
    JsonDocument doc;
    if (!deserializeJson(doc, f)) {
      seq = doc["seq"] | 0UL;
      long ep = doc["epoch"] | 0L;
      if (ep > 1700000000L) lastEpoch = ep;
      tzOffsetS = doc["tz"] | -10800L;
      lastEpochMillis = millis();
    }
    f.close();
  }

  bool salvarMeta() {
    if (!fsOK) return false;
    fs::File f = LittleFS.open(PATH_META_TMP, "w");
    if (!f) return false;
    JsonDocument doc;
    doc["seq"] = seq;
    doc["epoch"] = lastEpoch;
    doc["tz"] = tzOffsetS;
    size_t n = serializeJson(doc, f);
    f.close();
    if (n > 0) {
      if (substituirArquivo(PATH_META_TMP, PATH_META)) return true;
    }
    LittleFS.remove(PATH_META_TMP);
    return false;
  }

  void atualizarRelogioReferencia(long epoch, long tz, RTC_DS3231& rtc, bool rtcOK) {
    if (epoch > 1700000000L) {
      lastEpoch = epoch;
      tzOffsetS = tz;
      lastEpochMillis = millis();
      salvarMeta();
      if (rtcOK) {
        DateTime srv((uint32_t)(epoch + tz));
        DateTime cur = rtc.now();
        if (labs((long)srv.unixtime() - (long)cur.unixtime()) > 5) {
          rtc.adjust(srv);
        }
      }
    }
  }

  String formatarTimestamp(RTC_DS3231& rtc, bool rtcOK, bool& confiavel) {
    DateTime dt;
    if (rtcOK && !rtc.lostPower()) {
      dt = rtc.now();
      if (dt.year() >= 2024 && dt.year() <= 2099) {
        confiavel = true;
      } else {
        confiavel = false;
      }
    } else {
      confiavel = false;
    }
    if (!confiavel) {
      uint32_t est = (uint32_t)(lastEpoch + tzOffsetS + (long)((millis() - lastEpochMillis) / 1000UL));
      dt = DateTime(est);
    }
    char buf[24];
    snprintf(buf, sizeof(buf), "%04d-%02d-%02d %02d:%02d:%02d",
             dt.year(), dt.month(), dt.day(), dt.hour(), dt.minute(), dt.second());
    return String(buf);
  }

  bool carregarCatalogo() {
    if (!LittleFS.exists(PATH_CATALOGO)) return false;
    fs::File f = LittleFS.open(PATH_CATALOGO, "r");
    if (!f) return false;
    DeserializationError err = deserializeJson(catalogo, f);
    f.close();
    return !err && catalogo["usuarios"].is<JsonArray>();
  }

  bool salvarCatalogo() {
    if (!fsOK) return false;
    // Escrita atomica via arquivo temporario para proteger contra queda de energia
    fs::File f = LittleFS.open(PATH_CATALOGO_TMP, "w");
    if (!f) return false;
    size_t n = serializeJson(catalogo, f);
    f.close();
    if (n == 0) {
      LittleFS.remove(PATH_CATALOGO_TMP);
      return false;
    }
    if (substituirArquivo(PATH_CATALOGO_TMP, PATH_CATALOGO)) return true;
    LittleFS.remove(PATH_CATALOGO_TMP);
    return false;
  }

  bool aplicarSnapshotJson(const String& jsonStr) {
    JsonDocument novo;
    if (deserializeJson(novo, jsonStr)) return false;
    if (!(novo["ok"] | false) || !novo["usuarios"].is<JsonArray>()) return false;
    catalogo.set(novo.as<JsonVariantConst>());
    return salvarCatalogo();
  }

  void semearCatalogoPadrao() {
    catalogo.clear();
    catalogo["ttl_sessao_min"] = 5;
    catalogo["ttl_aut_h"] = 2;
    catalogo["prazo_casa_dias"] = 7;

    JsonArray us = catalogo["usuarios"].to<JsonArray>();
    JsonObject u1 = us.add<JsonObject>();
    u1["id"] = 2; u1["nome"] = "Prof. Responsavel"; u1["tipo"] = "docente"; u1["tag"] = "4D:87:4E:07";
    JsonObject u2 = us.add<JsonObject>();
    u2["id"] = 3; u2["nome"] = "Monitor Lab"; u2["tipo"] = "monitor"; u2["tag"] = "C0:3E:35:5C";

    JsonArray ts = catalogo["tipos"].to<JsonArray>();
    const char* nomesIndiv[] = { "Arduino Uno", "ESP32 DevKit", "Protoboard 830 pts", "Multimetro" };
    for (int i = 0; i < 4; i++) {
      JsonObject t = ts.add<JsonObject>();
      t["id"] = i + 1; t["nome"] = nomesIndiv[i]; t["qtd"] = 0;
    }
    JsonObject tj = ts.add<JsonObject>();
    tj["id"] = 5; tj["nome"] = "Jumpers (unid.)"; tj["qtd"] = 1; tj["cod"] = "DEX-CX-JUMP"; tj["tot"] = 200; tj["disp"] = 200;
    JsonObject tr = ts.add<JsonObject>();
    tr["id"] = 6; tr["nome"] = "Resistores (unid.)"; tr["qtd"] = 1; tr["cod"] = "DEX-CX-RES"; tr["tot"] = 500; tr["disp"] = 500;

    JsonArray its = catalogo["itens"].to<JsonArray>();
    const char* rot[] = { "Arduino Uno #1", "Arduino Uno #2", "ESP32 DevKit #1", "Protoboard 830 pts #1", "Multimetro #1" };
    const char* qrs[] = { "DEX-0001", "DEX-0002", "DEX-0003", "DEX-0004", "DEX-0005" };
    const int tids[]  = { 1, 1, 2, 3, 4 };
    for (int i = 0; i < 5; i++) {
      JsonObject it = its.add<JsonObject>();
      it["id"] = i + 1; it["tipo_id"] = tids[i]; it["rotulo"] = rot[i];
      it["nfc"] = ""; it["qr"] = qrs[i]; it["estado"] = "disponivel"; it["resp"] = "";
    }
    catalogo["aulas"].to<JsonArray>();
    catalogo["autorizacoes"].to<JsonArray>();
  }

  void recontarPendentes() {
    pendentes = 0;
    if (!fsOK || !LittleFS.exists(PATH_FILA)) return;
    fs::File f = LittleFS.open(PATH_FILA, "r");
    if (!f) return;
    while (f.available()) {
      String line = f.readStringUntil('\n');
      line.trim();
      if (line.length() > 2) pendentes++;
    }
    f.close();
  }

  bool enfileirarEvento(const char* deviceId, const char* op, const String& usuarioTag,
                        const JsonDocument& payloadDoc, RTC_DS3231& rtc, bool rtcOK) {
    if (!fsOK) return false;
    seq++;
    bool relOk = false;
    String ts = formatarTimestamp(rtc, rtcOK, relOk);

    JsonDocument ev;
    char rndBuf[10];
    snprintf(rndBuf, sizeof(rndBuf), "%08x", (unsigned)esp_random());
    ev["uuid"] = String(deviceId) + "-" + String(lastEpoch) + "-" + String(seq) + "-" + String(rndBuf);
    ev["op"] = op;
    ev["data"] = ts;
    ev["relogio_confiavel"] = relOk ? 1 : 0;
    ev["usuario_tag"] = usuarioTag;
    ev["payload"].set(payloadDoc.as<JsonVariantConst>());

    fs::File f = LittleFS.open(PATH_FILA, "a");
    if (!f) return false;
    size_t n = serializeJson(ev, f);
    size_t nl = (n > 0) ? f.print('\n') : 0;
    f.close();
    if (n == 0 || nl == 0) return false;

    pendentes++;
    salvarMeta();
    return true;
  }

  // Monta um JSON {"dispositivo": "...", "eventos": [ ... ]} com ate maxEventos validos da fila
  // Pula linhas JSON corrompidas para evitar poison pill na sincronizacao
  int montarLoteJson(const char* deviceId, int maxEventos, String& outJson) {
    if (!fsOK || !LittleFS.exists(PATH_FILA)) return 0;
    fs::File f = LittleFS.open(PATH_FILA, "r");
    if (!f) return 0;

    outJson = String("{\"dispositivo\":\"") + deviceId + "\",\"eventos\":[";
    int n = 0;
    int corrompidas = 0;
    while (f.available() && n < maxEventos) {
      String line = f.readStringUntil('\n');
      line.trim();
      if (line.length() <= 2) continue;
      JsonDocument chk;
      if (deserializeJson(chk, line) || !chk.is<JsonObject>() || chk["uuid"].isNull()) {
        corrompidas++;
        Serial.println("[FS] Linha corrompida ignorada em /fila.jsonl");
        continue;
      }
      if (n > 0) outJson += ",";
      outJson += line;
      n++;
    }
    f.close();
    outJson += "]}";
    if (n == 0 && corrompidas > 0) {
      LittleFS.remove(PATH_FILA);
      pendentes = 0;
    }
    return n;
  }

  // Remove da fila todos os eventos cujos uuids foram confirmados (e descarta linhas corrompidas)
  void removerConfirmados(JsonArray confirmados) {
    if (!fsOK || !LittleFS.exists(PATH_FILA) || confirmados.size() == 0) return;

    fs::File in = LittleFS.open(PATH_FILA, "r");
    fs::File out = LittleFS.open(PATH_FILA_TMP, "w");
    if (!in || !out) {
      if (in) in.close();
      if (out) out.close();
      LittleFS.remove(PATH_FILA_TMP);
      return;
    }

    uint32_t restantes = 0;
    bool erroEscrita = false;
    while (in.available()) {
      String line = in.readStringUntil('\n');
      line.trim();
      if (line.length() <= 2) continue;

      JsonDocument chk;
      if (deserializeJson(chk, line) || !chk.is<JsonObject>() || chk["uuid"].isNull()) {
        continue; // remove linha corrompida durante compactacao
      }

      const char* lineUuid = chk["uuid"] | "";
      bool ok = false;
      for (JsonVariant v : confirmados) {
        const char* confUuid = v.as<const char*>();
        if (confUuid && strcmp(lineUuid, confUuid) == 0) {
          ok = true;
          break;
        }
      }
      if (!ok) {
        if (out.println(line) == 0) {
          erroEscrita = true;
          break;
        }
        restantes++;
      }
    }
    in.close();
    out.close();

    if (erroEscrita) {
      LittleFS.remove(PATH_FILA_TMP);
      Serial.println("[FS] Erro ao compactar /fila.jsonl; fila original preservada.");
      return;
    }

    if (restantes > 0) {
      if (!substituirArquivo(PATH_FILA_TMP, PATH_FILA)) {
        LittleFS.remove(PATH_FILA_TMP);
        return;
      }
    } else {
      LittleFS.remove(PATH_FILA);
      LittleFS.remove(PATH_FILA_TMP);
    }
    pendentes = restantes;
  }
};
