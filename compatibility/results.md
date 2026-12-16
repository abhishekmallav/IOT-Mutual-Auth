# Suite 4 verification · 16 December 2026

**Passed on the classic ESP32 emulator under the LAB policy.** [Environment and reproduction](README.md) · [Probe source](main/probe.c)

Native ESP-IDF v6.1.1, Xtensa GCC 15.2.0, Python 3.12.10 and Espressif QEMU 9.2.2. Built with `idf.py reconfigure build`. Ran the merged 4 MiB flash image with Espressif's ESP32 rev. 3 emulated eFuses, no network, and both peers in memory. The emulator was stopped after the app returned. No physical board was flashed. The final app image was 278144 bytes, SHA-256 `721C7707480E030F85128702050B46E720A319E3F7964ECFC037BEFB32B45219`. Build time and source paths can change the digest.

## Captured console excerpt

```text
Starting LAB-only suite 4 self-test
EDHOC message 1: 45 bytes
EDHOC message 2: 114 bytes
EDHOC message 3: 89 bytes
EDHOC message 4: 17 bytes
PASS exporters 32768/32769/32770 and context separation
PASS 76-byte AEAD layout and invalid-tag rejection
EDHOC message 1: 45 bytes
PASS wrong master pin rejected
EDHOC message 1: 45 bytes
EDHOC message 2: 114 bytes
PASS wrong sensor pin rejected
SUITE4_PROBE_PASS
```

The successful handshake's 265 body bytes plus four 22-byte headers total 353 projected profile bytes. The largest body leaves 114 bytes of margin under the 228-byte cap. Adding the specified 250 bytes for post-handshake activation gives 603 projected bytes before bearer framing and retries. Only the EDHOC bodies were measured. No activation or transport implementation was included.

The build emitted two unused-code warnings in upstream libedhoc and zcbor. No upstream sources were edited. Compact25519's software signing path cannot satisfy SEALED. Both peers used the same library, so independent interoperability, physical entropy, radio behavior, real-world latency and energy remain open.
