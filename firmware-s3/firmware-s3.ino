/*
 * DEX0199 - Firmware da Estacao Optica (ESP32-S3 com Camera)
 *
 * Responsavel por:
 *  - Capturar frames em escala de cinza (QVGA 320x240) via esp_camera;
 *  - Decodificar QR Codes localmente usando o modulo QrReader (qr_reader.h/cpp + quirc);
 *  - Enviar cada codigo lido DIRETAMENTE para o Terminal CYD via ESP-NOW
 *    (funciona 100% sem Wi-Fi / sem roteador / sem internet);
 *  - Quando houver Wi-Fi, tambem reportar heartbeat e preview em http://<IP_DA_S3>/ .
 */

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_idf_version.h>
#include <ArduinoJson.h>
#include "esp_camera.h"
#include "img_converters.h"

#include "config.h"
#include "camera_pins.h"
#include "qr_reader.h"
#include "dex_espnow.h"

WebServer web(80);
static QrReader qrReader;

// Buffer intermediario em PSRAM/DRAM para copiar o frame e liberar a camera em <1ms
static uint8_t *qrFrameBuf = nullptr;
static const int CAM_WIDTH = 320;
static const int CAM_HEIGHT = 240;
static const size_t CAM_FRAME_BYTES = (size_t)CAM_WIDTH * (size_t)CAM_HEIGHT;

// Mutex para proteger acesso a camera e ao radio Wi-Fi/ESP-NOW entre cores 0 e 1
static SemaphoreHandle_t camMutex = nullptr;
static SemaphoreHandle_t wifiMutex = nullptr;

// Estado compartilhado
static bool cameraOK = false;
static bool espNowOK = false;
static uint32_t espNowSeq = 0;
static uint32_t espNowKeyHash = 0;
static volatile bool espNowAckOk = false;
static volatile uint32_t espNowAckEsperadoSeq = 0;
static volatile uint8_t ultimoCanalCyd = DEX_ESPNOW_OFFLINE_CH;
static unsigned long espNowEnviados = 0;
static unsigned long espNowAcks = 0;
static unsigned long ultimoEnvioStatus = 0;
static unsigned long ultimoHeartbeat = 0;
static unsigned long ultimoRetryWifi = 0;
static unsigned long ultimoLogStatus = 0;

static const uint8_t BROADCAST_MAC[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// =====================================================================
// FEEDBACK VISUAL
// =====================================================================
void piscarLed(int vezes = 2, int ms = 80)
{
#if STATUS_LED_PIN >= 0
  for (int i = 0; i < vezes; i++)
  {
    digitalWrite(STATUS_LED_PIN, STATUS_LED_ACTIVE);
    delay(ms);
    digitalWrite(STATUS_LED_PIN, !STATUS_LED_ACTIVE);
    if (i + 1 < vezes)
      delay(ms);
  }
#endif
}

// =====================================================================
// ESP-NOW (ENVIO S3 -> CYD COM ACK E VARREDURA AUTOMATICA DE CANAL)
// =====================================================================
#if ESP_IDF_VERSION_MAJOR >= 5
void onEspNowAck(const esp_now_recv_info_t *info, const uint8_t *data, int len)
{
  (void)info;
#else
void onEspNowAck(const uint8_t *mac, const uint8_t *data, int len)
{
  (void)mac;
#endif
  if (len != (int)sizeof(DexAckPacket))
    return;
  const DexAckPacket *pkt = (const DexAckPacket *)data;
  if (pkt->magic != DEX_ESPNOW_MAGIC_ACK)
    return;
  if (pkt->keyHash != espNowKeyHash)
    return;
  if (pkt->seq == espNowAckEsperadoSeq)
  {
    if (pkt->channel >= 1 && pkt->channel <= 13)
      ultimoCanalCyd = pkt->channel;
    espNowAckOk = true;
  }
}

void iniciarEspNow()
{
  espNowKeyHash = dexHashKey(API_KEY);
  if (esp_now_init() != ESP_OK)
  {
    Serial.println("[ESP-NOW] Falha ao iniciar.");
    return;
  }
  esp_now_register_recv_cb(onEspNowAck);
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, BROADCAST_MAC, 6);
  peer.channel = 0;
  peer.encrypt = false;
  if (esp_now_add_peer(&peer) == ESP_OK)
  {
    espNowOK = true;
    Serial.println("[ESP-NOW] Transmissor bidirecional pronto!");
  }
  else
  {
    Serial.println("[ESP-NOW] Falha ao adicionar peer broadcast.");
  }
}

static bool tentarEnvioNoCanal(DexQrPacket &pkt, uint8_t canal, bool trocarCanal, unsigned long esperaMs)
{
  if (trocarCanal)
  {
    esp_wifi_set_channel(canal, WIFI_SECOND_CHAN_NONE);
  }
  pkt.channel = canal;
  espNowAckOk = false;
  if (esp_now_send(BROADCAST_MAC, (const uint8_t *)&pkt, sizeof(pkt)) != ESP_OK)
    return false;

  unsigned long t0 = millis();
  while (!espNowAckOk && (millis() - t0 < esperaMs))
  {
    vTaskDelay(pdMS_TO_TICKS(5));
  }
  return espNowAckOk;
}

bool enviarQrEspNow(const String &codigo)
{
  if (!espNowOK)
    return false;

  bool locked = (wifiMutex != nullptr && xSemaphoreTake(wifiMutex, pdMS_TO_TICKS(1500)) == pdTRUE);
  if (wifiMutex != nullptr && !locked)
  {
    Serial.println("[ESP-NOW] Radio ocupado (reconexao Wi-Fi); envio adiado.");
    return false;
  }

  bool wifiConectado = (WiFi.status() == WL_CONNECTED);
  uint8_t canalInicial = wifiConectado ? (uint8_t)WiFi.channel() : ultimoCanalCyd;
  if (canalInicial < 1 || canalInicial > 13)
    canalInicial = DEX_ESPNOW_OFFLINE_CH;

  if (!wifiConectado)
  {
    WiFi.disconnect(false);
  }

  DexQrPacket pkt = {};
  pkt.magic = DEX_ESPNOW_MAGIC_QR;
  pkt.keyHash = espNowKeyHash;
  pkt.seq = ++espNowSeq;
  espNowAckEsperadoSeq = pkt.seq;
  strncpy(pkt.deviceId, DEVICE_ID, sizeof(pkt.deviceId) - 1);
  strncpy(pkt.codigo, codigo.c_str(), sizeof(pkt.codigo) - 1);

  espNowEnviados++;
  bool ok = tentarEnvioNoCanal(pkt, canalInicial, !wifiConectado, 120);

  // Se nao houve ACK e estamos sem Wi-Fi, varre os canais ate achar o canal da CYD
  if (!ok && !wifiConectado)
  {
    const uint8_t ordemCanais[] = {1, 6, 11, 2, 3, 4, 5, 7, 8, 9, 10, 12, 13};
    for (size_t i = 0; i < sizeof(ordemCanais); i++)
    {
      uint8_t ch = ordemCanais[i];
      if (ch == canalInicial)
        continue;
      if (tentarEnvioNoCanal(pkt, ch, true, 70))
      {
        ultimoCanalCyd = ch;
        ok = true;
        Serial.printf("[ESP-NOW] CYD encontrada no canal %u!\n", ch);
        break;
      }
    }
    if (!ok)
    {
      esp_wifi_set_channel(ultimoCanalCyd, WIFI_SECOND_CHAN_NONE);
    }
  }

  if (locked)
    xSemaphoreGive(wifiMutex);

  if (ok)
  {
    espNowAcks++;
    Serial.printf("[ESP-NOW] QR confirmado pela CYD (seq=%lu, ch=%u): %s\n",
                  (unsigned long)pkt.seq, ultimoCanalCyd, codigo.c_str());
  }
  else
  {
    Serial.printf("[ESP-NOW] QR enviado sem ACK (seq=%lu, ch=%u): %s\n",
                  (unsigned long)pkt.seq, canalInicial, codigo.c_str());
  }
  return ok;
}

static bool ssidValido(const char *ssid)
{
  return ssid != nullptr && ssid[0] != '\0' && strcmp(ssid, "SEU_WIFI_AQUI") != 0;
}

bool conectarWifiComFallback(unsigned long timeoutMs)
{
  if (WiFi.status() == WL_CONNECTED)
    return true;
  if (!ssidValido(WIFI_SSID) && !ssidValido(WIFI_SSID_2))
    return false;

  if (ssidValido(WIFI_SSID))
  {
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < timeoutMs)
    {
      delay(250);
    }
    if (WiFi.status() == WL_CONNECTED)
      return true;
  }

  if (ssidValido(WIFI_SSID_2))
  {
    Serial.println("[WiFi] Tentando rede secundaria...");
    WiFi.disconnect(false);
    WiFi.begin(WIFI_SSID_2, WIFI_PASS_2);
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - t0 < timeoutMs)
    {
      delay(250);
    }
  }
  return WiFi.status() == WL_CONNECTED;
}

// =====================================================================
// COMUNICACAO OPCIONAL COM SERVIDOR CENTRAL (QUANDO HA WI-FI)
// =====================================================================
int httpPost(const String &path, const String &body)
{
  if (WiFi.status() != WL_CONNECTED)
    return -1;

  String base = String(SERVER_URL);
  while (base.endsWith("/"))
    base.remove(base.length() - 1);
  String url = base + path;

  HTTPClient http;
  WiFiClientSecure *clientSec = nullptr;
  http.setTimeout(HTTP_TIMEOUT_MS);

  bool ok = false;
  if (url.startsWith("https://"))
  {
    clientSec = new WiFiClientSecure();
    if (!clientSec)
      return -1;
    clientSec->setInsecure();
    ok = http.begin(*clientSec, url);
  }
  else
  {
    ok = http.begin(url);
  }
  if (!ok)
  {
    delete clientSec;
    return -1;
  }

  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Api-Key", API_KEY);
  http.addHeader("X-Dispositivo", DEVICE_ID);
  int code = http.POST(body);
  http.end();
  delete clientSec;
  return code;
}

bool enviarLeituraServidor(const String &codigo, bool apenasLog)
{
  if (WiFi.status() != WL_CONNECTED)
    return false;

  JsonDocument payload;
  payload["dispositivo"] = DEVICE_ID;
  payload["codigo"] = codigo;
  payload["origem"] = "qr";
  payload["apenas_log"] = apenasLog;
  String body;
  serializeJson(payload, body);

  int httpCode = httpPost("/api/camera/leitura", body);
  ultimoEnvioStatus = (httpCode > 0) ? (unsigned long)httpCode : 0;
  return httpCode == 200;
}

void enviarHeartbeat()
{
  if (WiFi.status() != WL_CONNECTED)
    return;

  QrReaderStats st = qrReader.stats();
  JsonDocument payload;
  payload["id"] = DEVICE_ID;
  payload["tipo"] = "camera";
  payload["ip"] = WiFi.localIP().toString();
  payload["firmware"] = FW_VERSION;
  JsonObject info = payload["info"].to<JsonObject>();
  info["rssi"] = WiFi.RSSI();
  info["camera"] = cameraOK;
  info["qr_pronto"] = st.ready;
  info["espnow"] = espNowOK;
  info["espnow_tx"] = espNowEnviados;
  info["espnow_ack"] = espNowAcks;
  info["lidos"] = st.codesDecoded;
  info["decode_ms"] = st.lastDecodeMs;
  String body;
  serializeJson(payload, body);

  httpPost("/api/dispositivos/heartbeat", body);
}

// =====================================================================
// CAMERA + MODULO QR
// =====================================================================
bool iniciarCamera()
{
  camera_config_t cfg = {};
  cfg.ledc_channel = LEDC_CHANNEL_0;
  cfg.ledc_timer = LEDC_TIMER_0;
  cfg.pin_d0 = Y2_GPIO_NUM;
  cfg.pin_d1 = Y3_GPIO_NUM;
  cfg.pin_d2 = Y4_GPIO_NUM;
  cfg.pin_d3 = Y5_GPIO_NUM;
  cfg.pin_d4 = Y6_GPIO_NUM;
  cfg.pin_d5 = Y7_GPIO_NUM;
  cfg.pin_d6 = Y8_GPIO_NUM;
  cfg.pin_d7 = Y9_GPIO_NUM;
  cfg.pin_xclk = XCLK_GPIO_NUM;
  cfg.pin_pclk = PCLK_GPIO_NUM;
  cfg.pin_vsync = VSYNC_GPIO_NUM;
  cfg.pin_href = HREF_GPIO_NUM;
  cfg.pin_sccb_sda = SIOD_GPIO_NUM;
  cfg.pin_sccb_scl = SIOC_GPIO_NUM;
  cfg.pin_pwdn = PWDN_GPIO_NUM;
  cfg.pin_reset = RESET_GPIO_NUM;
  cfg.xclk_freq_hz = 16000000;
  cfg.pixel_format = PIXFORMAT_GRAYSCALE;
  cfg.frame_size = FRAMESIZE_QVGA; // 320x240: rapido e nitido para QR
  cfg.fb_count = psramFound() ? 2 : 1;
  cfg.grab_mode = psramFound() ? CAMERA_GRAB_LATEST : CAMERA_GRAB_WHEN_EMPTY;
  cfg.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;

  Serial.printf("[CAM] PSRAM: %s (livre: %u bytes, heap livre: %u bytes)\n",
                psramFound() ? "OK" : "NAO DETECTADA",
                ESP.getFreePsram(), ESP.getFreeHeap());

  if (qrReader.begin(CAM_WIDTH, CAM_HEIGHT, QR_COOLDOWN_MS))
  {
    qrFrameBuf = static_cast<uint8_t *>(psramFound() ? ps_malloc(CAM_FRAME_BYTES) : malloc(CAM_FRAME_BYTES));
    if (qrFrameBuf != nullptr)
    {
      Serial.println("[QR] Modulo QrReader inicializado (320x240)!");
    }
    else
    {
      Serial.println("[QR] Falha ao alocar buffer de copia do frame.");
      qrReader.end();
    }
  }
  else
  {
    Serial.println("[QR] Falha ao inicializar QrReader (verifique Tools -> PSRAM: OPI PSRAM).");
  }

  esp_err_t err = esp_camera_init(&cfg);
  if (err != ESP_OK)
  {
    Serial.printf("[CAM] Erro ao inicializar camera: 0x%x\n", err);
    if (qrFrameBuf != nullptr)
    {
      free(qrFrameBuf);
      qrFrameBuf = nullptr;
    }
    qrReader.end();
    return false;
  }

  sensor_t *s = esp_camera_sensor_get();
  if (s != nullptr)
  {
    s->set_vflip(s, 1);
    s->set_hmirror(s, 0);
    s->set_contrast(s, 1);
    s->set_brightness(s, 0);
    s->set_gain_ctrl(s, 1);
    s->set_exposure_ctrl(s, 1);
    s->set_whitebal(s, 1);
    if (s->id.PID == OV5640_PID)
    {
      s->set_sharpness(s, 1);
    }
  }

  Serial.println("[CAM] Camera QVGA GRAYSCALE pronta!");
  return true;
}

void processarFrameQR()
{
  if (!cameraOK || !qrReader.isReady() || qrFrameBuf == nullptr)
    return;

  int w = 0, h = 0;
  size_t len = 0;
  bool copiado = false;

  if (xSemaphoreTake(camMutex, pdMS_TO_TICKS(150)) == pdTRUE)
  {
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb)
    {
      if (fb->width == (size_t)CAM_WIDTH && fb->height == (size_t)CAM_HEIGHT && fb->len >= CAM_FRAME_BYTES)
      {
        memcpy(qrFrameBuf, fb->buf, CAM_FRAME_BYTES);
        w = (int)fb->width;
        h = (int)fb->height;
        len = CAM_FRAME_BYTES;
        copiado = true;
      }
      esp_camera_fb_return(fb);
    }
    xSemaphoreGive(camMutex);
  }

  if (!copiado)
    return;

  QrReadResult res = qrReader.decodeGrayscale(qrFrameBuf, len, w, h);
  if (res.valid && res.isNew)
  {
    Serial.printf("[QR] Lido (%lu ms, v%d): %s\n", res.decodeMs, res.version, res.payload.c_str());

    // 1. Sempre envia direto para a CYD via ESP-NOW (funciona sem Wi-Fi!)
    bool okRadio = enviarQrEspNow(res.payload);
    // 2. Se houver Wi-Fi, envia ao servidor: apenas log se CYD ja confirmou ACK,
    //    ou entra na fila HTTP como fallback se o ESP-NOW nao recebeu ACK.
    bool okSrv = enviarLeituraServidor(res.payload, okRadio);

    if (okRadio || okSrv)
    {
      piscarLed(2, 60);
    }
    else
    {
      piscarLed(4, 40);
    }
  }
  else if (res.found && !res.valid)
  {
    Serial.printf("[QR] Padrao detectado mas falhou (%lu ms): %s\n", res.decodeMs, res.error.c_str());
  }
}

void taskLeitorQR(void *pvParameters)
{
  (void)pvParameters;
  for (;;)
  {
    processarFrameQR();
    vTaskDelay(pdMS_TO_TICKS(40));
  }
}

// =====================================================================
// PAGINA DE DIAGNOSTICO / PREVIEW (http://<IP_DA_S3>/)
// =====================================================================
void configurarWebDiagnostico()
{
  web.on("/", HTTP_GET, []()
         {
    String html = F(
      "<!doctype html><html><head><meta charset='utf-8'>"
      "<title>DEX0199 Camera S3</title>"
      "<style>"
      "body{font-family:sans-serif;background:#0f172a;color:#f1f5f9;padding:20px;}"
      "img{border:2px solid #3b82f6;border-radius:8px;max-width:100%;display:block;}"
      ".box{background:#1e293b;padding:12px;border-radius:8px;margin:12px 0;max-width:440px;line-height:1.6;}"
      ".qr{font-size:1.15em;color:#4ade80;font-weight:bold;}"
      "button{background:#2563eb;color:#fff;border:none;padding:8px 12px;border-radius:6px;cursor:pointer;margin-right:8px;}"
      "button:hover{background:#1d4ed8;}"
      "</style></head><body>"
      "<h2>DEX0199 - Estacao Optica (ESP32-S3)</h2>"
      "<div class='box'>"
    );
    html += "<b>Dispositivo:</b> " + String(DEVICE_ID) + "<br>";
    html += "<b>Servidor:</b> " + String(SERVER_URL) + "<br>";
    html += "<b>Camera:</b> <span id='st_cam'>--</span> | <b>QR:</b> <span id='st_qr'>--</span> | <b>ESP-NOW:</b> <span id='st_now'>--</span><br>";
    html += "<b>Frames QR:</b> <span id='st_frames'>0</span> | <b>Detectados:</b> <span id='st_det'>0</span> | <b>Decode:</b> <span id='st_ms'>0</span> ms<br>";
    html += "<b>Total lidos:</b> <span id='st_lidos'>0</span> | <b>ESP-NOW TX/ACK:</b> <span id='st_tx'>0</span>/<span id='st_ack'>0</span> | <b>HTTP:</b> <span id='st_http'>0</span><br>";
    html += "<b>Ultimo QR:</b> <code id='st_code' class='qr'>(nenhum)</code><br>";
    html += "<b>Ultimo erro QR:</b> <span id='st_err'>-</span>";
    html += "</div>";
    html += "<img id='cam' src='/capture' width='320' height='240'><br>";
    html += "<p>";
    html += "<button onclick='toggleStream()' id='btnStream'>Pausar preview</button>";
    html += "<button onclick='resetQr()'>Re-ler mesmo QR</button>";
    html += "</p>";
    html += F(
      "<script>"
      "let running=true;"
      "const img=document.getElementById('cam');"
      "function nextFrame(){if(running){img.src='/capture?t='+Date.now();}}"
      "img.onload=()=>setTimeout(nextFrame,250);"
      "img.onerror=()=>setTimeout(nextFrame,1000);"
      "function toggleStream(){running=!running;document.getElementById('btnStream').textContent=running?'Pausar preview':'Retomar preview';if(running)nextFrame();}"
      "function resetQr(){fetch('/api/qr/reset',{method:'POST'}).then(atualizarStatus);}"
      "function atualizarStatus(){"
      "  fetch('/api/status').then(r=>r.json()).then(d=>{"
      "    document.getElementById('st_cam').textContent=d.camera?'OK':'ERRO';"
      "    document.getElementById('st_qr').textContent=d.qr_pronto?'OK':'ERRO';"
      "    document.getElementById('st_now').textContent=d.espnow?'OK':'ERRO';"
      "    document.getElementById('st_frames').textContent=d.frames_qr;"
      "    document.getElementById('st_det').textContent=d.detectados;"
      "    document.getElementById('st_ms').textContent=d.decode_ms;"
      "    document.getElementById('st_lidos').textContent=d.lidos;"
      "    document.getElementById('st_tx').textContent=d.espnow_tx;"
      "    document.getElementById('st_ack').textContent=d.espnow_ack;"
      "    document.getElementById('st_http').textContent=d.http_status;"
      "    document.getElementById('st_code').textContent=d.ultimo_qr||'(nenhum)';"
      "    document.getElementById('st_err').textContent=d.ultimo_erro||'-';"
      "  }).catch(()=>{});"
      "}"
      "atualizarStatus();setInterval(atualizarStatus,800);"
      "</script></body></html>"
    );
    web.send(200, "text/html", html); });

  web.on("/capture", HTTP_GET, []()
         {
    if (!cameraOK) {
      web.send(503, "text/plain", "Camera indisponivel");
      return;
    }
    if (xSemaphoreTake(camMutex, pdMS_TO_TICKS(300)) != pdTRUE) {
      web.send(503, "text/plain", "Camera ocupada");
      return;
    }
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
      xSemaphoreGive(camMutex);
      web.send(500, "text/plain", "Falha ao capturar frame");
      return;
    }
    uint8_t* jpgBuf = nullptr;
    size_t jpgLen = 0;
    bool ok = frame2jpg(fb, 60, &jpgBuf, &jpgLen);
    esp_camera_fb_return(fb);
    xSemaphoreGive(camMutex);

    if (!ok || !jpgBuf) {
      web.send(500, "text/plain", "Falha ao converter JPEG");
      return;
    }
    web.sendHeader("Cache-Control", "no-store, no-cache, must-revalidate");
    web.send_P(200, "image/jpeg", (const char *)jpgBuf, jpgLen);
    free(jpgBuf); });

  web.on("/api/status", HTTP_GET, []()
         {
    QrReaderStats st = qrReader.stats();
    JsonDocument doc;
    doc["id"] = DEVICE_ID;
    doc["camera"] = cameraOK;
    doc["qr_pronto"] = st.ready;
    doc["espnow"] = espNowOK;
    doc["espnow_tx"] = espNowEnviados;
    doc["espnow_ack"] = espNowAcks;
    doc["frames_qr"] = st.framesProcessed;
    doc["detectados"] = st.codesDetected;
    doc["lidos"] = st.codesDecoded;
    doc["decode_ms"] = st.lastDecodeMs;
    doc["ultimo_qr"] = st.lastCode;
    doc["ultimo_erro"] = st.lastError;
    doc["http_status"] = ultimoEnvioStatus;
    String out;
    serializeJson(doc, out);
    web.send(200, "application/json", out); });

  web.on("/api/qr/reset", HTTP_POST, []()
         {
    qrReader.resetCooldown();
    web.send(200, "application/json", "{\"ok\":true}"); });

  web.begin();
}

// =====================================================================
// SETUP & LOOP
// =====================================================================
void setup()
{
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n[DEX0199] Iniciando Estacao Optica Offline-First (ESP32-S3)...");

#if STATUS_LED_PIN >= 0
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, !STATUS_LED_ACTIVE);
#endif

  camMutex = xSemaphoreCreateMutex();
  wifiMutex = xSemaphoreCreateMutex();
  if (camMutex == nullptr || wifiMutex == nullptr)
  {
    Serial.println("[SYS] Erro critico ao criar mutex FreeRTOS!");
  }
  cameraOK = (camMutex != nullptr) ? iniciarCamera() : false;

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(false);
  if (ssidValido(WIFI_SSID) || ssidValido(WIFI_SSID_2))
  {
    Serial.println("[WiFi] Conectando...");
    conectarWifiComFallback(7000);
  }
  else
  {
    Serial.println("[WiFi] SSID nao configurado — operando 100% offline via ESP-NOW.");
  }

  iniciarEspNow();
  configurarWebDiagnostico();

  if (WiFi.status() == WL_CONNECTED)
  {
    ultimoCanalCyd = (uint8_t)WiFi.channel();
    Serial.println("[WiFi] Conectado! IP S3: " + WiFi.localIP().toString());
    Serial.println("[WEB] Preview da camera em: http://" + WiFi.localIP().toString() + "/");
    enviarHeartbeat();
    piscarLed(1, 150);
  }
  else
  {
    WiFi.disconnect(false);
    esp_wifi_set_channel(ultimoCanalCyd, WIFI_SECOND_CHAN_NONE);
    Serial.printf("[WiFi] Offline no boot — enviando QRs direto para CYD via ESP-NOW (canal %u).\n", ultimoCanalCyd);
  }

  // Task dedicada no core 0 com 24KB de stack para decodificacao QR
  if (cameraOK && qrReader.isReady() && camMutex != nullptr)
  {
    BaseType_t okTask = xTaskCreatePinnedToCore(taskLeitorQR, "qr_task", 24576, nullptr, 1, nullptr, 0);
    if (okTask != pdPASS)
    {
      Serial.println("[QR] Erro ao criar taskLeitorQR no Core 0!");
    }
  }
}

void loop()
{
  unsigned long agora = millis();

  if (WiFi.status() == WL_CONNECTED)
  {
    web.handleClient();
    if (agora - ultimoHeartbeat >= HEARTBEAT_MS)
    {
      ultimoHeartbeat = agora;
      enviarHeartbeat();
    }
  }
  else if ((ssidValido(WIFI_SSID) || ssidValido(WIFI_SSID_2)) && agora - ultimoRetryWifi >= WIFI_RETRY_MS)
  {
    ultimoRetryWifi = agora;
    if (wifiMutex == nullptr || xSemaphoreTake(wifiMutex, pdMS_TO_TICKS(500)) == pdTRUE)
    {
      if (conectarWifiComFallback(3500))
      {
        ultimoCanalCyd = (uint8_t)WiFi.channel();
        Serial.printf("[WiFi] Reconectado (ch=%u): %s\n", ultimoCanalCyd, WiFi.localIP().toString().c_str());
      }
      else
      {
        WiFi.disconnect(false);
        esp_wifi_set_channel(ultimoCanalCyd, WIFI_SECOND_CHAN_NONE);
      }
      if (wifiMutex != nullptr)
        xSemaphoreGive(wifiMutex);
    }
  }

  if (agora - ultimoLogStatus >= 3000)
  {
    ultimoLogStatus = agora;
    QrReaderStats st = qrReader.stats();
    Serial.printf("[STATUS] WiFi=%s ESPNOW=%s(tx=%lu/ack=%lu/ch=%u) CAM=%s QR=%s frames=%lu lidos=%lu decode=%lums ultimo='%s'\n",
                  WiFi.status() == WL_CONNECTED ? "OK" : "OFF",
                  espNowOK ? "OK" : "ERRO",
                  espNowEnviados,
                  espNowAcks,
                  ultimoCanalCyd,
                  cameraOK ? "OK" : "ERRO",
                  st.ready ? "OK" : "ERRO",
                  st.framesProcessed,
                  st.codesDecoded,
                  st.lastDecodeMs,
                  st.lastCode.c_str());
  }

  delay(1);
}
