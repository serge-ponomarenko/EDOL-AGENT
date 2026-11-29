#include <cassert>
#include <iostream>
#include "mqtt/BambuMqttClient.h"
#include "config/ConfigManager.h"

FakeSerial Serial;
FakeSocket socketState;
FakeMqttState mqttState;
uint32_t fakeMillis = 0;
String ConfigManager::getBambuPrinterHost() { return "192.0.2.10"; }
uint16_t ConfigManager::getBambuMqttPort() { return 8883; }
String ConfigManager::getBambuPrinterSerial() { return "fixture-printer"; }
String ConfigManager::getBambuAccessCode() { return "fixture-access"; }
String ConfigManager::getEdolAgentId() { return "fixture-agent"; }
unsigned reports = 0;
void report(const char *, const byte *, unsigned) { ++reports; }

int main()
{
    BambuMqttClient client;
    client.setMessageHandler(report);
    assert(mqttState.socketTimeout == 2);
    assert(fakeConfiguredTimeoutSeconds() == 2);
    assert(fakeConfiguredHandshakeSeconds() == 3);
    assert(!client.isHealthy());
    assert(client.connect());
    assert(!client.isHealthy()); // CONNACK is not printer telemetry, including at millis() == 0.
    mqttState.hasMessage = true;
    mqttState.topic = "device/foreign/report";
    mqttState.payload = "{}";
    client.loop();
    assert(!client.isHealthy() && reports == 0);
    mqttState.topic = "device/fixture-printer/report";
    mqttState.hasMessage = true;
    mqttState.payload = "";
    client.loop();
    assert(!client.isHealthy());
    mqttState.hasMessage = true;
    mqttState.payload = "{\"print\":{}}";
    client.loop();
    assert(client.isHealthy() && reports == 1);
    fakeMillis = 60000;
    assert(!client.isHealthy());
    client.disconnect();
    assert(client.connect() && !client.isHealthy());
    client.disconnect();
    mqttState.subscribeOk = false;
    assert(!client.connect() && !client.isConnected());
    mqttState.subscribeOk = true;
    assert(client.connect());
    client.disconnect();
    Serial.output.clear();
    mqttState.connectOk = false;
    mqttState.connectDelayMs = 7000;
    fakeMillis += 30000;
    client.reconnectIfNeeded();
    unsigned attempts = mqttState.connects;
    fakeMillis += 29999;
    client.reconnectIfNeeded();
    assert(mqttState.connects == attempts); // Cooldown starts AFTER the simulated failed attempt.
    ++fakeMillis;
    client.reconnectIfNeeded();
    assert(mqttState.connects == attempts + 1);
    std::string outage = Serial.output;
    assert(outage == "Bambu printer unavailable; retrying in background\n");
    for (unsigned i = 0; i < 20; ++i) {
        fakeMillis += 30000;
        client.reconnectIfNeeded();
    }
    assert(Serial.output == outage); // Repeated retries stay silent at normal level.
    mqttState.connectOk = true;
    fakeMillis += 30000;
    client.reconnectIfNeeded();
    assert(client.isConnected());
    assert(Serial.output == outage + "Bambu MQTT connected\n");
    client.disconnect();
    mqttState.connectOk = false;
    // The same cooldown survives millis() wrapping.
    fakeMillis = UINT32_MAX - 1000;
    client.connect();
    attempts = mqttState.connects;
    fakeMillis += 29999;
    client.reconnectIfNeeded();
    assert(mqttState.connects == attempts);
    ++fakeMillis;
    client.reconnectIfNeeded();
    assert(mqttState.connects == attempts + 1);
    std::cout << "Bambu report freshness, disconnect, bounded settings and reconnect cooldown passed (fake MQTT/TLS)\n";
}
