# Fictional configuration examples

Enter real credentials only in the device setup portal. These are deliberately
non-working examples. NVS settings override compile-time defaults.

## Public secure EDOL (`lolin_d32_secure_public`)

| Setting | Example |
| --- | --- |
| Wi-Fi SSID/password | your local Wi-Fi; enter locally |
| EDOL hostname | `edol.example.org`, without `https://` |
| HTTPS port | `443` |
| Pairing code | fresh five-minute code from Hub's printer Agent page |
| Printer host | `192.168.1.50` on the Agent's LAN |
| Printer serial / access code | printer's actual values; enter locally |
| FTPS directory | `/` or `/cache`, as appropriate for the printer |

The server supplies EDOL MQTT hostname/port through verified HTTPS discovery.
Do not substitute the printer's MQTT port for the server's external MQTT port.
Public roots are shipped in firmware; the user does not find/build a CA file.

## Home (`lolin_d32`) and explicit legacy/manual endpoint profiles

Home uses existing EDOL agent ID/password fields and explicit server MQTT/Core
hosts/ports, for example MQTT `1783`, Core HTTP `8080` and upload path
`/api/agent/upload`. These are Home examples, not Secure server settings.
Legacy secure/lab environments retain explicit HTTPS/MQTT endpoints and pairing.
Printer MQTT normally uses TLS `8883`; FTPS uses implicit TLS `990`, user `bblp`.
These printer-side settings are independent of EDOL's public server ports.

See [flashing/setup](flashing.md) and [public TLS](public-tls.md). Never commit
Wi-Fi passwords, access codes, pairing codes or saved NVS dumps.
