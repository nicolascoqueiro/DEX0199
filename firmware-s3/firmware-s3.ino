/*
 * DEX0199 - Firmware da Estacao Optica (ESP32-S3 com Camera)
 *
 * Responsavel por:
 *  - Capturar frames em escala de cinza (QVGA 320x240) via esp_camera;
 *  - Decodificar QR Codes localmente usando o modulo QrReader (qr_reader.h/cpp + quirc);
 *  - Persistir leituras em fila local (LittleFS) e sincronizar com o servidor
 *    via HttpTransport (HTTPS com fallback para HTTP quando configurado);
 *  - Enviar heartbeat periodico para o painel web (/api/dispositivos/heartbeat);
 *  - Disponibilizar pagina de diagnostico em http://<IP_DA_S3>/ com preview
 *    em tempo real (/capture) e status ao vivo (/api/status).
 */

#include <WiFi.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include "esp_camera.h"
#include "img_converters.h"

#include "config.h"
#include "camera_pins.h"
#include "qr_reader.h"
#include "sync_middleware.h"
#include "ntp_time.h"
#include "http_transport.h"

WebServer web(80);
static QrReader qrReader;
static SyncMiddleware syncDB;
static NtpTimeManager ntpTime;
static HttpTransport transport;

// Buffer intermediario em PSRAM/DRAM para copiar o frame e liberar a camera em <1ms
static uint8_t *qrFrameBuf = nullptr;
static const int CAM_WIDTH = 320;
static const int CAM_HEIGHT = 240;
static const size_t CAM_FRAME_BYTES = (size_t)CAM_WIDTH * (size_t)CAM_HEIGHT;

// Mutex para proteger acesso a camera entre a task de QR e o /capture HTTP
static SemaphoreHandle_t camMutex = nullptr;

// Estado compartilhado
static bool cameraOK = false;
static unsigned long ultimoHeartbeat = 0;
static unsigned long ultimoLogStatus = 0;

// Adaptador passado ao SyncMiddleware
static bool enviarParaServidorCallback(const String &path,
                                       const String &jsonBody,
                                       int &outHttpCode,
                                       String &outResp)
{
  HttpPostResult r = transport.postJson(path, jsonBody);
  outHttpCode = r.httpCode;
  outResp = r.response;
  return r.ok;
}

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
// COMUNICACAO COM O SERVIDOR LOCAL PYTHON
// =====================================================================
void taskSincronizacao(void *pvParameters)
{
  (void)pvParameters;
  for (;;)
  {
#if ENABLE_SERVER_SYNC
    syncDB.processarFila();
#endif
    vTaskDelay(pdMS_TO_TICKS(100));
  }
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
  info["lidos"] = st.codesDecoded;
  info["decode_ms"] = st.lastDecodeMs;

  String body;
  serializeJson(payload, body);

  transport.postJson("/api/dispositivos/heartbeat", body);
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
  cfg.jpeg_quality = 12;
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

  int w = 0;
  int h = 0;
  size_t len = 0;
  bool copiado = false;

  // Segura o mutex da camera apenas o tempo de copiar o frame (<1ms)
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
    time_t tsEpoch = ntpTime.nowEpoch();
    Serial.printf("[QR] Lido (%lu ms, v%d, ts=%lld): %s\n",
                  res.decodeMs, res.version, (long long)tsEpoch, res.payload.c_str());
    if (syncDB.registrarLeitura(res.payload, "qr", tsEpoch))
    {
      // 2 piscadas se ja estiver online; 3 piscadas curtas se ficou guardado offline
      piscarLed(WiFi.status() == WL_CONNECTED ? 2 : 3, 60);
    }
    else
    {
      piscarLed(5, 40); // Erro critico ao gravar na Flash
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
    html += "<b>Servidor:</b> " + String(SERVER_HOST) + " (HTTP:" + String(SERVER_PORT) + " / HTTPS:" + String(SERVER_HTTPS_PORT) + ")<br>";
    html += "<b>Camera:</b> <span id='st_cam'>--</span> | <b>Leitor QR:</b> <span id='st_qr'>--</span><br>";
    html += "<b>Frames QR:</b> <span id='st_frames'>0</span> | <b>Detectados:</b> <span id='st_det'>0</span> | <b>Decode:</b> <span id='st_ms'>0</span> ms<br>";
    html += "<b>Total lidos:</b> <span id='st_lidos'>0</span> | <b>Ultimo HTTP:</b> <span id='st_http'>0</span><br>";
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
      "    document.getElementById('st_frames').textContent=d.frames_qr;"
      "    document.getElementById('st_det').textContent=d.detectados;"
      "    document.getElementById('st_ms').textContent=d.decode_ms;"
      "    document.getElementById('st_lidos').textContent=d.lidos;"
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
    SyncStats sst = syncDB.stats();
    JsonDocument doc;
    doc["id"] = DEVICE_ID;
    doc["camera"] = cameraOK;
    doc["qr_pronto"] = st.ready;
    doc["frames_qr"] = st.framesProcessed;
    doc["detectados"] = st.codesDetected;
    doc["lidos"] = st.codesDecoded;
    doc["decode_ms"] = st.lastDecodeMs;
    doc["ultimo_qr"] = st.lastCode;
    doc["ultimo_erro"] = st.lastError;
    doc["http_status"] = sst.lastHttpStatus;
    doc["fila_pendente"] = sst.pendingCount;
    doc["total_sincronizado"] = sst.totalSynced;
    doc["sync_erro"] = sst.lastError;
    NtpStatus nst = ntpTime.status();
    doc["ntp_habilitado"] = nst.enabled;
    doc["ntp_sincronizado"] = nst.timeSynced;
    doc["ntp_servidor"] = nst.ntpServer;
    doc["dns_servidor"] = nst.dnsServer;
    doc["dns_fallback_usado"] = nst.fallbackDnsApplied;
    doc["hora_iso"] = nst.isoTime;
    doc["server_sync_habilitado"] = (ENABLE_SERVER_SYNC != 0);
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
  delay(1500);
  Serial.println("\n[DEX0199] Iniciando Estacao Optica (ESP32-S3)...");

#if STATUS_LED_PIN >= 0
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, !STATUS_LED_ACTIVE);
#endif

  HttpTransportConfig tcfg;
  tcfg.host = SERVER_HOST;
  tcfg.httpPort = SERVER_PORT;
  tcfg.httpsPort = SERVER_HTTPS_PORT;
  tcfg.apiKey = API_KEY;
  tcfg.deviceId = DEVICE_ID;
  tcfg.timeoutMs = HTTP_TIMEOUT_MS;
  tcfg.httpsFirst = (ENABLE_HTTPS_FIRST != 0);
  tcfg.httpFallback = (ENABLE_HTTP_FALLBACK != 0);
  tcfg.allowInsecureTls = (HTTPS_ALLOW_INSECURE != 0);
  transport.begin(tcfg);

  // Inicializa o banco local persistente (LittleFS) com o transporte configurado
  syncDB.begin(enviarParaServidorCallback);

  camMutex = xSemaphoreCreateMutex();
  cameraOK = iniciarCamera();

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  ntpTime.begin(ENABLE_NTP != 0,
                DEFAULT_NTP_SERVER,
                NTP_TIMEZONE,
                ENABLE_FALLBACK_DNS != 0,
                DEFAULT_DNS_PRIMARY,
                DEFAULT_DNS_SECONDARY);

  Serial.print("[WiFi] Conectando");
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 15000)
  {
    delay(300);
    Serial.print(".");
  }
  Serial.println();

  configurarWebDiagnostico();

  if (WiFi.status() == WL_CONNECTED)
  {
    Serial.println("[WiFi] Conectado! IP S3: " + WiFi.localIP().toString());
    Serial.println("[WEB] Preview da camera em: http://" + WiFi.localIP().toString() + "/");
    enviarHeartbeat();
    piscarLed(1, 150);
  }
  else
  {
    Serial.println("[WiFi] Modo offline ativo; operacoes serao salvas na Flash.");
  }

  // Core 0: decodificacao de QR Codes
  if (cameraOK && qrReader.isReady())
  {
    xTaskCreatePinnedToCore(taskLeitorQR, "qr_task", 24576, nullptr, 1, nullptr, 0);
  }

  // Core 1: replicacao assincrona para o servidor externo
#if ENABLE_SERVER_SYNC
  xTaskCreatePinnedToCore(taskSincronizacao, "sync_task", 8192, nullptr, 1, nullptr, 1);
#else
  Serial.println("[SYNC] Replicacao para servidor externo desabilitada via #define.");
#endif
}

void loop()
{
  ntpTime.update();
  if (WiFi.status() == WL_CONNECTED)
  {
    web.handleClient();
  }

  if (millis() - ultimoHeartbeat >= HEARTBEAT_MS)
  {
    ultimoHeartbeat = millis();
    if (WiFi.status() == WL_CONNECTED)
    {
      enviarHeartbeat();
    }
    else
    {
      WiFi.reconnect();
    }
  }
  if (millis() - ultimoLogStatus >= 3000)
  {
    ultimoLogStatus = millis();
    QrReaderStats st = qrReader.stats();
    Serial.printf("[STATUS] WiFi=%s IP=%s CAM=%s QR=%s fila=%u frames=%lu det=%lu lidos=%lu decode=%lums ultimo='%s' err='%s'\n",
                  WiFi.status() == WL_CONNECTED ? "OK" : "OFF",
                  WiFi.localIP().toString().c_str(),
                  cameraOK ? "OK" : "ERRO",
                  st.ready ? "OK" : "ERRO",
                  syncDB.stats().pendingCount,
                  st.framesProcessed,
                  st.codesDetected,
                  st.codesDecoded,
                  st.lastDecodeMs,
                  st.lastCode.c_str(),
                  st.lastError.c_str());
  }

  delay(1);
}
