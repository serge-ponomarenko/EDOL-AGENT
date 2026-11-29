#include "BambuConnectLogScope.h"
#include <atomic>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cerrno>
#if defined(ARDUINO_ARCH_ESP32)
#include <esp32-hal-log.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#endif

extern "C" int __real_log_printfv(const char *format, va_list args);

namespace
{
std::atomic<void *> printerTask{nullptr};

void *currentTask()
{
#if defined(ARDUINO_ARCH_ESP32)
    return xTaskGetCurrentTaskHandle();
#else
    static thread_local char identity;
    return &identity;
#endif
}

bool expectedConnectionDiagnostic(const char *line)
{
    if (std::strstr(line, "[WiFiClientSecure.cpp:") != nullptr)
    {
        const char *result = std::strstr(line, "connect(): start_ssl_client: ");
        // Drop only the redundant generic -1; detailed TLS/resource causes pass below.
        return result != nullptr && std::strtol(result + std::strlen("connect(): start_ssl_client: "), nullptr, 10) == -1;
    }
    if (std::strstr(line, "[ssl_client.cpp:") == nullptr) return false;
    if (std::strstr(line, "start_ssl_client(): select returned due to timeout ") != nullptr) return true;
    if (std::strstr(line, "start_ssl_client(): connect on fd ") == nullptr
        && std::strstr(line, "start_ssl_client(): socket error on fd ") == nullptr) return false;
    const char *number = std::strstr(line, "errno: ");
    if (number == nullptr) return false;
    long error = std::strtol(number + std::strlen("errno: "), nullptr, 10);
    return error == ECONNREFUSED || error == ETIMEDOUT || error == EHOSTUNREACH || error == ENETUNREACH;
}
}

BambuConnectLogScope::BambuConnectLogScope()
    : previous_(printerTask.exchange(currentTask())) {}

BambuConnectLogScope::~BambuConnectLogScope()
{
    printerTask.store(previous_);
}

// Chain through the SDK diagnostics wrapper's log_printfv sink; do not replace
// its existing __wrap_log_printf. Preserve the Arduino formatter
// and sink; inspect only a bounded copy while the Bambu connect scope is active.
extern "C" int __wrap_log_printfv(const char *format, va_list args)
{
    void *owner = printerTask.load();
    bool quiet = owner != nullptr && owner == currentTask();
#if defined(ARDUHAL_LOG_LEVEL) && ARDUHAL_LOG_LEVEL >= ARDUHAL_LOG_LEVEL_DEBUG
    quiet = false;
#endif
    if (quiet)
    {
        char line[384];
        va_list copy;
        va_copy(copy, args);
        int size = std::vsnprintf(line, sizeof(line), format, copy);
        va_end(copy);
        // Truncated or unknown messages fail open to the original logger.
        if (size >= 0 && static_cast<size_t>(size) < sizeof(line) && expectedConnectionDiagnostic(line))
        {
            return size;
        }
    }
    return __real_log_printfv(format, args);
}
