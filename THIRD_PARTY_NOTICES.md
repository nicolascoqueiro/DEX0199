# Avisos de Software de Terceiros (Third-Party Notices)

O projeto **DEX0199** é distribuído sob a licença **MIT** (consulte [LICENSE](LICENSE)).

Este sistema utiliza e/ou integra os seguintes componentes de terceiros, cujos direitos autorais e licenças pertencem aos respectivos autores:

---

## Firmware (ESP32 CYD e ESP32-S3)

| Componente | Licença | Uso no DEX0199 | Referência |
| :--- | :--- | :--- | :--- |
| **quirc** | ISC License | Decodificação de QR Codes na câmera ESP32-S3 | https://github.com/dlbeer/quirc |
| **arduino-esp32** | LGPL-2.1 | Core Arduino para ESP32 / ESP32-S3 | https://github.com/espressif/arduino-esp32 |
| **ESP-IDF** | Apache-2.0 | SDK base e drivers Wi-Fi/UART/câmera/LittleFS da Espressif | https://github.com/espressif/esp-idf |
| **TFT_eSPI** | MIT / FreeBSD | Driver do display TFT ILI9341 na placa ESP32-2432S028 (CYD) | https://github.com/Bodmer/TFT_eSPI |
| **XPT2046_Touchscreen** | MIT License | Driver do touchscreen resistivo na CYD | https://github.com/PaulStoffregen/XPT2046_Touchscreen |
| **Adafruit_PN532** | BSD-3-Clause | Comunicação SPI/I2C com o leitor NFC PN532 | https://github.com/adafruit/Adafruit-PN532 |
| **Adafruit_BusIO** | MIT License | Camada de barramento I2C/SPI usada por `Adafruit_PN532` e `RTClib` | https://github.com/adafruit/Adafruit_BusIO |
| **RTClib** | MIT License | Interface com o relógio de tempo real DS3231 | https://github.com/adafruit/RTClib |
| **ArduinoJson** | MIT License | Serialização/desserialização JSON do catálogo e fila offline | https://arduinojson.org/ |

### Nota sobre conformidade LGPL-2.1 (`arduino-esp32`)

O core `arduino-esp32` é licenciado sob a **GNU Lesser General Public License v2.1 (LGPL-2.1)**. Como o projeto DEX0199 distribui o código-fonte completo do firmware aberto sob licença MIT, qualquer escola ou integrador pode recompilar e religar o firmware contra versões modificadas do `arduino-esp32` e do `ESP-IDF`, atendendo integralmente aos requisitos da LGPL-2.1.

---

## Servidor Local e Banco de Dados

| Componente | Licença | Uso no DEX0199 | Referência |
| :--- | :--- | :--- | :--- |
| **Python Standard Library** | PSF License 2.0 | Servidor HTTP, autenticação `scrypt`, CSV, SSL/TLS, testes (zero dependências `pip` externas) | https://www.python.org/ |
| **SQLite** | Domínio Público | Banco de dados relacional embutido (WAL, triggers, views) | https://www.sqlite.org/copyright.html |

---

## Textos resumidos das licenças aplicáveis

- **ISC License (`quirc`):** Permissão de uso, cópia, modificação e distribuição para qualquer finalidade, com ou sem taxa, desde que o aviso de copyright e a permissão apareçam em todas as cópias.
- **Apache License 2.0 (`ESP-IDF`):** Permissão de uso, modificação e distribuição, preservando avisos de copyright, licença e eventuais arquivos `NOTICE`.
- **BSD 3-Clause (`Adafruit_PN532`):** Permissão de redistribuição e uso em código-fonte ou binário, preservando avisos de copyright e sem usar o nome dos autores para endosso sem permissão prévia.
- **MIT License (`DEX0199`, `TFT_eSPI`, `XPT2046_Touchscreen`, `RTClib`, `ArduinoJson`):** Permissão ampla de uso, cópia, modificação, fusão, publicação e distribuição mantendo o aviso de copyright e a licença.
