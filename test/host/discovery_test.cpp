#include <cassert>
#include <HTTPClient.h>
#include "security/AgentDiscoveryClient.h"
#include "security/SecureTransport.h"
#include "config/ConfigManager.h"

FakeSerial Serial;
FakeSocket socketState;
FakeHttpState httpState;
uint32_t fakeMillis = 0;
bool clockReady = true;
bool stored = false;
String ConfigManager::getCoreHost() { return "edol.example.org"; }
uint16_t ConfigManager::getCorePort() { return 443; }
bool ConfigManager::setDiscoveredMqtt(const String &host, uint16_t port)
{
    stored = strcmp(host.c_str(), "broker.example.org") == 0 && port == 18885;
    return stored;
}
bool SecureTransport::synchronizeClock() { return clockReady; }
bool SecureTransport::prepare(SecureTransport::Client &) { return true; }

int main()
{
    const std::string good = "{\"version\":1,\"mqttProtocol\":\"3.1.1\",\"mqttTls\":true,"
                             "\"mqttHost\":\"broker.example.org\",\"mqttPort\":18885}";
    httpState.response = good;
    assert(AgentDiscoveryClient::discover() == ProvisioningResult::Success);
    assert(stored && httpState.posts == 1 && httpState.authorization.empty());
    assert(httpState.url == "https://edol.example.org:443/api/agent/v1/configuration");
    for (const std::string &bad : {std::string("{}"), std::string(1025, 'x'),
            std::string("{\"version\":1,\"mqttTls\":false}"),
            std::string("{\"version\":2,\"mqttHost\":\"broker.example.org\",\"mqttPort\":18885}")})
    {
        stored = false;
        httpState.response = bad;
        assert(AgentDiscoveryClient::discover() == ProvisioningResult::InvalidEndpoint);
        assert(!stored);
    }
    for (int status : {301, 401, 404})
    {
        httpState.status = status;
        assert(AgentDiscoveryClient::discover() == ProvisioningResult::InvalidEndpoint);
    }
    httpState.status = 200;
    httpState.response = good;
    clockReady = false;
    int calls = httpState.posts;
    assert(AgentDiscoveryClient::discover() == ProvisioningResult::ClockTimeout);
    assert(httpState.posts == calls);
    clockReady = true;
    socketState.connectOk = false;
    assert(AgentDiscoveryClient::discover() == ProvisioningResult::TlsFailed);
    assert(httpState.posts == calls);
}
