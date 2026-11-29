/*
 * DEX0199 - Firmware da Estacao Optica (ESP32-S3 com Camera)
 *
 * Responsavel por:
 *  - Capturar frames em escala de cinza (QVGA 320x240) via esp_camera;
 *  - Decodificar QR Codes localmente usando o modulo QrReader (qr_reader.h/cpp + quirc);
 *  - Enviar cada codigo lido para o servidor local Python/SQLite:
 *      POST http://<SERVER_HOST>:<SERVER_PORT>/api/camera/leitura
 *  - Enviar heartbeat periodico para o painel web (/api/dispositivos/heartbeat);
 *  - Disponibilizar pagina de diagnostico em http://<IP_DA_S3>/ com preview
 *    em tempo real (/capture) e status ao vivo (/api/status).
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <ArduinoJson.h>
#include "esp_camera.h"
#include "img_converters.h"

#include "config.h"
#include "camera_pins.h"
#include "qr_reader.h"

WebServer web(80);
static QrReader qrReader;

// Buffer intermediario em PSRAM/DRAM para copiar o frame e liberar a camera em <1ms
static uint8_t *qrFrameBuf = nullptr;
static const int CAM_WIDTH = 320;
static const int CAM_HEIGHT = 240;
static const size_t CAM_FRAME_BYTES = (size_t)CAM_WIDTH * (size_t)CAM_HEIGHT;

// Mutex para proteger acesso a camera entre a task de QR e o /capture HTTP
static SemaphoreHandle_t camMutex = nullptr;

// Estado compartilhado
static bool cameraOK = false;
static unsigned long ultimoEnvioStatus = 0;
static unsigned long ultimoHeartbeat = 0;
static unsigned long ultimoLogStatus = 0;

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
bool enviarLeituraServidor(const String &codigo)
{
  if (WiFi.status() != WL_CONNECTED)
  {
    Serial.println("[HTTP] Wi-Fi desconectado, leitura nao enviada.");
    return false;
  }

  HTTPClient http;
  String url = String("http://") + SERVER_HOST + ":" + String(SERVER_PORT) + "/api/camera/leitura";
  http.setTimeout(HTTP_TIMEOUT_MS);
  if (!http.begin(url))
    return false;

  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Api-Key", API_KEY);
  http.addHeader("X-Dispositivo", DEVICE_ID);

  JsonDocument payload;
  payload["dispositivo"] = DEVICE_ID;
  payload["codigo"] = codigo;
  payload["origem"] = "qr";
  String body;
  serializeJson(payload, body);

  int httpCode = http.POST(body);
  String resp = (httpCode > 0) ? http.getString() : "";
  http.end();

  ultimoEnvioStatus = (httpCode > 0) ? (unsigned long)httpCode : 0;
  if (httpCode == 200)
  {
    Serial.println("[SRV] Leitura aceita: " + codigo);
    return true;
  }
  Serial.printf("[SRV] Falha HTTP %d: %s\n", httpCode, resp.c_str());
  return false;
}

void enviarHeartbeat()
{
  if (WiFi.status() != WL_CONNECTED)
    return;

  HTTPClient http;
  String url = String("http://") + SERVER_HOST + ":" + String(SERVER_PORT) + "/api/dispositivos/heartbeat";
  http.setTimeout(HTTP_TIMEOUT_MS);
  if (!http.begin(url))
    return;

  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Api-Key", API_KEY);
  http.addHeader("X-Dispositivo", DEVICE_ID);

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

  http.POST(body);
  http.end();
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
    Serial.printf("[QR] Lido (%lu ms, v%d): %s\n", res.decodeMs, res.version, res.payload.c_str());
    if (enviarLeituraServidor(res.payload))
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
    html += "<b>Servidor:</b> http://" + String(SERVER_HOST) + ":" + String(SERVER_PORT) + "<br>";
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
  delay(1500);
  Serial.println("\n[DEX0199] Iniciando Estacao Optica (ESP32-S3)...");

#if STATUS_LED_PIN >= 0
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, !STATUS_LED_ACTIVE);
#endif

  camMutex = xSemaphoreCreateMutex();
  cameraOK = iniciarCamera();

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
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
    Serial.println("[WiFi] Nao conectou no boot; tentara reconectar.");
  }

  // Task dedicada no core 0 com 24KB de stack para decodificacao QR (libera o core 1 para o servidor web)
  if (cameraOK && qrReader.isReady())
  {
    xTaskCreatePinnedToCore(taskLeitorQR, "qr_task", 24576, nullptr, 1, nullptr, 0);
  }
}

void loop()
{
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
    Serial.printf("[STATUS] WiFi=%s IP=%s CAM=%s QR=%s frames=%lu det=%lu lidos=%lu decode=%lums ultimo='%s' err='%s'\n",
                  WiFi.status() == WL_CONNECTED ? "OK" : "OFF",
                  WiFi.localIP().toString().c_str(),
                  cameraOK ? "OK" : "ERRO",
                  st.ready ? "OK" : "ERRO",
                  st.framesProcessed,
                  st.codesDetected,
                  st.codesDecoded,
                  st.lastDecodeMs,
                  st.lastCode.c_str(),
                  st.lastError.c_str());
  }

  delay(1);
}
