#pragma once
/*
 * Armazenamento local offline-first em LittleFS (flash interna da CYD).
 *
 * Arquivos:
 *   /catalogo.json     -> cache local (usuarios, tipos, itens, aulas, autorizacoes)
 *   /fila.jsonl        -> fila persistente de eventos pendentes (1 JSON por linha)
 *   /deadletter.jsonl  -> quarentena de linhas corrompidas ou rejeitadas (max 16 KB)
 *   /meta.json         -> ETag do snapshot e relogio de referencia (baixa escrita)
 *   /conferencia.json  -> persistencia da sessao de conferencia em andamento
 */

#include <Arduino.h>
#include <FS.h>
#include <LittleFS.h>
#include <ArduinoJson.h>
#include <RTClib.h>
#include <esp_system.h>
#if defined(__has_include)
  #if __has_include(<esp_random.h>)
    #include <esp_random.h>
  #endif
#endif
#include <esp_timer.h>
#include "config.h"

#if ARDUINOJSON_VERSION_MAJOR < 7
  #error "Instale ArduinoJson v7+ (Benoit Blanchon) para compilar DEX0199!"
#endif

static const char* PATH_CATALOGO        = "/catalogo.json";
static const char* PATH_CATALOGO_TMP    = "/catalogo.tmp";
static const char* PATH_FILA            = "/fila.jsonl";
static const char* PATH_FILA_TMP        = "/fila.tmp";
static const char* PATH_META            = "/meta.json";
static const char* PATH_META_TMP        = "/meta.tmp";
static const char* PATH_DEADLETTER      = "/deadletter.jsonl";
static const char* PATH_CONFERENCIA     = "/conferencia.json";
static const char* PATH_CONFERENCIA_TMP = "/conferencia.tmp";

static const size_t MIN_FS_FREE_BYTES    = 32768U; // 32 KB livres obrigatorios
static const size_t MAX_DEADLETTER_BYTES = 16384U; // 16 KB limite de quarentena

struct LocalStore {
  bool fsOK = false;
  JsonDocument catalogo;
  uint32_t pendentes = 0;

  long lastEpoch = 1767225600L; // fallback 2026-01-01 UTC
  long lastEpochSalvo = 0L;
  long tzOffsetS = -10800L;     // BRT (-03:00) padrao
  uint64_t lastEpochMonoS = 0ULL;

  String etag = "";
  String etagSalvo = "";

  // Tempo monotonico em segundos (64 bits — sem wraparound de 49,7 dias - FW-19)
  static uint64_t monotonicSec() {
    return (uint64_t)(esp_timer_get_time() / 1000000ULL);
  }

  // UUID v4 criptograficamente aleatorio via hardware TRNG (FW-05 / SEC-14)
  static String gerarUuidV4() {
    uint8_t b[16];
    esp_fill_random(b, sizeof(b));
    b[6] = (uint8_t)((b[6] & 0x0FU) | 0x40U); // versao 4
    b[8] = (uint8_t)((b[8] & 0x3FU) | 0x80U); // variante RFC 4122
    char buf[37];
    snprintf(buf, sizeof(buf),
             "%02x%02x%02x%02x-%02x%02x-%02x%02x-%02x%02x-%02x%02x%02x%02x%02x%02x",
             b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7],
             b[8], b[9], b[10], b[11], b[12], b[13], b[14], b[15]);
    return String(buf);
  }

  size_t espacoLivreBytes() const {
    if (!fsOK) return 0;
    size_t tot = LittleFS.totalBytes();
    size_t used = LittleFS.usedBytes();
    return (tot > used) ? (tot - used) : 0;
  }

  bool temEspacoLivre(size_t minimo = MIN_FS_FREE_BYTES) const {
    return fsOK && (espacoLivreBytes() >= minimo);
  }

  // Recovery automatico de .tmp orfaos apos queda de energia no meio de uma gravacao (FW-04)
  void recuperarOrfao(const char* principal, const char* tmp) {
    if (!fsOK) return;
    bool temMain = LittleFS.exists(principal);
    bool temTmp = LittleFS.exists(tmp);
    if (!temMain && temTmp) {
      fs::File f = LittleFS.open(tmp, "r");
      size_t sz = f ? f.size() : 0;
      if (f) f.close();
      if (sz > 0) {
        if (LittleFS.rename(tmp, principal)) {
          Serial.printf("[FS] Recuperado arquivo orfao %s -> %s (%u B)\n",
                        tmp, principal, (unsigned)sz);
        }
      } else {
        LittleFS.remove(tmp);
      }
    } else if (temMain && temTmp) {
      LittleFS.remove(tmp);
    }
  }

  // Substituicao segura de arquivo (valida tmp > 0 bytes antes de remover destino)
  bool substituirAtomico(const char* tmp, const char* destino) {
    if (!fsOK || !LittleFS.exists(tmp)) return false;
    fs::File f = LittleFS.open(tmp, "r");
    size_t sz = f ? f.size() : 0;
    if (f) f.close();
    if (sz == 0) {
      LittleFS.remove(tmp);
      return false;
    }
    if (LittleFS.exists(destino)) {
      LittleFS.remove(destino);
    }
    return LittleFS.rename(tmp, destino);
  }

  bool begin() {
    // Tenta montar particao customizada 'littlefs' (partitions.csv) e faz fallback para 'spiffs'
    fsOK = LittleFS.begin(false, "/littlefs", 10, "littlefs");
    if (!fsOK) {
      fsOK = LittleFS.begin(false, "/littlefs", 10, "spiffs");
    }
    if (!fsOK) {
      fsOK = LittleFS.begin(true, "/littlefs", 10, "littlefs");
    }
    if (!fsOK) {
      fsOK = LittleFS.begin(true, "/littlefs", 10, "spiffs");
    }
    if (!fsOK) {
      Serial.println("[FS] Erro critico ao montar LittleFS!");
      return false;
    }

    lastEpochMonoS = monotonicSec();

    // Recovery automatico de todos os arquivos temporarios antes de abrir
    recuperarOrfao(PATH_META, PATH_META_TMP);
    recuperarOrfao(PATH_CATALOGO, PATH_CATALOGO_TMP);
    recuperarOrfao(PATH_FILA, PATH_FILA_TMP);
    recuperarOrfao(PATH_CONFERENCIA, PATH_CONFERENCIA_TMP);

    carregarMeta();
    if (!carregarCatalogo()) {
#if DEX_ENABLE_DEMO_SEED == 1
      Serial.println("[FS] Catalogo vazio -> semeando dados DEMO (DEX_ENABLE_DEMO_SEED=1).");
      semearCatalogoPadrao();
      salvarCatalogo();
#else
      Serial.println("[FS] Catalogo vazio -> aguardando primeiro snapshot do servidor.");
      inicializarCatalogoVazio();
#endif
    }
    recontarPendentes();
    Serial.printf("[FS] LittleFS OK (%u/%u B usados, livre=%u B) | Pendentes: %u\n",
                  (unsigned)LittleFS.usedBytes(), (unsigned)LittleFS.totalBytes(),
                  (unsigned)espacoLivreBytes(), pendentes);
    return true;
  }

  void carregarMeta() {
    if (!fsOK || !LittleFS.exists(PATH_META)) return;
    fs::File f = LittleFS.open(PATH_META, "r");
    if (!f) return;
    JsonDocument doc;
    if (!deserializeJson(doc, f)) {
      long ep = doc["epoch"] | 0L;
      if (ep > 1700000000L) {
        lastEpoch = ep;
        lastEpochSalvo = ep;
      }
      tzOffsetS = doc["tz"] | -10800L;
      etag = doc["etag"] | "";
      etagSalvo = etag;
      lastEpochMonoS = monotonicSec();
    }
    f.close();
  }

  // Persiste /meta.json apenas se etag mudou ou drift > 1h (reduz desgaste de flash >99% - FW-11)
  void salvarMeta(bool forcar = false) {
    if (!fsOK) return;
    bool mudouEtag = (etag != etagSalvo);
    bool mudouEpoch = (labs(lastEpoch - lastEpochSalvo) > 3600L);
    if (!forcar && !mudouEtag && !mudouEpoch) return;
    if (!temEspacoLivre(4096U)) return;

    fs::File f = LittleFS.open(PATH_META_TMP, "w");
    if (!f) return;
    JsonDocument doc;
    doc["epoch"] = lastEpoch;
    doc["tz"] = tzOffsetS;
    doc["etag"] = etag;
    size_t n = serializeJson(doc, f);
    f.close();
    if (n > 0 && substituirAtomico(PATH_META_TMP, PATH_META)) {
      etagSalvo = etag;
      lastEpochSalvo = lastEpoch;
    } else {
      LittleFS.remove(PATH_META_TMP);
    }
  }

  void atualizarRelogioReferencia(long epoch, long tz, RTC_DS3231& rtc, bool rtcOK) {
    if (epoch > 1700000000L) {
      lastEpoch = epoch;
      tzOffsetS = tz;
      lastEpochMonoS = monotonicSec();
      salvarMeta(false);
      if (rtcOK) {
        DateTime srv((uint32_t)(epoch + tz));
        DateTime cur = rtc.now();
        bool curValido = (!rtc.lostPower() && cur.year() >= 2024 && cur.year() <= 2099);
        if (!curValido || labs((long)srv.unixtime() - (long)cur.unixtime()) > 5L) {
          rtc.adjust(srv);
        }
      }
    }
  }

  uint32_t estimarUnixLocal(RTC_DS3231& rtc, bool rtcOK, bool& confiavel) const {
    confiavel = false;
    if (rtcOK && !rtc.lostPower()) {
      DateTime dt = rtc.now();
      if (dt.year() >= 2024 && dt.year() <= 2099) {
        confiavel = true;
        return dt.unixtime();
      }
    }
    uint64_t curMono = monotonicSec();
    uint64_t delta = (curMono >= lastEpochMonoS) ? (curMono - lastEpochMonoS) : 0ULL;
    int64_t est = (int64_t)lastEpoch + (int64_t)tzOffsetS + (int64_t)delta;
    if (est < 1704067200LL) est = 1767225600LL;
    return (uint32_t)est;
  }

  String formatarTimestamp(RTC_DS3231& rtc, bool rtcOK, bool& confiavel, long offsetSeg = 0L) const {
    uint32_t unixLocal = estimarUnixLocal(rtc, rtcOK, confiavel);
    int64_t ajustado = (int64_t)unixLocal + (int64_t)offsetSeg;
    if (ajustado < 0) ajustado = 0;
    DateTime dt((uint32_t)ajustado);
    char buf[24];
    snprintf(buf, sizeof(buf), "%04d-%02d-%02d %02d:%02d:%02d",
             dt.year(), dt.month(), dt.day(), dt.hour(), dt.minute(), dt.second());
    return String(buf);
  }

  void inicializarCatalogoVazio() {
    catalogo.clear();
    catalogo["ttl_sessao_min"] = 5;
    catalogo["ttl_aut_h"] = 2;
    catalogo["prazo_casa_dias"] = 7;
    JsonObject cfgObj = catalogo["config"].to<JsonObject>();
    cfgObj["devolucao_expressa"] = 0;
    cfgObj["feedback_obrigatorio"] = 0;
    cfgObj["bloquear_casa_atrasado"] = 1;
    catalogo["usuarios"].to<JsonArray>();
    catalogo["tipos"].to<JsonArray>();
    catalogo["itens"].to<JsonArray>();
    catalogo["aulas"].to<JsonArray>();
    catalogo["autorizacoes"].to<JsonArray>();
  }

  bool carregarCatalogo() {
    if (!fsOK || !LittleFS.exists(PATH_CATALOGO)) return false;
    fs::File f = LittleFS.open(PATH_CATALOGO, "r");
    if (!f) return false;
    catalogo.clear();
    DeserializationError err = deserializeJson(catalogo, f);
    f.close();
    return !err && catalogo["usuarios"].is<JsonArray>();
  }

  bool salvarCatalogo() {
    if (!temEspacoLivre()) {
      Serial.println("[FS] Espaco insuficiente (<32 KB) para salvar catalogo!");
      return false;
    }
    fs::File f = LittleFS.open(PATH_CATALOGO_TMP, "w");
    if (!f) return false;
    size_t n = serializeJson(catalogo, f);
    f.close();
    if (n == 0) {
      LittleFS.remove(PATH_CATALOGO_TMP);
      return false;
    }
    return substituirAtomico(PATH_CATALOGO_TMP, PATH_CATALOGO);
  }

  // Streaming snapshot direto de /catalogo.tmp -> catalogo (elimina copia tripla em RAM - FW-07)
  bool aplicarSnapshotDeArquivo(const char* pathTmp = PATH_CATALOGO_TMP) {
    if (!fsOK || !LittleFS.exists(pathTmp)) return false;

    fs::File f = LittleFS.open(pathTmp, "r");
    if (!f) return false;

    catalogo.clear();
    DeserializationError err = deserializeJson(catalogo, f);
    f.close();

    bool valido = !err && (catalogo["ok"] | false) && catalogo["usuarios"].is<JsonArray>();
    if (!valido) {
      LittleFS.remove(pathTmp);
      // Restaura o catalogo anterior que continua intacto em /catalogo.json
      if (!carregarCatalogo()) {
        inicializarCatalogoVazio();
      }
      return false;
    }

    if (!substituirAtomico(pathTmp, PATH_CATALOGO)) {
      return false;
    }
    return true;
  }

#if DEX_ENABLE_DEMO_SEED == 1
  void semearCatalogoPadrao() {
    catalogo.clear();
    catalogo["ttl_sessao_min"] = 5;
    catalogo["ttl_aut_h"] = 2;
    catalogo["prazo_casa_dias"] = 7;
    JsonObject cfgObj = catalogo["config"].to<JsonObject>();
    cfgObj["devolucao_expressa"] = 1;
    cfgObj["feedback_obrigatorio"] = 0;
    cfgObj["bloquear_casa_atrasado"] = 1;

    JsonArray us = catalogo["usuarios"].to<JsonArray>();
    JsonObject u1 = us.add<JsonObject>();
    u1["id"] = 2; u1["nome"] = "Prof. Responsavel"; u1["tipo"] = "docente"; u1["tag"] = "4D:87:4E:07";
    JsonObject u2 = us.add<JsonObject>();
    u2["id"] = 3; u2["nome"] = "Monitor Lab"; u2["tipo"] = "monitor"; u2["tag"] = "C0:3E:35:5C";

    JsonArray ts = catalogo["tipos"].to<JsonArray>();
    const char* nomesIndiv[] = { "Arduino Uno", "ESP32 DevKit", "Protoboard 830 pts", "Multimetro" };
    for (int i = 0; i < 4; i++) {
      JsonObject t = ts.add<JsonObject>();
      t["id"] = i + 1; t["nome"] = nomesIndiv[i]; t["qtd"] = 0; t["casa"] = 1;
    }
    JsonObject tj = ts.add<JsonObject>();
    tj["id"] = 5; tj["nome"] = "Jumpers (unid.)"; tj["qtd"] = 1; tj["casa"] = 1;
    tj["cod"] = "DEX-CX-JUMP"; tj["tot"] = 200; tj["disp"] = 200;

    JsonArray its = catalogo["itens"].to<JsonArray>();
    const char* rot[] = { "Arduino Uno #1", "Arduino Uno #2", "ESP32 DevKit #1", "Protoboard #1", "Multimetro #1" };
    const char* qrs[] = { "DEX-0001", "DEX-0002", "DEX-0003", "DEX-0004", "DEX-0005" };
    const int tids[]  = { 1, 1, 2, 3, 4 };
    for (int i = 0; i < 5; i++) {
      JsonObject it = its.add<JsonObject>();
      it["id"] = i + 1; it["tipo_id"] = tids[i]; it["rotulo"] = rot[i];
      it["nfc"] = ""; it["qr"] = qrs[i]; it["estado"] = "disponivel";
      it["resp"] = ""; it["mod"] = ""; it["exp_id"] = 0; it["casa"] = 1;
    }
    catalogo["aulas"].to<JsonArray>();
    catalogo["autorizacoes"].to<JsonArray>();
  }
#endif

  // Quarentena com limite de 16 KB para poison pills e eventos rejeitados
  void moverParaDeadletter(const String& linha, const char* motivo) {
    if (!fsOK || linha.length() == 0) return;
    if (LittleFS.exists(PATH_DEADLETTER)) {
      fs::File chk = LittleFS.open(PATH_DEADLETTER, "r");
      size_t sz = chk ? chk.size() : 0;
      if (chk) chk.close();
      if (sz >= MAX_DEADLETTER_BYTES) {
        LittleFS.remove(PATH_DEADLETTER);
      }
    }
    if (!temEspacoLivre(4096U)) return;
    fs::File dl = LittleFS.open(PATH_DEADLETTER, "a");
    if (!dl) return;
    dl.print("{\"motivo\":\"");
    dl.print(motivo ? motivo : "erro");
    dl.print("\",\"raw\":");
    // Escapa como string JSON se nao for JSON valido
    JsonDocument testDoc;
    if (!deserializeJson(testDoc, linha)) {
      dl.print(linha);
    } else {
      JsonDocument wrap;
      wrap["corrompido"] = linha;
      serializeJson(wrap, dl);
    }
    dl.println("}");
    dl.close();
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
    (void)deviceId;
    if (!temEspacoLivre()) {
      Serial.println("[FS] LittleFS cheio (<32 KB livres)! Evento nao enfileirado.");
      return false;
    }

    bool relOk = false;
    String ts = formatarTimestamp(rtc, rtcOK, relOk);

    JsonDocument ev;
    ev["uuid"] = gerarUuidV4();
    ev["op"] = op;
    ev["data"] = ts;
    ev["relogio_confiavel"] = relOk ? 1 : 0;
    ev["usuario_tag"] = usuarioTag;
    ev["payload"].set(payloadDoc.as<JsonVariantConst>());

    fs::File f = LittleFS.open(PATH_FILA, "a");
    if (!f) return false;
    size_t written = serializeJson(ev, f);
    if (written > 0) {
      f.print('\n');
    }
    f.close();

    if (written == 0) return false;
    pendentes++;
    return true;
  }

  // Monta lote JSON com anti-poison-pill: valida cada linha e isola linhas corrompidas (FW-04)
  int montarLoteJson(const char* deviceId, int maxEventos, String& outJson) {
    if (!fsOK || !LittleFS.exists(PATH_FILA)) return 0;
    fs::File f = LittleFS.open(PATH_FILA, "r");
    if (!f) return 0;

    // Escapa deviceId via ArduinoJson para impedir corrupcao/injecao no lote
    String dispEsc;
    {
      JsonDocument d;
      d.set(deviceId ? deviceId : "kiosk");
      serializeJson(d, dispEsc);
    }
    outJson = String("{\"dispositivo\":") + dispEsc + ",\"eventos\":[";
    int n = 0;
    bool encontrouCorrompida = false;

    while (f.available() && n < maxEventos) {
      String line = f.readStringUntil('\n');
      line.trim();
      if (line.length() <= 2) continue;

      JsonDocument checkDoc;
      DeserializationError err = deserializeJson(checkDoc, line);
      const char* u = (!err && checkDoc["uuid"].is<const char*>()) ? checkDoc["uuid"].as<const char*>() : nullptr;
      const char* o = (!err && checkDoc["op"].is<const char*>()) ? checkDoc["op"].as<const char*>() : nullptr;
      if (err || !u || strlen(u) == 0 || !o || strlen(o) == 0) {
        encontrouCorrompida = true;
        moverParaDeadletter(line, "json_corrompido");
        continue;
      }

      if (n > 0) outJson += ",";
      outJson += line;
      n++;
    }
    f.close();
    outJson += "]}";

    if (encontrouCorrompida) {
      purgarLinhasCorrompidasFila();
    }
    return n;
  }

  void purgarLinhasCorrompidasFila() {
    if (!fsOK || !LittleFS.exists(PATH_FILA)) return;
    fs::File in = LittleFS.open(PATH_FILA, "r");
    fs::File out = LittleFS.open(PATH_FILA_TMP, "w");
    if (!in || !out) {
      if (in) in.close();
      if (out) out.close();
      return;
    }

    uint32_t validas = 0;
    bool erroEscrita = false;
    while (in.available()) {
      String line = in.readStringUntil('\n');
      line.trim();
      if (line.length() <= 2) continue;
      JsonDocument checkDoc;
      DeserializationError err = deserializeJson(checkDoc, line);
      const char* u = (!err && checkDoc["uuid"].is<const char*>()) ? checkDoc["uuid"].as<const char*>() : nullptr;
      const char* o = (!err && checkDoc["op"].is<const char*>()) ? checkDoc["op"].as<const char*>() : nullptr;
      if (!err && u && strlen(u) > 0 && o && strlen(o) > 0) {
        if (out.print(line) != line.length() || out.print('\n') != 1) {
          erroEscrita = true;
          break;
        }
        validas++;
      }
    }
    in.close();
    out.close();

    if (erroEscrita) {
      LittleFS.remove(PATH_FILA_TMP);
      return;
    }
    if (validas > 0) {
      substituirAtomico(PATH_FILA_TMP, PATH_FILA);
    } else {
      LittleFS.remove(PATH_FILA);
      LittleFS.remove(PATH_FILA_TMP);
    }
    pendentes = validas;
  }

  // Remove da fila os UUIDs confirmados e move rejeitados para deadletter.
  // Faz parse JSON estrito de cada linha e ignora valores nulos/vazios (SEC-14).
  void removerProcessados(JsonArray confirmados, JsonArray rejeitados = JsonArray()) {
    if (!fsOK || !LittleFS.exists(PATH_FILA)) return;
    if (confirmados.size() == 0 && rejeitados.size() == 0) return;

    fs::File in = LittleFS.open(PATH_FILA, "r");
    fs::File out = LittleFS.open(PATH_FILA_TMP, "w");
    if (!in || !out) {
      if (in) in.close();
      if (out) out.close();
      return;
    }

    uint32_t restantes = 0;
    bool erroEscrita = false;
    while (in.available()) {
      String line = in.readStringUntil('\n');
      line.trim();
      if (line.length() <= 2) continue;

      JsonDocument evDoc;
      DeserializationError err = deserializeJson(evDoc, line);
      if (err || !evDoc["uuid"].is<const char*>()) {
        moverParaDeadletter(line, "linha_invalida");
        continue;
      }
      const char* evUuid = evDoc["uuid"].as<const char*>();
      if (!evUuid || strlen(evUuid) == 0) {
        moverParaDeadletter(line, "uuid_vazio");
        continue;
      }

      bool confirmado = false;
      for (JsonVariant v : confirmados) {
        if (!v.is<const char*>()) continue;
        const char* s = v.as<const char*>();
        if (s && strlen(s) > 0 && strcmp(evUuid, s) == 0) {
          confirmado = true;
          break;
        }
      }
      if (confirmado) continue;

      bool rejeitado = false;
      for (JsonVariant v : rejeitados) {
        const char* s = nullptr;
        if (v.is<const char*>()) {
          s = v.as<const char*>();
        } else if (v.is<JsonObject>() && v["uuid"].is<const char*>()) {
          s = v["uuid"].as<const char*>();
        }
        if (s && strlen(s) > 0 && strcmp(evUuid, s) == 0) {
          rejeitado = true;
          break;
        }
      }
      if (rejeitado) {
        moverParaDeadletter(line, "rejeitado_servidor");
        continue;
      }

      if (out.print(line) != line.length() || out.print('\n') != 1) {
        erroEscrita = true;
        break;
      }
      restantes++;
    }
    in.close();
    out.close();

    if (erroEscrita) {
      LittleFS.remove(PATH_FILA_TMP);
      return;
    }
    if (restantes > 0) {
      substituirAtomico(PATH_FILA_TMP, PATH_FILA);
    } else {
      LittleFS.remove(PATH_FILA);
      LittleFS.remove(PATH_FILA_TMP);
    }
    pendentes = restantes;
  }

  void removerConfirmados(JsonArray confirmados) {
    removerProcessados(confirmados, JsonArray());
  }

  // Persistencia da conferencia de inventario em /conferencia.json (LOG-05 / SYNC-07)
  bool salvarConferencia(bool aberta, int total, int lidos, int emp, const String& chavesLista) {
    if (!fsOK) return false;
    if (!aberta) {
      LittleFS.remove(PATH_CONFERENCIA);
      LittleFS.remove(PATH_CONFERENCIA_TMP);
      return true;
    }
    if (!temEspacoLivre(4096U)) return false;

    fs::File f = LittleFS.open(PATH_CONFERENCIA_TMP, "w");
    if (!f) return false;
    JsonDocument doc;
    doc["aberta"] = true;
    doc["total"] = total;
    doc["lidos"] = lidos;
    doc["emp"] = emp;
    doc["chaves"] = chavesLista;
    size_t n = serializeJson(doc, f);
    f.close();
    if (n == 0) {
      LittleFS.remove(PATH_CONFERENCIA_TMP);
      return false;
    }
    return substituirAtomico(PATH_CONFERENCIA_TMP, PATH_CONFERENCIA);
  }

  bool carregarConferencia(bool& aberta, int& total, int& lidos, int& emp, String& chavesLista) {
    aberta = false;
    total = 0;
    lidos = 0;
    emp = 0;
    chavesLista = "|";
    if (!fsOK || !LittleFS.exists(PATH_CONFERENCIA)) return false;

    fs::File f = LittleFS.open(PATH_CONFERENCIA, "r");
    if (!f) return false;
    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, f);
    f.close();
    if (err || !(doc["aberta"] | false)) return false;

    aberta = true;
    total = doc["total"] | 0;
    lidos = doc["lidos"] | 0;
    emp = doc["emp"] | 0;
    chavesLista = doc["chaves"] | "|";
    if (!chavesLista.startsWith("|")) chavesLista = "|" + chavesLista;
    if (!chavesLista.endsWith("|")) chavesLista += "|";
    return true;
  }
};
