#pragma once
#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <esp_system.h>
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "example.h"
#endif

String bootId;

void connectNetwork() {
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  bootId = String(esp_random(), HEX) + "-" + String(esp_random(), HEX);
}

bool sendSample(String body) {
  if (WiFi.status() != WL_CONNECTED) return false;
  HTTPClient http;
  WiFiClient plain;
  WiFiClientSecure tls;
  String server = SERVER;
  bool ok = false;
  if (server.startsWith("https://")) {
    tls.setCACert(ROOT_CA);
    ok = http.begin(tls, server + API_PATH);
  } else if (server.startsWith("http://") && LAB_HTTP) {
    ok = http.begin(plain, server + API_PATH);
  }
  if (!ok) return false;
  http.setConnectTimeout(2500);
  http.setTimeout(3000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-IOT-API-KEY", DEVICE_KEY);
  int status = http.POST(body);
  http.end();
  Serial.printf("Upload HTTP %d\n", status);
  return status == 201 || status == 200;
}
