#pragma once

#include <Arduino.h>

struct HttpTransportConfig {
  String host = "";
  uint16_t httpPort = 80;
  uint16_t httpsPort = 443;
  String apiKey = "";
  String deviceId = "";
  uint32_t timeoutMs = 4000;
  bool httpsFirst = true;
  bool httpFallback = true;
  bool allowInsecureTls = true;
};

struct HttpPostResult {
  bool ok = false;
  int httpCode = 0;
  String usedScheme = "";
  String response = "";
};

class HttpTransport {
public:
  void begin(const HttpTransportConfig &cfg);
  HttpPostResult postJson(const String &path, const String &jsonBody) const;

private:
  HttpPostResult sendOnce(const char *scheme, uint16_t port, const String &path, const String &jsonBody) const;
  HttpTransportConfig cfg_;
};