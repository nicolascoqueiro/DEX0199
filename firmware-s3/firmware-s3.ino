/*
 * DEX0199 - Firmware da Estacao Optica v3.0 (ESP32-S3-CAM)
 * Arquitetura Enxuta: Link Serial 1-Fio (UART TX -> CYD P3 GPIO 35)
 *
 * Operacao normal (18 escolas do DF — binario unico universal):
 *  - Wi-Fi 100% DESLIGADO (WiFi.mode(WIFI_OFF)): zero stream na rede escolar,
 *    zero crosstalk entre totens, menor aquecimento e zero configuracao na S3.
 *  - Captura GRAYSCALE em VGA (640x480) quando ha PSRAM ou QVGA (320x240)
 *    fallback, decodificando QR Codes localmente com quirc (FPU float32).
 *  - Idle throttle por detector de movimento SAD (16x12): ~4 FPS parado
 *    (250 ms) e ~15 FPS instantaneo ao aproximar mao/etiqueta (30 ms).
 *  - Transmite frames ASCII com checksum XOR-8 via Serial1 (115200 8N1):
 *      $QR,<seq>,<codigo>*<HH>\n
 *      $HB,<cam_ok>,<frames>,<temp_c>*<HH>\n  (a cada 5 s)
 *
 * Modo Calibracao de Foco (manutencao):
 *  - Segure o botao BOOT (GPIO 0) por 3 segundos para abrir SoftAP isolado
 *    "DEX-CAM-CAL" (senha "dexcal0199", http://192.168.4.1/) com preview
 *    /capture. Encerra automaticamente apos 5 min ou no 2o toque em BOOT,
 *    voltando para WiFi.mode(WIFI_OFF).
 */

#include <WiFi.h>
#include <WebServer.h>
#include <esp_idf_version.h>
#include <esp_task_wdt.h>
#include <ArduinoJson.h>
#include "esp_camera.h"
#include "img_converters.h"

#include "config.h"
#include "camera_pins.h"
#include "qr_reader.h"
#include "dex_link.h"

static WebServer web(80);
static QrReader qrReader;

// Mutexes de concorrencia
static SemaphoreHandle_t camMutex = nullptr;
static SemaphoreHandle_t uartMutex = nullptr;

// Estado da camera e telemetria
static volatile bool cameraOK = false;
static int camWidth = 320;
static int camHeight = 240;
static uint32_t qrSeq = 0;
static volatile unsigned long qrEnviados = 0;
static unsigned long ultimoHeartbeatMs = 0;
static unsigned long ultimoLogStatusMs = 0;

// Estado do LED de status (controlado sem bloqueio no loop)
static volatile unsigned long ledOkAteMs = 0;
static bool ledEstadoAtual = false;
static unsigned long ultimoPiscaCalMs = 0;

// Estado do Modo Calibracao SoftAP (BOOT GPIO 0)
static bool webRotasConfiguradas = false;
static volatile bool calibracaoAtiva = false;
static volatile bool solicitarEncerrarCal = false;
static unsigned long calibracaoInicioMs = 0;
static bool btnPressionado = false;
static unsigned long btnPressionadoEmMs = 0;
static bool btnAguardandoSoltarPosAcao = false;

// =====================================================================
// WATCHDOG (COMPATIVEL COM ARDUINO-ESP32 v2.x E v3.x)
// =====================================================================
static void inicializarWatchdog() {
#if ESP_IDF_VERSION_MAJOR >= 5
  esp_task_wdt_config_t cfg = {};
  cfg.timeout_ms = 15000;
  cfg.idle_core_mask = 0;
  cfg.trigger_panic = true;
  if (esp_task_wdt_reconfigure(&cfg) == ESP_ERR_INVALID_STATE) {
    esp_task_wdt_init(&cfg);
  }
#else
  esp_task_wdt_init(15, true);
#endif
}

// =====================================================================
// LED DE STATUS POR MODELO DE PLACA (NAO-BLOQUEANTE)
// =====================================================================
static void setStatusLed(bool on, uint8_t r = 0, uint8_t g = 40, uint8_t b = 0) {
#if STATUS_LED_PIN >= 0
  #if STATUS_LED_IS_NEOPIXEL == 1
    neopixelWrite(STATUS_LED_PIN, on ? r : 0, on ? g : 0, on ? b : 0);
  #else
    (void)r;
    (void)g;
    (void)b;
    digitalWrite(STATUS_LED_PIN, on ? STATUS_LED_ACTIVE : !STATUS_LED_ACTIVE);
  #endif
#else
  (void)on;
  (void)r;
  (void)g;
  (void)b;
#endif
}

static void atualizarStatusLed() {
  unsigned long agora = millis();

  if (calibracaoAtiva) {
    // Piscada rapida em azul durante Modo Calibracao SoftAP
    if (agora - ultimoPiscaCalMs >= 150UL) {
      ultimoPiscaCalMs = agora;
      ledEstadoAtual = !ledEstadoAtual;
      setStatusLed(ledEstadoAtual, 0, 12, 48);
    }
    return;
  }

  unsigned long ate = ledOkAteMs;
  if (ate != 0 && (long)(ate - agora) > 0) {
    if (!ledEstadoAtual) {
      ledEstadoAtual = true;
      setStatusLed(true, 0, 50, 0);
    }
    return;
  }

  if (!cameraOK) {
    // Piscada lenta em vermelho se a camera estiver em falha
    if (agora - ultimoPiscaCalMs >= 800UL) {
      ultimoPiscaCalMs = agora;
      ledEstadoAtual = !ledEstadoAtual;
      setStatusLed(ledEstadoAtual, 48, 0, 0);
    }
    return;
  }

  if (ledEstadoAtual) {
    ledEstadoAtual = false;
    setStatusLed(false, 0, 0, 0);
  }
}

// =====================================================================
// TRANSMISSAO SERIAL 1-FIO (S3 -> CYD)
// =====================================================================
static bool enviarLinhaLink(const char *linha, size_t len) {
  if (!linha || len == 0) return false;
  if (uartMutex && xSemaphoreTake(uartMutex, pdMS_TO_TICKS(50)) == pdTRUE) {
    Serial1.write(reinterpret_cast<const uint8_t *>(linha), len);
    xSemaphoreGive(uartMutex);
    return true;
  }
  return false;
}

static bool enviarQrSerial(const char *codigo) {
  char frame[DEX_LINK_MAX_LINE];
  uint32_t seq = ++qrSeq;
  size_t len = dexLinkFormatarQR(frame, sizeof(frame), seq, codigo);
  if (len == 0) return false;

  if (enviarLinhaLink(frame, len)) {
    qrEnviados++;
    return true;
  }
  return false;
}

static void enviarHeartbeatSerial() {
  QrReaderStats st = qrReader.stats();
  float tempC = temperatureRead();
  char frame[DEX_LINK_MAX_LINE];
  size_t len = dexLinkFormatarHB(frame, sizeof(frame), cameraOK && st.ready,
                                 (uint32_t)st.framesProcessed, tempC);
  if (len > 0) {
    enviarLinhaLink(frame, len);
  }
}

// =====================================================================
// CAMERA (VGA COM PSRAM / QVGA FALLBACK + AUTO-RECOVERY)
// =====================================================================
static bool iniciarCamera() {
  const bool temPsram = psramFound();
  camWidth = temPsram ? 640 : 320;
  camHeight = temPsram ? 480 : 240;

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
  cfg.frame_size = temPsram ? FRAMESIZE_VGA : FRAMESIZE_QVGA;
  cfg.jpeg_quality = 12;
  cfg.fb_count = temPsram ? 2 : 1;
  cfg.grab_mode = temPsram ? CAMERA_GRAB_LATEST : CAMERA_GRAB_WHEN_EMPTY;
  cfg.fb_location = temPsram ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;

  Serial.printf("[CAM] PSRAM: %s (livre: %u B | heap: %u B) -> %dx%d GRAYSCALE\n",
                temPsram ? "OK" : "AUSENTE",
                (unsigned)ESP.getFreePsram(), (unsigned)ESP.getFreeHeap(),
                camWidth, camHeight);

  if (!qrReader.begin(camWidth, camHeight, QR_COOLDOWN_MS)) {
    Serial.println("[QR] Falha ao alocar quirc (verifique Tools -> PSRAM: OPI PSRAM).");
    return false;
  }

  esp_err_t err = esp_camera_init(&cfg);
  if (err != ESP_OK) {
    Serial.printf("[CAM] Erro esp_camera_init: 0x%x\n", (unsigned)err);
    qrReader.end();
    return false;
  }

  sensor_t *s = esp_camera_sensor_get();
  if (s != nullptr) {
    s->set_vflip(s, CAM_VFLIP);
    s->set_hmirror(s, CAM_HMIRROR);
    s->set_contrast(s, 1);
    s->set_brightness(s, 0);
    s->set_gain_ctrl(s, 1);
    s->set_exposure_ctrl(s, 1);
    s->set_ae_level(s, -1);   // Evita estouro branco nas etiquetas sob LED difusor
    s->set_whitebal(s, 0);    // Desabilitado em GRAYSCALE
    s->set_awb_gain(s, 0);
    if (s->id.PID == OV5640_PID) {
      s->set_sharpness(s, 1);
    }
  }

  Serial.printf("[CAM] Pronta (%dx%d GRAYSCALE)!\n", camWidth, camHeight);
  return true;
}

static void tentarRecuperarCamera() {
  Serial.println("[CAM] 15 falhas consecutivas de captura — executando auto-recovery...");
  if (xSemaphoreTake(camMutex, pdMS_TO_TICKS(500)) == pdTRUE) {
    cameraOK = false;
    esp_camera_deinit();
    xSemaphoreGive(camMutex);
  }
  vTaskDelay(pdMS_TO_TICKS(250));
  esp_task_wdt_reset();

  if (xSemaphoreTake(camMutex, pdMS_TO_TICKS(500)) == pdTRUE) {
    cameraOK = iniciarCamera();
    xSemaphoreGive(camMutex);
  }
}

// =====================================================================
// TASK DEDICADA DE LEITURA QR (CORE 1 + WDT + IDLE THROTTLE)
// =====================================================================
static void taskLeitorQR(void *pvParameters) {
  (void)pvParameters;
  esp_task_wdt_add(NULL);

  int falhasConsecutivas = 0;

  for (;;) {
    esp_task_wdt_reset();

    if (!cameraOK || !qrReader.isReady()) {
      vTaskDelay(pdMS_TO_TICKS(500));
      falhasConsecutivas++;
      if (falhasConsecutivas >= 10) {
        falhasConsecutivas = 0;
        tentarRecuperarCamera();
      }
      continue;
    }

    bool frameCarregado = false;
    bool motionDetected = false;

    if (xSemaphoreTake(camMutex, pdMS_TO_TICKS(150)) == pdTRUE) {
      camera_fb_t *fb = esp_camera_fb_get();
      if (fb != nullptr) {
        falhasConsecutivas = 0;
        frameCarregado = qrReader.loadFrame(fb->buf, fb->len, (int)fb->width, (int)fb->height, motionDetected);
        esp_camera_fb_return(fb);
      } else {
        falhasConsecutivas++;
      }
      xSemaphoreGive(camMutex);
    }

    if (falhasConsecutivas >= 15) {
      falhasConsecutivas = 0;
      tentarRecuperarCamera();
      continue;
    }

    if (frameCarregado) {
      QrReadResult res = qrReader.decodeLoadedFrame(motionDetected);
      if (res.valid && res.isNew) {
        if (enviarQrSerial(res.payload.c_str())) {
          ledOkAteMs = millis() + 200UL;
          Serial.printf("[QR] OK (%lu ms, v%d) -> UART: %s\n",
                        res.decodeMs, res.version, res.payload.c_str());
        }
      } else if (res.found && !res.valid && res.error.length() > 0) {
        Serial.printf("[QR] Detectado sem decode (%lu ms): %s\n",
                      res.decodeMs, res.error.c_str());
      }
    }

    // Idle throttle: economiza calor/energia parado (~4 FPS) e acelera com movimento (~15 FPS)
    uint32_t pausaMs = calibracaoAtiva ? 80U : (motionDetected ? 30U : 250U);
    vTaskDelay(pdMS_TO_TICKS(pausaMs));
  }
}

// =====================================================================
// MODO CALIBRACAO DE FOCO (SOFTAP ISOLADO — TIMEOUT 5 MIN)
// =====================================================================
static void configurarRotasCalibracao() {
  if (webRotasConfiguradas) return;
  webRotasConfiguradas = true;

  web.on("/", HTTP_GET, []() {
    String html = F(
      "<!doctype html><html><head><meta charset='utf-8'>"
      "<meta name='viewport' content='width=device-width,initial-scale=1'>"
      "<title>DEX0199 Calibracao Foco S3</title>"
      "<style>"
      "body{font-family:sans-serif;background:#0f172a;color:#f1f5f9;padding:14px;margin:0;}"
      "h2{margin:0 0 10px 0;font-size:1.15em;color:#38bdf8;}"
      ".wrap{position:relative;display:inline-block;max-width:100%;}"
      "img{border:2px solid #38bdf8;border-radius:8px;max-width:100%;height:auto;display:block;}"
      ".mira{position:absolute;left:25%;top:20%;width:50%;height:60%;border:2px dashed #4ade80;pointer-events:none;box-sizing:border-box;}"
      ".box{background:#1e293b;padding:10px 12px;border-radius:8px;margin:10px 0;max-width:520px;line-height:1.55;font-size:0.92em;}"
      ".qr{color:#4ade80;font-weight:bold;font-size:1.1em;}"
      "button{background:#2563eb;color:#fff;border:none;padding:10px 14px;border-radius:6px;cursor:pointer;margin:4px 6px 4px 0;font-size:0.95em;}"
      ".btn-stop{background:#dc2626;}"
      "</style></head><body>"
      "<h2>DEX0199 - Calibracao de Foco (S3 v" FW_VERSION ")</h2>"
      "<div class='box'>"
      "<b>Camera:</b> <span id='st_cam'>--</span> (<span id='st_res'>--</span>) | "
      "<b>Temp:</b> <span id='st_temp'>--</span> C<br>"
      "<b>Frames:</b> <span id='st_fr'>0</span> | <b>Decode:</b> <span id='st_ms'>0</span> ms | "
      "<b>Lidos:</b> <span id='st_ok'>0</span><br>"
      "<b>Ultimo QR:</b> <code id='st_code' class='qr'>(nenhum)</code><br>"
      "<b>Tempo restante SoftAP:</b> <span id='st_rem'>--</span> s"
      "</div>"
      "<div class='wrap'><img id='cam' src='/capture'><div class='mira'></div></div>"
      "<p>"
      "<button onclick='toggleStream()' id='btnStream'>Pausar</button>"
      "<button onclick='resetQr()'>Re-ler mesmo QR</button>"
      "<button class='btn-stop' onclick='encerrarCal()'>Concluir e Desligar Wi-Fi</button>"
      "</p>"
      "<script>"
      "let run=true;const img=document.getElementById('cam');"
      "function nxt(){if(run)img.src='/capture?t='+Date.now();}"
      "img.onload=()=>setTimeout(nxt,250);"
      "img.onerror=()=>setTimeout(nxt,1000);"
      "function toggleStream(){run=!run;document.getElementById('btnStream').textContent=run?'Pausar':'Retomar';if(run)nxt();}"
      "function resetQr(){fetch('/api/qr/reset',{method:'POST'}).then(upd);}"
      "function encerrarCal(){run=false;fetch('/api/cal/encerrar',{method:'POST'}).then(()=>{document.body.innerHTML='<h2>Calibracao encerrada. Wi-Fi da S3 desligado!</h2>';});}"
      "function upd(){fetch('/api/status').then(r=>r.json()).then(d=>{"
      "document.getElementById('st_cam').textContent=d.camera?'OK':'ERRO';"
      "document.getElementById('st_res').textContent=d.width+'x'+d.height;"
      "document.getElementById('st_temp').textContent=d.temp_c;"
      "document.getElementById('st_fr').textContent=d.frames_qr;"
      "document.getElementById('st_ms').textContent=d.decode_ms;"
      "document.getElementById('st_ok').textContent=d.lidos;"
      "document.getElementById('st_code').textContent=d.ultimo_qr||'(nenhum)';"
      "document.getElementById('st_rem').textContent=d.cal_restante_s;"
      "}).catch(()=>{});}"
      "upd();setInterval(upd,900);"
      "</script></body></html>"
    );
    web.send(200, "text/html", html);
  });

  web.on("/capture", HTTP_GET, []() {
    if (!cameraOK) {
      web.send(503, "text/plain", "Camera indisponivel");
      return;
    }
    if (xSemaphoreTake(camMutex, pdMS_TO_TICKS(350)) != pdTRUE) {
      web.send(503, "text/plain", "Camera ocupada");
      return;
    }
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
      xSemaphoreGive(camMutex);
      web.send(500, "text/plain", "Falha ao capturar frame");
      return;
    }
    uint8_t *jpgBuf = nullptr;
    size_t jpgLen = 0;
    bool ok = frame2jpg(fb, 65, &jpgBuf, &jpgLen);
    esp_camera_fb_return(fb);
    xSemaphoreGive(camMutex);

    if (!ok || jpgBuf == nullptr || jpgLen == 0) {
      if (jpgBuf != nullptr) {
        free(jpgBuf);
      }
      web.send(500, "text/plain", "Falha ao converter JPEG");
      return;
    }

    web.sendHeader("Cache-Control", "no-store, no-cache, must-revalidate");
    web.send_P(200, "image/jpeg", reinterpret_cast<const char *>(jpgBuf), jpgLen);
    free(jpgBuf);
  });

  web.on("/api/status", HTTP_GET, []() {
    QrReaderStats st = qrReader.stats();
    unsigned long decorrido = millis() - calibracaoInicioMs;
    unsigned long restanteS = (decorrido < CAL_TIMEOUT_MS) ? ((CAL_TIMEOUT_MS - decorrido) / 1000UL) : 0UL;

    JsonDocument doc;
    doc["firmware"] = FW_VERSION;
    doc["camera"] = cameraOK;
    doc["qr_pronto"] = st.ready;
    doc["width"] = st.width;
    doc["height"] = st.height;
    doc["frames_qr"] = st.framesProcessed;
    doc["detectados"] = st.codesDetected;
    doc["lidos"] = st.codesDecoded;
    doc["uart_tx"] = qrEnviados;
    doc["decode_ms"] = st.lastDecodeMs;
    doc["motion"] = st.motionActive;
    doc["ultimo_qr"] = st.lastCode;
    doc["ultimo_erro"] = st.lastError;
    doc["temp_c"] = (int)(temperatureRead() * 10.0f) / 10.0f;
    doc["cal_restante_s"] = restanteS;

    String out;
    serializeJson(doc, out);
    web.send(200, "application/json", out);
  });

  web.on("/api/qr/reset", HTTP_POST, []() {
    qrReader.resetCooldown();
    web.send(200, "application/json", "{\"ok\":true}");
  });

  web.on("/api/cal/encerrar", HTTP_POST, []() {
    web.send(200, "application/json", "{\"ok\":true}");
    solicitarEncerrarCal = true;
  });
}

static void iniciarModoCalibracao() {
  if (calibracaoAtiva) return;

  Serial.println("[CAL] Iniciando Modo Calibracao de Foco (SoftAP 5 min)...");
  WiFi.mode(WIFI_AP);
  WiFi.softAP(CAL_AP_SSID, CAL_AP_PASS);
  configurarRotasCalibracao();
  web.begin();

  calibracaoAtiva = true;
  solicitarEncerrarCal = false;
  calibracaoInicioMs = millis();
  ultimoPiscaCalMs = 0;
  Serial.printf("[CAL] Conecte em SSID '%s' (senha '%s') -> http://%s/\n",
                CAL_AP_SSID, CAL_AP_PASS, WiFi.softAPIP().toString().c_str());
}

static void encerrarModoCalibracao() {
  if (!calibracaoAtiva) return;

  Serial.println("[CAL] Encerrando Modo Calibracao -> desligando 100% o Wi-Fi.");
  calibracaoAtiva = false;
  solicitarEncerrarCal = false;
  web.stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_OFF);
  ledEstadoAtual = false;
  setStatusLed(false, 0, 0, 0);
}

static void verificarBotaoCalibracao() {
  bool pressionadoAgora = (digitalRead(S3_BTN_CAL_PIN) == LOW);
  unsigned long agora = millis();

  if (pressionadoAgora) {
    if (!btnPressionado) {
      btnPressionado = true;
      btnPressionadoEmMs = agora;
    } else if (!btnAguardandoSoltarPosAcao) {
      if (!calibracaoAtiva && (agora - btnPressionadoEmMs >= CAL_BTN_HOLD_MS)) {
        btnAguardandoSoltarPosAcao = true;
        iniciarModoCalibracao();
      } else if (calibracaoAtiva && (agora - btnPressionadoEmMs >= 150UL)) {
        // 2o toque no BOOT encerra calibracao imediatamente
        btnAguardandoSoltarPosAcao = true;
        encerrarModoCalibracao();
      }
    }
  } else {
    btnPressionado = false;
    btnAguardandoSoltarPosAcao = false;
  }
}

// =====================================================================
// SETUP & LOOP
// =====================================================================
void setup() {
  Serial.begin(115200);
  delay(400);
  Serial.printf("\n[DEX0199] Estacao Optica S3 v%s (Link Serial 1-Fio)\n", FW_VERSION);

  // Garante Wi-Fi 100% DESLIGADO em operacao normal
  WiFi.persistent(false);
  WiFi.mode(WIFI_OFF);

  pinMode(S3_BTN_CAL_PIN, INPUT_PULLUP);

#if STATUS_LED_PIN >= 0 && STATUS_LED_IS_NEOPIXEL == 0
  pinMode(STATUS_LED_PIN, OUTPUT);
#endif
  setStatusLed(false, 0, 0, 0);

#if USE_LED_ILLUM == 1 && S3_LED_ILLUM_PIN >= 0
  pinMode(S3_LED_ILLUM_PIN, OUTPUT);
  digitalWrite(S3_LED_ILLUM_PIN, HIGH);
  Serial.printf("[LED] Iluminacao difusa ativa no GPIO %d.\n", S3_LED_ILLUM_PIN);
#endif

  // UART TX-only para a CYD (CYD P3 GPIO 35 RX)
  Serial1.begin(S3_LINK_BAUD, SERIAL_8N1, -1, S3_UART_TX_PIN);
  Serial.printf("[LINK] UART TX no GPIO %d @ %lu bps -> CYD P3 GPIO 35.\n",
                S3_UART_TX_PIN, (unsigned long)S3_LINK_BAUD);

  camMutex = xSemaphoreCreateMutex();
  uartMutex = xSemaphoreCreateMutex();

  inicializarWatchdog();
  esp_task_wdt_add(NULL);

  cameraOK = iniciarCamera();
  enviarHeartbeatSerial();

  // Task dedicada no Core 0 com 24 KB de stack para quirc (Core 1 livre para loop/status)
  xTaskCreatePinnedToCore(taskLeitorQR, "qr_task", 24576, nullptr, 1, nullptr, 0);

  Serial.println("[S3] Pronta! Segure BOOT (GPIO 0) por 3 s para calibrar foco via SoftAP.");
}

void loop() {
  esp_task_wdt_reset();

  verificarBotaoCalibracao();
  atualizarStatusLed();

  unsigned long agora = millis();

  if (calibracaoAtiva) {
    web.handleClient();
    if (solicitarEncerrarCal || (agora - calibracaoInicioMs >= CAL_TIMEOUT_MS)) {
      encerrarModoCalibracao();
    }
  }

  if (agora - ultimoHeartbeatMs >= S3_HEARTBEAT_MS) {
    ultimoHeartbeatMs = agora;
    enviarHeartbeatSerial();
  }

  if (agora - ultimoLogStatusMs >= 5000UL) {
    ultimoLogStatusMs = agora;
    QrReaderStats st = qrReader.stats();
    Serial.printf("[STATUS] CAM=%s(%dx%d) QR=%s frames=%lu lidos=%lu tx=%lu decode=%lums mov=%d temp=%.1fC CAL=%s\n",
                  cameraOK ? "OK" : "ERRO", st.width, st.height,
                  st.ready ? "OK" : "ERRO",
                  st.framesProcessed, st.codesDecoded, qrEnviados,
                  st.lastDecodeMs, st.motionActive ? 1 : 0,
                  (double)temperatureRead(),
                  calibracaoAtiva ? "ON" : "OFF");
  }

  delay(calibracaoAtiva ? 2 : 10);
}
