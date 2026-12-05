/*
 * DEX0199 - Firmware do Terminal Kiosk (ESP32-2432S028 / Cheap Yellow Display)
 * Arquitetura Offline-First + Sincronizacao Automatica + ESP-NOW
 *
 * Como funciona:
 *  - Opera 100% localmente mesmo sem Wi-Fi usando LittleFS (/catalogo.json e /fila.jsonl);
 *  - Recebe QR Codes da Estacao Optica (ESP32-S3) diretamente via ESP-NOW (sem roteador!)
 *    e tambem aceita o simulador web quando conectado ao servidor;
 *  - Carimba cada evento com horario do RTC DS3231 (ou fallback estimado) e UUID unico;
 *  - Assim que o Wi-Fi da escola conecta, envia a fila em lotes (/api/sync/lote),
 *    baixa atualizacoes do painel (/api/sync/snapshot) e sincroniza o relogio RTC.
 */

#include <Wire.h>
#include <SPI.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_idf_version.h>
#include <TFT_eSPI.h>
#include <XPT2046_Touchscreen.h>
#include <Adafruit_PN532.h>
#include <RTClib.h>
#include <ArduinoJson.h>

#include "config.h"
#include "dex_espnow.h"
#include "local_store.h"

// ===== PINOS HARDWARE CYD (ESP32-2432S028) =====
#ifndef TFT_BL
  #define TFT_BL 21
#endif

// Touchscreen XPT2046 (SPI dedicado na CYD)
#define XPT2046_IRQ  36
#define XPT2046_MOSI 32
#define XPT2046_MISO 39
#define XPT2046_CLK  25
#define XPT2046_CS   33

// Barramento I2C dedicado no conector CN1 (PN532 0x24 + DS3231 0x68)
#define I2C_SDA      27
#define I2C_SCL      22

// ===== INSTANCIAS =====
TFT_eSPI tft = TFT_eSPI();
SPIClass touchSPI = SPIClass(VSPI);
XPT2046_Touchscreen ts(XPT2046_CS, XPT2046_IRQ);

TwoWire I2CExt = TwoWire(1);
Adafruit_PN532 nfc(-1, -1, &I2CExt);
RTC_DS3231 rtc;
LocalStore store;

// ===== CORES (RGB565) =====
#define COR_FUNDO    0x0861
#define COR_CARD     0x18E3
#define COR_AZUL     0x2D7F
#define COR_AZUL_ESC 0x192B
#define COR_BRANCO   0xFFFF
#define COR_VERDE    0x1D86
#define COR_VERDE_OK 0x07E0
#define COR_VERMELHO 0xC8A2
#define COR_AMARELO  0xFFE0
#define COR_LARANJA  0xD340
#define COR_ROXO     0x6194
#define COR_CINZA    0x7BEF
#define COR_CINZA_E  0x39E7

// ===== TELAS =====
enum Tela {
  TELA_LOGIN,
  TELA_MENU,
  TELA_EMPRESTIMO,
  TELA_QUANTIDADE,
  TELA_AULA,
  TELA_AULA_AUTORIZAR,
  TELA_AULA_DECISAO,
  TELA_AULA_FEEDBACK,
  TELA_INVENTARIO,
  TELA_CAD_TIPO,
  TELA_CAD_LER,
  TELA_OCORRENCIA,
  TELA_CONFERENCIA
};

Tela telaAtual = TELA_LOGIN;

// ===== HARDWARE / CONEXAO / ESP-NOW =====
bool nfcOK = false;
bool rtcOK = false;
bool espNowOK = false;
bool servidorOK = false;

unsigned long ultimoSync = 0;
unsigned long ultimoSnapshot = 0;
unsigned long ultimoHeartbeat = 0;
unsigned long ultimoPollQR = 0;
unsigned long ultimoRetryWifi = 0;
unsigned long ultimoToque = 0;
unsigned long ultimoNFC = 0;

// Buffer seguro para recepcao ESP-NOW + ACK (callback -> loop)
static portMUX_TYPE espNowMux = portMUX_INITIALIZER_UNLOCKED;
static volatile bool espNowTemQR = false;
static volatile bool espNowEnviarAck = false;
static volatile uint32_t espNowAckSeq = 0;
static char espNowCodigoBuf[96] = {0};
static uint32_t espNowKeyHashEsperado = 0;
static const uint8_t BROADCAST_MAC[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// Deduplicacao de QR (evita processar 2x se chegar por ESP-NOW e pelo servidor)
static String ultimoQrProcessado = "";
static unsigned long ultimoQrEm = 0;

// ===== SESSAO DO USUARIO (LOCAL) =====
int usuarioId = 0;
String usuarioTag = "";
String usuarioNome = "";
String usuarioTipo = "";    // docente / monitor / admin
String usuarioPerfil = "";  // PROFESSOR / MONITOR / ADMIN
bool podeGerenciarAula = false;
bool aulaAberta = false;
String aulaNome = "";
int aulaItensAbertos = 0;
bool monitorAutorizado = true;
String monitorAutorizador = "";
unsigned long inicioAtividade = 0;
unsigned long sessaoTtlMs = 300000;

// ===== ESTADO DAS TELAS =====
String msgStatus = "";
bool msgErro = false;

String modoEmprestimo = "bancada";
String qtdCodigo = "";
String qtdOrigem = "qr";
String qtdNome = "";
int qtdDisp = 0;
int qtdTotal = 0;
int qtdSel = 1;

String aulaDecisao = "sem_pendencia";
int aulaPendencias = 0;

int invPag = 0;
int invPaginas = 1;

int tiposPag = 0;
int tiposPaginas = 1;
int tipoSelecionadoId = 0;
String tipoSelecionadoNome = "";

String tipoOcorrencia = "danificado";

// Conferencia local
bool confAberta = false;
int confTotal = 0;
int confLidos = 0;
int confEmp = 0;
String confLidosLista = "|"; // "|#1|DEX-0001|"

// =====================================================================
// CALLBACK ESP-NOW (RECEBE QR DIRETO DA ESP32-S3 + ENVIA ACK)
// =====================================================================
#if ESP_IDF_VERSION_MAJOR >= 5
void onEspNowRecv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  (void)info;
#else
void onEspNowRecv(const uint8_t* mac, const uint8_t* data, int len) {
  (void)mac;
#endif
  if (len != (int)sizeof(DexQrPacket)) return;
  const DexQrPacket* pkt = (const DexQrPacket*)data;
  if (pkt->magic != DEX_ESPNOW_MAGIC_QR) return;
  if (pkt->keyHash != espNowKeyHashEsperado) return;

  portENTER_CRITICAL_ISR(&espNowMux);
  strncpy(espNowCodigoBuf, pkt->codigo, sizeof(espNowCodigoBuf) - 1);
  espNowCodigoBuf[sizeof(espNowCodigoBuf) - 1] = '\0';
  espNowAckSeq = pkt->seq;
  espNowEnviarAck = true;
  espNowTemQR = true;
  portEXIT_CRITICAL_ISR(&espNowMux);
}

void iniciarEspNow() {
  espNowKeyHashEsperado = dexHashKey(API_KEY);
  if (esp_now_init() != ESP_OK) {
    Serial.println("[ESP-NOW] Falha ao iniciar.");
    return;
  }
  esp_now_register_recv_cb(onEspNowRecv);
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, BROADCAST_MAC, 6);
  peer.channel = 0;
  peer.encrypt = false;
  esp_now_add_peer(&peer);
  espNowOK = true;
  Serial.println("[ESP-NOW] Receptor bidirecional ativo!");
}

void ajustarCanalOfflineSeNecessario() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.disconnect(false);
    esp_wifi_set_channel(DEX_ESPNOW_OFFLINE_CH, WIFI_SECOND_CHAN_NONE);
  }
}

static bool ssidValido(const char* ssid) {
  return ssid != nullptr && ssid[0] != '\0' && strcmp(ssid, "SEU_WIFI_AQUI") != 0;
}

bool conectarWifiComFallback(unsigned long timeoutMs) {
  if (WiFi.status() == WL_CONNECTED) return true;
  if (!ssidValido(WIFI_SSID) && !ssidValido(WIFI_SSID_2)) return false;

  if (ssidValido(WIFI_SSID)) {
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < timeoutMs) {
      delay(200);
    }
    if (WiFi.status() == WL_CONNECTED) return true;
  }

  if (ssidValido(WIFI_SSID_2)) {
    Serial.println("[WiFi] Tentando rede secundaria...");
    WiFi.disconnect(false);
    WiFi.begin(WIFI_SSID_2, WIFI_PASS_2);
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < timeoutMs) {
      delay(200);
    }
  }
  return WiFi.status() == WL_CONNECTED;
}

// =====================================================================
// UTILITARIOS DE INTERFACE
// =====================================================================
String cortar(const String& s, int maxLen) {
  if ((int)s.length() <= maxLen) return s;
  if (maxLen <= 2) return s.substring(0, maxLen);
  return s.substring(0, maxLen - 2) + "..";
}

void imprimirQuebrado(int x, int y, int maxChars, int maxLinhas, const String& texto, uint16_t cor, uint16_t fundo) {
  tft.setTextColor(cor, fundo);
  tft.setTextSize(1);
  int inicio = 0;
  int len = texto.length();
  for (int l = 0; l < maxLinhas && inicio < len; l++) {
    int fim = min(len, inicio + maxChars);
    if (fim < len) {
      int esp = texto.lastIndexOf(' ', fim);
      if (esp > inicio) fim = esp;
    }
    String linha = texto.substring(inicio, fim);
    linha.trim();
    tft.setCursor(x, y + l * 12);
    tft.print(linha);
    inicio = fim;
    while (inicio < len && texto[inicio] == ' ') inicio++;
  }
}

void desenharCabecalho(const char* titulo, bool comSair = false) {
  tft.fillRect(0, 0, 320, 32, COR_AZUL);
  tft.setTextColor(COR_BRANCO, COR_AZUL);
  tft.setTextSize(2);
  tft.setCursor(8, 8);
  tft.print(titulo);
  if (comSair) {
    tft.fillRoundRect(256, 4, 58, 24, 5, COR_VERMELHO);
    tft.drawRoundRect(256, 4, 58, 24, 5, COR_BRANCO);
    tft.setTextColor(COR_BRANCO, COR_VERMELHO);
    tft.setTextSize(1);
    tft.setCursor(273, 12);
    tft.print("SAIR");
  } else {
    // Indicador compacto ONLINE/OFFLINE + pendencias no topo direito
    uint16_t corPill = servidorOK ? COR_VERDE : COR_LARANJA;
    tft.fillRoundRect(236, 5, 78, 22, 4, corPill);
    tft.setTextColor(COR_BRANCO, corPill);
    tft.setTextSize(1);
    tft.setCursor(242, 12);
    if (store.pendentes > 0) {
      tft.print("PEND:" + String(store.pendentes));
    } else {
      tft.print(servidorOK ? "ONLINE" : "OFFLINE");
    }
  }
}

void desenharBotao(int x, int y, int w, int h, uint16_t cor, const char* texto, int textSize = 2) {
  tft.fillRoundRect(x, y, w, h, 7, cor);
  tft.drawRoundRect(x, y, w, h, 7, COR_BRANCO);
  tft.setTextColor(COR_BRANCO, cor);
  tft.setTextSize(textSize);
  int charW = 6 * textSize;
  int charH = 8 * textSize;
  int tx = x + (w - (int)strlen(texto) * charW) / 2;
  int ty = y + (h - charH) / 2;
  tft.setCursor(max(x + 4, tx), ty);
  tft.print(texto);
}

bool dentro(int x, int y, int bx, int by, int bw, int bh) {
  return x >= bx && x <= (bx + bw) && y >= by && y <= (by + bh);
}

void desenharBoxStatus(int y, int h) {
  uint16_t borda = msgStatus.length() == 0 ? COR_CINZA_E : (msgErro ? COR_VERMELHO : COR_VERDE_OK);
  uint16_t textoCor = msgErro ? COR_VERMELHO : COR_VERDE_OK;
  if (msgStatus.length() == 0) textoCor = COR_CINZA;
  tft.fillRoundRect(10, y, 300, h, 6, COR_CARD);
  tft.drawRoundRect(10, y, 300, h, 6, borda);
  if (msgStatus.length() > 0) {
    imprimirQuebrado(16, y + 6, 46, max(1, (h - 10) / 12), msgStatus, textoCor, COR_CARD);
  }
}

String formatarUID(uint8_t* uid, uint8_t len) {
  String out = "";
  for (uint8_t i = 0; i < len; i++) {
    if (uid[i] < 0x10) out += "0";
    out += String(uid[i], HEX);
    if (i < len - 1) out += ":";
  }
  out.toUpperCase();
  return out;
}

// =====================================================================
// CLIENTE HTTP (SUPORTA HTTP LOCAL E HTTPS NA NUVEM)
// =====================================================================
int httpChamar(const char* metodo, const String& path, const String& corpoJson, String& respOut) {
  if (WiFi.status() != WL_CONNECTED) {
    servidorOK = false;
    return -1;
  }

  String base = String(SERVER_URL);
  while (base.endsWith("/")) base.remove(base.length() - 1);
  String url = base + path;

  HTTPClient http;
  WiFiClientSecure* clientSec = nullptr;
  http.setTimeout(HTTP_TIMEOUT_MS);

  bool okBegin = false;
  if (url.startsWith("https://")) {
    clientSec = new WiFiClientSecure();
    if (!clientSec) {
      servidorOK = false;
      return -1;
    }
    clientSec->setInsecure();
    okBegin = http.begin(*clientSec, url);
  } else {
    okBegin = http.begin(url);
  }
  if (!okBegin) {
    delete clientSec;
    servidorOK = false;
    return -1;
  }

  http.addHeader("X-Api-Key", API_KEY);
  http.addHeader("X-Dispositivo", DEVICE_ID);
  if (corpoJson.length() > 0) {
    http.addHeader("Content-Type", "application/json");
  }

  int code = (strcmp(metodo, "GET") == 0)
                 ? http.GET()
                 : http.POST(corpoJson.length() > 0 ? corpoJson : "{}");
  if (code > 0) respOut = http.getString();
  http.end();
  delete clientSec;

  servidorOK = (code >= 200 && code < 300);
  return code;
}

bool sincronizarFila() {
  if (WiFi.status() != WL_CONNECTED || store.pendentes == 0) return false;
  String lote;
  int n = store.montarLoteJson(DEVICE_ID, MAX_BATCH_EVENTOS, lote);
  if (n <= 0) {
    store.pendentes = 0;
    return false;
  }

  String respStr;
  int code = httpChamar("POST", "/api/sync/lote", lote, respStr);
  if (code != 200) return false;

  JsonDocument resp;
  if (deserializeJson(resp, respStr)) return false;
  if (resp["confirmados"].is<JsonArray>()) {
    store.removerConfirmados(resp["confirmados"].as<JsonArray>());
  }
  store.atualizarRelogioReferencia(resp["epoch"] | 0L, resp["tz_offset_s"] | -10800L, rtc, rtcOK);
  Serial.printf("[SYNC] Lote enviado: aplicados=%d dup=%d confl=%d | Restam=%u\n",
                resp["aplicados"] | 0, resp["duplicados"] | 0, resp["conflitos"] | 0, store.pendentes);
  return true;
}

bool baixarSnapshot() {
  if (WiFi.status() != WL_CONNECTED) return false;
  // So sobrescreve o catalogo local quando a fila ja foi enviada,
  // para nao perder alteracoes offline ainda pendentes
  if (store.pendentes > 0) return false;

  String respStr;
  int code = httpChamar("GET", "/api/sync/snapshot", "", respStr);
  if (code != 200) return false;

  if (store.aplicarSnapshotJson(respStr)) {
    long ep = store.catalogo["epoch"] | 0L;
    long tz = store.catalogo["tz_offset_s"] | -10800L;
    store.atualizarRelogioReferencia(ep, tz, rtc, rtcOK);
    sessaoTtlMs = (unsigned long)(store.catalogo["ttl_sessao_min"] | 5) * 60000UL;
    Serial.println("[SYNC] Catalogo local atualizado!");
    return true;
  }
  return false;
}

void enviarHeartbeat() {
  if (WiFi.status() != WL_CONNECTED) return;
  JsonDocument payload;
  payload["id"] = DEVICE_ID;
  payload["tipo"] = "kiosk";
  payload["ip"] = WiFi.localIP().toString();
  payload["firmware"] = FW_VERSION;
  JsonObject info = payload["info"].to<JsonObject>();
  info["rssi"] = WiFi.RSSI();
  info["nfc"] = nfcOK;
  info["rtc"] = rtcOK;
  info["espnow"] = espNowOK;
  info["pendentes"] = store.pendentes;
  info["fs_used"] = store.fsOK ? (unsigned long)LittleFS.usedBytes() : 0UL;
  String body, resp;
  serializeJson(payload, body);
  httpChamar("POST", "/api/dispositivos/heartbeat", body, resp);
}

// =====================================================================
// CONSULTAS E REGRAS LOCAIS (100% OFFLINE SOBRE store.catalogo)
// =====================================================================
void atualizarEstadoAulaLocal() {
  aulaAberta = false;
  aulaNome = "";
  aulaItensAbertos = 0;
  monitorAutorizado = podeGerenciarAula;
  monitorAutorizador = "";

  JsonArray aulas = store.catalogo["aulas"].as<JsonArray>();
  for (JsonObject a : aulas) {
    if (podeGerenciarAula) {
      if ((a["docente_id"] | 0) == usuarioId) {
        aulaAberta = true;
        aulaNome = a["nome"] | "";
        aulaItensAbertos = a["itens_abertos"] | 0;
        break;
      }
    } else {
      aulaAberta = true;
      aulaNome = a["nome"] | "";
      aulaItensAbertos = a["itens_abertos"] | 0;
      break;
    }
  }

  if (!podeGerenciarAula) {
    JsonArray auts = store.catalogo["autorizacoes"].as<JsonArray>();
    for (JsonObject au : auts) {
      if ((au["monitor_id"] | 0) == usuarioId) {
        monitorAutorizado = true;
        monitorAutorizador = au["autorizador"] | "Professor";
        break;
      }
    }
  }
}

JsonObject buscarItemFisicoLocal(const String& codigo) {
  JsonArray itens = store.catalogo["itens"].as<JsonArray>();
  for (JsonObject it : itens) {
    String nfcCod = it["nfc"] | "";
    String qrCod  = it["qr"]  | "";
    if ((nfcCod.length() > 0 && nfcCod.equalsIgnoreCase(codigo)) ||
        (qrCod.length() > 0 && qrCod.equalsIgnoreCase(codigo))) {
      return it;
    }
  }
  return JsonObject();
}

JsonObject buscarTipoQtdLocal(const String& codigo) {
  JsonArray tipos = store.catalogo["tipos"].as<JsonArray>();
  for (JsonObject t : tipos) {
    if ((t["qtd"] | 0) == 1) {
      String cod = t["cod"] | "";
      if (cod.length() > 0 && cod.equalsIgnoreCase(codigo)) return t;
    }
  }
  return JsonObject();
}

JsonObject buscarUsuarioPorTag(const String& tag) {
  JsonArray us = store.catalogo["usuarios"].as<JsonArray>();
  for (JsonObject u : us) {
    String utag = u["tag"] | "";
    if (utag.equalsIgnoreCase(tag)) return u;
  }
  return JsonObject();
}

int contarItensInventarioTotal() {
  int total = store.catalogo["itens"].as<JsonArray>().size();
  for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
    if ((t["qtd"] | 0) == 1) total++;
  }
  return total;
}

int contarTiposIndividuais() {
  int n = 0;
  for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
    if ((t["qtd"] | 0) == 0) n++;
  }
  return n;
}

// =====================================================================
// DESENHO DAS TELAS
// =====================================================================
void mostrarBoasVindas(const String& nome, const String& perfil) {
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("ACESSO AUTORIZADO");
  uint16_t cor = (perfil == "PROFESSOR") ? COR_VERDE_OK : (perfil == "ADMIN" ? COR_AZUL : COR_LARANJA);
  tft.drawRoundRect(14, 46, 292, 134, 10, cor);
  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(26, 62);
  tft.print("Bem-vindo(a):");
  tft.setTextColor(cor, COR_FUNDO);
  tft.setTextSize(3);
  tft.setCursor(26, 94);
  tft.print(perfil);
  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(26, 138);
  tft.print(cortar(nome, 22));
  delay(1200);
}

void desenharTelaLogin() {
  telaAtual = TELA_LOGIN;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("DEX0199 - MAKER");

  tft.fillRoundRect(12, 40, 296, 80, 8, COR_CARD);
  tft.drawRoundRect(12, 40, 296, 80, 8, COR_AZUL);
  tft.setTextColor(COR_AMARELO, COR_CARD);
  tft.setTextSize(2);
  tft.setCursor(38, 54);
  tft.print("APROXIME O CRACHA");
  tft.setCursor(46, 82);
  tft.print("NFC PARA ENTRAR");

  if (msgStatus.length() > 0) {
    desenharBoxStatus(126, 36);
  }

  tft.setTextSize(1);
  tft.setCursor(12, 170);
  tft.setTextColor(servidorOK ? COR_VERDE_OK : COR_LARANJA, COR_FUNDO);
  if (WiFi.status() == WL_CONNECTED) {
    tft.print(servidorOK ? "Wi-Fi + Servidor: ONLINE" : "Wi-Fi OK | Servidor: OFFLINE");
  } else {
    tft.print("Modo OFFLINE (salva local)");
  }

  tft.setCursor(12, 186);
  tft.setTextColor(store.pendentes > 0 ? COR_AMARELO : COR_CINZA, COR_FUNDO);
  tft.print("Fila p/ sync: " + String(store.pendentes) + " evento(s)");

  tft.setCursor(12, 202);
  tft.setTextColor(nfcOK ? COR_VERDE_OK : COR_VERMELHO, COR_FUNDO);
  tft.print(nfcOK ? "NFC:OK " : "NFC:ERRO ");
  tft.setTextColor(espNowOK ? COR_VERDE_OK : COR_CINZA, COR_FUNDO);
  tft.print(espNowOK ? "S3-RADIO:OK " : "S3:OFF ");
  tft.setTextColor(COR_CINZA, COR_FUNDO);
  if (rtcOK) {
    DateTime now = rtc.now();
    char buf[16];
    snprintf(buf, sizeof(buf), "RTC %02d:%02d", now.hour(), now.minute());
    tft.print(buf);
  } else {
    tft.print("RTC:N/A");
  }

  desenharBotao(198, 194, 112, 36, COR_AZUL_ESC, "SINCRONIZAR", 1);
}

void desenharTelaMenu() {
  telaAtual = TELA_MENU;
  atualizarEstadoAulaLocal();
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("MENU PRINCIPAL", true);

  tft.setTextSize(1);
  tft.setTextColor(COR_AMARELO, COR_FUNDO);
  tft.setCursor(10, 38);
  tft.print("[" + usuarioPerfil + "] " + cortar(usuarioNome, 19));

  tft.setCursor(192, 38);
  tft.setTextColor(servidorOK ? COR_VERDE_OK : COR_LARANJA, COR_FUNDO);
  tft.print(servidorOK ? "ON " : "OFF ");
  if (store.pendentes > 0) {
    tft.setTextColor(COR_AMARELO, COR_FUNDO);
    tft.print("P:" + String(store.pendentes) + " ");
  }
  tft.setTextColor(aulaAberta ? COR_VERDE_OK : COR_CINZA, COR_FUNDO);
  tft.print(aulaAberta ? "AULA:ON" : "AULA:OFF");

  desenharBotao(10,  54, 145, 54, COR_LARANJA,  "EMPRESTIMO", 2);
  desenharBotao(165, 54, 145, 54, aulaAberta ? COR_VERDE : COR_AZUL_ESC, "AULA", 2);

  desenharBotao(10,  116, 145, 54, COR_AZUL_ESC, "INVENTARIO", 2);
  desenharBotao(165, 116, 145, 54, COR_VERDE,    "CADASTRAR",  2);

  desenharBotao(10,  178, 145, 54, COR_VERMELHO, "OCORRENCIA", 2);
  desenharBotao(165, 178, 145, 54, COR_ROXO,     "CONFERIR",   2);
}

void desenharTelaEmprestimo() {
  telaAtual = TELA_EMPRESTIMO;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("EMPRESTIMO");

  desenharBotao(10,  40, 145, 38, (modoEmprestimo == "bancada") ? COR_VERDE : COR_CINZA_E,   "BANCADA", 2);
  desenharBotao(165, 40, 145, 38, (modoEmprestimo == "casa")    ? COR_LARANJA : COR_CINZA_E, "CASA",    2);

  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(12, 86);
  tft.print("Aproxime o item (NFC ou QR na camera S3)");
  tft.setCursor(12, 98);
  tft.print("para emprestar ou devolver automaticamente.");

  desenharBoxStatus(114, 70);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "VOLTAR", 2);
}

void desenharTelaQuantidade() {
  telaAtual = TELA_QUANTIDADE;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("QUANTIDADE");

  tft.setTextColor(COR_AMARELO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(10, 40);
  tft.print(cortar(qtdNome, 24));

  tft.setTextColor(COR_CINZA, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(10, 62);
  tft.print("Disponivel: " + String(qtdDisp) + "/" + String(qtdTotal) + " | Modo: " + modoEmprestimo);

  desenharBotao(10,  82, 54, 42, COR_CINZA_E, "-5", 2);
  desenharBotao(70,  82, 54, 42, COR_CINZA_E, "-1", 2);

  tft.fillRoundRect(130, 82, 60, 42, 6, COR_CARD);
  tft.drawRoundRect(130, 82, 60, 42, 6, COR_BRANCO);
  tft.setTextColor(COR_AMARELO, COR_CARD);
  tft.setTextSize(2);
  String qStr = String(qtdSel);
  tft.setCursor(160 - qStr.length() * 6, 95);
  tft.print(qStr);

  desenharBotao(196, 82, 54, 42, COR_CINZA_E, "+1", 2);
  desenharBotao(256, 82, 54, 42, COR_CINZA_E, "+5", 2);

  desenharBotao(10,  138, 145, 44, COR_LARANJA, "EMPRESTAR", 2);
  desenharBotao(165, 138, 145, 44, COR_VERDE,   "DEVOLVER",  2);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "CANCELAR", 2);
}

void desenharTelaAula() {
  telaAtual = TELA_AULA;
  atualizarEstadoAulaLocal();
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("GESTAO DE AULA");

  tft.fillRoundRect(10, 40, 300, 66, 7, COR_CARD);
  tft.drawRoundRect(10, 40, 300, 66, 7, aulaAberta ? COR_VERDE_OK : COR_CINZA_E);
  tft.setTextSize(1);
  if (aulaAberta) {
    tft.setTextColor(COR_VERDE_OK, COR_CARD);
    tft.setCursor(18, 48);
    tft.print("AULA EM ANDAMENTO:");
    tft.setTextColor(COR_BRANCO, COR_CARD);
    tft.setCursor(18, 64);
    tft.print(cortar(aulaNome, 44));
    tft.setTextColor(COR_AMARELO, COR_CARD);
    tft.setCursor(18, 82);
    tft.print("Itens em aberto nesta aula: " + String(aulaItensAbertos));
  } else {
    tft.setTextColor(COR_CINZA, COR_CARD);
    tft.setCursor(18, 66);
    tft.print("Nenhuma aula aberta no momento.");
  }

  if (podeGerenciarAula) {
    if (!aulaAberta) {
      desenharBotao(10, 114, 300, 40, COR_VERDE, "INICIAR AULA", 2);
    } else {
      desenharBotao(10,  114, 145, 40, COR_AZUL,     "AUTORIZAR MON", 1);
      desenharBotao(165, 114, 145, 40, COR_VERMELHO, "ENCERRAR AULA", 1);
    }
  } else {
    tft.setTextSize(1);
    tft.setCursor(12, 120);
    tft.setTextColor(monitorAutorizado ? COR_VERDE_OK : COR_AMARELO, COR_FUNDO);
    if (monitorAutorizado) {
      tft.print("Autorizado por: " + cortar(monitorAutorizador, 30));
    } else {
      tft.print("Sem autorizacao de professor (CASA bloqueado).");
    }
  }

  desenharBoxStatus(160, 28);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "VOLTAR", 2);
}

void desenharTelaAutorizar() {
  telaAtual = TELA_AULA_AUTORIZAR;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("AUTORIZAR");

  tft.fillRoundRect(12, 46, 296, 80, 8, COR_CARD);
  tft.drawRoundRect(12, 46, 296, 80, 8, COR_AZUL);
  tft.setTextColor(COR_AMARELO, COR_CARD);
  tft.setTextSize(2);
  tft.setCursor(26, 62);
  tft.print("Aproxime o cracha");
  tft.setCursor(26, 90);
  tft.print("NFC do MONITOR");

  desenharBoxStatus(136, 48);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "VOLTAR", 2);
}

void desenharTelaDecisaoAula() {
  telaAtual = TELA_AULA_DECISAO;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("PENDENCIAS");

  tft.setTextColor(COR_AMARELO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(12, 42);
  tft.print(String(aulaPendencias) + " item(ns) sem devolver!");

  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(12, 68);
  tft.print("Como deseja encerrar a aula?");

  desenharBotao(10, 86,  300, 44, COR_LARANJA,  "DEVOLVER DEPOIS (manter emprest.)", 1);
  desenharBotao(10, 138, 300, 44, COR_VERMELHO, "MARCAR COMO PERDIDOS (ocorrencia)", 1);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "CANCELAR", 2);
}

void desenharTelaFeedback() {
  telaAtual = TELA_AULA_FEEDBACK;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("FEEDBACK");

  tft.setTextColor(COR_AMARELO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(20, 46);
  tft.print("Como foi a aula hoje?");

  const uint16_t cores[5] = { COR_VERMELHO, COR_LARANJA, COR_CINZA, COR_AZUL, COR_VERDE };
  const char* labels[5] = { "1", "2", "3", "4", "5" };
  for (int i = 0; i < 5; i++) {
    desenharBotao(10 + i * 61, 84, 56, 56, cores[i], labels[i], 3);
  }

  tft.setTextColor(COR_CINZA, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(10, 148);
  tft.print("1 = Muito ruim                  5 = Muito bom");

  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "CANCELAR", 2);
}

void desenharTelaInventario() {
  telaAtual = TELA_INVENTARIO;
  int total = contarItensInventarioTotal();
  invPaginas = max(1, (total + 4) / 5);
  invPag = constrain(invPag, 0, invPaginas - 1);

  tft.fillScreen(COR_FUNDO);
  char tit[24];
  snprintf(tit, sizeof(tit), "INVENT. %d/%d", invPag + 1, invPaginas);
  desenharCabecalho(tit);

  tft.setTextSize(1);
  int inicio = invPag * 5;
  int idx = 0;
  int desenhados = 0;

  for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
    if (idx >= inicio && desenhados < 5) {
      int y = 40 + desenhados * 22;
      String est = it["estado"] | "disponivel";
      uint16_t c = COR_CINZA;
      const char* tag = "[OUTR] ";
      if (est == "disponivel")      { c = COR_VERDE_OK; tag = "[DISP] "; }
      else if (est == "emprestado") { c = COR_AMARELO;  tag = "[EMPR] "; }
      else if (est == "manutencao") { c = COR_LARANJA;  tag = "[MANU] "; }
      else if (est == "perdido")    { c = COR_VERMELHO; tag = "[PERD] "; }
      else if (est == "removido_pendente") { c = COR_LARANJA; tag = "[REMP] "; }
      tft.setCursor(10, y);
      tft.setTextColor(c, COR_FUNDO);
      tft.print(tag);
      tft.setTextColor(COR_BRANCO, COR_FUNDO);
      String linha = it["rotulo"] | "";
      String resp = it["resp"] | "";
      if (resp.length() > 0) linha += " (" + resp + ")";
      tft.print(cortar(linha, 41));
      desenhados++;
    }
    idx++;
  }
  for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
    if ((t["qtd"] | 0) != 1) continue;
    if (idx >= inicio && desenhados < 5) {
      int y = 40 + desenhados * 22;
      tft.setCursor(10, y);
      tft.setTextColor(COR_AZUL, COR_FUNDO);
      tft.print("[QTD ] ");
      tft.setTextColor(COR_BRANCO, COR_FUNDO);
      String linha = String(t["nome"] | "") + " (" + String(t["disp"] | 0) + "/" + String(t["tot"] | 0) + ")";
      tft.print(cortar(linha, 41));
      desenhados++;
    }
    idx++;
  }

  if (desenhados == 0) {
    tft.setTextColor(COR_CINZA, COR_FUNDO);
    tft.setCursor(16, 56);
    tft.print("Nenhum item no cache local.");
  }

  desenharBoxStatus(152, 34);
  desenharBotao(10,  194, 85,  38, (invPag > 0) ? COR_AZUL_ESC : COR_CINZA_E, "< ANT",  2);
  desenharBotao(102, 194, 92,  38, (invPag + 1 < invPaginas) ? COR_AZUL_ESC : COR_CINZA_E, "PROX >", 2);
  desenharBotao(202, 194, 108, 38, COR_AZUL_ESC, "VOLTAR", 2);
}

void desenharTelaCadTipo() {
  telaAtual = TELA_CAD_TIPO;
  int total = contarTiposIndividuais();
  tiposPaginas = max(1, (total + 3) / 4);
  tiposPag = constrain(tiposPag, 0, tiposPaginas - 1);

  tft.fillScreen(COR_FUNDO);
  char tit[24];
  snprintf(tit, sizeof(tit), "TIPO %d/%d", tiposPag + 1, tiposPaginas);
  desenharCabecalho(tit);

  int inicio = tiposPag * 4;
  int idx = 0, desenhados = 0;
  for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
    if ((t["qtd"] | 0) != 0) continue;
    if (idx >= inicio && desenhados < 4) {
      int y = 40 + desenhados * 36;
      desenharBotao(10, y, 300, 30, COR_CARD, cortar(String(t["nome"] | ""), 36).c_str(), 1);
      desenhados++;
    }
    idx++;
  }

  desenharBotao(10,  194, 85,  38, (tiposPag > 0) ? COR_AZUL_ESC : COR_CINZA_E, "< ANT", 2);
  desenharBotao(102, 194, 92,  38, (tiposPag + 1 < tiposPaginas) ? COR_AZUL_ESC : COR_CINZA_E, "PROX >", 2);
  desenharBotao(202, 194, 108, 38, COR_AZUL_ESC, "VOLTAR", 2);
}

void desenharTelaCadLer() {
  telaAtual = TELA_CAD_LER;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("CADASTRAR");

  tft.setTextColor(COR_AMARELO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(10, 42);
  tft.print(cortar(tipoSelecionadoNome, 24));

  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(10, 68);
  tft.print("Aproxime Tag NFC ou leia QR Code na S3:");

  desenharBoxStatus(86, 94);
  desenharBotao(10,  194, 150, 38, COR_CINZA_E,  "TROCAR TIPO", 1);
  desenharBotao(170, 194, 140, 38, COR_AZUL_ESC, "VOLTAR",      2);
}

void desenharTelaOcorrencia() {
  telaAtual = TELA_OCORRENCIA;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("OCORRENCIA");

  desenharBotao(10,  38, 72, 34, (tipoOcorrencia == "danificado") ? COR_LARANJA  : COR_CINZA_E, "DANIF", 1);
  desenharBotao(86,  38, 72, 34, (tipoOcorrencia == "perdido")    ? COR_VERMELHO : COR_CINZA_E, "PERD",  1);
  desenharBotao(162, 38, 72, 34, (tipoOcorrencia == "encontrado") ? COR_VERDE    : COR_CINZA_E, "ENCON", 1);
  desenharBotao(238, 38, 72, 34, (tipoOcorrencia == "furto")      ? COR_ROXO     : COR_CINZA_E, "FURTO", 1);

  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(12, 82);
  tft.print("Tipo: " + tipoOcorrencia + " | Aproxime item (NFC ou QR S3):");

  desenharBoxStatus(100, 82);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "VOLTAR", 2);
}

void desenharTelaConferencia() {
  telaAtual = TELA_CONFERENCIA;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("CONFERENCIA");

  if (!confAberta) {
    tft.setTextColor(COR_CINZA, COR_FUNDO);
    tft.setTextSize(1);
    tft.setCursor(12, 54);
    tft.print("Nenhuma conferencia aberta no momento.");
    desenharBotao(10, 80, 300, 44, COR_VERDE, "INICIAR CONFERENCIA", 2);
    desenharBoxStatus(134, 48);
    desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "VOLTAR", 2);
  } else {
    int faltando = max(0, confTotal - confLidos - confEmp);
    tft.fillRoundRect(10, 38, 300, 62, 7, COR_CARD);
    tft.drawRoundRect(10, 38, 300, 62, 7, COR_ROXO);
    tft.setTextColor(COR_AMARELO, COR_CARD);
    tft.setTextSize(2);
    tft.setCursor(18, 46);
    tft.print("Lidos: " + String(confLidos) + " / " + String(confTotal));
    tft.setTextColor(COR_BRANCO, COR_CARD);
    tft.setTextSize(1);
    tft.setCursor(18, 74);
    tft.print("Emprestados: " + String(confEmp) + "  |  Faltando: " + String(faltando));

    tft.setTextColor(COR_CINZA, COR_FUNDO);
    tft.setCursor(12, 106);
    tft.print("Leia cada item via NFC ou QR na S3:");

    desenharBoxStatus(120, 64);
    desenharBotao(10,  194, 150, 38, COR_VERMELHO, "ENCERRAR", 2);
    desenharBotao(170, 194, 140, 38, COR_AZUL_ESC, "VOLTAR",   2);
  }
}

// =====================================================================
// ACOES LOCAIS + ENFILEIRAMENTO PARA SYNC
// =====================================================================
void renovarAtividade() {
  inicioAtividade = millis();
}

void encerrarSessaoLocal(const String& aviso = "") {
  usuarioId = 0;
  usuarioTag = "";
  usuarioNome = "";
  usuarioTipo = "";
  usuarioPerfil = "";
  podeGerenciarAula = false;
  msgStatus = aviso;
  msgErro = aviso.length() > 0;
  desenharTelaLogin();
}

void realizarLoginLocal(const String& uid) {
  JsonObject u = buscarUsuarioPorTag(uid);
  if (u.isNull()) {
    msgStatus = "Cracha nao autorizado (" + uid + ")";
    msgErro = true;
    desenharTelaLogin();
    return;
  }
  usuarioId = u["id"] | 0;
  usuarioTag = u["tag"] | uid;
  usuarioNome = u["nome"] | "";
  usuarioTipo = u["tipo"] | "monitor";
  if (usuarioTipo == "docente") usuarioPerfil = "PROFESSOR";
  else if (usuarioTipo == "admin") usuarioPerfil = "ADMIN";
  else usuarioPerfil = "MONITOR";
  podeGerenciarAula = (usuarioTipo == "docente" || usuarioTipo == "admin");
  sessaoTtlMs = (unsigned long)(store.catalogo["ttl_sessao_min"] | 5) * 60000UL;
  atualizarEstadoAulaLocal();
  renovarAtividade();
  msgStatus = "";
  msgErro = false;
  mostrarBoasVindas(usuarioNome, usuarioPerfil);
  desenharTelaMenu();
}

void ajustarItensAulaLocal(int delta) {
  JsonArray aulas = store.catalogo["aulas"].as<JsonArray>();
  for (JsonObject a : aulas) {
    if (!podeGerenciarAula || (a["docente_id"] | 0) == usuarioId) {
      int cur = a["itens_abertos"] | 0;
      a["itens_abertos"] = max(0, cur + delta);
      break;
    }
  }
}

bool registrarFilaComAviso(const char* op, const JsonDocument& payload, const String& msgOk) {
  if (store.enfileirarEvento(DEVICE_ID, op, usuarioTag, payload, rtc, rtcOK)) {
    msgStatus = msgOk;
    msgErro = false;
    return true;
  }
  msgStatus = msgOk + " [ERRO: fila local!]";
  msgErro = true;
  return false;
}

void processarCodigo(const String& codigo, const String& origem) {
  renovarAtividade();

  // Deduplicacao para leituras QR (15s, alinhada a JANELA_LEITURA_S do servidor)
  if (origem == "qr") {
    unsigned long agora = millis();
    if (codigo == ultimoQrProcessado && (agora - ultimoQrEm) < 15000UL) return;
    ultimoQrProcessado = codigo;
    ultimoQrEm = agora;
  }

  if (telaAtual == TELA_EMPRESTIMO) {
    // 1. Verifica se e caixa controlada por quantidade
    JsonObject tq = buscarTipoQtdLocal(codigo);
    if (!tq.isNull()) {
      qtdCodigo = codigo;
      qtdOrigem = origem;
      qtdNome = tq["nome"] | codigo;
      qtdDisp = tq["disp"] | 0;
      qtdTotal = tq["tot"] | 0;
      qtdSel = 1;
      desenharTelaQuantidade();
      return;
    }

    // 2. Item individual
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (it.isNull()) {
      msgStatus = "Item nao cadastrado: " + codigo;
      msgErro = true;
      desenharTelaEmprestimo();
      return;
    }

    String est = it["estado"] | "disponivel";
    String rotulo = it["rotulo"] | codigo;
    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    payload["modalidade"] = modoEmprestimo;

    if (est == "emprestado" || est == "removido_pendente") {
      String modAnt = it["mod"] | "";
      bool eraPend = (est == "removido_pendente");
      payload["operacao"] = "devolver";
      it["estado"] = eraPend ? "removido" : "disponivel";
      it["resp"] = "";
      it["mod"] = "";
      atualizarEstadoAulaLocal();
      if (aulaAberta && aulaItensAbertos > 0 && modAnt != "casa") {
        ajustarItensAulaLocal(-1);
      }
      store.salvarCatalogo();
      registrarFilaComAviso("movimentar", payload,
                            (eraPend ? "DEVOLVIDO (REMOVIDO): " : "DEVOLVIDO: ") + rotulo);
    } else if (est == "disponivel") {
      atualizarEstadoAulaLocal();
      if (modoEmprestimo == "bancada" && !aulaAberta) {
        msgStatus = podeGerenciarAula ? "Inicie uma aula (menu AULA) para BANCADA"
                                      : "Nenhuma aula aberta. Peca ao professor.";
        msgErro = true;
        desenharTelaEmprestimo();
        return;
      }
      if (modoEmprestimo == "casa" && !podeGerenciarAula && !monitorAutorizado) {
        msgStatus = "Monitor precisa de autorizacao p/ CASA";
        msgErro = true;
        desenharTelaEmprestimo();
        return;
      }

      payload["operacao"] = "emprestar";
      it["estado"] = "emprestado";
      it["resp"] = usuarioNome;
      it["mod"] = modoEmprestimo;
      if (modoEmprestimo == "bancada" && aulaAberta) {
        ajustarItensAulaLocal(1);
      }
      store.salvarCatalogo();
      String m = "EMPRESTADO (" + modoEmprestimo + "): " + rotulo;
      if (!podeGerenciarAula && !monitorAutorizado) m += " [sem aut.]";
      registrarFilaComAviso("movimentar", payload, m);
    } else {
      msgStatus = rotulo + " esta " + est;
      msgErro = true;
    }
    desenharTelaEmprestimo();
  }
  else if (telaAtual == TELA_CAD_LER) {
    if (!buscarItemFisicoLocal(codigo).isNull() || !buscarTipoQtdLocal(codigo).isNull() || !buscarUsuarioPorTag(codigo).isNull()) {
      msgStatus = "Codigo ja cadastrado: " + codigo;
      msgErro = true;
      desenharTelaCadLer();
      return;
    }
    int n = 1;
    for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
      if ((it["tipo_id"] | 0) == tipoSelecionadoId) n++;
    }
    String rotulo = tipoSelecionadoNome + " #" + String(n);
    JsonObject novo = store.catalogo["itens"].as<JsonArray>().add<JsonObject>();
    novo["id"] = 0;
    novo["tipo_id"] = tipoSelecionadoId;
    novo["rotulo"] = rotulo;
    novo["nfc"] = (origem == "nfc") ? codigo : "";
    novo["qr"]  = (origem == "nfc") ? "" : codigo;
    novo["estado"] = "disponivel";
    novo["resp"] = "";
    store.salvarCatalogo();

    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    payload["tipo_id"] = tipoSelecionadoId;
    payload["rotulo"] = rotulo;
    registrarFilaComAviso("cadastrar", payload, "Cadastrado: " + rotulo);
    desenharTelaCadLer();
  }
  else if (telaAtual == TELA_OCORRENCIA) {
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (it.isNull()) {
      msgStatus = "Item nao cadastrado: " + codigo;
      msgErro = true;
      desenharTelaOcorrencia();
      return;
    }
    String est = it["estado"] | "disponivel";
    if (est == "removido") {
      msgStatus = "Item ja removido do inventario";
      msgErro = true;
      desenharTelaOcorrencia();
      return;
    }
    if (tipoOcorrencia == "encontrado" && est != "perdido") {
      msgStatus = "Item nao esta marcado como perdido";
      msgErro = true;
      desenharTelaOcorrencia();
      return;
    }
    if ((tipoOcorrencia == "perdido" || tipoOcorrencia == "furto") && est == "perdido") {
      msgStatus = "Item ja esta marcado como perdido";
      msgErro = true;
      desenharTelaOcorrencia();
      return;
    }
    if (tipoOcorrencia == "danificado") it["estado"] = "manutencao";
    else if (tipoOcorrencia == "perdido" || tipoOcorrencia == "furto") it["estado"] = "perdido";
    else if (tipoOcorrencia == "encontrado") it["estado"] = "disponivel";
    it["resp"] = "";
    it["mod"] = "";
    store.salvarCatalogo();

    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    payload["tipo"] = tipoOcorrencia;
    payload["quantidade"] = 1;
    registrarFilaComAviso("ocorrencia", payload,
                          "Ocorrencia " + tipoOcorrencia + ": " + String(it["rotulo"] | codigo));
    desenharTelaOcorrencia();
  }
  else if (telaAtual == TELA_CONFERENCIA && confAberta) {
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (it.isNull()) {
      msgStatus = "Codigo nao cadastrado: " + codigo;
      msgErro = true;
      desenharTelaConferencia();
      return;
    }
    String est = it["estado"] | "disponivel";
    if (est == "perdido" || est == "removido") {
      msgStatus = "Item fora da conferencia (" + est + ")";
      msgErro = true;
      desenharTelaConferencia();
      return;
    }
    String rotulo = it["rotulo"] | codigo;
    int itemId = it["id"] | 0;
    String nfcKey = it["nfc"] | "";
    String qrKey  = it["qr"]  | "";
    String idUnico = (itemId > 0) ? ("#" + String(itemId))
                   : (nfcKey.length() > 0 ? nfcKey : (qrKey.length() > 0 ? qrKey : codigo));
    String chave = "|" + idUnico + "|";
    if (confLidosLista.indexOf(chave) >= 0) {
      msgStatus = "Ja lido: " + rotulo;
      msgErro = false;
      desenharTelaConferencia();
      return;
    }
    confLidosLista += idUnico + "|";
    confLidos++;
    if (est == "emprestado" || est == "removido_pendente") {
      confEmp = max(0, confEmp - 1);
    }
    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    registrarFilaComAviso("conferencia_ler", payload,
                          "OK: " + rotulo + " (" + String(confLidos) + "/" + String(confTotal) + ")");
    desenharTelaConferencia();
  }
  else if (telaAtual == TELA_INVENTARIO) {
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (!it.isNull()) {
      String r = String(it["rotulo"] | "") + ": " + String(it["estado"] | "");
      String resp = it["resp"] | "";
      if (resp.length() > 0) r += " (" + resp + ")";
      msgStatus = r;
      msgErro = false;
    } else {
      JsonObject tq = buscarTipoQtdLocal(codigo);
      if (!tq.isNull()) {
        msgStatus = String(tq["nome"] | "") + ": " + String(tq["disp"] | 0) + "/" + String(tq["tot"] | 0);
        msgErro = false;
      } else {
        msgStatus = "Nao cadastrado: " + codigo;
        msgErro = true;
      }
    }
    desenharTelaInventario();
  }
  else if (telaAtual == TELA_AULA_AUTORIZAR && origem == "nfc") {
    JsonObject mon = buscarUsuarioPorTag(codigo);
    if (mon.isNull() || String(mon["tipo"] | "") != "monitor") {
      msgStatus = "Cracha nao pertence a um monitor";
      msgErro = true;
      desenharTelaAutorizar();
      return;
    }
    JsonObject au = store.catalogo["autorizacoes"].as<JsonArray>().add<JsonObject>();
    au["monitor_id"] = mon["id"] | 0;
    au["autorizador_id"] = usuarioId;
    au["autorizador"] = usuarioNome;
    store.salvarCatalogo();

    JsonDocument payload;
    payload["tag"] = codigo;
    registrarFilaComAviso("aula_autorizar", payload,
                          String(mon["nome"] | "Monitor") + " autorizado!");
    desenharTelaAutorizar();
  }
}

void enviarMovimentacaoQuantidadeLocal(const char* operacao) {
  JsonObject tq = buscarTipoQtdLocal(qtdCodigo);
  if (tq.isNull()) {
    desenharTelaEmprestimo();
    return;
  }
  int disp = tq["disp"] | 0;
  int tot = tq["tot"] | 0;
  if (strcmp(operacao, "emprestar") == 0) {
    atualizarEstadoAulaLocal();
    if (modoEmprestimo == "casa" && !podeGerenciarAula && !monitorAutorizado) {
      msgStatus = "Monitor precisa de autorizacao p/ CASA";
      msgErro = true;
      desenharTelaEmprestimo();
      return;
    }
    if (disp < qtdSel) {
      msgStatus = "So ha " + String(disp) + " disponiveis";
      msgErro = true;
      desenharTelaEmprestimo();
      return;
    }
    tq["disp"] = disp - qtdSel;
  } else {
    if (disp + qtdSel > tot) {
      msgStatus = "Devolucao excede total (" + String(tot) + ")";
      msgErro = true;
      desenharTelaEmprestimo();
      return;
    }
    tq["disp"] = disp + qtdSel;
  }
  store.salvarCatalogo();

  JsonDocument payload;
  payload["codigo"] = qtdCodigo;
  payload["origem"] = qtdOrigem;
  payload["modalidade"] = modoEmprestimo;
  payload["operacao"] = operacao;
  payload["quantidade"] = qtdSel;
  String m = String(strcmp(operacao, "emprestar") == 0 ? "EMPRESTADO " : "DEVOLVIDO ") +
             String(qtdSel) + "x " + qtdNome + " (" + String(tq["disp"] | 0) + "/" + String(tot) + ")";
  registrarFilaComAviso("movimentar", payload, m);
  desenharTelaEmprestimo();
}

void encerrarAulaLocal(int nota) {
  JsonDocument payload;
  payload["decisao"] = aulaDecisao;
  payload["feedback"] = nota;

  // Remove aula aberta do cache local
  JsonArray aulas = store.catalogo["aulas"].as<JsonArray>();
  for (size_t i = 0; i < aulas.size(); i++) {
    if ((aulas[i]["docente_id"] | 0) == usuarioId) {
      aulas.remove(i);
      break;
    }
  }
  store.salvarCatalogo();

  registrarFilaComAviso("aula_encerrar", payload, "Aula encerrada (nota " + String(nota) + "/5)");
  desenharTelaAula();
}

// =====================================================================
// TOUCHSCREEN
// =====================================================================
void processarToque() {
  if (!ts.tirqTouched() || !ts.touched()) return;
  if (millis() - ultimoToque < 280) return;

  TS_Point p = ts.getPoint();
  ultimoToque = millis();

  int x = constrain(map(p.x, TOUCH_MIN_X, TOUCH_MAX_X, 0, 320), 0, 319);
  int y = constrain(map(p.y, TOUCH_MIN_Y, TOUCH_MAX_Y, 0, 240), 0, 239);

  if (telaAtual == TELA_LOGIN) {
    if (dentro(x, y, 198, 194, 112, 36)) {
      msgStatus = "Sincronizando...";
      msgErro = false;
      desenharTelaLogin();
      if (WiFi.status() != WL_CONNECTED) {
        conectarWifiComFallback(4500);
      }
      if (WiFi.status() == WL_CONNECTED) {
        sincronizarFila();
        bool snapOk = baixarSnapshot();
        enviarHeartbeat();
        msgStatus = (store.pendentes == 0 && (snapOk || servidorOK))
                        ? "Sincronizado com sucesso!"
                        : (servidorOK ? ("Restam " + String(store.pendentes) + " pendente(s)") : "Servidor inacessivel");
        msgErro = !servidorOK;
      } else {
        ajustarCanalOfflineSeNecessario();
        msgStatus = "Sem Wi-Fi. Operando offline.";
        msgErro = true;
      }
      desenharTelaLogin();
    }
    return;
  }

  renovarAtividade();

  if (telaAtual == TELA_MENU) {
    if (dentro(x, y, 250, 0, 70, 34)) {
      encerrarSessaoLocal("");
      return;
    }
    if (dentro(x, y, 10, 54, 145, 54)) {
      msgStatus = "Pronto para leitura (NFC ou QR S3).";
      msgErro = false;
      desenharTelaEmprestimo();
    } else if (dentro(x, y, 165, 54, 145, 54)) {
      msgStatus = "";
      msgErro = false;
      desenharTelaAula();
    } else if (dentro(x, y, 10, 116, 145, 54)) {
      msgStatus = "Aproxime NFC/QR para consultar.";
      msgErro = false;
      invPag = 0;
      desenharTelaInventario();
    } else if (dentro(x, y, 165, 116, 145, 54)) {
      msgStatus = "";
      msgErro = false;
      tiposPag = 0;
      desenharTelaCadTipo();
    } else if (dentro(x, y, 10, 178, 145, 54)) {
      msgStatus = "Selecione o tipo e aproxime o item.";
      msgErro = false;
      desenharTelaOcorrencia();
    } else if (dentro(x, y, 165, 178, 145, 54)) {
      msgStatus = "";
      msgErro = false;
      desenharTelaConferencia();
    }
  }
  else if (telaAtual == TELA_EMPRESTIMO) {
    if (dentro(x, y, 10, 40, 145, 38)) {
      modoEmprestimo = "bancada";
      msgStatus = "Modo: BANCADA";
      msgErro = false;
      desenharTelaEmprestimo();
    } else if (dentro(x, y, 165, 40, 145, 38)) {
      modoEmprestimo = "casa";
      msgStatus = "Modo: CASA";
      msgErro = false;
      desenharTelaEmprestimo();
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      desenharTelaMenu();
    }
  }
  else if (telaAtual == TELA_QUANTIDADE) {
    if (dentro(x, y, 10, 82, 54, 42))        { qtdSel = max(1, qtdSel - 5); desenharTelaQuantidade(); }
    else if (dentro(x, y, 70, 82, 54, 42))   { qtdSel = max(1, qtdSel - 1); desenharTelaQuantidade(); }
    else if (dentro(x, y, 196, 82, 54, 42))  { qtdSel = min(max(1, qtdTotal), qtdSel + 1); desenharTelaQuantidade(); }
    else if (dentro(x, y, 256, 82, 54, 42))  { qtdSel = min(max(1, qtdTotal), qtdSel + 5); desenharTelaQuantidade(); }
    else if (dentro(x, y, 10, 138, 145, 44)) { enviarMovimentacaoQuantidadeLocal("emprestar"); }
    else if (dentro(x, y, 165, 138, 145, 44)){ enviarMovimentacaoQuantidadeLocal("devolver"); }
    else if (dentro(x, y, 180, 194, 130, 38)){ desenharTelaEmprestimo(); }
  }
  else if (telaAtual == TELA_AULA) {
    if (podeGerenciarAula && !aulaAberta && dentro(x, y, 10, 114, 300, 40)) {
      bool relOk = false;
      String ts = store.formatarTimestamp(rtc, rtcOK, relOk);
      JsonObject nova = store.catalogo["aulas"].as<JsonArray>().add<JsonObject>();
      nova["id"] = 0;
      nova["docente_id"] = usuarioId;
      nova["nome"] = usuarioNome + " - " + ts.substring(0, 16);
      nova["itens_abertos"] = 0;
      store.salvarCatalogo();

      JsonDocument payload;
      registrarFilaComAviso("aula_iniciar", payload, "Aula iniciada!");
      desenharTelaAula();
    } else if (podeGerenciarAula && aulaAberta && dentro(x, y, 10, 114, 145, 40)) {
      msgStatus = "Aguardando cracha do monitor...";
      msgErro = false;
      desenharTelaAutorizar();
    } else if (podeGerenciarAula && aulaAberta && dentro(x, y, 165, 114, 145, 40)) {
      atualizarEstadoAulaLocal();
      msgStatus = "";
      msgErro = false;
      if (aulaItensAbertos > 0) {
        aulaPendencias = aulaItensAbertos;
        desenharTelaDecisaoAula();
      } else {
        aulaDecisao = "sem_pendencia";
        desenharTelaFeedback();
      }
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      desenharTelaMenu();
    }
  }
  else if (telaAtual == TELA_AULA_AUTORIZAR) {
    if (dentro(x, y, 180, 194, 130, 38)) {
      msgStatus = "";
      desenharTelaAula();
    }
  }
  else if (telaAtual == TELA_AULA_DECISAO) {
    if (dentro(x, y, 10, 86, 300, 44)) {
      aulaDecisao = "devolver_depois";
      desenharTelaFeedback();
    } else if (dentro(x, y, 10, 138, 300, 44)) {
      aulaDecisao = "com_pendencia";
      desenharTelaFeedback();
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      desenharTelaAula();
    }
  }
  else if (telaAtual == TELA_AULA_FEEDBACK) {
    for (int i = 0; i < 5; i++) {
      if (dentro(x, y, 10 + i * 61, 84, 56, 56)) {
        encerrarAulaLocal(i + 1);
        return;
      }
    }
    if (dentro(x, y, 180, 194, 130, 38)) {
      desenharTelaAula();
    }
  }
  else if (telaAtual == TELA_INVENTARIO) {
    if (dentro(x, y, 10, 194, 85, 38) && invPag > 0)                 { invPag--; desenharTelaInventario(); }
    else if (dentro(x, y, 102, 194, 92, 38) && invPag + 1 < invPaginas) { invPag++; desenharTelaInventario(); }
    else if (dentro(x, y, 202, 194, 108, 38))                        { desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_CAD_TIPO) {
    int inicio = tiposPag * 4;
    int idx = 0, slot = 0;
    for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
      if ((t["qtd"] | 0) != 0) continue;
      if (idx >= inicio && slot < 4) {
        if (dentro(x, y, 10, 40 + slot * 36, 300, 30)) {
          tipoSelecionadoId = t["id"] | 0;
          tipoSelecionadoNome = t["nome"] | "";
          msgStatus = "Aguardando leitura...";
          msgErro = false;
          desenharTelaCadLer();
          return;
        }
        slot++;
      }
      idx++;
    }
    if (dentro(x, y, 10, 194, 85, 38) && tiposPag > 0)                    { tiposPag--; desenharTelaCadTipo(); }
    else if (dentro(x, y, 102, 194, 92, 38) && tiposPag + 1 < tiposPaginas) { tiposPag++; desenharTelaCadTipo(); }
    else if (dentro(x, y, 202, 194, 108, 38))                             { desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_CAD_LER) {
    if (dentro(x, y, 10, 194, 150, 38))      { desenharTelaCadTipo(); }
    else if (dentro(x, y, 170, 194, 140, 38)){ desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_OCORRENCIA) {
    if (dentro(x, y, 10, 38, 72, 34))        { tipoOcorrencia = "danificado"; desenharTelaOcorrencia(); }
    else if (dentro(x, y, 86, 38, 72, 34))   { tipoOcorrencia = "perdido";    desenharTelaOcorrencia(); }
    else if (dentro(x, y, 162, 38, 72, 34))  { tipoOcorrencia = "encontrado"; desenharTelaOcorrencia(); }
    else if (dentro(x, y, 238, 38, 72, 34))  { tipoOcorrencia = "furto";      desenharTelaOcorrencia(); }
    else if (dentro(x, y, 180, 194, 130, 38)){ desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_CONFERENCIA) {
    if (!confAberta && dentro(x, y, 10, 80, 300, 44)) {
      confAberta = true;
      confLidos = 0;
      confLidosLista = "|";
      confTotal = 0;
      confEmp = 0;
      for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
        String e = it["estado"] | "";
        if (e != "perdido" && e != "removido") {
          confTotal++;
          if (e == "emprestado" || e == "removido_pendente") confEmp++;
        }
      }
      JsonDocument payload;
      registrarFilaComAviso("conferencia_iniciar", payload, "Conferencia iniciada!");
      desenharTelaConferencia();
    } else if (confAberta && dentro(x, y, 10, 194, 150, 38)) {
      confAberta = false;
      JsonDocument payload;
      registrarFilaComAviso("conferencia_encerrar", payload,
                            "Encerrada: " + String(confLidos) + "/" + String(confTotal) + " lidos");
      desenharTelaConferencia();
    } else if (dentro(x, y, 170, 194, 140, 38)) {
      desenharTelaMenu();
    }
  }
}

// =====================================================================
// CONSUMO DE QR (ESP-NOW DIRETO DA S3 + POLLING OPCIONAL DO SIMULADOR)
// =====================================================================
bool telaAceitaQR() {
  return telaAtual == TELA_EMPRESTIMO ||
         telaAtual == TELA_CAD_LER ||
         telaAtual == TELA_OCORRENCIA ||
         telaAtual == TELA_INVENTARIO ||
         (telaAtual == TELA_CONFERENCIA && confAberta);
}

void verificarEspNow() {
  if (espNowEnviarAck) {
    uint32_t seqAck = 0;
    portENTER_CRITICAL(&espNowMux);
    seqAck = espNowAckSeq;
    espNowEnviarAck = false;
    portEXIT_CRITICAL(&espNowMux);

    if (espNowOK) {
      DexAckPacket ack = {};
      ack.magic = DEX_ESPNOW_MAGIC_ACK;
      ack.keyHash = espNowKeyHashEsperado;
      ack.seq = seqAck;
      ack.channel = (WiFi.status() == WL_CONNECTED) ? (uint8_t)WiFi.channel() : DEX_ESPNOW_OFFLINE_CH;
      esp_now_send(BROADCAST_MAC, (const uint8_t*)&ack, sizeof(ack));
    }
  }

  if (!espNowTemQR) return;
  char copia[96];
  portENTER_CRITICAL(&espNowMux);
  strncpy(copia, espNowCodigoBuf, sizeof(copia));
  espNowTemQR = false;
  portEXIT_CRITICAL(&espNowMux);

  String codigo = String(copia);
  codigo.trim();
  if (codigo.length() > 0 && telaAceitaQR()) {
    Serial.println("[ESP-NOW] QR recebido da S3: " + codigo);
    processarCodigo(codigo, "qr");
  }
}

#if ENABLE_WEB_SIMULATOR
void verificarSimuladorWeb() {
  if (!servidorOK || !telaAceitaQR() || WiFi.status() != WL_CONNECTED) return;
  if (millis() - ultimoPollQR < POLL_QR_MS) return;
  ultimoPollQR = millis();

  String respStr;
  int code = httpChamar("GET", "/api/kiosk/leitura", "", respStr);
  if (code == 200) {
    JsonDocument doc;
    if (!deserializeJson(doc, respStr) && !doc["codigo"].isNull()) {
      String codigo = doc["codigo"] | "";
      if (codigo.length() > 0) {
        processarCodigo(codigo, doc["origem"] | "qr");
      }
    }
  }
}
#endif

// =====================================================================
// SETUP & LOOP
// =====================================================================
void setup() {
  Serial.begin(115200);
  Serial.println("\n[DEX0199] Iniciando Terminal Kiosk Offline-First (CYD)...");

  pinMode(TFT_BL, OUTPUT);
  digitalWrite(TFT_BL, HIGH);
  tft.init();
  tft.setRotation(1);
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("INICIANDO...");
  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(12, 50);
  tft.print("Montando LittleFS, NFC, RTC e ESP-NOW...");

  if (!store.begin()) {
    tft.fillRoundRect(12, 80, 296, 60, 6, COR_VERMELHO);
    tft.setTextColor(COR_BRANCO, COR_VERMELHO);
    tft.setTextSize(2);
    tft.setCursor(24, 92);
    tft.print("ERRO NO LITTLEFS!");
    tft.setTextSize(1);
    tft.setCursor(24, 118);
    tft.print("Verifique Partition Scheme: Huge APP.");
    msgStatus = "ERRO: memoria local (LittleFS) indisponivel!";
    msgErro = true;
    delay(2500);
  }

  touchSPI.begin(XPT2046_CLK, XPT2046_MISO, XPT2046_MOSI, XPT2046_CS);
  ts.begin(touchSPI);
  ts.setRotation(1);

  I2CExt.begin(I2C_SDA, I2C_SCL, 100000);
  rtcOK = rtc.begin(&I2CExt);
  Serial.println(rtcOK ? "[RTC] DS3231 detectado." : "[RTC] Nao detectado (usando horario estimado).");

  nfc.begin();
  uint32_t ver = nfc.getFirmwareVersion();
  if (ver != 0) {
    nfc.SAMConfig();
    nfcOK = true;
    Serial.printf("[NFC] PN532 OK (v%d.%d)\n", (ver >> 16) & 0xFF, (ver >> 8) & 0xFF);
  } else {
    Serial.println("[NFC] PN532 nao respondeu (SDA=27, SCL=22).");
  }

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(false);
  conectarWifiComFallback(5000);

  iniciarEspNow();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("[WiFi] Conectado! IP: " + WiFi.localIP().toString());
    sincronizarFila();
    baixarSnapshot();
    enviarHeartbeat();
  } else {
    ajustarCanalOfflineSeNecessario();
    Serial.println("[WiFi] Offline no boot — operando 100% localmente (canal 1).");
  }

  desenharTelaLogin();
}

void loop() {
  unsigned long agora = millis();

  // 1. Prioridade maxima: interface fisica (Touch, ESP-NOW da S3, NFC)
  processarToque();
  verificarEspNow();

  if (nfcOK && (millis() - ultimoNFC >= NFC_COOLDOWN_MS)) {
    uint8_t uid[7];
    uint8_t uidLen = 0;
    if (nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &uidLen, 25)) {
      ultimoNFC = millis();
      String uidTxt = formatarUID(uid, uidLen);
      Serial.println("[NFC] Tag lida: " + uidTxt);
      if (telaAtual == TELA_LOGIN) {
        realizarLoginLocal(uidTxt);
      } else {
        processarCodigo(uidTxt, "nfc");
      }
    }
  }

  // 2. Expiracao local da sessao (usa millis() atual para evitar underflow apos toque/login)
  if (telaAtual != TELA_LOGIN && (millis() - inicioAtividade > sessaoTtlMs)) {
    encerrarSessaoLocal("Sessao expirada por inatividade.");
  }

  agora = millis();
  // 3. Reconexao Wi-Fi periodica (estaciona no canal 1 quando offline para ouvir a S3)
  if (WiFi.status() != WL_CONNECTED) {
    servidorOK = false;
    if ((ssidValido(WIFI_SSID) || ssidValido(WIFI_SSID_2)) && (agora - ultimoRetryWifi >= WIFI_RETRY_MS)) {
      ultimoRetryWifi = agora;
      if (!conectarWifiComFallback(3500)) {
        ajustarCanalOfflineSeNecessario();
      } else {
        sincronizarFila();
        baixarSnapshot();
        enviarHeartbeat();
        if (telaAtual == TELA_LOGIN) desenharTelaLogin();
      }
    }
  } else {
    // 4. Sincronizacao automatica quando houver Wi-Fi
    if (store.pendentes > 0 && (agora - ultimoSync >= SYNC_INTERVAL_MS)) {
      ultimoSync = agora;
      if (sincronizarFila() && store.pendentes == 0) {
        baixarSnapshot();
        if (telaAtual == TELA_LOGIN) desenharTelaLogin();
      }
    }
    if (store.pendentes == 0 && (agora - ultimoSnapshot >= SNAPSHOT_INTERVAL_MS)) {
      ultimoSnapshot = agora;
      baixarSnapshot();
    }
    if (agora - ultimoHeartbeat >= HEARTBEAT_MS) {
      ultimoHeartbeat = agora;
      enviarHeartbeat();
    }
#if ENABLE_WEB_SIMULATOR
    verificarSimuladorWeb();
#endif
  }
}
