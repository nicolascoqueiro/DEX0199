#include "ntp_time.h"

#include <WiFi.h>
#include "esp_sntp.h"

void NtpTimeManager::begin(bool enableNtp,
                           const char *defaultNtpServer,
                           const char *tzInfo,
                           bool enableFallbackDns,
                           const char *fallbackDns1,
                           const char *fallbackDns2) {
  enabled_ = enableNtp;
  enableFallbackDns_ = enableFallbackDns;
  fallbackDnsApplied_ = false;
  sntpStarted_ = false;
  synced_ = false;

  if (defaultNtpServer && defaultNtpServer[0] != '\0') {
    defaultNtpServer_ = defaultNtpServer;
  }
  if (tzInfo && tzInfo[0] != '\0') {
    tzInfo_ = tzInfo;
  }
  if (fallbackDns1 && fallbackDns1[0] != '\0') {
    fallbackDns1_ = fallbackDns1;
  }
  if (fallbackDns2 && fallbackDns2[0] != '\0') {
    fallbackDns2_ = fallbackDns2;
  }

  setenv("TZ", tzInfo_.c_str(), 1);
  tzset();

  if (!enabled_) {
    Serial.println("[NTP] Desabilitado via #define.");
    return;
  }

  if (WiFi.status() == WL_CONNECTED) {
    applyFallbackDnsIfNeeded();
    startSntp();
  }
}

void NtpTimeManager::applyFallbackDnsIfNeeded() {
  if (!enableFallbackDns_ || fallbackDnsApplied_) {
    return;
  }

  IPAddress currentDns = WiFi.dnsIP(0);
  if (currentDns == INADDR_NONE || currentDns == IPAddress(0, 0, 0, 0)) {
    IPAddress dns1;
    IPAddress dns2(0, 0, 0, 0);

    if (dns1.fromString(fallbackDns1_)) {
      dns2.fromString(fallbackDns2_);
      // Mantem IP, gateway e subnet obtidos via DHCP; ajusta apenas DNS
      if (WiFi.config(WiFi.localIP(), WiFi.gatewayIP(), WiFi.subnetMask(), dns1, dns2)) {
        fallbackDnsApplied_ = true;
        Serial.printf("[NTP/DNS] DHCP sem DNS; aplicado DNS padrao: %s\n", dns1.toString().c_str());
      } else {
        Serial.println("[NTP/DNS] Falha ao aplicar DNS padrao.");
      }
    }
  }
}

void NtpTimeManager::startSntp() {
  if (!enabled_ || sntpStarted_) {
    return;
  }

  // Prioriza NTP via DHCP quando fornecido pela rede, com fallback para servidor padrao
  esp_sntp_servermode_dhcp(1);
  configTzTime(tzInfo_.c_str(), defaultNtpServer_.c_str());
  sntpStarted_ = true;

  Serial.printf("[NTP] Iniciado (DHCP preferencial + fallback '%s', TZ='%s').\n",
                defaultNtpServer_.c_str(), tzInfo_.c_str());
}

void NtpTimeManager::update() {
  if (!enabled_) {
    synced_ = false;
    return;
  }

  if (WiFi.status() == WL_CONNECTED) {
    applyFallbackDnsIfNeeded();
    if (!sntpStarted_) {
      startSntp();
    }
  }

  struct tm timeinfo {};
  if (getLocalTime(&timeinfo, 10)) {
    // Ano >= 2024 indica sincronizacao real (evita epoch zerado 1970)
    synced_ = (timeinfo.tm_year + 1900) >= 2024;
  } else {
    synced_ = false;
  }
}

bool NtpTimeManager::isSynced() const {
  return synced_;
}

time_t NtpTimeManager::nowEpoch() const {
  if (!synced_) {
    return 0;
  }
  time_t t = 0;
  time(&t);
  return t;
}

String NtpTimeManager::iso8601() const {
  if (!synced_) {
    return "";
  }
  struct tm timeinfo {};
  if (!getLocalTime(&timeinfo, 10)) {
    return "";
  }
  char buf[32];
  strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%S", &timeinfo);
  return String(buf);
}

NtpStatus NtpTimeManager::status() const {
  NtpStatus st;
  st.enabled = enabled_;
  st.timeSynced = synced_;
  st.fallbackDnsApplied = fallbackDnsApplied_;
  st.dnsServer = WiFi.dnsIP(0).toString();

  const char *srv0 = esp_sntp_getservername(0);
  if (srv0 && srv0[0] != '\0') {
    st.ntpServer = srv0;
  } else {
    ip_addr_t addr = esp_sntp_getserver(0);
    if (!ip_addr_isany(&addr)) {
      st.ntpServer = ipaddr_ntoa(&addr);
    } else {
      st.ntpServer = defaultNtpServer_;
    }
  }

  st.epoch = nowEpoch();
  st.isoTime = iso8601();
  return st;
}