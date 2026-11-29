#include <Arduino.h>
#include <cassert>
#include <cstdarg>
#include <thread>
#include <string>
#include <cerrno>
#include "util/BambuConnectLogScope.h"

FakeSerial Serial;
uint32_t fakeMillis = 0;
extern "C" int __wrap_log_printfv(const char *, va_list);
int testLog(const char *format, ...)
{
    va_list args;
    va_start(args, format);
    int result = __wrap_log_printfv(format, args);
    va_end(args);
    return result;
}

int main()
{
    const char *generic = "[1][E][WiFiClientSecure.cpp:144] connect(): start_ssl_client: -1\r\n";
    testLog("%s", generic); // EDOL outside the Bambu scope is never filtered.
    assert(Serial.output == generic);
    Serial.output.clear();
    {
        BambuConnectLogScope scope;
        testLog("%s", generic);
        for (int code : {ECONNREFUSED, ETIMEDOUT, EHOSTUNREACH, ENETUNREACH})
            testLog("[1][E][ssl_client.cpp:129] start_ssl_client(): socket error on fd 4, errno: %d\r\n", code);
        testLog("[1][I][ssl_client.cpp:112] start_ssl_client(): select returned due to timeout 2000 ms for fd 4\r\n");
        assert(Serial.output.empty());
        std::thread edol([&]() { testLog("%s", generic); });
        edol.join();
        assert(Serial.output == generic); // A concurrent HTTPS worker remains visible.
        Serial.output.clear();
        for (const char *message : {
            "[1][E][WiFiClientSecure.cpp:144] connect(): start_ssl_client: -80\r\n",
            "[1][E][WiFiClientSecure.cpp:144] connect(): start_ssl_client: -9984\r\n",
            "[1][E][ssl_client.cpp:37] _handle_error(): [start_ssl_client():273]: (-80) TLS error\r\n",
            "[1][E][ssl_client.cpp:37] _handle_error(): [start_ssl_client():273]: (-1) handshake timeout\r\n",
            "[1][E][ssl_client.cpp:75] start_ssl_client(): ERROR opening socket\r\n",
            "[1][E][ssl_client.cpp:129] start_ssl_client(): socket error on fd 4, errno: 104\r\n",
            "[1][E][other.cpp:1] connect(): start_ssl_client: -1\r\n"})
        {
            testLog("%s", message);
            assert(Serial.output == message);
            Serial.output.clear();
        }
        std::string longMessage(500, 'x');
        testLog("%s%s", generic, longMessage.c_str());
        assert(Serial.output == generic + longMessage); // Oversized messages fail open, intact.
        Serial.output.clear();
        { BambuConnectLogScope nested; testLog("%s", generic); }
        testLog("%s", generic);
        assert(Serial.output.empty());
    }
    testLog("%s", generic);
    assert(Serial.output == generic);
    Serial.println("PASS: only expected Bambu connect noise is filtered; EDOL/worker/TLS/resource errors remain visible");
}
