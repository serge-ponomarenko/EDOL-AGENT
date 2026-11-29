#include "AgentDiscoveryClient.h"
#include "SecureConfig.h"

#if EDOL_AGENT_SECURE_BUILD
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include "BoundedResponse.h"
#include "PairingProtocol.h"
#include "SecureTransport.h"
#include "../config/ConfigManager.h"
#include "../util/ScopeExit.h"
#endif

ProvisioningResult AgentDiscoveryClient::discover()
{
#if EDOL_AGENT_SECURE_BUILD
    const String host = ConfigManager::getCoreHost();
    if (!PairingProtocol::validHost(host.c_str()) || ConfigManager::getCorePort() == 0)
        return ProvisioningResult::InvalidEndpoint;
    if (!SecureTransport::synchronizeClock()) return ProvisioningResult::ClockTimeout;
    SecureTransport::Client transport;
    if (!SecureTransport::prepare(transport)) return ProvisioningResult::ClockTimeout;
    HTTPClient http;
    auto close = [&]() { http.end(); transport.stop(); };
    ScopeExit<decltype(close)> cleanup(close);
    String url = String("https://") + host + ":" + ConfigManager::getCorePort() + "/api/agent/v1/configuration";
    if (!http.begin(transport, url)) return ProvisioningResult::InvalidEndpoint;
    http.setReuse(false);
    http.setConnectTimeout(10000);
    http.setTimeout(10000);
    http.setFollowRedirects(HTTPC_DISABLE_FOLLOW_REDIRECTS);
    if (!transport.connect(host.c_str(), ConfigManager::getCorePort())) return ProvisioningResult::TlsFailed;
    const int status = http.GET();
    if (status < 0 || status >= 500) return ProvisioningResult::TlsFailed;
    if (status != 200) return ProvisioningResult::InvalidEndpoint;
    BoundedResponse response;
    if (http.writeToStream(&response) < 0 || response.failed()) return ProvisioningResult::InvalidEndpoint;
    JsonDocument document;
    if (deserializeJson(document, response.data(), response.size())) return ProvisioningResult::InvalidEndpoint;
    const char *mqttHost = document["mqttHost"];
    const char *protocol = document["mqttProtocol"];
    if (!document["version"].is<int>() || document["version"].as<int>() != 1
        || !document["mqttTls"].is<bool>() || !document["mqttTls"].as<bool>()
        || !document["mqttPort"].is<int>() || document["mqttPort"].as<int>() < 1
        || document["mqttPort"].as<int>() > 65535 || !PairingProtocol::validHost(mqttHost)
        || protocol == nullptr || strcmp(protocol, "3.1.1") != 0) return ProvisioningResult::InvalidEndpoint;
    return ConfigManager::setDiscoveredMqtt(mqttHost, static_cast<uint16_t>(document["mqttPort"].as<int>()))
        ? ProvisioningResult::Success : ProvisioningResult::InvalidEndpoint;
#else
    return ProvisioningResult::InvalidEndpoint;
#endif
}
