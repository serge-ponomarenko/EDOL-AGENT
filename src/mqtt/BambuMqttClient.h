#pragma once

#include <PubSubClient.h>
#include "../util/SocketTlsClient.h"

using MessageHandler =
    void (*)(const char *topic,
             const byte *payload,
             unsigned int length);

class BambuMqttClient
{
public:
    BambuMqttClient();

    bool connect();

    void loop();

    void setMessageHandler(MessageHandler handler);

    bool publish(
        const char *topic,
        const uint8_t *payload,
        unsigned int length);

    bool isConnected();
    bool isHealthy();
    bool requiresReconnect();

    void reconnectIfNeeded();

    void disconnect();

private:
    static void mqttCallback(
        char *topic,
        byte *payload,
        unsigned int length);

    static BambuMqttClient *instance_;

    MessageHandler messageHandler_ = nullptr;

    uint32_t lastMessageReceivedTime_ = 0;
    bool receivedReport_ = false;
    bool attemptedConnection_ = false;
    uint32_t lastAttemptFinished_ = 0;
    String reportTopic_;
    bool unavailableReported_ = false;
    int lastFailureState_ = 0;
    void reportUnavailable();

    SocketTlsClient secureClient_;
    PubSubClient mqttClient_;

    String mqttHost_;
};
