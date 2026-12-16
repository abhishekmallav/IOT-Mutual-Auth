# Evidence matrix | ESP32 authentication and measurement age

16 December 2026 · [Synthesis](review.md) · [Search record](search-log.md)

The 15 research records below were selected for the design decisions they constrain. “Text” indicates inspection of relevant paper sections, not a complete replication or line-by-line review. “Abstract” and “excerpt” limit the inference to the accessible material. No reported security or performance claim has been independently reproduced. The final column gives this review's interpretation.

## Direct ESP-NOW work

| ID and source | Evidence inspected | What this rules out or leaves open |
|---|---|---|
| 01 · Nour-El Aine & Leghris, 2025, [Stego-CIMA](https://inass.org/wp-content/uploads/2025/05/2025083156-1.pdf) | Text, pp. 892, 895, 900–901. ESP32 experiments compare ESP-NOW configurations. The authors report mutual authentication, replay testing, recovery from desynchronization, energy, timing and Scyther analysis. | Closest direct overlap. Shared secret state recovery differs from a bound on physical sample age. CityHash and xxHash are not cryptographic MACs. Do not infer cryptographic strength from detection percentages or compare their cycle times to our future per-packet times. |
| 02 · [A GA-Optimised Chaotic Key as an Authentication Layer for X25519 Key Exchange on ESP32 IoT Devices](https://www.preprints.org/manuscript/202610.0464), October 2026 | Preprint, text, protocol and testbed. Two boards over ESP-NOW with pinned signing keys, ephemeral key agreement and key confirmation. | Mutual key establishment on ESP-NOW is already disclosed. Handshake success does not establish freshness of later samples. Lower evidential weight for performance until independently reviewed. |
| 03 · [Medical Data in Wireless Body Area Networks](https://doi.org/10.3390/network4020007), 2024 | Text, system design. ESP-NOW data collection with token passing and human-body communication for onboarding. | Separates admission from telemetry delivery. A circulating token is different from a time-based password. Medical multi-hop results cannot be transferred directly to a star. |
| 04 · Chatue et al., 2025, [Cryptographic Algorithm Grafted onto the ESP-NOW Protocol](https://doi.org/10.4236/jis.2025.162016) | Text, abstract and implementation. Additional symmetric protection on ESP32 sensor traffic. | Adding a cryptographic layer and timing it is prior work. Do not equate custom encryption benchmarks with mutual authentication or comparable security levels. |
| 05 · Levush & Luchechko, 2026, [Performance Evaluation of ESP-NOW for Low-Latency Indoor IoT Systems](https://doi.org/10.23939/acps2026.01.001) | Text, abstract and methods. Two transmitters and one master, software clock alignment for one-way latency, indoor distance variation. | Useful physical setup. Synchronization error can affect latency estimates. Independent timing references are needed for a bound. |
| 06 · Montiel Torres, Balich & Balich, 2026, [ESP-NOW vs. Wi-Fi in industrial telemetry](https://revistas.unlp.edu.ar/JAIIO/article/view/22059) | Spanish abstract. ESP32, UDP comparison, 10, 50 and 100 Hz, round-trip timing and jitter. | A transport comparison alone has limited novelty. RTT does not give sample age at use. |

## Foundational and adjacent work

| ID and source | Evidence inspected | Consequence for the proposed thesis |
|---|---|---|
| 07 · Perrig et al., 2002, [SPINS](https://css.csail.mit.edu/6.858/2018/readings/spins.pdf) | Text, freshness definitions and SNEP. Counters establish ordering and a challenge supplies stronger freshness. | A previously unseen message can still be stale. Challenge-based freshness is established. |
| 08 · Krentz & Meinel, 2015, [Handling Reboots and Mobility in 802.15.4 Security](https://doi.org/10.1145/2818000.2818002) | [Author copy](https://www.researchgate.net/publication/286883154_Handling_Reboots_and_Mobility_in_802154_Security), abstract and design. AKES handles reboots with pairwise session establishment and considers flash costs. | Session replacement to avoid persistent per-frame writes already exists on a different link. Include gateway and simultaneous reboot cases. |
| 09 · Zhong, Chen & He, 2011, [On-Demand Time Synchronization with Predictable Accuracy](https://doi.org/10.1109/INFCOM.2011.5935071) | Indexed paper excerpt, abstract. Clock uncertainty drives individual calibration intervals to reduce traffic. | Adaptive calibration is a mandatory baseline. An estimated confidence interval cannot be silently treated as a deterministic security bound. |
| 10 · Narula & Humphreys, [Requirements for Secure Clock Synchronization](https://arxiv.org/abs/1710.05798), 2018 revision | Abstract. Conditions for secure time transfer and threats to one-way synchronization. | Authentication alone cannot establish a precise offset under arbitrary asymmetric delays. Explicitly model delay and drift. |
| 11 · Gu et al., [Attack-Aware Synchronization-Free Data Timestamping in LoRaWAN](https://tanrui.github.io/pub/LoRaTS-TOSN.pdf) | Author manuscript, text. Gateway reception timestamps can be misleading under delayed delivery. Uses physical signal features for detection. | Closely related low-power star topology. The physical detector is radio-specific. Use a portable, conservative age bound as a comparator. |
| 12 · [Toward Sensor Measurement Reliability in Blockchains](https://doi.org/10.3390/s23249659), 2023 | Text, freshness subsection. A nonce unknown before a lower time bound and publication at an upper bound constrain signed measurement time. | Direct conceptual overlap. A nonce-derived sampling interval alone is insufficient novelty. Compare repeated sampling after one challenge and the cost of renewing evidence. |
| 13 · Hristozov et al., 2021, [The Cost of OSCORE and EDHOC for Constrained Devices](https://doi.org/10.1145/3422337.3447834) | [Institutional abstract](https://portal.fis.tum.de/en/publications/the-cost-of-oscore-and-edhoc-for-constrained-devices/). Four libraries, memory and runtime across microcontrollers. | Benchmark the actual pinned build. This study predates the final EDHOC RFC. Separate setup and steady-state costs. |
| 14 · Günzel et al., 2021, [Timing Analysis of Asynchronized Distributed Cause-Effect Chains](https://doi.org/10.1109/RTAS52030.2021.00012) | Indexed abstract. Maximum data age and reaction time across distributed periodic tasks. | Maximum age at consumption is established in real-time systems. Account for scheduling after reception. |
| 15 · [Trusted Operations on Sensor Data](https://doi.org/10.3390/s18051364), 2018 | Indexed text excerpt. Trusted execution, controlled timestamps and session timeout for freshness. | Sampling trust needs a stated basis. Ordinary ESP32 software cannot prove a compromised sensor measured the physical world honestly. |

## Standards and platform evidence, separate from the 15 studies

- [RFC 6238 §§3–5](https://www.rfc-editor.org/rfc/rfc6238.html) specifies a unique secret per prover and restrictions on reuse. The shared, repeatedly accepted code is a deliberately weaker experimental control.
- [RFC 8613 §7.5 and Appendix B](https://www.rfc-editor.org/rfc/rfc8613.html) covers OSCORE replay state, lost context and persistent sender sequence management. [RFC 9175 §2 and Appendix A](https://www.rfc-editor.org/rfc/rfc9175.html) covers Echo, including preemptive challenges and state synchronization. Challenge reuse must be represented in the strongest baseline.
- [RFC 9528](https://www.rfc-editor.org/rfc/rfc9528.html) specifies EDHOC. Use its standardized authentication and key establishment as a reference. Confirm required peer assurance before accepting readings. Porting it to another transport adds framing and integration work.
- [ESP-IDF ESP-NOW API](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html) documents CCMP, peers and callback semantics. [ESP-NETIF](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/network/esp_netif.html) documents the Ethernet limitation of L2 TAP. Custom checks here gate application delivery.
- [Espressif advisory GHSA-wf6q-c2xr-77xj](https://github.com/espressif/esp-now/security/advisories/GHSA-wf6q-c2xr-77xj) concerns the separate esp-now component. It cannot establish the replay behavior of any particular ESP-IDF build.

## Supplementary searches beyond the bounded index

Records 14 and 15 came from two further web queries. These are outside the A–AD counts.

- AE · "age" "end-to-end" real-time sensor networks guarantees maximum data age cause effect chains reaction time worst case sampling age paper
- AF · "secure" "freshness" "sensor data" authenticated time guarantees age cyber physical systems timing delay security authenticated sensing freshness sensor timestamps delay verification clock bounds protocol age maximum delay secure data freshness industrial wireless control
