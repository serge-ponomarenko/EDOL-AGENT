#include <cstdarg>
#include <cstdio>
#include <Arduino.h>
extern "C" int __real_log_printfv(const char *format, va_list args)
{
    char message[1024];
    int size = std::vsnprintf(message, sizeof(message), format, args);
    if (size > 0) Serial.output.append(message, static_cast<size_t>(size) < sizeof(message) ? size : sizeof(message) - 1);
    return size;
}
