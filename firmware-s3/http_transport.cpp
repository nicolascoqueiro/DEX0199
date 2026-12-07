#include "http_transport.h"

#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>

void HttpTransport::begin(const HttpTransportConfig &cfg) {
  cfg_ = cfg;
}

HttpPostResult HttpTransport::sendOnce(const char *scheme,
                                       uint16_t port,
                                       const String &path,
                                       const String &jsonBody) const {
  HttpPostResult res;
  res.usedScheme = scheme;

  HTTPClient http;
  String url = String(scheme) + "://" + cfg_.host + ":" + String(port) + path;
  http.setTimeout(cfg_.timeoutMs);

  bool begun = false;
  WiFiClientSecure secureClient;

  if (strcmp(scheme, "https") == 0) {
    if (cfg_.allowInsecureTls) {
      secureClient.setInsecure();
    }
    begun = http.begin(secureClient, url);
  } else {
    begun = http.begin(url);
  }

  if (!begun) {
    res.httpCode = -1;
    res.response = "Falha http.begin";
    return res;
  }

  http.addHeader("Content-Type", "application/json");
  if (cfg_.apiKey.length() > 0) {
    http.addHeader("X-Api-Key", cfg_.apiKey);
  }
  if (cfg_.deviceId.length() > 0) {
    http.addHeader("X-Dispositivo", cfg_.deviceId);
  }

  res.httpCode = http.POST(jsonBody);
  res.response = (res.httpCode > 0) ? http.getString() : http.errorToString(res.httpCode);
  res.ok = (res.httpCode == 200);
  http.end();

  return res;
}

HttpPostResult HttpTransport::postJson(const String &path, const String &jsonBody) const {
  HttpPostResult res;

  if (WiFi.status() != WL_CONNECTED) {
    res.httpCode = 0;
    res.response = "WiFi desconectado";
    return res;
  }

  if (cfg_.httpsFirst) {
    res = sendOnce("https", cfg_.httpsPort, path, jsonBody);
    if (res.ok) {
      return res;
    }
    // Só cai para HTTP se não houve resposta HTTP válida (erro de socket/TLS)
    if (cfg_.httpFallback && res.httpCode <= 0) {
      return sendOnce("http", cfg_.httpPort, path, jsonBody);
    }
    return res;
  }

  return sendOnce("http", cfg_.httpPort, path, jsonBody);
}