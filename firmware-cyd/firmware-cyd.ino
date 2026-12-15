/*
 * DEX0199 - Firmware do Terminal Kiosk v3.0 (ESP32-2432S028R / CYD)
 * Arquitetura Offline-First + Link Serial 1-Fio S3 + Provisionamento NVS/Portal
 *
 * Destaques v3.0 (binario unico universal, provisionavel sem recompilacao):
 *  - Provisionamento zero-recompilacao: NVS Preferences("dex0199") + Portal Cativo
 *    Wi-Fi ("DEX0199-SETUP") + Calibracao interativa de Touch 4 pontos na tela.
 *  - Link serial 1-fio da ESP32-S3-CAM em Serial2 (CYD P3 GPIO 35 RX, 115200 8N1)
 *    com protocolo ASCII + checksum XOR-8 (dex_link.h): zero ESP-NOW, zero crosstalk.
 *  - Uso completo dos recursos nativos da CYD:
 *      * Audio SC8002B (GPIO 26) — bipes de confirmacao/erro/alerta;
 *      * LED RGB onboard (GPIO 4/16/17, ativo-LOW) — status visual instantaneo;
 *      * Backlight PWM (GPIO 21, 5 kHz) — dimmer automatico apos 60 s ocioso;
 *      * Botao BOOT (GPIO 0) — segurar 3 s abre tela de manutencao.
 *  - Touch XPT2046 blindado (sem IRQ no GPIO 36, mediana de 3 amostras,
 *    filtro Z 450..3800 e release-debounce >= 80 ms).
 *  - Barramento I2C CN1 com recovery de 9 pulsos SCL + timeout 50 ms + polling
 *    NFC a 150 ms + auto-recovery + validacao estrita do RTC DS3231.
 *  - Devolucao Expressa na tela inicial, troca rapida de usuario, feedback opcional,
 *    ETag/304 + streaming snapshot -> /catalogo.tmp, Wi-Fi nao-bloqueante e WDT.
 */

#include <Wire.h>
#include <SPI.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <Preferences.h>
#include <esp_idf_version.h>
#include <esp_task_wdt.h>
#include <esp_system.h>
#include <esp_timer.h>
#include <TFT_eSPI.h>
#include <XPT2046_Touchscreen.h>
#include <Adafruit_PN532.h>
#include <RTClib.h>
#include <ArduinoJson.h>

#include "config.h"
#include "dex_link.h"
#include "local_store.h"

// ===== INSTANCIAS DE HARDWARE =====
TFT_eSPI tft = TFT_eSPI();
SPIClass touchSPI = SPIClass(VSPI);
XPT2046_Touchscreen ts(XPT2046_CS); // SEM IRQ no GPIO 36 (Errata §3.11 / ELE-09)

TwoWire I2CExt = TwoWire(1);
Adafruit_PN532 nfc(-1, -1, &I2CExt);
RTC_DS3231 rtc;
LocalStore store;

// Portal Cativo de provisionamento (ativo apenas na TELA_PORTAL)
WebServer portalWeb(80);
DNSServer portalDns;

// ===== CONFIGURACAO PERSISTENTE (NVS Preferences) =====
struct DeviceConfig {
  String wifiSsid;
  String wifiPass;
  String wifiSsid2;
  String wifiPass2;
  String serverUrl;
  String apiKey;
  String deviceId;
  int escolaId;
  int touchMinX;
  int touchMaxX;
  int touchMinY;
  int touchMaxY;
  bool touchCalibrado;
};

DeviceConfig cfg;

// ===== PALETA ALTO-CONTRASTE AMIGAVEL A DALTONISMO (Okabe-Ito / POL-08) =====
#define COR_FUNDO    0x0883  // Azul-noite profundo
#define COR_CARD     0x1926  // Ardosia escuro
#define COR_AZUL     0x0396  // Azul Okabe-Ito (#0072B2)
#define COR_AZUL_ESC 0x09EC  // Azul marinho botao
#define COR_BRANCO   0xFFFF  // Branco puro
#define COR_VERDE    0x04EE  // Verde-teal (#009E73)
#define COR_VERDE_OK 0x4737  // Verde-ciano claro alto contraste
#define COR_VERMELHO 0xD1C5  // Vermilion (#D53829)
#define COR_ERRO_TXT 0xFBD5  // Coral claro legivel em fundo escuro
#define COR_AMARELO  0xF728  // Amarelo vivo (#F0E442)
#define COR_LARANJA  0xE4E0  // Laranja-ambar (#E69F00)
#define COR_ROXO     0x7A52  // Roxo contraste
#define COR_CINZA    0xB5F8  // Cinza claro legivel
#define COR_CINZA_E  0x3229  // Cinza escuro inativo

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
  TELA_CONFERENCIA,
  TELA_CONFIG,
  TELA_PORTAL,
  TELA_CAL_TOUCH
};

Tela telaAtual = TELA_LOGIN;

// ===== ESTADO DE HARDWARE, LINK S3 E CONEXAO =====
bool nfcOK = false;
bool rtcOK = false;
volatile bool servidorOK = false;

// Link Serial 1-Fio S3 -> CYD (Serial2 RX GPIO 35)
static char s3LineBuf[DEX_LINK_MAX_LINE];
static size_t s3LineLen = 0;
bool s3CamOk = false;
uint32_t s3Frames = 0;
float s3TempC = 0.0f;
unsigned long s3UltimoHbMs = 0;
uint32_t s3UltimaSeq = 0;
unsigned long s3UltimoQrMs = 0;
bool s3LinkEraAtivo = false;

// Wi-Fi nao-bloqueante (FW-09)
volatile bool wifiRecemConectou = false;
bool wifiUsandoSecundaria = false;
unsigned long ultimoRetryWifi = 0;

// Temporizadores
unsigned long ultimoSync = 0;
unsigned long ultimoSnapshot = 0;
unsigned long ultimoHeartbeat = 0;
unsigned long ultimoPollQR = 0;
unsigned long ultimaPollNFC = 0;
unsigned long ultimaTentativaI2C = 0;
unsigned long ultimoRelogioLogin = 0;

// Cooldown apenas para a MESMA tag NFC
String ultimaTagNfc = "";
unsigned long ultimaTagNfcMs = 0;

// Deduplicacao QR
String ultimoQrProcessado = "";
unsigned long ultimoQrEm = 0;

// Touch release-debounce (FW-12)
bool touchAguardandoSoltar = false;
unsigned long touchSoltoDesdeMs = 0;

// Backlight PWM e LED RGB onboard
unsigned long ultimaInteracaoMs = 0;
bool backlightAtenuado = false;
unsigned long ledRgbRestaurarEmMs = 0;

// Botao fisico BOOT (GPIO 0)
bool bootBtnPressionado = false;
unsigned long bootBtnInicioMs = 0;
bool bootBtnDisparado = false;

// Portal Cativo & Calibracao de Touch
bool portalAtivo = false;
bool portalRotasConfiguradas = false;
bool portalSalvarSolicitado = false;
unsigned long portalInicioMs = 0;

int calStep = 0;
int calRawX[4] = {0, 0, 0, 0};
int calRawY[4] = {0, 0, 0, 0};
unsigned long calInicioMs = 0;

// ===== SESSAO DO USUARIO =====
int usuarioId = 0;
String usuarioTag = "";
String usuarioNome = "";
String usuarioTipo = "";
String usuarioPerfil = "";
bool podeGerenciarAula = false;
bool usuarioTemAtraso = false;
bool aulaAberta = false;
int aulaIdAtual = 0;
String aulaNome = "";
int aulaItensAbertos = 0;
bool monitorAutorizado = true;
String monitorAutorizador = "";
unsigned long inicioAtividade = 0;
unsigned long sessaoTtlMs = 300000UL;
int proximoIdAulaLocal = -1;

// ===== ESTADO DAS TELAS =====
String msgStatus = "";
bool msgErro = false;
bool msgAlerta = false;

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

String tipoOcorrencia = "";

// Conferencia local (persistida em /conferencia.json)
bool confAberta = false;
int confTotal = 0;
int confLidos = 0;
int confEmp = 0;
String confLidosLista = "|";

// ===== PROTOTIPOS =====
void desenharTelaLogin();
void desenharRodapeLogin();
void desenharTelaMenu();
void desenharTelaEmprestimo();
void desenharTelaQuantidade();
void desenharTelaAula();
void desenharTelaAutorizar();
void desenharTelaDecisaoAula();
void desenharTelaFeedback();
void desenharTelaInventario();
void desenharTelaCadTipo();
void desenharTelaCadLer();
void desenharTelaOcorrencia();
void desenharTelaConferencia();
void desenharTelaConfig();
void desenharTelaPortal();
void desenharTelaCalTouch();
void iniciarPortalCativo();
void encerrarPortalCativo(bool reconectarWifi);
void iniciarCalibracaoTouch();

// =====================================================================
// WATCHDOG (COMPATIVEL COM ARDUINO-ESP32 v2.x E v3.x - FW-16)
// =====================================================================
static void inicializarWatchdog() {
#if ESP_IDF_VERSION_MAJOR >= 5
  esp_task_wdt_config_t wcfg = {};
  wcfg.timeout_ms = 20000;
  wcfg.idle_core_mask = 0;
  wcfg.trigger_panic = true;
  if (esp_task_wdt_reconfigure(&wcfg) == ESP_ERR_INVALID_STATE) {
    esp_task_wdt_init(&wcfg);
  }
#else
  esp_task_wdt_init(20, true);
#endif
  esp_task_wdt_add(NULL);
}

// =====================================================================
// HARDWARE NATIVO CYD: BACKLIGHT PWM, AUDIO SC8002B, LED RGB
// =====================================================================
static void configurarBacklightPwm() {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcAttach(TFT_BL_PIN, 5000, 8);
  ledcWrite(TFT_BL_PIN, 255);
#else
  ledcSetup(0, 5000, 8);
  ledcAttachPin(TFT_BL_PIN, 0);
  ledcWrite(0, 255);
#endif
  backlightAtenuado = false;
  ultimaInteracaoMs = millis();
}

static void definirBrilhoBacklight(uint8_t nivel) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcWrite(TFT_BL_PIN, nivel);
#else
  ledcWrite(0, nivel);
#endif
}

static void registrarInteracaoFisica() {
  ultimaInteracaoMs = millis();
  if (backlightAtenuado) {
    backlightAtenuado = false;
    definirBrilhoBacklight(255);
  }
}

static void atualizarDimmerBacklight() {
  if (telaAtual == TELA_PORTAL || telaAtual == TELA_CAL_TOUCH) return;
  if (!backlightAtenuado && (millis() - ultimaInteracaoMs >= DIM_BACKLIGHT_MS)) {
    backlightAtenuado = true;
    definirBrilhoBacklight(64); // 25% de brilho em espera
  }
}

static void configurarAudio() {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  ledcAttach(SPEAKER_PIN, 2000, 8);
  ledcWrite(SPEAKER_PIN, 0);
#else
  ledcSetup(2, 2000, 8);
  ledcAttachPin(SPEAKER_PIN, 2);
  ledcWrite(2, 0);
#endif
}

static void tocarTom(uint32_t freqHz, uint16_t durMs) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && (ESP_ARDUINO_VERSION_MAJOR >= 3)
  if (freqHz > 0) {
    ledcWriteTone(SPEAKER_PIN, freqHz);
    delay(durMs);
    ledcWriteTone(SPEAKER_PIN, 0);
    ledcWrite(SPEAKER_PIN, 0);
  }
#else
  // Canal 2 usa Timer 1 (evita conflito com canal 0 / Timer 0 do backlight PWM!)
  if (freqHz > 0) {
    ledcWriteTone(2, freqHz);
    delay(durMs);
    ledcWriteTone(2, 0);
    ledcWrite(2, 0);
  }
#endif
}

static void bipeOk() {
  tocarTom(1760, 55);
  delay(20);
  tocarTom(2349, 70);
}

static void bipeErro() {
  tocarTom(380, 160);
}

static void bipeAlerta() {
  tocarTom(1046, 60);
  delay(40);
  tocarTom(1046, 60);
}

static void bipeCurto() {
  tocarTom(2000, 22);
}

static void configurarLedRgb() {
  pinMode(RGB_R_PIN, OUTPUT);
  pinMode(RGB_G_PIN, OUTPUT);
  pinMode(RGB_B_PIN, OUTPUT);
  // LED RGB onboard da CYD e ativo-LOW (HIGH = apagado)
  digitalWrite(RGB_R_PIN, HIGH);
  digitalWrite(RGB_G_PIN, HIGH);
  digitalWrite(RGB_B_PIN, HIGH);
}

static void definirLedRgb(bool r, bool g, bool b) {
  digitalWrite(RGB_R_PIN, r ? LOW : HIGH);
  digitalWrite(RGB_G_PIN, g ? LOW : HIGH);
  digitalWrite(RGB_B_PIN, b ? LOW : HIGH);
}

static void pulsoLedRgb(bool r, bool g, bool b, unsigned long durMs = 900UL) {
  definirLedRgb(r, g, b);
  ledRgbRestaurarEmMs = millis() + durMs;
}

static void atualizarLedRgbStandby() {
  if (portalAtivo) {
    // Azul/magenta suave durante Portal Cativo
    bool fase = ((millis() / 350UL) & 1UL) != 0UL;
    definirLedRgb(fase, false, true);
    return;
  }
  if (ledRgbRestaurarEmMs != 0) {
    if ((long)(ledRgbRestaurarEmMs - millis()) > 0) return;
    ledRgbRestaurarEmMs = 0;
  }
  // Em repouso: ambar se offline, apagado se online
  if (!servidorOK) {
    definirLedRgb(true, true, false); // ambar
  } else {
    definirLedRgb(false, false, false);
  }
}

// =====================================================================
// CONFIGURACAO NVS (Preferences "dex0199" — ZERO RECOMPILACAO)
// =====================================================================
static void carregarConfigNvs() {
  Preferences p;
  p.begin("dex0199", true);
  cfg.wifiSsid       = p.getString("wifi_ssid", WIFI_SSID);
  cfg.wifiPass       = p.getString("wifi_pass", WIFI_PASS);
  cfg.wifiSsid2      = p.getString("wifi_ssid2", WIFI_SSID_2);
  cfg.wifiPass2      = p.getString("wifi_pass2", WIFI_PASS_2);
  cfg.serverUrl      = p.getString("server_url", SERVER_URL);
  cfg.apiKey         = p.getString("api_key", API_KEY);
  cfg.deviceId       = p.getString("device_id", DEVICE_ID);
  cfg.escolaId       = p.getInt("escola_id", ESCOLA_ID_PADRAO);
  cfg.touchMinX      = p.getInt("t_min_x", TOUCH_MIN_X);
  cfg.touchMaxX      = p.getInt("t_max_x", TOUCH_MAX_X);
  cfg.touchMinY      = p.getInt("t_min_y", TOUCH_MIN_Y);
  cfg.touchMaxY      = p.getInt("t_max_y", TOUCH_MAX_Y);
  cfg.touchCalibrado = p.getBool("t_cal", false);
  p.end();

  cfg.serverUrl.trim();
  while (cfg.serverUrl.endsWith("/")) {
    cfg.serverUrl.remove(cfg.serverUrl.length() - 1);
  }
  if (cfg.deviceId.length() == 0) cfg.deviceId = DEVICE_ID;
  if (cfg.escolaId <= 0) cfg.escolaId = ESCOLA_ID_PADRAO;
}

static void salvarConfigNvs() {
  Preferences p;
  p.begin("dex0199", false);
  p.putString("wifi_ssid", cfg.wifiSsid);
  p.putString("wifi_pass", cfg.wifiPass);
  p.putString("wifi_ssid2", cfg.wifiSsid2);
  p.putString("wifi_pass2", cfg.wifiPass2);
  p.putString("server_url", cfg.serverUrl);
  p.putString("api_key", cfg.apiKey);
  p.putString("device_id", cfg.deviceId);
  p.putInt("escola_id", cfg.escolaId);
  p.putInt("t_min_x", cfg.touchMinX);
  p.putInt("t_max_x", cfg.touchMaxX);
  p.putInt("t_min_y", cfg.touchMinY);
  p.putInt("t_max_y", cfg.touchMaxY);
  p.putBool("t_cal", cfg.touchCalibrado);
  p.end();
}

// =====================================================================
// BARRAMENTO I2C (CN1: PN532 0x24 + DS3231 0x68) COM RECOVERY 9 PULSOS
// =====================================================================
static void recuperarBarramentoI2C() {
  pinMode(I2C_SDA, INPUT_PULLUP);
  pinMode(I2C_SCL, OUTPUT);
  for (int i = 0; i < 9; i++) {
    digitalWrite(I2C_SCL, HIGH);
    delayMicroseconds(10);
    digitalWrite(I2C_SCL, LOW);
    delayMicroseconds(10);
  }
  // Condicao STOP para liberar qualquer escravo travado
  pinMode(I2C_SDA, OUTPUT);
  digitalWrite(I2C_SDA, LOW);
  delayMicroseconds(10);
  digitalWrite(I2C_SCL, HIGH);
  delayMicroseconds(10);
  digitalWrite(I2C_SDA, HIGH);
  delayMicroseconds(10);
}

static void inicializarI2CePerifericos(bool reinicio) {
  if (reinicio) {
    I2CExt.end();
    delay(20);
  }
  recuperarBarramentoI2C();
  I2CExt.begin(I2C_SDA, I2C_SCL, 50000); // 50 kHz estavel em cabos CN1
  I2CExt.setTimeOut(50);

  rtcOK = rtc.begin(&I2CExt);
  if (rtcOK) {
    DateTime now = rtc.now();
    bool dtOk = (now.year() >= 2024 && now.year() <= 2099);
    Serial.printf("[RTC] DS3231 OK (%s)\n", dtOk ? "hora valida" : "aguardando ajuste");
  } else if (!reinicio) {
    Serial.println("[RTC] Nao detectado (usando horario estimado).");
  }

  nfc.begin();
  uint32_t ver = nfc.getFirmwareVersion();
  if (ver != 0) {
    nfc.SAMConfig();
    nfc.setPassiveActivationRetries(0x01); // evita travar loop esperando tag
    nfcOK = true;
    Serial.printf("[NFC] PN532 OK (v%u.%u)\n", (unsigned)((ver >> 16) & 0xFF), (unsigned)((ver >> 8) & 0xFF));
  } else {
    nfcOK = false;
    if (!reinicio) {
      Serial.println("[NFC] PN532 nao respondeu (SDA=27, SCL=22).");
    }
  }
}

// =====================================================================
// WI-FI NAO-BLOQUEANTE (FW-09)
// =====================================================================
static void iniciarConexaoWifiNaoBloqueante() {
  if (portalAtivo) return;
  if (cfg.wifiSsid.length() == 0 && cfg.wifiSsid2.length() == 0) return;

  String ssidAlvo = cfg.wifiSsid;
  String passAlvo = cfg.wifiPass;
  if (wifiUsandoSecundaria && cfg.wifiSsid2.length() > 0) {
    ssidAlvo = cfg.wifiSsid2;
    passAlvo = cfg.wifiPass2;
  } else if (ssidAlvo.length() == 0 && cfg.wifiSsid2.length() > 0) {
    ssidAlvo = cfg.wifiSsid2;
    passAlvo = cfg.wifiPass2;
  }

  if (ssidAlvo.length() == 0) return;
  Serial.println("[WiFi] Conectando (nao-bloqueante) a: " + ssidAlvo);
  WiFi.disconnect(false);
  WiFi.begin(ssidAlvo.c_str(), passAlvo.c_str());

  if (cfg.wifiSsid.length() > 0 && cfg.wifiSsid2.length() > 0) {
    wifiUsandoSecundaria = !wifiUsandoSecundaria;
  }
}

static void configurarWifiEventos() {
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(true);

  WiFi.onEvent([](WiFiEvent_t event) {
    if (event == ARDUINO_EVENT_WIFI_STA_GOT_IP) {
      wifiRecemConectou = true;
    } else if (event == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) {
      servidorOK = false;
    }
  });
}

// =====================================================================
// UTILITARIOS DE INTERFACE E ACESSIBILIDADE (POL-08)
// =====================================================================
static void definirStatus(const String& texto, bool erro, bool alerta = false) {
  msgErro = erro;
  msgAlerta = alerta;
  if (texto.length() == 0) {
    msgStatus = "";
    return;
  }
  if (texto.startsWith("[OK]") || texto.startsWith("[ERRO]") || texto.startsWith("[!]")) {
    msgStatus = texto;
  } else if (erro) {
    msgStatus = "[ERRO] " + texto;
  } else if (alerta) {
    msgStatus = "[!] " + texto;
  } else {
    msgStatus = "[OK] " + texto;
  }
}

static bool s3LinkAtivo() {
  return (s3UltimoHbMs > 0) && ((millis() - s3UltimoHbMs) < 15000UL);
}

static String cortar(const String& s, int maxLen) {
  if ((int)s.length() <= maxLen) return s;
  if (maxLen <= 2) return s.substring(0, maxLen);
  return s.substring(0, maxLen - 2) + "..";
}

static String escaparHtml(const String& s) {
  String out;
  out.reserve(s.length() + 16);
  for (size_t i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '&') out += "&amp;";
    else if (c == '<') out += "&lt;";
    else if (c == '>') out += "&gt;";
    else if (c == '"') out += "&quot;";
    else if (c == '\'') out += "&#39;";
    else out += c;
  }
  return out;
}

static void imprimirQuebrado(int x, int y, int maxChars, int maxLinhas, const String& texto, uint16_t cor, uint16_t fundo) {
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

static void desenharCabecalho(const char* titulo, bool comSair = false) {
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
    uint16_t corPill = servidorOK ? COR_VERDE : COR_LARANJA;
    tft.fillRoundRect(236, 5, 78, 22, 4, corPill);
    tft.drawRoundRect(236, 5, 78, 22, 4, COR_BRANCO);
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

static void desenharBotao(int x, int y, int w, int h, uint16_t cor, const char* texto, int textSize = 2) {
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

static bool dentro(int x, int y, int bx, int by, int bw, int bh) {
  return x >= bx && x <= (bx + bw) && y >= by && y <= (by + bh);
}

static void desenharBoxStatus(int y, int h) {
  uint16_t borda = COR_CINZA_E;
  uint16_t textoCor = COR_CINZA;
  if (msgStatus.length() > 0) {
    if (msgErro) {
      borda = COR_VERMELHO;
      textoCor = COR_ERRO_TXT;
    } else if (msgAlerta) {
      borda = COR_LARANJA;
      textoCor = COR_AMARELO;
    } else {
      borda = COR_VERDE_OK;
      textoCor = COR_VERDE_OK;
    }
  }
  tft.fillRoundRect(10, y, 300, h, 6, COR_CARD);
  tft.drawRoundRect(10, y, 300, h, 6, borda);
  if (msgStatus.length() > 0) {
    imprimirQuebrado(16, y + 6, 46, max(1, (h - 10) / 12), msgStatus, textoCor, COR_CARD);
  }
}

static String formatarUID(const uint8_t* uid, uint8_t len) {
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
// CLIENTE HTTP + TLS VALIDADO + STREAMING SNAPSHOT + ETAG/304
// =====================================================================
static bool configurarClienteHttp(HTTPClient& http, WiFiClientSecure& clientSec, const String& url) {
  http.setTimeout(HTTP_TIMEOUT_MS);
  if (url.startsWith("https://")) {
    if (strlen(SERVER_CA_CERT) > 0) {
      clientSec.setCACert(SERVER_CA_CERT);
    } else {
#if DEX_ALLOW_INSECURE_TLS == 1
      clientSec.setInsecure();
#else
      Serial.println("[TLS] HTTPS bloqueado: defina SERVER_CA_CERT em config.h (SEC-05).");
      return false;
#endif
    }
    return http.begin(clientSec, url);
  }
  return http.begin(url);
}

static int httpChamar(const char* metodo, const String& path, const String& corpoJson, String& respOut) {
  if (WiFi.status() != WL_CONNECTED || cfg.serverUrl.length() == 0) {
    servidorOK = false;
    return -1;
  }

  String url = cfg.serverUrl + path;
  WiFiClientSecure clientSec;
  HTTPClient http;
  if (!configurarClienteHttp(http, clientSec, url)) {
    servidorOK = false;
    return -1;
  }

  http.addHeader("X-Api-Key", cfg.apiKey);
  http.addHeader("X-Dispositivo", cfg.deviceId);
  http.addHeader("X-Escola-Id", String(cfg.escolaId));
  if (corpoJson.length() > 0) {
    http.addHeader("Content-Type", "application/json");
  }

  int code = (strcmp(metodo, "GET") == 0)
                 ? http.GET()
                 : http.POST(corpoJson.length() > 0 ? corpoJson : "{}");
  if (code > 0) {
    respOut = http.getString();
  }
  http.end();

  // FW-09: somente 2xx (ou 304) indica servidor saudavel e autenticado
  servidorOK = (code >= 200 && code < 300) || (code == 304);
  return code;
}

static void sincronizarConferenciaDoSnapshot() {
  if (!store.catalogo["conferencia"].is<JsonObject>()) return;
  JsonObject c = store.catalogo["conferencia"].as<JsonObject>();
  bool abertaSrv = c["aberta"] | false;
  if (!abertaSrv) {
    confAberta = false;
    confTotal = 0;
    confLidos = 0;
    confEmp = 0;
    confLidosLista = "|";
    store.salvarConferencia(false, 0, 0, 0, "|");
    return;
  }

  confAberta = true;
  // Suporta tanto c["lidos"] (array de IDs do backend v3/v4) quanto c["lidos_ids"]
  JsonArray idsArr = c["lidos"].is<JsonArray>()
                         ? c["lidos"].as<JsonArray>()
                         : (c["lidos_ids"].is<JsonArray>() ? c["lidos_ids"].as<JsonArray>() : JsonArray());
  if (idsArr.size() > 0 || c["lidos"].is<JsonArray>()) {
    confLidosLista = "|";
    int cnt = 0;
    for (JsonVariant v : idsArr) {
      int id = v | 0;
      if (id > 0) {
        confLidosLista += "id:" + String(id) + "|";
        cnt++;
      }
    }
    confLidos = cnt;
  } else {
    confLidos = c["lidos"] | 0;
  }

  // Recalcula total/emprestados (apenas emprestados AINDA NAO LIDOS, alinhado ao servidor)
  int totCalc = 0;
  int empCalc = 0;
  for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
    String e = it["estado"] | "";
    if (e != "perdido" && e != "removido") {
      totCalc++;
      int itId = it["id"] | 0;
      bool jaLido = (itId > 0) && (confLidosLista.indexOf("|id:" + String(itId) + "|") >= 0);
      if (!jaLido && (e == "emprestado" || e == "removido_pendente")) empCalc++;
    }
  }
  confTotal = c["total"].isNull() ? totCalc : (c["total"] | totCalc);
  confEmp   = c["emprestados"].isNull() ? empCalc : (c["emprestados"] | empCalc);
  store.salvarConferencia(confAberta, confTotal, confLidos, confEmp, confLidosLista);
}

static bool sincronizarFila() {
  if (WiFi.status() != WL_CONNECTED || store.pendentes == 0) return false;
  String lote;
  int n = store.montarLoteJson(cfg.deviceId.c_str(), MAX_BATCH_EVENTOS, lote);
  if (n <= 0) {
    store.recontarPendentes();
    return false;
  }

  pulsoLedRgb(false, false, true, 500); // azul durante sync
  String respStr;
  int code = httpChamar("POST", "/api/sync/lote", lote, respStr);
  if (code < 200 || code >= 300) return false;

  JsonDocument resp;
  if (deserializeJson(resp, respStr)) return false;

  JsonArray confirmados = resp["confirmados"].is<JsonArray>()
                              ? resp["confirmados"].as<JsonArray>()
                              : JsonArray();
  JsonArray rejeitados = resp["rejeitados"].is<JsonArray>()
                             ? resp["rejeitados"].as<JsonArray>()
                             : JsonArray();
  store.removerProcessados(confirmados, rejeitados);

  store.atualizarRelogioReferencia(resp["epoch"] | 0L, resp["tz_offset_s"] | -10800L, rtc, rtcOK);
  Serial.printf("[SYNC] Lote OK: aplicados=%d dup=%d confl=%d | Restam=%u\n",
                resp["aplicados"] | 0, resp["duplicados"] | 0, resp["conflitos"] | 0, store.pendentes);
  return true;
}

static bool baixarSnapshot() {
  if (WiFi.status() != WL_CONNECTED || cfg.serverUrl.length() == 0) return false;
  if (store.pendentes > 0) return false;
  if (!store.temEspacoLivre()) return false;

  String url = cfg.serverUrl + "/api/sync/snapshot";
  WiFiClientSecure clientSec;
  HTTPClient http;
  if (!configurarClienteHttp(http, clientSec, url)) {
    servidorOK = false;
    return false;
  }

  const char* headerKeys[] = {"ETag"};
  http.collectHeaders(headerKeys, 1);

  http.addHeader("X-Api-Key", cfg.apiKey);
  http.addHeader("X-Dispositivo", cfg.deviceId);
  http.addHeader("X-Escola-Id", String(cfg.escolaId));
  if (store.etag.length() > 0) {
    http.addHeader("If-None-Match", store.etag);
  }

  int code = http.GET();
  if (code == 304) {
    http.end();
    servidorOK = true;
    return true; // Catalogo inalterado (ETag bateu - zero escrita flash!)
  }

  if (code != 200) {
    http.end();
    servidorOK = (code >= 200 && code < 300);
    return false;
  }

  // Streaming direto da rede para /catalogo.tmp com limite seguro para DRAM/LittleFS
  int restante = http.getSize(); // -1 se chunked
  const size_t MAX_SNAPSHOT_BYTES = 65536U;
  if (restante > (int)MAX_SNAPSHOT_BYTES ||
      (restante > 0 && (size_t)restante + MIN_FS_FREE_BYTES > store.espacoLivreBytes())) {
    Serial.printf("[SYNC] Snapshot grande demais (%d B, freeHeap=%lu, freeFS=%u)\n",
                  restante, (unsigned long)ESP.getFreeHeap(), (unsigned)store.espacoLivreBytes());
    http.end();
    return false;
  }
  fs::File f = LittleFS.open(PATH_CATALOGO_TMP, "w");
  if (!f) {
    http.end();
    return false;
  }

  WiFiClient* stream = http.getStreamPtr();
  uint8_t buf[512];
  size_t totalLido = 0;
  unsigned long ultimoByteMs = millis();

  while (http.connected() && (restante > 0 || restante == -1)) {
    esp_task_wdt_reset();
    size_t disp = stream->available();
    if (disp > 0) {
      size_t pedir = disp > sizeof(buf) ? sizeof(buf) : disp;
      if (restante > 0 && (int)pedir > restante) pedir = (size_t)restante;
      int lido = stream->readBytes(buf, pedir);
      if (lido > 0) {
        if (totalLido + (size_t)lido > MAX_SNAPSHOT_BYTES) {
          totalLido = 0;
          break;
        }
        size_t escrito = f.write(buf, (size_t)lido);
        if (escrito != (size_t)lido) {
          totalLido = 0;
          break;
        }
        totalLido += (size_t)lido;
        if (restante > 0) restante -= lido;
        ultimoByteMs = millis();
      }
    } else {
      if (millis() - ultimoByteMs > HTTP_TIMEOUT_MS) break;
      delay(2);
    }
  }
  f.close();

  String novoEtag = http.header("ETag");
  http.end();
  servidorOK = true;

  if (totalLido == 0) {
    LittleFS.remove(PATH_CATALOGO_TMP);
    return false;
  }

  if (store.aplicarSnapshotDeArquivo(PATH_CATALOGO_TMP)) {
    if (novoEtag.length() > 0) {
      store.etag = novoEtag;
    } else if (store.catalogo["etag"].is<const char*>()) {
      String bodyEtag = store.catalogo["etag"].as<const char*>();
      if (bodyEtag.length() > 0) store.etag = bodyEtag;
    }
    long ep = store.catalogo["epoch"] | 0L;
    long tz = store.catalogo["tz_offset_s"] | -10800L;
    store.atualizarRelogioReferencia(ep, tz, rtc, rtcOK);
    store.salvarMeta(false);
    sessaoTtlMs = (unsigned long)(store.catalogo["ttl_sessao_min"] | 5) * 60000UL;
    sincronizarConferenciaDoSnapshot();
    Serial.printf("[SYNC] Snapshot streaming OK (%u B, ETag=%s)\n",
                  (unsigned)totalLido, store.etag.c_str());
    return true;
  }
  return false;
}

static void enviarHeartbeat() {
  if (WiFi.status() != WL_CONNECTED) return;

  bool s3On = s3LinkAtivo();
  JsonDocument payload;
  payload["id"] = cfg.deviceId;
  payload["tipo"] = "kiosk";
  payload["ip"] = WiFi.localIP().toString();
  payload["firmware"] = FW_VERSION;
  payload["escola_id"] = cfg.escolaId;

  JsonObject info = payload["info"].to<JsonObject>();
  info["escola_id"] = cfg.escolaId;
  info["rssi"] = WiFi.RSSI();
  info["nfc"] = nfcOK;
  info["rtc"] = rtcOK;
  info["pendentes"] = store.pendentes;
  info["fs_used"] = store.fsOK ? (unsigned long)LittleFS.usedBytes() : 0UL;
  info["fs_total"] = store.fsOK ? (unsigned long)LittleFS.totalBytes() : 0UL;
  info["cam_s3_ok"] = s3On && s3CamOk;
  info["cam_s3_link"] = s3On;
  info["cam_s3_frames"] = s3Frames;
  info["cam_s3_temp"] = (int)(s3TempC * 10.0f) / 10.0f;
  info["free_heap"] = (unsigned long)ESP.getFreeHeap();
  info["min_heap"] = (unsigned long)ESP.getMinFreeHeap();
  info["reset_reason"] = (int)esp_reset_reason();
  info["uptime_s"] = (unsigned long)(esp_timer_get_time() / 1000000ULL);

  String body, resp;
  serializeJson(payload, body);
  int code = httpChamar("POST", "/api/dispositivos/heartbeat", body, resp);
  if (code >= 200 && code < 300 && resp.length() > 0) {
    JsonDocument doc;
    if (!deserializeJson(doc, resp)) {
      long ep = doc["epoch"] | 0L;
      if (ep > 1700000000L) {
        store.atualizarRelogioReferencia(ep, store.tzOffsetS, rtc, rtcOK);
      }
    }
  }
}

// =====================================================================
// CONSULTAS E REGRAS LOCAIS ALINHADAS AO BACKEND (SYNC-05..08 / FW-08)
// =====================================================================
static bool flagConfigSnapshot(const char* chave, bool padrao) {
  JsonVariant v;
  if (store.catalogo["config"].is<JsonObject>()) {
    v = store.catalogo["config"][chave];
  }
  if (v.isNull()) {
    v = store.catalogo[chave];
  }
  if (v.isNull()) return padrao;
  if (v.is<bool>()) return v.as<bool>();
  return (v.as<int>() != 0);
}

static bool devExpressaAtiva() {
  return flagConfigSnapshot("devolucao_expressa", false);
}

static bool bloquearCasaAtrasadoAtivo() {
  return flagConfigSnapshot("bloquear_casa_atrasado", true);
}

static bool autorizacaoAindaValida(JsonObject au, const String& agoraStr) {
  String exp = au["expira_em"] | "";
  exp.trim();
  if (exp.length() >= 19 && agoraStr.length() >= 19) {
    return exp > agoraStr;
  }
  return true;
}

static void atualizarEstadoAulaLocal() {
  aulaAberta = false;
  aulaIdAtual = 0;
  aulaNome = "";
  aulaItensAbertos = 0;
  monitorAutorizado = podeGerenciarAula;
  monitorAutorizador = "";

  JsonArray aulas = store.catalogo["aulas"].as<JsonArray>();
  for (JsonObject a : aulas) {
    if (podeGerenciarAula) {
      if ((a["docente_id"] | 0) == usuarioId) {
        aulaAberta = true;
        aulaIdAtual = a["id"] | 0;
        aulaNome = a["nome"] | "";
        aulaItensAbertos = a["itens_abertos"] | 0;
        break;
      }
    } else {
      aulaAberta = true;
      aulaIdAtual = a["id"] | 0;
      aulaNome = a["nome"] | "";
      aulaItensAbertos = a["itens_abertos"] | 0;
      break;
    }
  }

  if (!podeGerenciarAula) {
    bool relOk = false;
    String agoraStr = store.formatarTimestamp(rtc, rtcOK, relOk);
    JsonArray auts = store.catalogo["autorizacoes"].as<JsonArray>();
    for (JsonObject au : auts) {
      if ((au["monitor_id"] | 0) == usuarioId && autorizacaoAindaValida(au, agoraStr)) {
        monitorAutorizado = true;
        monitorAutorizador = au["autorizador"] | "Professor";
        break;
      }
    }
  }
}

static void ajustarContadorAulaPorId(int expId, int delta) {
  if (expId == 0) return;
  JsonArray aulas = store.catalogo["aulas"].as<JsonArray>();
  for (JsonObject a : aulas) {
    if ((a["id"] | 0) == expId) {
      int cur = a["itens_abertos"] | 0;
      a["itens_abertos"] = max(0, cur + delta);
      return;
    }
  }
}

static JsonObject buscarItemFisicoLocal(const String& codigo) {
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

static JsonObject buscarTipoPorId(int tipoId) {
  JsonArray tipos = store.catalogo["tipos"].as<JsonArray>();
  for (JsonObject t : tipos) {
    if ((t["id"] | 0) == tipoId) return t;
  }
  return JsonObject();
}

static bool itemPermiteCasa(JsonObject it) {
  if (!it["casa"].isNull()) {
    return (it["casa"] | 1) != 0;
  }
  JsonObject t = buscarTipoPorId(it["tipo_id"] | 0);
  if (!t.isNull() && !t["casa"].isNull()) {
    return (t["casa"] | 1) != 0;
  }
  return true;
}

static JsonObject buscarTipoQtdLocal(const String& codigo) {
  JsonArray tipos = store.catalogo["tipos"].as<JsonArray>();
  for (JsonObject t : tipos) {
    if ((t["qtd"] | 0) == 1) {
      String cod = t["cod"] | "";
      if (cod.length() > 0 && cod.equalsIgnoreCase(codigo)) return t;
    }
  }
  return JsonObject();
}

static JsonObject buscarUsuarioPorTag(const String& tag) {
  JsonArray us = store.catalogo["usuarios"].as<JsonArray>();
  for (JsonObject u : us) {
    String utag = u["tag"] | "";
    if (utag.equalsIgnoreCase(tag)) return u;
  }
  return JsonObject();
}

static int contarItensInventarioTotal() {
  int total = 0;
  for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
    String e = it["estado"] | "";
    if (e != "removido") total++;
  }
  for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
    if ((t["qtd"] | 0) == 1) total++;
  }
  return total;
}

static int contarTiposIndividuais() {
  int n = 0;
  for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
    if ((t["qtd"] | 0) == 0) n++;
  }
  return n;
}

static String chaveConferenciaItem(JsonObject it, const String& codigo) {
  int id = it["id"] | 0;
  if (id > 0) return "id:" + String(id);
  String c = codigo;
  c.toUpperCase();
  return "cod:" + c;
}

// =====================================================================
// DESENHO DAS TELAS
// =====================================================================
void desenharRodapeLogin() {
  tft.fillRect(10, 158, 300, 32, COR_FUNDO);
  tft.setTextSize(1);

  tft.setCursor(10, 160);
  tft.setTextColor(servidorOK ? COR_VERDE_OK : COR_LARANJA, COR_FUNDO);
  if (WiFi.status() == WL_CONNECTED) {
    tft.print(servidorOK ? "Wi-Fi+Srv:ON " : "Wi-Fi:OK Srv:OFF ");
  } else {
    tft.print("OFFLINE (local) ");
  }
  tft.setTextColor(COR_CINZA, COR_FUNDO);
  tft.print("Esc:" + String(cfg.escolaId) + " ");
  tft.setTextColor(store.pendentes > 0 ? COR_AMARELO : COR_CINZA, COR_FUNDO);
  tft.print("Fila:" + String(store.pendentes));

  tft.setCursor(10, 176);
  tft.setTextColor(nfcOK ? COR_VERDE_OK : COR_ERRO_TXT, COR_FUNDO);
  tft.print(nfcOK ? "NFC:OK " : "NFC:ERRO ");

  bool s3On = s3LinkAtivo();
  tft.setTextColor((s3On && s3CamOk) ? COR_VERDE_OK : (s3On ? COR_AMARELO : COR_CINZA), COR_FUNDO);
  tft.print((s3On && s3CamOk) ? "S3:OK " : (s3On ? "S3:CAM! " : "S3:OFF "));

  tft.setTextColor(COR_CINZA, COR_FUNDO);
  bool relValido = false;
  if (rtcOK && !rtc.lostPower()) {
    DateTime now = rtc.now();
    if (now.year() >= 2024 && now.year() <= 2099) {
      char buf[16];
      snprintf(buf, sizeof(buf), "RTC %02d:%02d", now.hour(), now.minute());
      tft.print(buf);
      relValido = true;
    }
  }
  if (!relValido) {
    tft.print("RTC:--:--");
  }
}

void desenharTelaLogin() {
  telaAtual = TELA_LOGIN;
  ultimoRelogioLogin = millis();
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("DEX0199 - MAKER");

  tft.fillRoundRect(10, 38, 300, 74, 8, COR_CARD);
  tft.drawRoundRect(10, 38, 300, 74, 8, COR_AZUL);
  tft.setTextColor(COR_AMARELO, COR_CARD);
  tft.setTextSize(2);
  tft.setCursor(38, 48);
  tft.print("APROXIME O CRACHA");
  tft.setCursor(46, 72);
  tft.print("NFC PARA ENTRAR");
  tft.setTextColor(COR_CINZA, COR_CARD);
  tft.setTextSize(1);
  tft.setCursor(22, 96);
  if (devExpressaAtiva()) {
    tft.print("Devolucao expressa ativa: passe o item na S3/NFC");
  } else {
    tft.print("Terminal " + cortar(cfg.deviceId, 16) + " | v" FW_VERSION);
  }

  desenharBoxStatus(118, 36);
  desenharRodapeLogin();

  // Configuracao restrita ao botao fisico BOOT (3s) interno ao gabinete
  desenharBotao(192, 194, 118, 36, COR_AZUL_ESC, "SINCRONIZAR", 1);
}

void desenharTelaMenu() {
  telaAtual = TELA_MENU;
  atualizarEstadoAulaLocal();
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("MENU PRINCIPAL", true);

  // Banner integrado de boas-vindas / perfil (sem delay bloqueante de 1,2 s!)
  uint16_t corPerfil = (usuarioPerfil == "PROFESSOR") ? COR_VERDE_OK : (usuarioPerfil == "ADMIN" ? COR_AZUL : COR_LARANJA);
  tft.fillRoundRect(10, 35, 300, 16, 4, COR_CARD);
  tft.setTextSize(1);
  tft.setTextColor(corPerfil, COR_CARD);
  tft.setCursor(14, 39);
  tft.print("[" + usuarioPerfil + "] ");
  tft.setTextColor(COR_BRANCO, COR_CARD);
  tft.print(cortar(usuarioNome, 18));

  tft.setCursor(214, 39);
  tft.setTextColor(servidorOK ? COR_VERDE_OK : COR_LARANJA, COR_CARD);
  tft.print(servidorOK ? "ON " : "OFF ");
  tft.setTextColor(aulaAberta ? COR_VERDE_OK : COR_CINZA, COR_CARD);
  tft.print(aulaAberta ? "AULA:ON" : "AULA:OFF");

  desenharBotao(10,  56, 145, 52, COR_LARANJA,  "EMPRESTIMO", 2);
  desenharBotao(165, 56, 145, 52, aulaAberta ? COR_VERDE : COR_AZUL_ESC, "AULA", 2);

  desenharBotao(10,  116, 145, 52, COR_AZUL_ESC, "INVENTARIO", 2);
  desenharBotao(165, 116, 145, 52, COR_VERDE,    "CADASTRAR",  2);

  desenharBotao(10,  176, 145, 54, COR_VERMELHO, "OCORRENCIA", 2);
  desenharBotao(165, 176, 145, 54, COR_ROXO,     "CONFERIR",   2);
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
  tft.setCursor(160 - (int)qStr.length() * 6, 95);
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
      tft.print("[OK] Autorizado por: " + cortar(monitorAutorizador, 26));
    } else {
      tft.print("[!] Sem autorizacao de professor (CASA bloq.).");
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
  tft.setCursor(12, 42);
  tft.print("Como foi a aula? (opc.)");

  const uint16_t cores[5] = { COR_VERMELHO, COR_LARANJA, COR_CINZA_E, COR_AZUL, COR_VERDE };
  const char* labels[5] = { "1", "2", "3", "4", "5" };
  for (int i = 0; i < 5; i++) {
    desenharBotao(10 + i * 61, 76, 56, 56, cores[i], labels[i], 3);
  }

  tft.setTextColor(COR_CINZA, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(10, 140);
  tft.print("1 = Muito ruim                  5 = Muito bom");

  desenharBoxStatus(156, 30);
  // Respeita flag config.feedback_obrigatorio do snapshot
  bool fbObrig = flagConfigSnapshot("feedback_obrigatorio", false);
  if (!fbObrig) {
    desenharBotao(10, 194, 145, 38, COR_CINZA_E, "PULAR", 2);
  }
  desenharBotao(fbObrig ? 85 : 165, 194, 150, 38, COR_AZUL_ESC, "CANCELAR", 2);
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
    String est = it["estado"] | "disponivel";
    if (est == "removido") continue;
    if (idx >= inicio && desenhados < 5) {
      int y = 40 + desenhados * 22;
      uint16_t c = COR_CINZA;
      const char* tag = "[OUTR] ";
      if (est == "disponivel")             { c = COR_VERDE_OK; tag = "[DISP] "; }
      else if (est == "emprestado")        { c = COR_AMARELO;  tag = "[EMPR] "; }
      else if (est == "removido_pendente") { c = COR_LARANJA;  tag = "[RPEN] "; }
      else if (est == "manutencao")        { c = COR_LARANJA;  tag = "[MANU] "; }
      else if (est == "perdido")           { c = COR_ERRO_TXT; tag = "[PERD] "; }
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
  if (tipoOcorrencia.length() == 0) tipoOcorrencia = "danificado";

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

void desenharTelaConfig() {
  telaAtual = TELA_CONFIG;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("MANUTENCAO");

  tft.fillRoundRect(10, 38, 300, 98, 7, COR_CARD);
  tft.drawRoundRect(10, 38, 300, 98, 7, COR_AZUL);
  tft.setTextSize(1);
  tft.setTextColor(COR_BRANCO, COR_CARD);

  tft.setCursor(16, 46);
  tft.print("ID: " + cortar(cfg.deviceId, 16) + " | Esc: " + String(cfg.escolaId) + " | v" FW_VERSION);

  tft.setCursor(16, 62);
  tft.print("Wi-Fi: " + cortar(cfg.wifiSsid.length() ? cfg.wifiSsid : "(nao config)", 18) +
            " | IP: " + (WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString() : "OFF"));

  tft.setCursor(16, 78);
  tft.print("Srv: " + cortar(cfg.serverUrl, 38));

  tft.setCursor(16, 94);
  bool s3On = s3LinkAtivo();
  char bufS3[52];
  snprintf(bufS3, sizeof(bufS3), "S3:%s fr=%lu %.1fC | Touch:%s",
           s3On ? (s3CamOk ? "OK" : "CAM!") : "OFF",
           (unsigned long)s3Frames, (double)s3TempC,
           cfg.touchCalibrado ? "CAL" : "PAD");
  tft.print(bufS3);

  tft.setCursor(16, 110);
  char bufMem[52];
  snprintf(bufMem, sizeof(bufMem), "Heap:%uK | FS livre:%uK | Pend:%u",
           (unsigned)(ESP.getFreeHeap() / 1024U),
           (unsigned)(store.espacoLivreBytes() / 1024U),
           (unsigned)store.pendentes);
  tft.print(bufMem);

  desenharBotao(10,  144, 145, 42, COR_VERDE,    "PORTAL WI-FI",   1);
  desenharBotao(165, 144, 145, 42, COR_LARANJA,  "CALIBRAR TOUCH", 1);
  desenharBotao(180, 194, 130, 38, COR_AZUL_ESC, "VOLTAR",         2);
}

void desenharTelaPortal() {
  telaAtual = TELA_PORTAL;
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("PORTAL SETUP");

  tft.fillRoundRect(10, 40, 300, 140, 8, COR_CARD);
  tft.drawRoundRect(10, 40, 300, 140, 8, COR_AMARELO);

  tft.setTextColor(COR_AMARELO, COR_CARD);
  tft.setTextSize(2);
  tft.setCursor(20, 50);
  tft.print("Conecte o celular:");

  tft.setTextColor(COR_BRANCO, COR_CARD);
  tft.setTextSize(1);
  tft.setCursor(20, 80);
  tft.print("Rede Wi-Fi : " SETUP_AP_SSID);
  tft.setCursor(20, 98);
  tft.print("Senha      : " SETUP_AP_PASS);
  tft.setCursor(20, 116);
  tft.print("Acesse     : http://192.168.4.1/");
  tft.setTextColor(COR_CINZA, COR_CARD);
  tft.setCursor(20, 142);
  tft.print("Configure Wi-Fi, Servidor, API Key e Escola.");
  tft.setCursor(20, 158);
  tft.print("Timeout automatico: 10 minutos.");

  desenharBotao(60, 194, 200, 38, COR_VERMELHO, "FECHAR PORTAL", 2);
}

void desenharTelaCalTouch() {
  telaAtual = TELA_CAL_TOUCH;
  tft.fillScreen(COR_FUNDO);

  const int alvoX[4] = { 20, 300,  20, 300 };
  const int alvoY[4] = { 20,  20, 220, 220 };
  int cx = alvoX[constrain(calStep, 0, 3)];
  int cy = alvoY[constrain(calStep, 0, 3)];

  tft.setTextColor(COR_AMARELO, COR_FUNDO);
  tft.setTextSize(2);
  tft.setCursor(32, 92);
  tft.print("CALIBRAR TOUCH (" + String(calStep + 1) + "/4)");
  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(38, 120);
  tft.print("Toque no centro da mira amarela.");
  tft.setTextColor(COR_CINZA, COR_FUNDO);
  tft.setCursor(44, 140);
  tft.print("Pressione BOOT para cancelar.");

  // Mira de calibracao
  tft.drawCircle(cx, cy, 12, COR_AMARELO);
  tft.drawLine(cx - 16, cy, cx + 16, cy, COR_VERDE_OK);
  tft.drawLine(cx, cy - 16, cx, cy + 16, COR_VERDE_OK);
  tft.fillCircle(cx, cy, 3, COR_VERMELHO);
}

// =====================================================================
// PORTAL CATIVO (PROVISIONAMENTO ZERO-RECOMPILACAO - LOG-04 / FW-18)
// =====================================================================
static void enviarPaginaPortal() {
  String html = F(
    "<!doctype html><html><head><meta charset='utf-8'>"
    "<meta name='viewport' content='width=device-width,initial-scale=1'>"
    "<title>DEX0199 Configuracao</title>"
    "<style>"
    "body{font-family:sans-serif;background:#0f172a;color:#f1f5f9;padding:16px;margin:0;}"
    "h2{color:#38bdf8;margin:0 0 12px 0;}"
    "form{background:#1e293b;padding:16px;border-radius:10px;max-width:460px;}"
    "label{display:block;font-size:.9em;margin-top:10px;color:#cbd5e1;}"
    "input{width:100%;box-sizing:border-box;padding:9px;margin-top:4px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;font-size:1em;}"
    "button{margin-top:16px;width:100%;padding:12px;border:none;border-radius:8px;background:#16a34a;color:#fff;font-size:1.05em;font-weight:bold;cursor:pointer;}"
    "</style></head><body>"
    "<h2>DEX0199 - Provisionamento CYD</h2>"
    "<form method='POST' action='/salvar'>"
  );
  html += "<label>Wi-Fi Principal (SSID)</label><input name='wifi_ssid' maxlength='64' value='" + escaparHtml(cfg.wifiSsid) + "'>";
  html += "<label>Senha Wi-Fi Principal (vazio = manter atual)</label><input name='wifi_pass' type='password' maxlength='64' placeholder='Manter senha atual'>";
  html += "<label>Wi-Fi Secundario (opcional)</label><input name='wifi_ssid2' maxlength='64' value='" + escaparHtml(cfg.wifiSsid2) + "'>";
  html += "<label>Senha Wi-Fi Secundario (vazio = manter atual)</label><input name='wifi_pass2' type='password' maxlength='64' placeholder='Manter senha atual'>";
  html += "<label>URL do Servidor (http:// ou https://)</label><input name='server_url' maxlength='128' required value='" + escaparHtml(cfg.serverUrl) + "'>";
  html += "<label>API Key (vazio = manter atual)</label><input name='api_key' type='password' maxlength='64' placeholder='Manter chave atual'>";
  html += "<label>Identificador do Terminal (Device ID)</label><input name='device_id' maxlength='32' required value='" + escaparHtml(cfg.deviceId) + "'>";
  html += "<label>ID da Escola (Rede DF)</label><input name='escola_id' type='number' min='1' max='9999' required value='" + String(cfg.escolaId) + "'>";
  html += "<button type='submit'>Salvar e Conectar</button></form></body></html>";
  portalWeb.send(200, "text/html", html);
}

static void configurarRotasPortal() {
  if (portalRotasConfiguradas) return;
  portalRotasConfiguradas = true;

  portalWeb.on("/", HTTP_GET, enviarPaginaPortal);
  portalWeb.on("/salvar", HTTP_POST, []() {
    String urlAnt = cfg.serverUrl;
    int escAnt = cfg.escolaId;
    if (portalWeb.hasArg("wifi_ssid"))  cfg.wifiSsid  = portalWeb.arg("wifi_ssid");
    if (portalWeb.hasArg("wifi_pass") && portalWeb.arg("wifi_pass").length() > 0) cfg.wifiPass = portalWeb.arg("wifi_pass");
    if (portalWeb.hasArg("wifi_ssid2")) cfg.wifiSsid2 = portalWeb.arg("wifi_ssid2");
    if (portalWeb.hasArg("wifi_pass2") && portalWeb.arg("wifi_pass2").length() > 0) cfg.wifiPass2 = portalWeb.arg("wifi_pass2");
    if (portalWeb.hasArg("server_url")) cfg.serverUrl = portalWeb.arg("server_url");
    if (portalWeb.hasArg("api_key") && portalWeb.arg("api_key").length() > 0) cfg.apiKey = portalWeb.arg("api_key");
    if (portalWeb.hasArg("device_id"))  cfg.deviceId  = portalWeb.arg("device_id");
    if (portalWeb.hasArg("escola_id")) {
      int e = portalWeb.arg("escola_id").toInt();
      if (e > 0) cfg.escolaId = e;
    }

    cfg.wifiSsid.trim();
    cfg.wifiSsid2.trim();
    cfg.serverUrl.trim();
    while (cfg.serverUrl.endsWith("/")) cfg.serverUrl.remove(cfg.serverUrl.length() - 1);
    cfg.apiKey.trim();
    // Sanitiza deviceId para [A-Za-z0-9._-]
    String devLimpo = "";
    for (size_t i = 0; i < cfg.deviceId.length() && devLimpo.length() < 32; i++) {
      char ch = cfg.deviceId[i];
      if ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') ||
          ch == '.' || ch == '_' || ch == '-') {
        devLimpo += ch;
      }
    }
    cfg.deviceId = devLimpo.length() > 0 ? devLimpo : String(DEVICE_ID);
    if (cfg.serverUrl != urlAnt || cfg.escolaId != escAnt) {
      store.etag = "";
      store.salvarMeta(true);
    }

    salvarConfigNvs();
    portalWeb.send(200, "text/html",
                   "<!doctype html><html><meta charset='utf-8'><body style='font-family:sans-serif;background:#0f172a;color:#4ade80;padding:24px;'>"
                   "<h2>[OK] Configuracao salva na NVS!</h2><p>O terminal CYD esta fechando o portal e conectando ao Wi-Fi configurado.</p></body></html>");
    portalSalvarSolicitado = true;
  });

  // Captive portal redirect (Android / iOS / Windows)
  portalWeb.onNotFound([]() {
    portalWeb.sendHeader("Location", "http://192.168.4.1/", true);
    portalWeb.send(302, "text/plain", "");
  });
}

void iniciarPortalCativo() {
  if (portalAtivo) return;
  Serial.println("[PORTAL] Abrindo SoftAP " SETUP_AP_SSID "...");
  WiFi.disconnect(true);
  WiFi.mode(WIFI_AP);
  WiFi.softAP(SETUP_AP_SSID, SETUP_AP_PASS);
  delay(100);
  portalDns.start(53, "*", WiFi.softAPIP());
  configurarRotasPortal();
  portalWeb.begin();

  portalAtivo = true;
  portalSalvarSolicitado = false;
  portalInicioMs = millis();
  desenharTelaPortal();
}

void encerrarPortalCativo(bool reconectarWifi) {
  if (!portalAtivo) return;
  portalAtivo = false;
  portalSalvarSolicitado = false;
  portalDns.stop();
  portalWeb.stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);

  if (reconectarWifi) {
    wifiUsandoSecundaria = false;
    iniciarConexaoWifiNaoBloqueante();
    definirStatus("Config salva! Conectando Wi-Fi...", false);
    bipeOk();
    pulsoLedRgb(false, true, false, 800);
  }
  desenharTelaLogin();
}

void iniciarCalibracaoTouch() {
  calStep = 0;
  calInicioMs = millis();
  desenharTelaCalTouch();
}

// =====================================================================
// SESSAO, DEVOLUCAO EXPRESSA E ACOES OFFLINE
// =====================================================================
static void renovarAtividade() {
  inicioAtividade = millis();
  registrarInteracaoFisica();
}

static void resetarEstadoSessaoMemoria() {
  usuarioId = 0;
  usuarioTag = "";
  usuarioNome = "";
  usuarioTipo = "";
  usuarioPerfil = "";
  podeGerenciarAula = false;
  usuarioTemAtraso = false;
  aulaAberta = false;
  aulaIdAtual = 0;
  aulaNome = "";
  aulaItensAbertos = 0;
  monitorAutorizado = true;
  monitorAutorizador = "";

  // FW-17: reseta TODOS os estados temporarios de tela
  modoEmprestimo = "bancada";
  qtdCodigo = "";
  qtdOrigem = "qr";
  qtdNome = "";
  qtdDisp = 0;
  qtdTotal = 0;
  qtdSel = 1;
  aulaDecisao = "sem_pendencia";
  aulaPendencias = 0;
  invPag = 0;
  tiposPag = 0;
  tipoSelecionadoId = 0;
  tipoSelecionadoNome = "";
  tipoOcorrencia = "";
  confAberta = false;
}

static void encerrarSessaoLocal(const String& aviso = "", bool erro = false, bool alerta = false) {
  resetarEstadoSessaoMemoria();
  definirStatus(aviso, erro, alerta);
  desenharTelaLogin();
}

static void realizarLoginLocal(const String& uid) {
  JsonObject u = buscarUsuarioPorTag(uid);
  if (u.isNull()) {
    definirStatus("Cracha nao autorizado (" + uid + ")", true);
    bipeErro();
    pulsoLedRgb(true, false, false, 1000);
    desenharTelaLogin();
    return;
  }

  resetarEstadoSessaoMemoria();
  usuarioId = u["id"] | 0;
  usuarioTag = u["tag"] | uid;
  usuarioNome = u["nome"] | "";
  usuarioTipo = u["tipo"] | "monitor";
  if (usuarioTipo == "docente") usuarioPerfil = "PROFESSOR";
  else if (usuarioTipo == "admin") usuarioPerfil = "ADMIN";
  else usuarioPerfil = "MONITOR";

  podeGerenciarAula = (usuarioTipo == "docente" || usuarioTipo == "admin");
  usuarioTemAtraso = ((u["tem_atraso"] | 0) != 0);
  sessaoTtlMs = (unsigned long)(store.catalogo["ttl_sessao_min"] | 5) * 60000UL;
  atualizarEstadoAulaLocal();
  renovarAtividade();

  definirStatus("", false);
  bipeOk();
  pulsoLedRgb(false, true, false, 700);
  desenharTelaMenu();
}

// Devolucao Expressa direto na TELA_LOGIN (sem precisar passar cracha - LOG-03)
static bool tentarDevolucaoExpressa(const String& codigo, const String& origem) {
  if (!devExpressaAtiva()) return false;

  JsonObject it = buscarItemFisicoLocal(codigo);
  if (it.isNull()) return false;

  String est = it["estado"] | "disponivel";
  String rotulo = it["rotulo"] | codigo;

  if (est == "emprestado" || est == "removido_pendente") {
    String modAnterior = it["mod"] | "";
    int expIdAnterior = it["exp_id"] | 0;
    if (modAnterior == "bancada" && expIdAnterior != 0) {
      ajustarContadorAulaPorId(expIdAnterior, -1);
    }
    it["estado"] = (est == "removido_pendente") ? "removido" : "disponivel";
    it["resp"] = "";
    it["mod"] = "";
    it["exp_id"] = 0;
    store.salvarCatalogo();

    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    store.enfileirarEvento(cfg.deviceId.c_str(), "devolucao_expressa", "", payload, rtc, rtcOK);

    definirStatus("Devolvido: " + rotulo, false);
    bipeOk();
    pulsoLedRgb(false, true, false, 900);
    desenharTelaLogin();
    return true;
  }

  definirStatus(rotulo + " ja " + est + " (passe cracha p/ emprestar)", false, true);
  bipeAlerta();
  pulsoLedRgb(true, true, false, 700);
  desenharTelaLogin();
  return true;
}

static void processarCodigo(const String& codigo, const String& origem) {
  renovarAtividade();

  if (origem == "qr") {
    unsigned long agora = millis();
    if (codigo == ultimoQrProcessado && (agora - ultimoQrEm) < 2000UL) return;
    ultimoQrProcessado = codigo;
    ultimoQrEm = agora;
  }

  if (telaAtual == TELA_EMPRESTIMO) {
    // 1. Caixa controlada por quantidade
    JsonObject tq = buscarTipoQtdLocal(codigo);
    if (!tq.isNull()) {
      qtdCodigo = codigo;
      qtdOrigem = origem;
      qtdNome = tq["nome"] | codigo;
      qtdDisp = tq["disp"] | 0;
      qtdTotal = tq["tot"] | 0;
      qtdSel = 1;
      bipeCurto();
      desenharTelaQuantidade();
      return;
    }

    // 2. Item fisico individual
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (it.isNull()) {
      definirStatus("Item nao cadastrado: " + codigo, true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaEmprestimo();
      return;
    }

    String est = it["estado"] | "disponivel";
    String rotulo = it["rotulo"] | codigo;
    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    payload["modalidade"] = modoEmprestimo;

    // Aceita devolucao tanto de emprestado quanto de removido_pendente (SYNC-06)
    if (est == "emprestado" || est == "removido_pendente") {
      payload["operacao"] = "devolver";
      String modAnterior = it["mod"] | "";
      int expIdAnterior = it["exp_id"] | 0;
      if (modAnterior == "bancada" && expIdAnterior != 0) {
        ajustarContadorAulaPorId(expIdAnterior, -1);
      }
      it["estado"] = (est == "removido_pendente") ? "removido" : "disponivel";
      it["resp"] = "";
      it["mod"] = "";
      it["exp_id"] = 0;
      store.salvarCatalogo();
      store.enfileirarEvento(cfg.deviceId.c_str(), "movimentar", usuarioTag, payload, rtc, rtcOK);

      definirStatus("DEVOLVIDO: " + rotulo, false);
      bipeOk();
      pulsoLedRgb(false, true, false, 800);
    } else if (est == "disponivel") {
      atualizarEstadoAulaLocal();
      if (modoEmprestimo == "bancada" && !aulaAberta) {
        definirStatus(podeGerenciarAula ? "Inicie uma aula (menu AULA) para BANCADA"
                                        : "Nenhuma aula aberta. Peca ao professor.", true);
        bipeErro();
        pulsoLedRgb(true, false, false, 900);
        desenharTelaEmprestimo();
        return;
      }
      if (modoEmprestimo == "casa") {
        if (bloquearCasaAtrasadoAtivo() && usuarioTemAtraso) {
          definirStatus("Usuario com devolucao em atraso (CASA bloq.)", true);
          bipeErro();
          pulsoLedRgb(true, false, false, 900);
          desenharTelaEmprestimo();
          return;
        }
        if (!itemPermiteCasa(it)) {
          definirStatus(rotulo + " nao liberado para CASA", true);
          bipeErro();
          pulsoLedRgb(true, false, false, 900);
          desenharTelaEmprestimo();
          return;
        }
        if (!podeGerenciarAula && !monitorAutorizado) {
          definirStatus("Monitor precisa de autorizacao p/ CASA", true);
          bipeErro();
          pulsoLedRgb(true, false, false, 900);
          desenharTelaEmprestimo();
          return;
        }
      }

      payload["operacao"] = "emprestar";
      it["estado"] = "emprestado";
      it["resp"] = usuarioNome;
      it["mod"] = modoEmprestimo;
      if (modoEmprestimo == "bancada" && aulaAberta && aulaIdAtual != 0) {
        it["exp_id"] = aulaIdAtual;
        ajustarContadorAulaPorId(aulaIdAtual, +1);
      } else {
        it["exp_id"] = 0;
      }
      store.salvarCatalogo();
      store.enfileirarEvento(cfg.deviceId.c_str(), "movimentar", usuarioTag, payload, rtc, rtcOK);

      String msg = "EMPRESTADO (" + modoEmprestimo + "): " + rotulo;
      if (!podeGerenciarAula && !monitorAutorizado) msg += " [sem aut.]";
      definirStatus(msg, false);
      bipeOk();
      pulsoLedRgb(false, true, false, 800);
    } else {
      definirStatus(rotulo + " esta " + est, true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
    }
    desenharTelaEmprestimo();
  }
  else if (telaAtual == TELA_CAD_LER) {
    if (!podeGerenciarAula && !monitorAutorizado) {
      definirStatus("Monitor precisa de autorizacao para cadastrar", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaCadLer();
      return;
    }
    if (!store.temEspacoLivre()) {
      definirStatus("Memoria cheia! Sincronize antes de cadastrar", true);
      bipeErro();
      desenharTelaCadLer();
      return;
    }
    if (!buscarItemFisicoLocal(codigo).isNull() || !buscarTipoQtdLocal(codigo).isNull() || !buscarUsuarioPorTag(codigo).isNull()) {
      definirStatus("Codigo ja cadastrado: " + codigo, true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaCadLer();
      return;
    }
    int n = 1;
    for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
      if ((it["tipo_id"] | 0) == tipoSelecionadoId) n++;
    }
    // Evita colisao de rotulo se houve remocao anterior
    String rotulo = tipoSelecionadoNome + " #" + String(n);
    bool colide = true;
    while (colide) {
      colide = false;
      for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
        if (String(it["rotulo"] | "") == rotulo) {
          n++;
          rotulo = tipoSelecionadoNome + " #" + String(n);
          colide = true;
          break;
        }
      }
    }
    JsonObject t = buscarTipoPorId(tipoSelecionadoId);
    int permiteCasa = (!t.isNull() && !t["casa"].isNull()) ? (t["casa"] | 1) : 1;

    JsonObject novo = store.catalogo["itens"].as<JsonArray>().add<JsonObject>();
    novo["id"] = 0;
    novo["tipo_id"] = tipoSelecionadoId;
    novo["rotulo"] = rotulo;
    novo["nfc"] = (origem == "nfc") ? codigo : "";
    novo["qr"]  = (origem == "nfc") ? "" : codigo;
    novo["estado"] = "disponivel";
    novo["resp"] = "";
    novo["mod"] = "";
    novo["exp_id"] = 0;
    novo["casa"] = permiteCasa;
    store.salvarCatalogo();

    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    payload["tipo_id"] = tipoSelecionadoId;
    payload["rotulo"] = rotulo;
    store.enfileirarEvento(cfg.deviceId.c_str(), "cadastrar", usuarioTag, payload, rtc, rtcOK);

    definirStatus("Cadastrado: " + rotulo, false);
    bipeOk();
    pulsoLedRgb(false, true, false, 800);
    desenharTelaCadLer();
  }
  else if (telaAtual == TELA_OCORRENCIA) {
    if (!store.temEspacoLivre()) {
      definirStatus("Memoria cheia! Sincronize antes", true);
      bipeErro();
      desenharTelaOcorrencia();
      return;
    }
    if (tipoOcorrencia == "encontrado" && !podeGerenciarAula) {
      definirStatus("Apenas professor pode registrar ENCONTRADO", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaOcorrencia();
      return;
    }
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (it.isNull()) {
      definirStatus("Item nao cadastrado: " + codigo, true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaOcorrencia();
      return;
    }
    String est = it["estado"] | "disponivel";
    if (est == "removido" || est == "removido_pendente") {
      definirStatus("Item removido do inventario", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaOcorrencia();
      return;
    }
    if (tipoOcorrencia == "encontrado" && est != "perdido") {
      definirStatus("Item nao esta marcado como perdido", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaOcorrencia();
      return;
    }
    if (est == "perdido" && (tipoOcorrencia == "perdido" || tipoOcorrencia == "furto" || tipoOcorrencia == "danificado")) {
      definirStatus("Item ja marcado como perdido", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaOcorrencia();
      return;
    }
    if (!podeGerenciarAula && est == "emprestado" && String(it["resp"] | "") == usuarioNome &&
        (tipoOcorrencia == "danificado" || tipoOcorrencia == "perdido" || tipoOcorrencia == "furto")) {
      definirStatus("Peca ao professor para registrar perda/dano do seu item", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaOcorrencia();
      return;
    }
    if (est == "emprestado" && (tipoOcorrencia == "danificado" || tipoOcorrencia == "perdido" || tipoOcorrencia == "furto")) {
      if (String(it["mod"] | "") == "bancada" && (it["exp_id"] | 0) != 0) {
        ajustarContadorAulaPorId(it["exp_id"] | 0, -1);
      }
    }
    if (tipoOcorrencia == "danificado") it["estado"] = "manutencao";
    else if (tipoOcorrencia == "perdido" || tipoOcorrencia == "furto") it["estado"] = "perdido";
    else if (tipoOcorrencia == "encontrado") it["estado"] = "disponivel";
    it["resp"] = "";
    it["mod"] = "";
    it["exp_id"] = 0;
    store.salvarCatalogo();

    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    payload["tipo"] = tipoOcorrencia;
    payload["quantidade"] = 1;
    store.enfileirarEvento(cfg.deviceId.c_str(), "ocorrencia", usuarioTag, payload, rtc, rtcOK);

    definirStatus("Ocorrencia " + tipoOcorrencia + ": " + String(it["rotulo"] | codigo), false);
    bipeOk();
    pulsoLedRgb(false, true, false, 800);
    desenharTelaOcorrencia();
  }
  else if (telaAtual == TELA_CONFERENCIA && confAberta) {
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (it.isNull()) {
      definirStatus("Codigo nao cadastrado: " + codigo, true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaConferencia();
      return;
    }
    String est = it["estado"] | "disponivel";
    String rotulo = it["rotulo"] | codigo;
    if (est == "perdido") {
      definirStatus(rotulo + " esta PERDIDO (use Ocorrencia ENCON)", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaConferencia();
      return;
    }
    if (est == "removido") {
      definirStatus(rotulo + " foi removido do inventario", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaConferencia();
      return;
    }

    // Deduplicacao por id/codigo (nunca por rotulo - LOG-05 / SYNC-07)
    String chaveUnica = chaveConferenciaItem(it, codigo);
    String token = "|" + chaveUnica + "|";
    if (confLidosLista.indexOf(token) >= 0) {
      definirStatus("Ja lido: " + rotulo, false, true);
      bipeAlerta();
      desenharTelaConferencia();
      return;
    }

    confLidosLista += chaveUnica + "|";
    confLidos++;
    if (est == "emprestado" || est == "removido_pendente") {
      confEmp = max(0, confEmp - 1);
    }
    store.salvarConferencia(confAberta, confTotal, confLidos, confEmp, confLidosLista);

    JsonDocument payload;
    payload["codigo"] = codigo;
    payload["origem"] = origem;
    store.enfileirarEvento(cfg.deviceId.c_str(), "conferencia_ler", usuarioTag, payload, rtc, rtcOK);

    definirStatus(rotulo + " (" + String(confLidos) + "/" + String(confTotal) + ")", false);
    bipeOk();
    pulsoLedRgb(false, true, false, 500);
    desenharTelaConferencia();
  }
  else if (telaAtual == TELA_INVENTARIO) {
    JsonObject it = buscarItemFisicoLocal(codigo);
    if (!it.isNull()) {
      String r = String(it["rotulo"] | "") + ": " + String(it["estado"] | "");
      String resp = it["resp"] | "";
      if (resp.length() > 0) r += " (" + resp + ")";
      definirStatus(r, false);
      bipeCurto();
    } else {
      JsonObject tq = buscarTipoQtdLocal(codigo);
      if (!tq.isNull()) {
        definirStatus(String(tq["nome"] | "") + ": " + String(tq["disp"] | 0) + "/" + String(tq["tot"] | 0), false);
        bipeCurto();
      } else {
        definirStatus("Nao cadastrado: " + codigo, true);
        bipeErro();
      }
    }
    desenharTelaInventario();
  }
  else if (telaAtual == TELA_AULA_AUTORIZAR && origem == "nfc") {
    JsonObject mon = buscarUsuarioPorTag(codigo);
    if (mon.isNull() || String(mon["tipo"] | "") != "monitor") {
      definirStatus("Cracha nao pertence a um monitor", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaAutorizar();
      return;
    }

    bool relOk = false;
    long ttlAutSeg = (long)(store.catalogo["ttl_aut_h"] | 2) * 3600L;
    String expiraStr = store.formatarTimestamp(rtc, rtcOK, relOk, ttlAutSeg);

    JsonObject au = store.catalogo["autorizacoes"].as<JsonArray>().add<JsonObject>();
    au["monitor_id"] = mon["id"] | 0;
    au["autorizador_id"] = usuarioId;
    au["autorizador"] = usuarioNome;
    au["expira_em"] = expiraStr;
    store.salvarCatalogo();

    JsonDocument payload;
    payload["tag"] = codigo;
    store.enfileirarEvento(cfg.deviceId.c_str(), "aula_autorizar", usuarioTag, payload, rtc, rtcOK);

    definirStatus(String(mon["nome"] | "Monitor") + " autorizado!", false);
    bipeOk();
    pulsoLedRgb(false, true, false, 800);
    desenharTelaAutorizar();
  }
}

static void enviarMovimentacaoQuantidadeLocal(const char* operacao) {
  JsonObject tq = buscarTipoQtdLocal(qtdCodigo);
  if (tq.isNull()) {
    desenharTelaEmprestimo();
    return;
  }

  int disp = tq["disp"] | 0;
  int tot = tq["tot"] | 0;
  if (strcmp(operacao, "emprestar") == 0) {
    atualizarEstadoAulaLocal();
    if (modoEmprestimo == "casa") {
      if (bloquearCasaAtrasadoAtivo() && usuarioTemAtraso) {
        definirStatus("Usuario com devolucao em atraso (CASA bloq.)", true);
        bipeErro();
        pulsoLedRgb(true, false, false, 900);
        desenharTelaEmprestimo();
        return;
      }
      if (!tq["casa"].isNull() && (tq["casa"] | 1) == 0) {
        definirStatus(qtdNome + " nao liberado para CASA", true);
        bipeErro();
        pulsoLedRgb(true, false, false, 900);
        desenharTelaEmprestimo();
        return;
      }
      if (!podeGerenciarAula && !monitorAutorizado) {
        definirStatus("Monitor precisa de autorizacao p/ CASA", true);
        bipeErro();
        pulsoLedRgb(true, false, false, 900);
        desenharTelaEmprestimo();
        return;
      }
    }
    if (disp < qtdSel) {
      definirStatus("So ha " + String(disp) + " disponiveis", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
      desenharTelaEmprestimo();
      return;
    }
    tq["disp"] = disp - qtdSel;
  } else {
    if (disp + qtdSel > tot) {
      definirStatus("Devolucao excede total (" + String(tot) + ")", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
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
  store.enfileirarEvento(cfg.deviceId.c_str(), "movimentar", usuarioTag, payload, rtc, rtcOK);

  String acaoTxt = (strcmp(operacao, "emprestar") == 0) ? "EMPRESTADO " : "DEVOLVIDO ";
  definirStatus(acaoTxt + String(qtdSel) + "x " + qtdNome + " (" + String(tq["disp"] | 0) + "/" + String(tot) + ")", false);
  bipeOk();
  pulsoLedRgb(false, true, false, 800);
  desenharTelaEmprestimo();
}

static void encerrarAulaLocal(int nota) {
  int idAulaEncerrando = aulaIdAtual;

  JsonDocument payload;
  payload["decisao"] = aulaDecisao;
  if (nota >= 1 && nota <= 5) {
    payload["feedback"] = nota;
  } else {
    payload["feedback"] = nullptr; // POL-11: feedback opcional (pulado)
  }
  store.enfileirarEvento(cfg.deviceId.c_str(), "aula_encerrar", usuarioTag, payload, rtc, rtcOK);

  // SYNC-08: se encerrada com_pendencia, marca itens pendentes da aula como perdidos localmente
  if (aulaDecisao == "com_pendencia" && idAulaEncerrando != 0) {
    for (JsonObject it : store.catalogo["itens"].as<JsonArray>()) {
      if (String(it["estado"] | "") == "emprestado" && (it["exp_id"] | 0) == idAulaEncerrando) {
        it["estado"] = "perdido";
        it["resp"] = "";
        it["mod"] = "";
        it["exp_id"] = 0;
      }
    }
  }

  // Remove aula aberta e revoga autorizacoes do docente no cache local (BE-19)
  JsonArray aulas = store.catalogo["aulas"].as<JsonArray>();
  for (size_t i = 0; i < aulas.size(); i++) {
    if ((aulas[i]["docente_id"] | 0) == usuarioId) {
      aulas.remove(i);
      break;
    }
  }
  JsonArray auts = store.catalogo["autorizacoes"].as<JsonArray>();
  for (int i = (int)auts.size() - 1; i >= 0; i--) {
    int expAut = auts[i]["exp_id"] | 0;
    int autPor = auts[i]["autorizador_id"] | 0;
    if ((idAulaEncerrando != 0 && expAut == idAulaEncerrando) || (expAut == 0 && autPor == usuarioId)) {
      auts.remove(i);
    }
  }
  store.salvarCatalogo();

  if (nota >= 1 && nota <= 5) {
    definirStatus("Aula encerrada (nota " + String(nota) + "/5)", false);
  } else {
    definirStatus("Aula encerrada (sem avaliacao)", false);
  }
  bipeOk();
  pulsoLedRgb(false, true, false, 800);
  desenharTelaAula();
}

// =====================================================================
// TOUCHSCREEN BLINDADO (MEDIANA 3 AMOSTRAS + Z 450..3800 + RELEASE-DEBOUNCE)
// =====================================================================
static int mediana3(int a, int b, int c) {
  if (a > b) { int t = a; a = b; b = t; }
  if (b > c) { int t = b; b = c; c = t; }
  if (a > b) { int t = a; a = b; b = t; }
  return b;
}

static bool lerToqueRawFiltrado(int& rawX, int& rawY) {
  if (!ts.touched()) return false;

  int xs[3], ys[3];
  int validas = 0;
  for (int tentativa = 0; tentativa < 6 && validas < 3; tentativa++) {
    TS_Point p = ts.getPoint();
    if (p.z >= 450 && p.z <= 3800) {
      xs[validas] = p.x;
      ys[validas] = p.y;
      validas++;
    }
    if (validas < 3) delayMicroseconds(400);
  }
  if (validas < 3) return false;

  rawX = mediana3(xs[0], xs[1], xs[2]);
  rawY = mediana3(ys[0], ys[1], ys[2]);
  return true;
}

static void executarSincronizacaoCompletaManual() {
  definirStatus("Sincronizando...", false, true);
  desenharTelaLogin();

  if (WiFi.status() != WL_CONNECTED) {
    wifiUsandoSecundaria = false;
    iniciarConexaoWifiNaoBloqueante();
    unsigned long t0 = millis();
    while (WiFi.status() != WL_CONNECTED && (millis() - t0 < 4000UL)) {
      esp_task_wdt_reset();
      delay(50);
    }
  }

  if (WiFi.status() == WL_CONNECTED) {
    // Drena toda a fila em loop (ate 25 lotes por toque)
    int maxLotes = 25;
    while (store.pendentes > 0 && maxLotes-- > 0) {
      esp_task_wdt_reset();
      if (!sincronizarFila()) break;
    }
    bool snapOk = baixarSnapshot();
    enviarHeartbeat();
    if (store.pendentes == 0 && (snapOk || servidorOK)) {
      definirStatus("Sincronizado com sucesso!", false);
      bipeOk();
      pulsoLedRgb(false, true, false, 800);
    } else if (servidorOK) {
      definirStatus("Restam " + String(store.pendentes) + " pendente(s)", false, true);
      bipeAlerta();
    } else {
      definirStatus("Servidor inacessivel", true);
      bipeErro();
      pulsoLedRgb(true, false, false, 900);
    }
  } else {
    definirStatus("Sem Wi-Fi. Operando offline.", true);
    bipeErro();
    pulsoLedRgb(true, false, false, 900);
  }
  desenharTelaLogin();
}

static void processarToque() {
  unsigned long agora = millis();

  // Release-debounce: exige soltar o dedo por >= 80 ms antes do proximo clique
  if (touchAguardandoSoltar) {
    bool aindaTocando = false;
    if (ts.touched()) {
      TS_Point p = ts.getPoint();
      if (p.z >= 450 && p.z <= 3800) aindaTocando = true;
    }
    if (aindaTocando) {
      touchSoltoDesdeMs = 0;
      return;
    }
    if (touchSoltoDesdeMs == 0) {
      touchSoltoDesdeMs = agora;
      return;
    }
    if (agora - touchSoltoDesdeMs < 80UL) return;
    touchAguardandoSoltar = false;
    touchSoltoDesdeMs = 0;
  }

  int rawX = 0, rawY = 0;
  if (!lerToqueRawFiltrado(rawX, rawY)) return;

  touchAguardandoSoltar = true;
  touchSoltoDesdeMs = 0;

  // Se tela estava escurecida, primeiro toque apenas acorda o brilho (evita clique acidental!)
  if (backlightAtenuado) {
    registrarInteracaoFisica();
    bipeCurto();
    return;
  }
  registrarInteracaoFisica();

  // Calibracao de 4 pontos usa coordenadas RAW diretamente
  if (telaAtual == TELA_CAL_TOUCH) {
    calRawX[calStep] = rawX;
    calRawY[calStep] = rawY;
    bipeCurto();
    calStep++;
    if (calStep < 4) {
      desenharTelaCalTouch();
    } else {
      long rxL = ((long)calRawX[0] + (long)calRawX[2]) / 2L;
      long rxR = ((long)calRawX[1] + (long)calRawX[3]) / 2L;
      long ryT = ((long)calRawY[0] + (long)calRawY[1]) / 2L;
      long ryB = ((long)calRawY[2] + (long)calRawY[3]) / 2L;

      long minX = rxL - (rxR - rxL) * 20L / 280L;
      long maxX = rxR + (rxR - rxL) * 19L / 280L;
      long minY = ryT - (ryB - ryT) * 20L / 200L;
      long maxY = ryB + (ryB - ryT) * 19L / 200L;

      if (labs(maxX - minX) >= 800L && labs(maxY - minY) >= 800L) {
        cfg.touchMinX = (int)minX;
        cfg.touchMaxX = (int)maxX;
        cfg.touchMinY = (int)minY;
        cfg.touchMaxY = (int)maxY;
        cfg.touchCalibrado = true;
        salvarConfigNvs();
        bipeOk();
        pulsoLedRgb(false, true, false, 800);
        Serial.printf("[TOUCH] Calibrado: X=[%d..%d] Y=[%d..%d]\n",
                      cfg.touchMinX, cfg.touchMaxX, cfg.touchMinY, cfg.touchMaxY);
      } else {
        bipeErro();
        Serial.println("[TOUCH] Calibracao invalida descartada (pontos muito proximos).");
      }
      desenharTelaConfig();
    }
    return;
  }

  int x = constrain((int)map((long)rawX, (long)cfg.touchMinX, (long)cfg.touchMaxX, 0L, 319L), 0, 319);
  int y = constrain((int)map((long)rawY, (long)cfg.touchMinY, (long)cfg.touchMaxY, 0L, 239L), 0, 239);

  if (telaAtual == TELA_PORTAL) {
    if (dentro(x, y, 60, 194, 200, 38)) {
      bipeCurto();
      encerrarPortalCativo(false);
    }
    return;
  }

  if (telaAtual == TELA_CONFIG) {
    if (dentro(x, y, 10, 144, 145, 42)) {
      bipeCurto();
      iniciarPortalCativo();
    } else if (dentro(x, y, 165, 144, 145, 42)) {
      bipeCurto();
      iniciarCalibracaoTouch();
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      bipeCurto();
      desenharTelaLogin();
    }
    return;
  }

  if (telaAtual == TELA_LOGIN) {
    if (dentro(x, y, 192, 194, 118, 36)) {
      bipeCurto();
      executarSincronizacaoCompletaManual();
    }
    return;
  }

  renovarAtividade();

  if (telaAtual == TELA_MENU) {
    if (dentro(x, y, 250, 0, 70, 34)) {
      bipeCurto();
      encerrarSessaoLocal("");
      return;
    }
    if (dentro(x, y, 10, 56, 145, 52)) {
      bipeCurto();
      definirStatus("Pronto para leitura (NFC ou QR S3).", false);
      desenharTelaEmprestimo();
    } else if (dentro(x, y, 165, 56, 145, 52)) {
      bipeCurto();
      definirStatus("", false);
      desenharTelaAula();
    } else if (dentro(x, y, 10, 116, 145, 52)) {
      bipeCurto();
      definirStatus("Aproxime NFC/QR para consultar.", false);
      invPag = 0;
      desenharTelaInventario();
    } else if (dentro(x, y, 165, 116, 145, 52)) {
      bipeCurto();
      definirStatus("", false);
      tiposPag = 0;
      desenharTelaCadTipo();
    } else if (dentro(x, y, 10, 176, 145, 54)) {
      bipeCurto();
      definirStatus("Selecione o tipo e aproxime o item.", false);
      desenharTelaOcorrencia();
    } else if (dentro(x, y, 165, 176, 145, 54)) {
      bipeCurto();
      store.carregarConferencia(confAberta, confTotal, confLidos, confEmp, confLidosLista);
      definirStatus("", false);
      desenharTelaConferencia();
    }
  }
  else if (telaAtual == TELA_EMPRESTIMO) {
    if (dentro(x, y, 10, 40, 145, 38)) {
      bipeCurto();
      modoEmprestimo = "bancada";
      definirStatus("Modo: BANCADA", false);
      desenharTelaEmprestimo();
    } else if (dentro(x, y, 165, 40, 145, 38)) {
      bipeCurto();
      modoEmprestimo = "casa";
      definirStatus("Modo: CASA", false);
      desenharTelaEmprestimo();
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      bipeCurto();
      desenharTelaMenu();
    }
  }
  else if (telaAtual == TELA_QUANTIDADE) {
    if (dentro(x, y, 10, 82, 54, 42))         { bipeCurto(); qtdSel = max(1, qtdSel - 5); desenharTelaQuantidade(); }
    else if (dentro(x, y, 70, 82, 54, 42))    { bipeCurto(); qtdSel = max(1, qtdSel - 1); desenharTelaQuantidade(); }
    else if (dentro(x, y, 196, 82, 54, 42))   { bipeCurto(); qtdSel = min(max(1, qtdTotal), qtdSel + 1); desenharTelaQuantidade(); }
    else if (dentro(x, y, 256, 82, 54, 42))   { bipeCurto(); qtdSel = min(max(1, qtdTotal), qtdSel + 5); desenharTelaQuantidade(); }
    else if (dentro(x, y, 10, 138, 145, 44))  { enviarMovimentacaoQuantidadeLocal("emprestar"); }
    else if (dentro(x, y, 165, 138, 145, 44)) { enviarMovimentacaoQuantidadeLocal("devolver"); }
    else if (dentro(x, y, 180, 194, 130, 38)) { bipeCurto(); desenharTelaEmprestimo(); }
  }
  else if (telaAtual == TELA_AULA) {
    if (podeGerenciarAula && !aulaAberta && dentro(x, y, 10, 114, 300, 40)) {
      bool relOk = false;
      String ts = store.formatarTimestamp(rtc, rtcOK, relOk);
      int idLocal = proximoIdAulaLocal--;
      JsonObject nova = store.catalogo["aulas"].as<JsonArray>().add<JsonObject>();
      nova["id"] = idLocal;
      nova["docente_id"] = usuarioId;
      nova["nome"] = usuarioNome + " - " + ts.substring(0, 16);
      nova["itens_abertos"] = 0;
      store.salvarCatalogo();

      JsonDocument payload;
      store.enfileirarEvento(cfg.deviceId.c_str(), "aula_iniciar", usuarioTag, payload, rtc, rtcOK);
      definirStatus("Aula iniciada!", false);
      bipeOk();
      pulsoLedRgb(false, true, false, 800);
      desenharTelaAula();
    } else if (podeGerenciarAula && aulaAberta && dentro(x, y, 10, 114, 145, 40)) {
      bipeCurto();
      definirStatus("Aguardando cracha do monitor...", false, true);
      desenharTelaAutorizar();
    } else if (podeGerenciarAula && aulaAberta && dentro(x, y, 165, 114, 145, 40)) {
      bipeCurto();
      atualizarEstadoAulaLocal();
      definirStatus("", false);
      if (aulaItensAbertos > 0) {
        aulaPendencias = aulaItensAbertos;
        desenharTelaDecisaoAula();
      } else {
        aulaDecisao = "sem_pendencia";
        desenharTelaFeedback();
      }
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      bipeCurto();
      desenharTelaMenu();
    }
  }
  else if (telaAtual == TELA_AULA_AUTORIZAR) {
    if (dentro(x, y, 180, 194, 130, 38)) {
      bipeCurto();
      definirStatus("", false);
      desenharTelaAula();
    }
  }
  else if (telaAtual == TELA_AULA_DECISAO) {
    if (dentro(x, y, 10, 86, 300, 44)) {
      bipeCurto();
      aulaDecisao = "devolver_depois";
      desenharTelaFeedback();
    } else if (dentro(x, y, 10, 138, 300, 44)) {
      bipeCurto();
      aulaDecisao = "com_pendencia";
      desenharTelaFeedback();
    } else if (dentro(x, y, 180, 194, 130, 38)) {
      bipeCurto();
      desenharTelaAula();
    }
  }
  else if (telaAtual == TELA_AULA_FEEDBACK) {
    for (int i = 0; i < 5; i++) {
      if (dentro(x, y, 10 + i * 61, 76, 56, 56)) {
        encerrarAulaLocal(i + 1);
        return;
      }
    }
    bool fbObrig = flagConfigSnapshot("feedback_obrigatorio", false);
    if (!fbObrig && dentro(x, y, 10, 194, 145, 38)) {
      encerrarAulaLocal(0); // PULAR (feedback opcional)
    } else if (dentro(x, y, fbObrig ? 85 : 165, 194, 150, 38)) {
      bipeCurto();
      desenharTelaAula();
    }
  }
  else if (telaAtual == TELA_INVENTARIO) {
    if (dentro(x, y, 10, 194, 85, 38) && invPag > 0)                    { bipeCurto(); invPag--; desenharTelaInventario(); }
    else if (dentro(x, y, 102, 194, 92, 38) && invPag + 1 < invPaginas) { bipeCurto(); invPag++; desenharTelaInventario(); }
    else if (dentro(x, y, 202, 194, 108, 38))                           { bipeCurto(); desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_CAD_TIPO) {
    int inicio = tiposPag * 4;
    int idx = 0, slot = 0;
    for (JsonObject t : store.catalogo["tipos"].as<JsonArray>()) {
      if ((t["qtd"] | 0) != 0) continue;
      if (idx >= inicio && slot < 4) {
        if (dentro(x, y, 10, 40 + slot * 36, 300, 30)) {
          bipeCurto();
          tipoSelecionadoId = t["id"] | 0;
          tipoSelecionadoNome = t["nome"] | "";
          definirStatus("Aguardando leitura...", false, true);
          desenharTelaCadLer();
          return;
        }
        slot++;
      }
      idx++;
    }
    if (dentro(x, y, 10, 194, 85, 38) && tiposPag > 0)                      { bipeCurto(); tiposPag--; desenharTelaCadTipo(); }
    else if (dentro(x, y, 102, 194, 92, 38) && tiposPag + 1 < tiposPaginas) { bipeCurto(); tiposPag++; desenharTelaCadTipo(); }
    else if (dentro(x, y, 202, 194, 108, 38))                               { bipeCurto(); desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_CAD_LER) {
    if (dentro(x, y, 10, 194, 150, 38))       { bipeCurto(); desenharTelaCadTipo(); }
    else if (dentro(x, y, 170, 194, 140, 38)) { bipeCurto(); desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_OCORRENCIA) {
    if (dentro(x, y, 10, 38, 72, 34))         { bipeCurto(); tipoOcorrencia = "danificado"; desenharTelaOcorrencia(); }
    else if (dentro(x, y, 86, 38, 72, 34))    { bipeCurto(); tipoOcorrencia = "perdido";    desenharTelaOcorrencia(); }
    else if (dentro(x, y, 162, 38, 72, 34))   { bipeCurto(); tipoOcorrencia = "encontrado"; desenharTelaOcorrencia(); }
    else if (dentro(x, y, 238, 38, 72, 34))   { bipeCurto(); tipoOcorrencia = "furto";      desenharTelaOcorrencia(); }
    else if (dentro(x, y, 180, 194, 130, 38)) { bipeCurto(); desenharTelaMenu(); }
  }
  else if (telaAtual == TELA_CONFERENCIA) {
    if (!confAberta && dentro(x, y, 10, 80, 300, 44)) {
      if (!podeGerenciarAula && !monitorAutorizado) {
        definirStatus("Monitor precisa de autorizacao para conferencia", true);
        bipeErro();
        desenharTelaConferencia();
        return;
      }
      if (!store.temEspacoLivre()) {
        definirStatus("Memoria cheia! Sincronize antes", true);
        bipeErro();
        desenharTelaConferencia();
        return;
      }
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
      store.salvarConferencia(confAberta, confTotal, confLidos, confEmp, confLidosLista);

      JsonDocument payload;
      store.enfileirarEvento(cfg.deviceId.c_str(), "conferencia_iniciar", usuarioTag, payload, rtc, rtcOK);
      definirStatus("Conferencia iniciada!", false);
      bipeOk();
      desenharTelaConferencia();
    } else if (confAberta && dentro(x, y, 10, 194, 150, 38)) {
      if (!podeGerenciarAula && !monitorAutorizado) {
        definirStatus("Monitor precisa de autorizacao para encerrar", true);
        bipeErro();
        desenharTelaConferencia();
        return;
      }
      confAberta = false;
      store.salvarConferencia(false, 0, 0, 0, "|");

      JsonDocument payload;
      store.enfileirarEvento(cfg.deviceId.c_str(), "conferencia_encerrar", usuarioTag, payload, rtc, rtcOK);
      definirStatus("Encerrada: " + String(confLidos) + "/" + String(confTotal) + " lidos", false);
      bipeOk();
      desenharTelaConferencia();
    } else if (dentro(x, y, 170, 194, 140, 38)) {
      bipeCurto();
      desenharTelaMenu();
    }
  }
}

// =====================================================================
// LINK SERIAL 1-FIO S3 -> CYD (Serial2 RX GPIO 35) + SIMULADOR OPCIONAL
// =====================================================================
static bool telaAceitaQR() {
  return telaAtual == TELA_EMPRESTIMO ||
         telaAtual == TELA_CAD_LER ||
         telaAtual == TELA_OCORRENCIA ||
         telaAtual == TELA_INVENTARIO ||
         (telaAtual == TELA_CONFERENCIA && confAberta);
}

static void verificarLinkS3() {
  int lidosCiclo = 0;
  while (Serial2.available() > 0 && lidosCiclo < 256) {
    char c = (char)Serial2.read();
    lidosCiclo++;

    if (c == '\r') continue;
    if (c == '\n') {
      if (s3LineLen > 0) {
        s3LineBuf[s3LineLen] = '\0';
        struct DexLinkFrame frame;
        if (dexLinkValidarLinha(s3LineBuf, &frame)) {
          s3UltimoHbMs = millis();
          if (frame.type == DEX_LINK_HB) {
            s3CamOk = frame.camOk;
            s3Frames = frame.frames;
            s3TempC = frame.tempC;
          } else if (frame.type == DEX_LINK_QR) {
            unsigned long agora = millis();
            bool dupSeq = (frame.seq == s3UltimaSeq && (agora - s3UltimoQrMs) < 2000UL);
            if (!dupSeq) {
              s3UltimaSeq = frame.seq;
              s3UltimoQrMs = agora;
              registrarInteracaoFisica();
              String codigo = String(frame.codigo);
              Serial.printf("[S3-LINK] QR #%lu: %s\n", (unsigned long)frame.seq, frame.codigo);
              if (telaAtual == TELA_LOGIN) {
                tentarDevolucaoExpressa(codigo, "qr");
              } else if (telaAceitaQR()) {
                processarCodigo(codigo, "qr");
              }
            }
          }
        }
        s3LineLen = 0;
      }
      continue;
    }

    if (c == '$') {
      s3LineLen = 0; // ressincroniza inicio de frame
    }
    if (s3LineLen < (DEX_LINK_MAX_LINE - 1U)) {
      s3LineBuf[s3LineLen++] = c;
    } else {
      s3LineLen = 0; // descarta linha estourada
    }
  }

  bool ativoAgora = s3LinkAtivo();
  if (ativoAgora != s3LinkEraAtivo) {
    s3LinkEraAtivo = ativoAgora;
    if (telaAtual == TELA_LOGIN) desenharRodapeLogin();
  }
}

static void verificarSimuladorWeb() {
  if (!servidorOK || WiFi.status() != WL_CONNECTED) return;
  if (!(telaAceitaQR() || (telaAtual == TELA_LOGIN && devExpressaAtiva()))) return;
  if (millis() - ultimoPollQR < POLL_QR_MS) return;
  ultimoPollQR = millis();

  String respStr;
  int code = httpChamar("GET", "/api/kiosk/leitura", "", respStr);
  if (code == 200) {
    JsonDocument doc;
    if (!deserializeJson(doc, respStr) && doc["codigo"].is<const char*>()) {
      String codigo = doc["codigo"].as<const char*>();
      codigo.trim();
      if (codigo.length() > 0) {
        String orig = doc["origem"] | "qr";
        if (telaAtual == TELA_LOGIN) {
          tentarDevolucaoExpressa(codigo, orig);
        } else if (telaAceitaQR()) {
          processarCodigo(codigo, orig);
        }
      }
    }
  }
}

// =====================================================================
// BOTAO FISICO BOOT (GPIO 0): SEGURAR 3 s ABRE MANUTENCAO / CANCELA CAL
// =====================================================================
static void verificarBotaoBoot() {
  bool pressionado = (digitalRead(BTN_CONFIG_PIN) == LOW);
  unsigned long agora = millis();

  if (pressionado) {
    if (!bootBtnPressionado) {
      bootBtnPressionado = true;
      bootBtnInicioMs = agora;
      bootBtnDisparado = false;
    } else if (!bootBtnDisparado) {
      if (telaAtual == TELA_CAL_TOUCH && (agora - bootBtnInicioMs >= 120UL)) {
        bootBtnDisparado = true;
        bipeCurto();
        desenharTelaConfig();
      } else if (telaAtual != TELA_CONFIG && telaAtual != TELA_PORTAL && telaAtual != TELA_CAL_TOUCH &&
                 (agora - bootBtnInicioMs >= 3000UL)) {
        bootBtnDisparado = true;
        registrarInteracaoFisica();
        resetarEstadoSessaoMemoria();
        bipeAlerta();
        desenharTelaConfig();
      }
    }
  } else {
    bootBtnPressionado = false;
    bootBtnDisparado = false;
  }
}

// =====================================================================
// SETUP & LOOP
// =====================================================================
void setup() {
  Serial.begin(115200);
  Serial.printf("\n[DEX0199] Terminal Kiosk CYD v%s\n", FW_VERSION);

  pinMode(BTN_CONFIG_PIN, INPUT_PULLUP);
  configurarLedRgb();
  configurarAudio();

  carregarConfigNvs();

  tft.init();
  tft.setRotation(1);
  // Configura PWM de backlight APOS tft.init() para evitar que pinMode() do TFT_eSPI desconecte o LEDC
  configurarBacklightPwm();
  tft.fillScreen(COR_FUNDO);
  desenharCabecalho("INICIANDO...");
  tft.setTextColor(COR_BRANCO, COR_FUNDO);
  tft.setTextSize(1);
  tft.setCursor(12, 50);
  tft.print("Montando LittleFS, Touch, NFC, RTC e Link S3...");

  store.begin();
  store.carregarConferencia(confAberta, confTotal, confLidos, confEmp, confLidosLista);
  sessaoTtlMs = (unsigned long)(store.catalogo["ttl_sessao_min"] | 5) * 60000UL;

  // Touch XPT2046 em VSPI (display usa HSPI via USE_HSPI_PORT em User_Setup.h)
  touchSPI.begin(XPT2046_CLK, XPT2046_MISO, XPT2046_MOSI, XPT2046_CS);
  ts.begin(touchSPI);
  ts.setRotation(1);

  // Link Serial 1-fio da ESP32-S3-CAM no conector P3 (GPIO 35 RX)
  Serial2.begin(S3_LINK_BAUD, SERIAL_8N1, S3_UART_RX_PIN, -1);

  // Barramento I2C externo (CN1: PN532 + DS3231) com recovery de 9 pulsos
  inicializarI2CePerifericos(false);

  // Wi-Fi nao-bloqueante
  configurarWifiEventos();
  iniciarConexaoWifiNaoBloqueante();

  inicializarWatchdog();
  bipeCurto();
  desenharTelaLogin();
}

void loop() {
  esp_task_wdt_reset();
  verificarBotaoBoot();
  atualizarDimmerBacklight();
  atualizarLedRgbStandby();

  // Modo Portal Cativo de provisionamento (bloqueia operacao normal enquanto aberto)
  if (portalAtivo) {
    portalDns.processNextRequest();
    portalWeb.handleClient();
    processarToque();
    if (portalSalvarSolicitado) {
      delay(250);
      encerrarPortalCativo(true);
    } else if (millis() - portalInicioMs >= PORTAL_TIMEOUT_MS) {
      encerrarPortalCativo(false);
    }
    delay(2);
    return;
  }

  // Timeout de seguranca da tela de calibracao de touch (45 s)
  if (telaAtual == TELA_CAL_TOUCH) {
    processarToque();
    if (millis() - calInicioMs >= 45000UL) {
      desenharTelaConfig();
    }
    delay(5);
    return;
  }

  // 1. Prioridade maxima: interface fisica (Touch, Link Serial S3, NFC)
  processarToque();
  verificarLinkS3();

  unsigned long agora = millis();

  // Polling NFC rapido a cada 150 ms (cooldown de 1200 ms apenas para a MESMA tag)
  if (nfcOK && telaAtual != TELA_CONFIG && (agora - ultimaPollNFC >= NFC_POLL_MS)) {
    ultimaPollNFC = agora;
    uint8_t uid[10];
    uint8_t uidLen = 0;
    if (nfc.readPassiveTargetID(PN532_MIFARE_ISO14443A, uid, &uidLen, 25) &&
        uidLen > 0 && uidLen <= sizeof(uid)) {
      String uidTxt = formatarUID(uid, uidLen);
      unsigned long agoraNfc = millis();
      bool mesmaTagEmCooldown = (uidTxt == ultimaTagNfc) && ((agoraNfc - ultimaTagNfcMs) < NFC_COOLDOWN_MS);
      if (!mesmaTagEmCooldown) {
        ultimaTagNfc = uidTxt;
        ultimaTagNfcMs = agoraNfc;
        registrarInteracaoFisica();
        Serial.println("[NFC] Tag lida: " + uidTxt);

        if (telaAtual == TELA_LOGIN) {
          if (!buscarUsuarioPorTag(uidTxt).isNull()) {
            realizarLoginLocal(uidTxt);
          } else if (!tentarDevolucaoExpressa(uidTxt, "nfc")) {
            realizarLoginLocal(uidTxt); // mostra erro com UID para cadastro
          }
        } else {
          // FW-17: troca rapida de usuario ao aproximar cracha de outro usuario
          JsonObject outroU = (telaAtual != TELA_AULA_AUTORIZAR) ? buscarUsuarioPorTag(uidTxt) : JsonObject();
          if (!outroU.isNull() && (outroU["id"] | 0) != usuarioId) {
            Serial.println("[NFC] Troca rapida de usuario detectada!");
            realizarLoginLocal(uidTxt);
          } else {
            processarCodigo(uidTxt, "nfc");
          }
        }
      }
    }
  } else if (!nfcOK && (agora - ultimaTentativaI2C >= NFC_RECOVERY_MS)) {
    // Recovery automatico de I2C/PN532 caso desconectado ou travado (ELE-08 / FW-13)
    ultimaTentativaI2C = agora;
    inicializarI2CePerifericos(true);
    if (nfcOK && telaAtual == TELA_LOGIN) desenharRodapeLogin();
  }

  // 2. Expiracao local da sessao (FIX FW-01: captura millis() IMEDIATAMENTE antes; imune a wraparound)
  unsigned long agoraSessao = millis();
  if (telaAtual != TELA_LOGIN && telaAtual != TELA_CONFIG &&
      telaAtual != TELA_PORTAL && telaAtual != TELA_CAL_TOUCH &&
      ((long)(agoraSessao - inicioAtividade) > (long)sessaoTtlMs)) {
    bipeAlerta();
    encerrarSessaoLocal("Sessao expirada por inatividade.", false, true);
  }

  // 3. Atualizacao periodica do relogio RTC HH:MM na tela de login (a cada 30 s - FW-17)
  if (telaAtual == TELA_LOGIN && (millis() - ultimoRelogioLogin >= CLOCK_REFRESH_MS)) {
    ultimoRelogioLogin = millis();
    desenharRodapeLogin();
  }

  // 4. Sincronizacao automatica e reconexao Wi-Fi nao-bloqueante
  if (wifiRecemConectou) {
    wifiRecemConectou = false;
    Serial.println("[WiFi] Conectado! IP: " + WiFi.localIP().toString());
    int maxLotes = 10;
    while (store.pendentes > 0 && maxLotes-- > 0) {
      esp_task_wdt_reset();
      if (!sincronizarFila()) break;
    }
    esp_task_wdt_reset();
    baixarSnapshot();
    esp_task_wdt_reset();
    enviarHeartbeat();
    unsigned long agoraSync = millis();
    ultimoSync = agoraSync;
    ultimoSnapshot = agoraSync;
    ultimoHeartbeat = agoraSync;
    if (telaAtual == TELA_LOGIN) desenharTelaLogin();
  }

  agora = millis();
  if (WiFi.status() != WL_CONNECTED) {
    servidorOK = false;
    if (agora - ultimoRetryWifi >= WIFI_RETRY_MS) {
      ultimoRetryWifi = agora;
      iniciarConexaoWifiNaoBloqueante();
    }
  } else {
    // Executa no maximo 1 tarefa HTTP periodica por iteracao para nao estourar o WDT (20 s)
    if (store.pendentes > 0 && (agora - ultimoSync >= SYNC_INTERVAL_MS)) {
      ultimoSync = agora;
      if (sincronizarFila() && store.pendentes == 0) {
        esp_task_wdt_reset();
        baixarSnapshot();
        if (telaAtual == TELA_LOGIN) desenharTelaLogin();
      }
    } else if (store.pendentes == 0 && (agora - ultimoSnapshot >= SNAPSHOT_INTERVAL_MS)) {
      ultimoSnapshot = agora;
      baixarSnapshot();
    } else if (agora - ultimoHeartbeat >= HEARTBEAT_MS) {
      ultimoHeartbeat = agora;
      enviarHeartbeat();
    } else {
      verificarSimuladorWeb();
    }
  }

  delay(2);
}
