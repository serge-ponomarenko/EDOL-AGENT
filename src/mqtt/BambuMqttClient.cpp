#include "BambuMqttClient.h"

#include <Arduino.h>

#include "../config/ConfigManager.h"
#include "../util/ScopeExit.h"
#include "../util/BambuConnectLogScope.h"
#include <esp32-hal-log.h>

BambuMqttClient *BambuMqttClient::instance_ =
    nullptr;

BambuMqttClient::BambuMqttClient()
    : mqttClient_(secureClient_)
{
    mqttClient_.setBufferSize(8192);

    // WiFiClientSecure uses seconds; MQTT CONNACK/read timeout is also seconds.
    secureClient_.setTimeout(2);
    secureClient_.setHandshakeTimeout(3);
    mqttClient_.setSocketTimeout(2);

    instance_ = this;
}

void BambuMqttClient::setMessageHandler(
    MessageHandler handler)
{
    messageHandler_ = handler;
}

bool BambuMqttClient::connect()
{
    if (isConnected()) return true;
    receivedReport_ = false;
    auto completed = [this]() {
        attemptedConnection_ = true;
        lastAttemptFinished_ = millis();
    };
    ScopeExit<decltype(completed)> finishAttempt(completed);
    secureClient_.setInsecure();

    mqttHost_ =
        ConfigManager::getBambuPrinterHost();

    mqttClient_.setServer(
        mqttHost_.c_str(),
        ConfigManager::getBambuMqttPort());

    mqttClient_.setCallback(
        mqttCallback);

    log_d("Connecting to Bambu MQTT...");
#if defined(ARDUHAL_LOG_LEVEL) && ARDUHAL_LOG_LEVEL >= 4
    uint32_t startTime = millis();
#endif

    BambuConnectLogScope printerDiagnostics;
    bool connected =
        mqttClient_.connect(
            ConfigManager::getEdolAgentId().c_str(),
            "bblp",
            ConfigManager::getBambuAccessCode().c_str());

    if (!connected)
    {
        reportUnavailable();
        log_d("Bambu MQTT connect failed: rc=%d elapsed_ms=%lu", mqttClient_.state(), millis() - startTime);
        return false;
    }

    reportTopic_ = String("device/") + ConfigManager::getBambuPrinterSerial() + "/report";
    if (!mqttClient_.subscribe(reportTopic_.c_str()))
    {
        disconnect();
        reportUnavailable();
        Serial.println("Bambu MQTT subscription failed");
        return false;
    }

    unavailableReported_ = false;
    lastFailureState_ = 0;
    Serial.println("Bambu MQTT connected");

    log_d("Bambu MQTT connected after %lu ms", millis() - startTime);
    return true;
}

void BambuMqttClient::loop()
{
    mqttClient_.loop();
}

bool BambuMqttClient::publish(
    const char *topic,
    const uint8_t *payload,
    unsigned int length)
{
    if (!isConnected())
    {
        return false;
    }

    return mqttClient_.publish(
        topic,
        payload,
        length,
        false);
}

void BambuMqttClient::mqttCallback(
    char *topic,
    byte *payload,
    unsigned int length)
{
    if (instance_ == nullptr)
    {
        return;
    }

    if (instance_->messageHandler_ == nullptr)
    {
        return;
    }

    if (length == 0 || strcmp(topic, instance_->reportTopic_.c_str()) != 0) return;
    instance_->receivedReport_ = true;
    instance_->lastMessageReceivedTime_ = millis();

    instance_->messageHandler_(
        topic,
        payload,
        length);
}

bool BambuMqttClient::isConnected()
{
    return mqttClient_.connected();
}

bool BambuMqttClient::isHealthy()
{
    if (!isConnected() || !receivedReport_)
    {
        return false;
    }

    return millis() - lastMessageReceivedTime_ < Config::BAMBU_MESSAGE_TIMEOUT_MS;
}

bool BambuMqttClient::requiresReconnect()
{
    return !isConnected();

}

void BambuMqttClient::reconnectIfNeeded()
{
    if (!requiresReconnect())
    {
        return;
    }

    reportUnavailable();
    // Cool down after completion, not before a potentially blocking attempt.
    if (attemptedConnection_ && millis() - lastAttemptFinished_ < 30000) return;
    log_d("Bambu MQTT retry");
    connect();
}

void BambuMqttClient::disconnect()
{
    receivedReport_ = false;
    mqttClient_.disconnect();

    secureClient_.stop();
}

void BambuMqttClient::reportUnavailable()
{
    if (!unavailableReported_)
    {
        Serial.println("Bambu printer unavailable; retrying in background");
        unavailableReported_ = true;
    }
    int state = mqttClient_.state();
    if (state > 0 && state != lastFailureState_)
        Serial.printf("Bambu MQTT rejected connection: rc=%d\n", state);
    lastFailureState_ = state;
}
