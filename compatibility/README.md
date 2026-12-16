# Protocol v1.1 · native ESP32 compatibility probe

This is a standalone LAB test image for the [v1.1 compatibility gates](../research/v1.1/conformance.md). It has no Wi-Fi, ESP-NOW, sensor or application state machine. Two library contexts exchange messages in memory on one classic ESP32 target. All identities are **public test fixtures** from libedhoc. Never provision them on devices or use this image in production.

## Run on this Windows workstation

In Command Prompt, from this directory:

```bat
call activate.cmd
idf.py --version
idf.py build
idf.py qemu
```

From PowerShell, use `cmd.exe /k "call compatibility\activate.cmd && cd compatibility"` from the workspace root to open an activated shell. Look for **SUITE4_PROBE_PASS** in the serial console, then exit QEMU with Ctrl+A followed by X. An assertion failure, panic or missing marker is a failed test. No serial board is needed. Activation is local to this shell. The generated SDK configuration and build outputs are ignored. A clean build defaults to esp32.

## Local dependencies

- [ESP-IDF v6.1.1](https://github.com/espressif/esp-idf/releases/tag/v6.1.1) extracted in `D:\Espressif\esp-idf-v6.1.1`. The official release archive SHA-256 was verified as `07572e75dd4ea96aea493af1614f3314ea90c5e205259b485d2c809e8d45986d`. Windows file mode and symlink settings apply only to the SDK checkout and its submodules.
- `D:\Espressif\tools` holds the ESP-IDF Python environment, Xtensa GCC 15.2.0 and Espressif QEMU 9.2.2 (esp_develop_9.2.2_20260417). Installation used `install.bat esp32` and `python tools/idf_tools.py install qemu-xtensa` with IDF_TOOLS_PATH pointing there.
- [libedhoc](https://github.com/kamil-kielbasa/libedhoc/tree/0363bd3af02265e919e888b60ccffb4606b68f16) at `D:\Espressif\libedhoc` is checked out at `0363bd3af02265e919e888b60ccffb4606b68f16`. Its pinned submodules are Compact25519 `1ed9c87ab6ed3bcbbb783289ea14e077a40ef127` and zcbor `d3093b5684f62268c7f27f8a5079f166772619de`. The native SDK provides PSA. No second Mbed TLS build is linked.

## Test scope

[The probe](main/probe.c) uses the upstream test credential callbacks with four-byte kids and deterministic 50-byte CCS public credentials. It exercises method 0, suite 4, eight-byte connection identifiers, all four flights in a 228-byte buffer, the three private exporter labels with a 78-byte v1.1 context and a synthetic one-stream manifest. It compares both peers' outputs, checks direction and version separation, and tests a 22-byte authenticated header, 38-byte synthetic body and 16-byte tag. Separate fresh handshakes substitute a wrong pinned public key while retaining the expected kid. The verifier must reject it at the corresponding signature check.

These checks demonstrate interoperability with the same implementation. They do not establish independent known-answer vectors, non-exportable identity keys, physical entropy quality, real radio delivery, memory headroom under load or energy usage. The test uses a 32 KiB main task stack. The upstream suite 4 signer needs temporary private key bytes in RAM and therefore cannot meet SEALED policy.
