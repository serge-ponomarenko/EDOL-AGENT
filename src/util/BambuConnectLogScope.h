#pragma once

// Scope only expected connection diagnostics from the main-task Bambu client.
// EDOL clients and other tasks always retain their original diagnostics.
class BambuConnectLogScope
{
public:
    BambuConnectLogScope();
    ~BambuConnectLogScope();
    BambuConnectLogScope(const BambuConnectLogScope &) = delete;
    BambuConnectLogScope &operator=(const BambuConnectLogScope &) = delete;
private:
    void *previous_;
};
