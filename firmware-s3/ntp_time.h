#pragma once

#include <Arduino.h>
#include <time.h>

struct NtpStatus {
  bool enabled = false;
  bool timeSynced = false;
  bool fallbackDnsApplied = false;
  String dnsServer = "0.0.0.0";
  String ntpServer = "";
  String isoTime = "";
  time_t epoch = 0;
};

class NtpTimeManager {
public:
  void begin(bool enableNtp,
             const char *defaultNtpServer,
             const char *tzInfo,
             bool enableFallbackDns,
             const char *fallbackDns1,
             const char *fallbackDns2);

  void update();
  bool isSynced() const;
  time_t nowEpoch() const;
  String iso8601() const;
  NtpStatus status() const;

private:
  void applyFallbackDnsIfNeeded();
  void startSntp();

  bool enabled_ = false;
  bool enableFallbackDns_ = false;
  bool fallbackDnsApplied_ = false;
  bool sntpStarted_ = false;
  bool synced_ = false;

  String defaultNtpServer_ = "pool.ntp.org";
  String tzInfo_ = "BRT3";
  String fallbackDns1_ = "8.8.8.8";
  String fallbackDns2_ = "1.1.1.1";
};