# ftel_dphy_rx - MIPI D-PHY Receiver High-Level Architecture Specification

**DRAFT v0.23** - architecture level. Items that are not yet agreed are marked **OPEN** with the
default assumption used by this draft; they are tracked in chapter 9.

## Revision and History

| Version | Date | Author | Description of Change |
|---|---|---|---|
| v0.1 (draft) | 2026-09-25 | Ho Khanh Linh | First draft: block partitioning, PPI contract, lane/clock-lane behaviour, open decisions |
| v0.2 (draft) | 2026-09-25 | Ho Khanh Linh | §1 restructured: system context across the two chips (1.1), layer view (1.2), data versus control direction (1.3) |
| v0.3 (draft) | 2026-09-26 | Ho Khanh Linh | Renamed to the FX1 naming convention: IP `ftel_dphy_rx` (wrapper `m_ftel_dphy_rx_wrap`), synthesis parameters prefixed `PARA_`; no technical change |
| v0.4 (draft) | 2026-09-26 | Ho Khanh Linh | Clarifications from the requirement review: sync-search window and start, output gating while the byte clock is stopped, run-time deskew bypass field, LP-path polarity and lane map, FSM precedence and aborted requests, escape-watchdog scope, rate-dependent settle values; new open items K8 and ADR-004; S5 and K6 extended; `errsyncesc_x` tie-off linked to K2; C1 traced; marker 🌐 defined |
| v0.5 (draft) | 2026-09-29 | Ho Khanh Linh | Drawn figures replace the ASCII block sketch: D-PHY lane modules and where each of their functions is implemented (§2.1, Figures 2-1 to 2-3), top level (§2.2, Figure 2-4); synchronization of `afe_cl_clk_active` made explicit (§4.1, §4.3) |
| v0.6 (draft) | 2026-09-29 | Ho Khanh Linh | Block figures down to standard elements (Figures 4-1 to 4-13). Text made explicit where the drawing needed it: synchronizer cells and reset synchronizers (§4.1, §4.2), LP filter rule, lane-map direction and clock-lane polarity (§4.3), FSM outputs per state and LP-11 exceptions, CL_WAIT for aborted requests (§4.4, §4.5), escape decoding and trigger bit order (§4.5), sync-search and deskew-detection details, delay-line flags and EoT cut (§4.6), TINIT counters, `init_done` and watchdogs (§4.7), output gating (§4.9), status path (§4.10); status crossing added and "settle done" removed (§4.1); new run-time field `eot_skip_bytes`; ADR-006 reopened: the lane keeps waiting for EoT done (not waiting noted as the faster option), the cut below ~270 Mb/s and the order of `stopstate_x` and `rxactivehs_x` at the PPI stay open |
| v0.7 (draft) | 2026-09-29 | Ho Khanh Linh | HAS document format (Word version built from this document): the §1 sketches become Figures 1-1 to 1-3, every table gets a numbered caption, the signal-naming note moves into §1, Appendix C lists the acronyms; no technical change |
| v0.8 (draft) | 2026-09-30 | Ho Khanh Linh | Timing diagrams: PPI of a data lane and of the clock lane (§5.1, Figures 5-1 to 5-8), SoT and EoT at the AFE interface (§5.2, Figure 5-9). Gaps found while drawing them: CL_HS_TERM also waits for clock activity, so `cl_rxclkactivehs` means a running `rxbyteclkhs` (§4.4); the sync search stops at its limit and after a deskew detection, and the timing of `rxskewcalhs_x` at the PPI (§4.6); the EoT delay line needs a continuous clock (§1.4, §4.6); new open item ADR-007, start of the sync search at low rates and during THS-PREPARE (§4.6, chapter 7) |
| v0.9 (draft) | 2026-10-02 | Ho Khanh Linh | ADR-007 decided, option D: the sync search starts at DL_HS_RX, the end of THS-SETTLE, and Block No. 4 ignores the words received before it (§4.5, §4.6); `hs_settle_cyc` is placed from the AFE word latency Λ (§5.2, Appendix B). Decided with a bit-level model (chapter 7), which also corrects v0.8: a quiet AFE causes no leader loss at low rates, because the data path is delayed about as much as the HS entry signal; AFE words before THS-SETTLE,min were not ignored, so `hs_settle_cyc` had no effect on the search; the v0.8 formula of option C was wrong. Behaviour after a corrupted leader stated (§4.6); S5 no longer asks for the maximum THS-ZERO |
| v0.10 (draft) | 2026-10-02 | Ho Khanh Linh | Standalone document: references to other documents and files removed. The baseline standards are named in §1.5 without clause numbers, and the content taken from them is stated here (escape entry commands, Table 4-6); Appendix A states the requirements Q1 to Q9 of the standards and C1 to C16 of the CSI-2 Rx controller; chapter 7 describes the model behind ADR-007; S9, cited in §4.3, is added to the open items; no technical change |
| v0.11 (draft) | 2026-10-02 | Ho Khanh Linh | Ambiguities found by the review of v0.9 resolved. A rising `forcerxmode_x` restarts initialization and no longer holds the lane, so the controller can observe Stop state (§4.2, §4.5, §4.7). `rxbyteclkhs` is the DDR clock divided by 4, line rate / 8. Block No. 3 sends Block No. 4 one signal, the sync-search start: its fall is the EoT request and it sets the active flag, so the crossings cannot arrive out of order and an aborted HS entry gives no `rxactivehs_x` (§4.1, §4.5, §4.6). New state DL_HS_WAIT: after an EoT during which the line showed LP-00 the lane waits for LP-11 (§4.5). EoT without a transition, and `errsotsynchs_x` at the end of a burst that ends before a lock (§4.6). Disabling a lane clears its Block No. 4 (§4.2, §4.9). Lane-map reset value and rule for a map that is not a permutation (§4.3). LP detection and termination-enable latencies stated per parameter, AFE budget corrected (§4.3, §5.2, Appendix B); `clk_settle_cyc` 33; `PARA_EOT_DELAY_BYTES` 36 in R2. Clock after the last burst: new open item S12 and Appendix B row TCLK-POST (§4.6) |
| v0.12 (draft) | 2026-10-03 | Ho Khanh Linh | AFE boundary stated explicitly, as announced by the AFE team (ADR-001 option B): the AFE samples the HS bits and cuts them into 8-bit words at an arbitrary boundary; this IP finds the byte boundary from the SoT leader and completes the deserialization (§1, §1.1, §1.4, §2.1, §4.3, §4.6, §5.2, chapter 7, chapter 9, Appendix C). ADR-001 stays open for the interface details: one byte clock for all lanes, word timing and latency, clock-activity detection, termination timing, delay taps and LP glitch width. No technical change |
| v0.13 (draft) | 2026-10-06 | Ho Khanh Linh | AFE boundary corrected, as announced by the AFE team (ADR-001 option A): the AFE contains the HS-RX, the LP-RX and the switched termination only; v0.12 had read the announcement of 2026-10-03 as option B (sampler and 1:8 deserializer in the AFE). This IP now samples the HS bits on both edges of the DDR clock, deserializes them 1:8, generates `rxbyteclkhs` through a clock gate and detects the clock activity for TCLK-MISS (Block No. 1, §4.3). The AFE interface carries one unsampled bit stream per data lane and the DDR clock (§5.2); the word latency Λ is set by Block No. 1. New design notes: why the termination stays switched by this IP, and the sampler timing, whose sign-off corners are open (§4.3, ADR-001). Clocks and crossings (§4.1), start of `rxbyteclkhs` (§4.2), deskew delay line (§4.8, ADR-004), Appendix B row TSETUP[RX] / THOLD[RX], and §1, §2, §5, §8, chapter 9 and Appendix C updated |
| v0.14 (draft) | 2026-10-07 | Ho Khanh Linh | Errata found while designing the RTL of Block No. 1 (§4.3). A deserializer that samples on both edges has one path of half a DDR clock period: the falling-edge parallel register takes its load phase from the rising-edge strobe of the divider through one falling-edge flip-flop; v0.13 had stated that no path was shorter than one period. The margin of that path is added to the design note on the sampler timing: about 110 ps at 1500 Mb/s and none at 1792 Mb/s, at 1.35 V and 125 °C. The byte-clock divider and the load phase are held in reset while the clock gate is closed, so `rxbyteclkhs` is Low while the gate is closed and restarts with a complete pulse (§4.1, §4.2). Both clock-activity toggles run on the rising edge of the DDR clock, one changing on every edge and one on every fourth edge, independent of the divider (§4.1). The HS path registers each word in two stages, which set Λ = 2. The loss of the clock is stated as an upper bound: `cl_rxclkactivehs` falls at most 60 ns after the last clock edge; the range of 50-60 ns did not hold at the lowest rates, where the last edge is a falling edge half a period after the last toggle change, nor where a toggle aliases (§4.3, §4.4, §5.1, Appendix B). Interfaces unchanged |
| v0.15 (draft) | 2026-10-10 | Ho Khanh Linh | Timing figures moved from the 130 nm cells assumed until v0.14 to 22 nm cells, the node of the target: sampler aperture, clock buffers, the window left for the clock-to-data delay differences and the half-period path, now from a trial synthesis (§4.3 design note); the steps of a standard-cell delay line (§4.8); the basis of the timing score of ADR-001. The 1.2 V, 175 °C corner of the 130 nm cells no longer applies, and the half-period path at 1792 Mb/s is no longer an open risk. The samplers stay hand-placed. The cell library, its body bias and the sign-off corners are open items (chapter 9). No behaviour, interface or figure changes |
| v0.16 (draft) | 2026-10-19 | Ho Khanh Linh | EoT corrected after the first simulation of the whole receiver, pads to PPI: the synchronized fall of the sync-search start reached Block No. 4 before the bytes of the same moment, so below about 800 Mb/s the last bytes of a burst were lost. Block No. 4 now holds that fall for three byte clocks; EoT done still leaves at the synchronized fall (§4.1, §4.5, §4.6). `eot_skip_bytes` lacked the latency of the data path: new formula from the value that cuts into the payload, with one byte of margin, fitted with LP-11 at every phase of the byte clock and of `core_clk` (Table 3-2, Appendix B). Range of the trailer removal measured and stated: no payload byte lost from 260 Mb/s; no trailer byte from 600 Mb/s without transition junk; otherwise some bursts keep trailer bytes, at most 4 at 260 Mb/s and 12 at 1500 Mb/s (Table 4-7, ADR-006). `rxvalidhs_x`, `rxsynchs_x` and `errsoths_x` only while the search has started, so `rxvalidhs_x` no longer pulses after `rxactivehs_x` falls (§4.6) |
| v0.17 (draft) | 2026-11-03 | Ho Khanh Linh | Return to Stop after EoT decided (ADR-006). DL_HS_EOT lasts one cycle and no longer waits for EoT done, which is removed: at the minimum THS-EXIT + TLPX the lane missed bursts below about 170 Mb/s, one in two at 80 Mb/s, and now receives every burst at all rates of Table 1-3 (§4.1, §4.5, §4.6, §5.2). New synthesis parameter `PARA_STOP_DRAIN_EN` (Table 3-1): with 0, the default, `stopstate_x` is the Stop state of the lane; with 1 it also waits, through the new HS busy crossing, until the burst has left the PPI (Table 4-2, §4.5, §4.6, §5.1). The hold of the EoT request always ends before the next burst with the Appendix B values (§4.6). ADR-006 decided with a weighted matrix and the measured results (Table 7-4; the ADR-007 tables become Tables 7-5 and 7-6); verification (chapter 8), open items (chapter 9) and TCLK-POST (Appendix B) updated. Figures 2-4, 4-5, 4-6, 4-8, 4-9, 5-1, 5-2, 5-3 and 5-9 follow; Figure 4-9 also loses an output register stage that neither §4.6 nor the design has: the PPI outputs come from the oldest entry |
| v0.18 (draft) | 2026-11-04 | Ho Khanh Linh | Module names take the prefix of the naming rules of the SoC physical-design flow: wrapper `m_fpt_dphy_rx_wrap` (K6 in Table 9-1); no technical change |
| v0.19 (draft) | 2026-11-26 | Ho Khanh Linh | Configuration path decided (ADR-005, option B): Block No. 8 is an APB subordinate on `core_clk`, outside the wrapper, reset by the APB reset so that a reset of the receiver keeps the configuration, and a clear of a status toggle by a reset or a disabled lane is not counted (§4.10, §5.3, Table 4-2); register map (chapter 6); the configuration clock is `core_clk` (Table 2-2, §4.1, §4.7); new parameter `PARA_CNT_WIDTH` (Table 3-1). New ADR-008: the AFE pad pairs and this IP are placed and routed in one physical block, decided A. K3 is closed pending the confirmation of the CSI team (Table 9-1). Figure 4-13 updated and the event list corrected to seven events; Figures 1-3, 2-4 and 4-10 no longer show K3, and Figure 4-10 drops the reset synchronizer of the configuration clock |
| v0.20 (draft) | 2026-11-27 | Ho Khanh Linh | Module names take the FX1 prefix again, which the SoC physical-design flow now also uses: wrapper `m_ftel_dphy_rx_wrap` (K6 in Table 9-1), Block No. 8 `m_ftel_dphy_rx_cfg_status` (section 4.10); no technical change |
| v0.21 (draft) | 2026-11-28 | Ho Khanh Linh | The registers of Block No. 8 are generated from the register map of chapter 6, and the HAS follows the access of the generated register file: every access takes three `pclk` cycles, with `pready` Low in the first access cycle (§5.3, Table 5-3, Figure 4-13). New Table 5-4: the ports of Block No. 8 besides the APB. Chapter 6: rows of Table 6-2 for the counters, lane fields and their reset by the lane count, no field for the deskew bypass in R1. Table 3-1: range of `PARA_CNT_WIDTH` (1 to 8), new derived parameter `PARA_LANE_SEL_W`. §4.10: the cycle of the clear of a flag, and the count of a source toggle at the release of `presetn` |
| v0.22 (draft) | 2026-12-04 | Ho Khanh Linh | New §5.4 with Tables 5-5 to 5-10: the ports of Blocks No. 1, 2, 3, 4, 6 and 7 (name, direction, width, clock, other end), so that each block can be verified on its own, with the encoding of a line state, the one-cycle rise of `forcerxmode_x` and the bit fields of the timing values at Block No. 6 as proposals of this draft. §4.7: Block No. 6 also gives `eot_skip_bytes` to Block No. 4. No change of function |
| v0.23 (draft) | 2026-12-07 | Ho Khanh Linh | Clarifications from the verification of Block No. 2. §4.4 and Table 4-4: each exit takes effect at the next `core_clk` edge; LP-11, and before it the hold of a disabled lane, take precedence over the other exits; the outputs of Table 4-4 are registers; only an HS request that leaves CL_HS_RQST on LP-10 is an aborted HS request and a status event, an HS request ended by LP-11 and an aborted ULPS entry are not. §4.10 and Tables 5-4, 5-6, 6-1 and 6-2 name the event so: the abort flag and counter of the clock lane count aborted HS requests only. Table 4-3 and Table 5-6: a disabled clock lane is held in CL_INIT from the next `core_clk` edge, which is not a reset and keeps its status toggle. §4.7, Table 5-9 and new open item K9 (this IP): Block No. 6 lowers the `init_done` of a lane after a disable. §5.1 and Figure 5-8: `init_done` rises with the Stop state or later. Figure 4-4 shows the settle counter as Table 3-2 states it, the enable and the reset, and the byte-clock enable; the note of Figure 4-1 no longer lists the FSM states among the synchronized signals, nor a configuration clock. Chapter 8: re-initialization at the PPI. §7 and Table 9-1: the difference between the LP-RX and HS-RX delays is listed under ADR-001 |

## Conventions

| Mark | Meaning |
|---|---|
| ✅ | Required by a baseline standard, [1] or [2] (§1.5), and checked against it |
| **[CSI]** | Requirement of the CSI-2 Rx controller, the user of the PPI (C1 to C16, Appendix A) |
| ⚠️ | Assumption or proposal of this draft, not yet agreed |
| 🌐 | Taken from a public secondary source (§1.5); not confirmed by the baseline standards |
| **OPEN Kx / Sx / ADR-nnn** | Open point; see chapter 7 (decisions) and chapter 9 (open items) |

## Table of Contents

- [1. Overview](#1-overview)
- [2. Block Diagram](#2-block-diagram)
- [3. Parameters](#3-parameters)
- [4. Functions](#4-functions)
- [5. Interfaces](#5-interfaces)
- [6. Registers](#6-registers)
- [7. Design Decisions](#7-design-decisions)
- [8. Verification Requirement](#8-verification-requirement)
- [9. Open Items](#9-open-items)
- [Appendix A. Requirement Traceability](#appendix-a-requirement-traceability)
- [Appendix B. Receiver Timing Parameters](#appendix-b-receiver-timing-parameters)
- [Appendix C. Acronyms](#appendix-c-acronyms)

---

## 1. Overview

`ftel_dphy_rx` is the digital controller of a MIPI D-PHY receiver. On the physical signal path it
sits **after** the analog front-end (AFE: HS-RX, LP-RX and termination) and **before** the CSI-2 Rx
controller, to which it presents the received lanes on the PHY-Protocol Interface (PPI). The CSI-2
Rx controller calls it the "D-PHY macro".

**Who deserializes.** This IP deserializes the HS data, as announced by the AFE team:
- The AFE contains the line receivers and the termination only. Its HS-RX outputs are one bit
  stream per data lane, not sampled, and the DDR clock of the clock lane.
- This IP samples the bits on both edges of the DDR clock, cuts them into 8-bit words and generates
  the byte clock (Block No. 1, §4.3). It then finds the byte boundary from the SoT leader, aligns the
  words into bytes (Block No. 4, §4.6) and presents the bytes on the PPI.
- Line-state decoding, the HS-RX and termination enables, SoT and EoT handling and escape mode are
  in this IP too. The AFE cannot enable its termination on its own: only the sequence of line states
  tells an HS request from an escape entry (§4.3).

Signal names ending in `_x` exist once per data lane. Unless stated otherwise, signals are active High.

### 1.1 System context: physical signal path

![Figure 1-1: system context: physical signal path from the sensor to the ISP](figures/ftel_dphy_rx_system.svg)

**Table 1-1: Elements on the physical signal path**

| Element | Location | Function | Owner |
|---|---|---|---|
| CSI-2 Tx protocol | Sensor chip | Builds packets (header, ECC, payload, CRC) and distributes bytes over the lanes | Sensor vendor / Tx side |
| D-PHY Tx | Sensor chip | Serializes bytes, drives the HS and LP line levels, performs SoT/EoT, drives the clock lane | Sensor vendor / Tx side |
| Lanes | PCB | One differential clock lane and 1, 2 or 4 differential data lanes | Board |
| AFE | Receiving chip, at the pins | Receives the analog line levels - HS: \|VOD\| 140-270 mV around a ~200 mV common mode; LP: 1.1-1.3 V single-ended (D-PHY [1] ✅) - plus the termination, switched on request; outputs the HS bits unsampled, one wire per data lane, and the DDR clock of the clock lane | Analog team |
| `ftel_dphy_rx` | Receiving chip | Sampling and 1:8 deserialization of the HS bits, byte clock, line-state FSMs, SoT sync and byte alignment, EoT, escape/ULPS, errors; outputs aligned bytes on the PPI | This IP |
| CSI-2 Rx controller | Receiving chip | Lane merging, header ECC, payload CRC, frame handling, pixel unpacking | CSI team |

The order AFE → D-PHY Rx → CSI-2 Rx is fixed by what each stage needs as input:
- Only analog circuits can receive the line levels, so the AFE must be at the pins.
- The D-PHY Rx turns line states and the HS bit streams into aligned bytes.
- The CSI-2 Rx controller needs bytes to parse packet headers and check ECC/CRC.

Basis:
- CSI-2 [2] ✅ draws the same chain: pins Cp/Cn, Dxp/Dxn → D-PHY (CIL-SCNN / CIL-SFEN) → PPI → lane merger → protocol.
- The CSI-2 Rx controller does not connect to the image sensor: the sensor drives the D-PHY lanes,
  and this IP presents the recovered byte streams to the controller over the PPI **[CSI]**.

### 1.2 Layer view: why "CSI-2 Tx talks to CSI-2 Rx"

![Figure 1-2: layer view: CSI-2 Tx and CSI-2 Rx are logical peers](figures/ftel_dphy_rx_layers.svg)

- **Logical peers.** The CSI-2 transmitter and receiver are peers: both follow the packet format of
  CSI-2 v1.3 (header, ECC, CRC). This is why they are often described as "connected".
- **Physical path.** There is no direct wire between them. A packet goes down the Tx stack
  (protocol → PPI → D-PHY Tx), crosses the lanes, and goes up the Rx stack (AFE → D-PHY Rx → PPI →
  protocol).
- **Basis.** In CSI-2 [2] ✅ the lane management layer of the protocol interfaces with the D-PHY, and
  D-PHY [1] ✅ defines the PPI as the logical PHY-Protocol interface of each lane towards the
  protocol.

### 1.3 Data direction versus control direction

The CSI-2 Rx controller **controls** this IP, while this IP **delivers data** to the controller.
Because the controller's registers drive the D-PHY enables and reset, a register-level view can
make the controller look as if it were "in front of" the D-PHY. The data path runs the other way.

![Figure 1-3: data direction versus control direction](figures/ftel_dphy_rx_directions.svg)

**Table 1-2: Data, control, clock and configuration paths**

| Path | Direction | Signals | Reference |
|---|---|---|---|
| Received data and lane status | AFE → `ftel_dphy_rx` → CSI-2 Rx controller | `rxbyteclkhs`, `rxdatahs_x`, `rxvalidhs_x`, `rxactivehs_x`, `rxsynchs_x`, `rxskewcalhs_x`, Stop / ULPS / trigger / error indications, `init_done` | Inputs of the CSI-2 Rx controller **[CSI]** |
| Link control | CSI-2 Rx controller → `ftel_dphy_rx` | `cl_enable`, `dl_enable_x`, `forcerxmode_x`, `phy_core_rst` | Outputs of the controller, driven from its registers **[CSI]** |
| AFE control | `ftel_dphy_rx` → AFE | HS-RX enable, termination enable, delay taps | §5.2 |
| Reference clock | System → `ftel_dphy_rx` | `core_clk` (200 MHz) | System clock **[CSI]** |
| Timer configuration | APB subordinate, Block No. 8 → `ftel_dphy_rx` | Timer values, lane map, polarity | §4.10, §5.3, chapter 6 |

### 1.4 Baselines, release plan and features

**Baselines.**
- MIPI CSI-2 v1.3 [2] ✅ sets the minimum D-PHY feature set of a CSI-2 receiver.
- D-PHY behaviour follows D-PHY v1.1 [1] ✅. The only D-PHY v1.2 feature needed is the deskew
  calibration, required above 1.5 Gb/s **[CSI]** C4. The v1.2 specification is not available to this
  project; the deskew items are therefore design decisions (ADR-004).

**Table 1-3: Release plan (proposed, OPEN K1)**

| Release | Line rate per lane | Deskew | Target use |
|---|---|---|---|
| R1 | 80-1500 Mb/s | Deskew burst **detected** and flagged on `rxskewcalhs_x`; no calibration | OS04C10 (750 Mb/s), 4K single exposure |
| R2 | 80-1792 Mb/s | Calibration active (Block No. 5) | 4K staggered HDR RAW12 **[CSI]** C4 |

**Features.**
- One clock lane and 1, 2 or 4 data lanes (`PARA_NUM_LANES` = 4) **[CSI]** C2.
- PPI with an 8-bit data path per lane on one shared `rxbyteclkhs` = line rate / 8, the HS DDR clock
  divided by 4 **[CSI]** C3.
- Clock lane: HS entry and exit, continuous-clock operation (mandatory, CSI-2 [2] ✅), and
  clock-lane ULPS (D-PHY [1] ✅). The clock-lane FSM also handles LP entry between bursts, but the
  EoT delay line needs `rxbyteclkhs` after each burst for longer than a non-continuous clock runs
  (§4.6 design note), so this IP needs a continuous clock ⚠️, as the system uses **[CSI]** C5. When
  the clock lane leaves HS after the last burst, the tail of that burst also needs the clock for
  longer than the minimum TCLK-POST (OPEN S12).
- Data lanes: sampling and 1:8 deserialization of the HS bits, SoT/EoT (D-PHY [1] ✅), sync
  detection with single-bit error tolerance, trailer removal, escape mode with **ULPS and Triggers**
  (D-PHY [1] ✅). Low-Power Data Transmission (LPDT) is not in R1 (OPEN K2).
- Error indications: SoT error, SoT sync error, escape entry error, false control error (D-PHY
  [1] ✅); EoT sync error as status. An HS RX timeout guarantees that `rxactivehs_x` falls while the
  byte clock runs, because the CSI-2 controller has no timeout of its own **[CSI]** C11.
- Initialization: TINIT detection and `init_done`, reset request `phy_core_rst`, per-lane enables,
  `forcerxmode_x` **[CSI]** C14, C16.
- Programmable receiver timing (THS-SETTLE, TCLK-SETTLE, TINIT, timeouts), counted in `core_clk`
  (200 MHz) **[CSI]** C15.

**Out of scope.** The CSI-2 protocol layer (packet header, ECC, CRC, pixel unpacking) is in the
CSI-2 Rx controller; this IP never parses byte content. The AFE, which holds the line receivers and
the termination only, is outside this IP; its interface is defined in §5.2 (details OPEN ADR-001).
Reverse direction, turnaround and 8b9b coding are not supported (unidirectional slave per CSI-2 [2] ✅).

### 1.5 References

This document states every rule and value it uses; the references give their origin. [1] and [2]
are the baseline standards that this IP follows; [3] is a public secondary source, used where the
baseline standards are not available to this project.

- [1] MIPI Alliance, Specification for D-PHY, version 1.1.
- [2] MIPI Alliance, Specification for Camera Serial Interface 2 (CSI-2), version 1.3.
- [3] Lattice Semiconductor, CSI-2/DSI D-PHY Rx IP User Guide, FPGA-IPUG-02081-2.1, January 2024,
  section 2.4.1: a receiver detects the D-PHY skew-calibration burst by its all-ones sync pattern;
  the detection is required above 1.5 Gb/s and ends when the lines return to LP-11.

---

## 2. Block Diagram

### 2.1 Lane modules (D-PHY reference)

D-PHY [1] ✅ describes every lane as a Universal Lane Module: a Lane Control and Interface Logic
(CIL) block between the PPI and the line-side functions HS-TX, HS-RX, LP-TX, LP-RX and LP-CD. A PHY
implements a stripped-down module per lane type, named after its functions (the letters are spelled
out for CIL-SFEN below). The slave side of a unidirectional data lane contains HS-RX, LP-RX and a
CIL-SFXN; the slave side of a clock lane contains HS-RX, LP-RX and a CIL-SCNN. CSI-2 [2] ✅ uses
CIL-SFEN for the data lanes.

- **CIL-SFEN.** Slave side, Forward-only high-speed, Escape mode with Events only (triggers and
  ULPS), No reverse escape. With LPDT (OPEN K2) the data lanes become CIL-SFAN.
- **AFE share.** Only the line-side receivers, HS-RX and LP-RX, and the switched termination are in
  the AFE, as announced by the AFE team. The data sampler and HS-Deserialize are in this IP: Block
  No. 1 samples each data lane on both edges of the clock-lane DDR clock, cuts the bits into 8-bit
  words at an arbitrary boundary and divides the DDR clock by 4 into `rxbyteclkhs`, line rate / 8;
  Block No. 4 finds the byte boundary (Table 2-1).
- **Clock lane.** It has no escape decoder: its ULPS entry is a line-state sequence handled by the
  clock-lane FSM (D-PHY [1] ✅).
- **Wires.** One clock lane and N data lanes use 2 × (N + 1) interconnect wires (D-PHY [1] ✅).

![Figure 2-1: data lane module: Universal Lane Module reduced to CIL-SFEN](figures/ftel_dphy_rx_ulm_data.svg)

![Figure 2-2: clock lane module: Universal Lane Module reduced to CIL-SCNN](figures/ftel_dphy_rx_ulm_clock.svg)

![Figure 2-3: lane configuration: one clock lane and N forward-only data lanes](figures/ftel_dphy_rx_lanes.svg)

Where each function of the Universal Lane Module of D-PHY [1] is implemented:

**Table 2-1: Universal Lane Module functions and where they are implemented**

| ULM function | Data lane (CIL-SFEN) | Clock lane (CIL-SCNN) |
|---|---|---|
| HS-RX with termination, LP-RX | AFE | AFE |
| HS-TX, LP-TX, LP-CD | Not used: unidirectional slave, no turnaround | Not used |
| TX Ctrl Logic, Esc Encoder, HS-Serialize, Sequences | Not used: transmit side | Not used |
| Data Sampler | No.1: samplers on both edges of the DDR clock | Not used: the HS-RX output is the DDR clock, which No.1 divides by 4 into `rxbyteclkhs` |
| HS-Deserialize | No.1: 1:8 at an arbitrary boundary. No.4: finds the byte boundary from the SoT leader (sync search) and aligns the bytes | Not used |
| Ctrl Decoder | No.1: synchronization, glitch filter, LP state. No.3: line-state sequences | No.1, also clock-activity detection. No.2: line-state sequences |
| Esc Decoder | No.3: ULPS and trigger commands | Not used |
| State Machine | No.3; timers and initialization in No.6 | No.2; timers and initialization in No.6 |
| Error detect | No.3: `errcontrol_x`, `erresc_x`. No.4: `errsoths_x`, `errsotsynchs_x`, EoT sync error | No.2: aborted HS request, status only (No.8) |
| Data IF logic | No.4: EoT trailer removal. No.7: PPI data outputs | Not used |
| Ctrl IF logic | No.6: `dl_enable_x`, `forcerxmode_x`. No.7: PPI outputs | No.6: `cl_enable`. No.7: PPI outputs |
| Not in the v1.1 module | No.5: deskew (D-PHY v1.2, R2). No.8: configuration and status | No.8: configuration and status |

### 2.2 Top level

![Figure 2-4: ftel_dphy_rx top-level block diagram](figures/ftel_dphy_rx_top.svg)

Each data lane slice is the CIL-SFEN of Figure 2-1; the clock lane slice is the CIL-SCNN of
Figure 2-2. Output groups in the figure, by the Source column of §5.1:
- HS outputs: the `rxbyteclkhs` outputs from No.4.
- LP / escape outputs: the outputs from No.3, `rxclkesc_x` and the LPDT outputs tied to 0 (K2).
- Clock-lane outputs: the outputs from No.2.

**Table 2-2: Blocks of the top level**

| Block | Name | Instances | Clock domain | Release |
|---|---|---|---|---|
| No.1 | AFE Adapter | per lane + clock lane | `core_clk` (LP path, clock activity), DDR clock (samplers, deserializer, byte-clock divider), `rxbyteclkhs` (HS path) | R1 |
| No.2 | Clock Lane Control (CIL-SCNN) | 1 | `core_clk` | R1 |
| No.3 | Data Lane Control (CIL-SFEN) | per data lane | `core_clk` | R1 |
| No.4 | HS Receive Datapath | per data lane | `rxbyteclkhs` | R1 |
| No.5 | Deskew Controller | per data lane | `rxbyteclkhs` | R2 |
| No.6 | Timing & Init Control | 1 | `core_clk` | R1 |
| No.7 | PPI Output Stage | 1 | `rxbyteclkhs` (HS signals), asynchronous (LP signals) | R1 |
| No.8 | Configuration & Status | 1 | `core_clk` (APB `pclk`) | R1 |

---

## 3. Parameters

Synthesis-time parameters. Values that depend on an open item show the default used by this draft.

**Table 3-1: Synthesis parameters**

| # | Parameter | Value / formula | Type | Description |
|---|---|---|---|---|
| 1 | `PARA_NUM_LANES` | 4 | Configurable | Data lane slices instantiated: 1, 2 or 4 **[CSI]** C2. Lanes are enabled at run time by `dl_enable_x` |
| 2 | `PARA_DESER_RATIO` | 8 | Fixed | Ratio of the deserializer of Block No. 1 and width of `rxdatahs_x` **[CSI]** C3. Kept as a parameter so a 1:16 deserializer can be supported later |
| 3 | `PARA_CORE_CLK_MHZ` | 200 | Fixed | Reference clock of all timers **[CSI]** C15; resolution 5 ns |
| 4 | `PARA_DESKEW_EN` | 0 (R1), 1 (R2) | Configurable | Instantiates Block No. 5. When 0, deskew bursts are still detected (Block No. 4) |
| 5 | `PARA_LPDT_EN` | 0 | Configurable | Instantiates LPDT reception. When 0, LPDT PPI outputs are tied inactive (OPEN K2) |
| 6 | `PARA_LP_SYNC_STAGES` | 2 | Fixed | Synchronizer depth of the LP-RX inputs into `core_clk` |
| 7 | `PARA_LP_FILTER_CYC` | 2 ⚠️ | Configurable | Glitch filter on LP states, in `core_clk` cycles. Bounded by the termination-enable budget (Appendix B) and by the maximum LP glitch width passed by the AFE (OPEN ADR-001) |
| 8 | `PARA_EOT_DELAY_BYTES` | 32 (R1), 36 (R2) ⚠️ | Configurable | Depth of the EoT delay line (Block No. 4). Shall hold TEOT,max plus the LP-11 detection latency, the crossing and the hold of the EoT request at the highest line rate, less the data path latency: about 30 bytes at 1500 Mb/s, 35 at 1792 Mb/s (§4.6) ⚠️. S5 confirms the Tx timing. The depth also sets the clock the Tx must supply after the last burst (S12) |
| 9 | `PARA_SYNC_SEARCH_BYTES` | 16 ⚠️ | Configurable | Byte clocks searched for the sync sequence before `errsotsynchs_x` is raised, counted from the first non-zero word after the sync-search start ⚠️ (§4.6); a burst that ends earlier without a lock raises it at its end |
| 10 | `PARA_DLY_TAP_WIDTH` | To be determined | Configurable | Width of the delay-tap control of a delay line in front of the samplers (R2, ADR-004; the AFE has none) |
| 11 | `PARA_STOP_DRAIN_EN` | 0 | Configurable | Meaning of `stopstate_x` (§4.5). 0: the Stop state of the lane, as D-PHY [1] ✅ defines it. 1: Stop state, and no HS output of the burst left in Block No. 4, so `stopstate_x` rises after the last HS output of the burst at the PPI; it then gives no pulse between two bursts closer than the drain of the delay line and, like the tail of the burst, needs `rxbyteclkhs` after the last burst (S12). The lane FSM is the same with both values. Which one the CSI-2 Rx controller needs is OPEN ADR-006 |
| 12 | `PARA_CNT_WIDTH` | 8 ⚠️ | Configurable | Width of each event counter of Block No. 8, 1 to 8 (a counter field of chapter 6 has 8 bits); the counters saturate (§4.10) |
| 13 | `PARA_LANE_SEL_W` | 1 when `PARA_NUM_LANES` ≤ 2, else 2 | Derived | Width of one lane-map field at the configuration ports `cfg_lane_map` (Table 5-4): the wrapper derives it from `PARA_NUM_LANES`, the integration passes the same value to Block No. 8 |

Run-time programmable timing values (reset defaults; software programs them through Block No. 8, chapter 6):

**Table 3-2: Run-time timing fields**

| Field | Default | Basis |
|---|---|---|
| `hs_settle_cyc` | 19 ⚠️ | Length of DL_HS_TERM, which ends with the start of the sync search (§4.6): places that start after THS-SETTLE,min and before the first 1 of a leader sent at the minimum THS-PREPARE + THS-ZERO, for the word latency Λ of Block No. 1 (Appendix B, ADR-007); 19 at 1500 Mb/s with Λ = 2 ⚠️. Rate dependent: software programs the value of Appendix B for the line rate before enabling the lanes ⚠️ |
| `clk_settle_cyc` | 33 ⚠️ | Length of CL_HS_TERM in cycles: the centre of TCLK-SETTLE (95-300 ns → 197.5 ns) minus the entry into CL_HS_TERM, 30-35 ns after the start of LP-00 (Appendix B) |
| `tinit_cyc` | 20 000 | TINIT,SLAVE ≥ 100 µs (D-PHY [1] ✅) |
| `hs_rx_timeout_cyc` | 2^18 (1.31 ms) ⚠️ | Longer than the longest burst: 5802-byte line at 80 Mb/s on one lane ≈ 580 µs; the longest burst per lane is OPEN K8 |
| `esc_timeout_cyc` | 2^18 ⚠️ | Escape-mode watchdog (D-PHY [1] ✅, informative); scope and expiry in §4.7 |
| `eot_skip_bytes` | 14 ⚠️ | Newest delay-line entries discarded before the last-transition search (§4.6). E = ⌊(THS-TRAIL,min + 24 ns) / byte period⌋ is the smallest value that can cut into the payload: THS-TRAIL,min = max(8·UI, 60 ns + 4·UI), and 24 ns is the shortest delay from LP-11 to the fall of the sync-search start, (`PARA_LP_SYNC_STAGES` + `PARA_LP_FILTER_CYC` + 1) × 5 ns = 25 ns less 1 ns, fitted to the RTL with LP-11 at every phase of the byte clock and of `core_clk`; the hold of Block No. 4 offsets the crossing against the data path latency (§4.6). `eot_skip_bytes` = max(E − 2, 0) keeps one byte of margin to E; at 1500 Mb/s ⌊(62.7 + 24) / 5.33⌋ − 2 = 14. The difference between the LP-RX and HS-RX delays of the AFE adds to the 24 ns (OPEN ADR-001). Rate dependent, programmed with `hs_settle_cyc` (Appendix B) ⚠️ |

---

## 4. Functions

### 4.1 Clock

**Table 4-1: Clocks**

| Clock | Source | Frequency | Used by | Notes |
|---|---|---|---|---|
| `core_clk` | System, free-running **[CSI]** | 200 MHz | Blocks No. 1 (LP path, clock activity), 2, 3, 6, 8 | All LP-state, escape and timer logic. Escape reception is by oversampling (ADR-002). Block No. 8 uses it as its APB clock `pclk` (§4.10) |
| DDR clock `afe_cl_hs_clk` | AFE: HS-RX output of the clock lane | Line rate / 2; 750 MHz at 1500 Mb/s, 896 MHz at 1792 Mb/s | Block No. 1: samplers (both edges), deserializer, byte-clock divider, clock-activity toggles | Runs only while the clock lane is in HS; its pulses during TCLK-SETTLE are ignored (§4.3) |
| `rxbyteclkhs` | Block No. 1: DDR clock / 4 through a clock gate | Line rate / 8; 187.5 MHz at 1500 Mb/s, 224 MHz at 1792 Mb/s | Blocks No. 1 (HS path), 4, 5, 7 | Runs only while the clock lane is in CL_HS_CLK (§4.3). Forwarded to the PPI as `rxbyteclkhs` **[CSI]** C3 |

Clock-domain crossings:

**Table 4-2: Clock-domain crossings**

| From → To | Signals | Method |
|---|---|---|
| AFE LP-RX (asynchronous) → `core_clk` | `afe_lp_dp_x`, `afe_lp_dn_x`, `afe_cl_lp_dp`, `afe_cl_lp_dn` | `PARA_LP_SYNC_STAGES` flip-flops + `PARA_LP_FILTER_CYC` glitch filter |
| AFE HS-RX → DDR clock | `afe_hs_bit_x` | Source-synchronous: sampled on both edges of the DDR clock, which the transmitter sends centred in the bits (D-PHY [1] ✅); hand-placed samplers within the setup and hold window (§4.3) ⚠️ |
| DDR clock → `rxbyteclkhs` | Words of the deserializer of Block No. 1 | Synchronous: `rxbyteclkhs` is generated from the DDR clock, and each word is held for four DDR clock periods; timed by STA, no synchronizer ⚠️ |
| DDR clock → `core_clk` | Clock-activity toggles of Block No. 1 | Level, 2-flop synchronizers; the clock is active while one toggle has changed within the last 8 `core_clk` cycles (§4.3) ⚠️ |
| `core_clk` → DDR clock | Byte-clock enable (Block No. 2, High in CL_HS_CLK) | Reset synchronizer in the DDR clock: cleared at once when the enable falls, set on the second DDR clock edge after it rises; it enables the clock gate of `rxbyteclkhs` and releases the byte-clock divider (§4.3) ⚠️ |
| `core_clk` → `rxbyteclkhs` | Sync-search start (Block No. 3 → No. 4) | Level, 2-flop synchronizer. Block No. 4 starts the sync search on its rise; it holds the fall for three byte clocks and takes the held fall as the EoT request, so the start, the active flag and the EoT request cannot arrive out of order ⚠️ (§4.6) |
| `rxbyteclkhs` → `core_clk` | HS busy (Block No. 4 → No. 3) | Level, 2-flop synchronizer of a register in `rxbyteclkhs`, High while the held sync-search start is High or an entry with the active or the skew-calibration flag is in the delay line (§4.6). Used only with `PARA_STOP_DRAIN_EN` = 1, to hold `stopstate_x` Low (§4.5) ⚠️ |
| `rxbyteclkhs`, `core_clk` → Block No. 8 (`core_clk`) | Status events of Blocks No. 2, 3, 4 and 6 | Each event toggles a signal in its own domain; a 2-flop toggle synchronizer and an edge detector in Block No. 8 turn each toggle into one event, also for the events of the `core_clk` blocks ⚠️. The lane FSM states are `core_clk` signals that Block No. 8 reads without a synchronizer |
| `phy_core_rst`, `cl_enable`, `dl_enable_x` → Block No. 8 (`core_clk`) | Clear of the destination halves of the status toggle synchronizers | `phy_core_rst` through a reset synchronizer; the enables through 2-flop synchronizers and a register, as in Block No. 6, then a reset synchronizer (§4.10) ⚠️ |
| Enables (`lite_aclk`) → `core_clk` | `cl_enable`, `dl_enable_x`, `forcerxmode_x` | Level, 2-flop synchronizers; `lite_aclk` is the register clock of the CSI-2 Rx controller, and the PPI defines the enables as level sensitive **[CSI]** C14 |
| Block No. 8 (`core_clk`) → `core_clk` / `rxbyteclkhs` | Timer values, lane map, polarity | Quasi-static: software changes them only while the affected lanes are disabled |
| `core_clk` → PPI outputs and Block No. 4 of the `rxbyteclkhs` domain | Synchronized lane enables | Combinational gating at the output stage (§4.9), and an asynchronous clear of Block No. 4 of the lane, released through a reset synchronizer in `rxbyteclkhs` (§4.2) ⚠️. An enable may change at any time |

The crossings use three cells (Figure 4-1):
- **Level synchronizer.** A chain of flip-flops in the destination clock: `PARA_LP_SYNC_STAGES` for the
  LP-RX inputs, 2 elsewhere.
- **Toggle synchronizer.** A one-cycle event inverts a flip-flop in the source clock. The level crosses
  through two flip-flops, and a third flip-flop with an XOR gate turns each change into a one-cycle
  pulse in the destination clock. Two events of one kind must be at least three destination cycles
  apart; each event listed above occurs at most once per burst or per LP sequence ⚠️.
- **Reset synchronizer.** §4.2. One more, in the DDR clock, sets the enable of the clock gate of
  `rxbyteclkhs` and releases the byte-clock divider (§4.3).

![Figure 4-1: synchronizer cells: level, toggle and reset](figures/ftel_dphy_rx_sync_cells.svg)

### 4.2 Reset

**Table 4-3: Reset controls**

| Control | Type | Scope | Behaviour |
|---|---|---|---|
| `phy_core_rst` | Input, asynchronous assert, synchronous release per domain | Whole IP | Asserted ≥ 40 `core_clk` cycles by the CSI-2 controller **[CSI]** C14. On release every lane restarts initialization (§4.7). Polarity and synchronicity OPEN K6; draft assumes active High, asynchronous |
| `cl_enable`, `dl_enable_x` | Input, level | One lane | Low: the lane is shut down - AFE enables off, lane FSM held in its INIT state (§4.7; the clock lane from the next `core_clk` edge, a hold and not a reset, so its status toggle keeps its value, Table 5-6), PPI outputs of the lane at their inactive values (Enable of the PPI, D-PHY [1] ✅). Block No. 4 of a data lane is cleared while its `dl_enable_x` or `cl_enable` is Low, so a burst cut by a disable is not delivered later ⚠️ |
| `forcerxmode_x` | Input, level | One data lane | Rising edge: the lane FSM returns to DL_INIT immediately and re-initializes; it reaches DL_STOP after LP-11 held for `tinit_cyc`, also while `forcerxmode_x` stays High, so the controller can observe Stop state for TINIT before it releases the signal (D-PHY [1] ✅: the lane waits for a Stop state) ⚠️. Asserted only while the lane is in Stop state **[CSI]**; exact semantics OPEN K6 |

Each clock domain has a reset synchronizer in Block No. 6 (Figure 4-1): `phy_core_rst` clears its two
flip-flops asynchronously. The second flip-flop is the active-low reset of the domain, released on the
second clock edge after `phy_core_rst` falls. The `rxbyteclkhs` domain therefore leaves reset only when
the byte clock runs. The clock lane is in HS before any data lane leaves Stop (TCLK-PRE, D-PHY
[1] ✅), so Block No. 4 is out of reset before its first burst ⚠️: at 80 Mb/s `rxbyteclkhs` starts at
most about 190 ns after the first clock edge (clock-activity detection and clock gate, §4.3) and
Block No. 4 is released two byte clocks later, before a data lane that starts its HS request at the
minimum TCLK-PRE can enter DL_HS_RX. The DDR-clock domain (clock-activity toggles of Block No. 1)
likewise leaves reset on the second DDR clock edge. The byte-clock divider and the load phase of the
deserializer are held in reset while the clock gate of `rxbyteclkhs` is closed (§4.3); the samplers,
shift registers and parallel registers of the deserializer hold data only and have no reset ⚠️.
Block No. 4 of each data lane has one more reset synchronizer in `rxbyteclkhs`, cleared also while
the synchronized `dl_enable_x` or `cl_enable` is Low; it is released on the second byte-clock edge
after the lane is enabled ⚠️.

### 4.3 AFE Adapter (Block No. 1)

**Overview.** Isolates the rest of the IP from the AFE, and holds what the AFE does not do: the
samplers, the 1:8 deserializer, the byte clock and the clock-activity detection (§1). It is the
only block that changes when the AFE changes.

**Function** (Figure 4-2).
- LP path: synchronizes each LP-RX output into `core_clk` (`PARA_LP_SYNC_STAGES` flip-flops), swaps
  Dp and Dn when the polarity bit of the physical lane is set, filters the 2-bit line state and
  presents one of LP-11, LP-10, LP-01, LP-00 per lane. The filter accepts a new state once it has
  been sampled `PARA_LP_FILTER_CYC` + 1 times in a row (Figure 4-3): at the LP-RX output a state
  shorter than `PARA_LP_FILTER_CYC` cycles is always ignored, and one of `PARA_LP_FILTER_CYC` + 1
  cycles or longer is always accepted ⚠️. The LP state follows a change at the LP-RX output after
  (`PARA_LP_SYNC_STAGES` + `PARA_LP_FILTER_CYC`) cycles plus a sampling delay of 0 to 1 cycle: the LP
  detection latency, 20-25 ns with the defaults, one cycle more when the first synchronizer flip-flop
  resolves late ⚠️.
- HS deserializer, one per physical data lane, clocked by the DDR clock `afe_cl_hs_clk` ⚠️:
  - Samplers: a flip-flop on the rising edge and one on the falling edge of the DDR clock sample
    `afe_hs_bit_x`. The transmitter places each clock edge in the middle of a bit (D-PHY [1] ✅), so
    the two flip-flops take alternate bits. They are hand-placed with their clock buffers (design
    note below).
  - Each sampler shifts into a 4-bit shift register on its own clock edge. Once every four DDR clock
    periods, at a phase set by the byte-clock divider, a parallel register per edge takes the four
    bits. The two parallel registers together hold 8 consecutive bits, interleaved in the order
    received, bit 0 received first: the word of the lane.
  - The word boundary is where the divider happens to be, not where the bytes of the burst begin;
    Block No. 4 finds the byte boundary (§4.6). The words of all lanes are cut at the same time.
  - Each sampler, shift register and parallel register works on one edge of the DDR clock. The load
    phase of the parallel registers is a strobe of the divider on the rising edge; the falling-edge
    parallel register takes it through one flip-flop on the falling edge, half a DDR clock period
    later. The path into that flip-flop is the only one of the deserializer shorter than one DDR
    clock period (design note on the sampler timing) ⚠️. The parallel registers hold each word for
    four DDR clock periods, so its transfer into `rxbyteclkhs` has several DDR clock periods ⚠️.
- Byte clock: a divider by 4 of the DDR clock gives line rate / 8. A clock gate passes it as
  `rxbyteclkhs` only while the clock lane is in CL_HS_CLK (Block No. 2). The gate enable is cleared
  at once when the clock lane leaves CL_HS_CLK and set two DDR clock edges after it enters it (reset
  synchronizer, §4.1), so `rxbyteclkhs` starts within about one byte clock after `cl_rxclkactivehs`
  rises ⚠️. While the gate enable is cleared, the divider and the load phase are held in reset:
  `rxbyteclkhs` is Low while the gate is closed, even when the DDR clock stopped in the high half of
  the divided clock, and its first pulse after the gate opens is complete ⚠️. Pulses at the HS-RX
  output while the clock lane starts or leaves HS never reach `rxbyteclkhs`; D-PHY [1] ✅ lets the
  receiver ignore the clock-lane transitions during TCLK-SETTLE.
- Clock activity, for Block No. 2: two toggle flip-flops on the rising edge of the DDR clock, one
  that changes on every edge (line rate / 4) and one that changes on every fourth edge (line
  rate / 16). They run whenever the DDR clock runs, independent of the clock gate and the divider.
  Each crosses into `core_clk` through a 2-flop synchronizer. The clock is active while one of them
  has changed within the last 8 `core_clk` cycles (40 ns), and inactive otherwise ⚠️.
  - The loss of the clock is seen 45-55 ns after the last toggle change that `core_clk` sees: the
    last rising edge of the DDR clock, or up to three DDR clock periods earlier where the toggle of
    every edge aliases. `cl_rxclkactivehs` falls one `core_clk` cycle later, at most 60 ns after the
    last clock edge, so within TCLK-MISS (60 ns) at every rate ⚠️.
  - Two toggles are needed because `core_clk` (200 MHz) sees a toggle whose frequency is near a
    multiple of 200 MHz as almost constant: line rate / 4 is 200 MHz at 800 Mb/s and 400 MHz at
    1600 Mb/s, where line rate / 16 is 50 and 100 MHz. At 80 Mb/s the toggle of every edge changes
    every 25 ns ⚠️.
- HS path: registers the word of each lane on `rxbyteclkhs` in two stages, which set the word
  latency Λ = 2 (§5.2), and inverts all its bits when the polarity bit of the physical lane is set
  (P/N polarity inversion). Alignment is done in Block No. 4.
- Lane mapping: one configuration field per logical lane selects its physical lane, for the LP
  path and the HS path alike. At reset each logical lane selects the physical lane of the same number
  and every polarity bit is 0 ⚠️. Software programs a permutation. The AFE enables of a physical lane
  are the OR of the requests of the logical lanes that select it, so a physical lane that no logical
  lane selects has its enables off; its delay taps come from the lowest-numbered logical lane that
  selects it ⚠️. The clock lane is neither inverted nor remapped ⚠️ (S9).
- Drives the AFE controls requested by Blocks No. 2, 3 and 5: HS-RX enable, termination enable,
  delay taps (R2). The FSM outputs `hs_en_x`, `term_en_x`, `cl_hs_en` and `cl_term_en` are internal
  requests, driven by registers; this block passes them to the AFE ports `afe_*` of §5.2 through the
  lane mapping without a further register, so the enable timing of Appendix B is unchanged ⚠️.

![Figure 4-2: Block No. 1, AFE Adapter: LP path, HS deserializer, byte clock and clock activity](figures/ftel_dphy_rx_afe_adapter.svg)

![Figure 4-3: LP glitch filter of Block No. 1](figures/ftel_dphy_rx_lp_filter.svg)

**Design note ⚠️.** TD-TERM-EN (≤ 35 ns + 4·UI) and TCLK-TERM-EN (≤ 38 ns) are measured from the
LP-00 crossing at the line. The termination enable is issued without an extra timer, by the register
of the FSM state entered on LP-00: 25-30 ns after the LP-RX output changes with the defaults (the LP
detection latency plus one cycle). The AFE then has 5-10 ns + 4·UI on a data lane and 8-13 ns on the
clock lane for its LP-RX delay and the termination switch, 5 ns less when the first synchronizer
flip-flop resolves late. If the AFE cannot meet this budget, `PARA_LP_FILTER_CYC` is reduced
(Appendix B) ⚠️. The AFE cannot switch the termination on its own: an HS request is the sequence
LP-11, LP-01, LP-00, while an escape entry, LP-11, LP-10, LP-00, LP-01, LP-00, also passes from
LP-01 to LP-00, and ULPS holds LP-00 (D-PHY [1] ✅). Only the line-state sequence of the lane FSM
tells them apart; a termination switched on LP-00 alone would load the lines during escape mode.

**Design note ⚠️ (sampler timing, OPEN ADR-001).** D-PHY [1] ✅ gives the receiver a setup and hold
window of 0.3·UI when its maximum rate is 1 Gb/s and of 0.4·UI above: 300 ps at 1 Gb/s, 267 ps at
1500 Mb/s, 223 ps at 1792 Mb/s (Appendix B). The window has to hold the aperture of the sampling
flip-flop (setup plus hold) and every difference between the clock and data delays from the AFE
inputs to the samplers: the HS-RX of the AFE, the wiring and the clock buffers of this IP.
- With the 22 nm standard cells assumed for this IP (core supply 0.8 V), the aperture of a D
  flip-flop is about 20 ps in the fast corner (0.88 V, −40 °C) and 35 ps in the slow corner (0.72 V,
  125 °C); one clock buffer takes about 15-20 ps in the fast corner and 25-30 ps in the slow one ⚠️.
- A clock tree of three buffer levels built by the usual flow varies by about 30 ps over the
  corners, and its whole delay, 45-90 ps, falls on one side of the window unless the data inputs are
  delayed to match. The samplers, the buffers of the DDR clock that drive them and the data inputs to
  them are therefore placed by hand next to the AFE, with the clock and data paths built from the
  same cells so that their delays track; the rest of the IP uses the usual flow ⚠️.
- In the slow corner this leaves about ±115 ps at 1500 Mb/s, ±95 ps at 1792 Mb/s and ±130 ps at
  1 Gb/s for the clock-to-data delay differences of the AFE and of this IP together, the duty-cycle
  error of the DDR clock included.
- The load phase of the falling-edge parallel register is the one path of half a DDR clock period
  (deserializer above). Half a period, plus the delay of the clock inverter of the falling edge, has
  to hold the clock-to-output delay of one flip-flop and the setup time of the next. A trial
  synthesis in the slow corner, before wiring and with ideal clocks, leaves about 470 ps at
  1500 Mb/s and 360 ps at 1792 Mb/s. Its two flip-flops are placed next to each other, with the
  samplers ⚠️.
- OPEN with physical design: the cell library and its body bias, the sign-off corners and the hand
  placement. OPEN with the AFE team: the clock-to-data delay difference and the duty cycle of the
  DDR clock at the AFE outputs, and the maximum line rate of the HS-RX.

### 4.4 Clock Lane Control (Block No. 2)

**Overview.** Implements CIL-SCNN: clock-lane HS entry/exit and clock-lane ULPS (D-PHY [1] ✅).

**Table 4-4: Clock lane FSM**

| State | Line state | Exit condition → next state | Outputs |
|---|---|---|---|
| CL_INIT | any | LP-11 held for `tinit_cyc` → CL_STOP | - |
| CL_STOP | LP-11 | LP-01 → CL_HS_RQST; LP-10 → CL_ULPS_RQST | `cl_stopstate` = 1 |
| CL_HS_RQST | LP-01 | LP-00 → CL_HS_PRPR; LP-11 → CL_STOP; LP-10 → CL_WAIT (aborted HS request: status event, no PPI error) ⚠️ | - |
| CL_HS_PRPR | LP-00 | termination enable issued → CL_HS_TERM | `cl_term_en` = 1 |
| CL_HS_TERM | LP-00 → HS | `clk_settle_cyc` elapsed and clock active → CL_HS_CLK ⚠️ | `cl_hs_en` = 1 |
| CL_HS_CLK | HS clock | clock activity lost (TCLK-MISS) → CL_HS_END | `cl_rxclkactivehs` = 1, byte-clock enable = 1 |
| CL_HS_END | HS-0 / trail | LP-11 → CL_STOP | HS-RX disabled |
| CL_ULPS_RQST | LP-10 | LP-00 → CL_ULPS; LP-11 → CL_STOP; LP-01 → CL_WAIT (aborted entry, D-PHY [1] ✅; no status event) | - |
| CL_ULPS | LP-00 | LP-10 (Mark-1) → CL_ULPS_EXIT | `cl_ulpsclknot` = 0, `cl_ulpsactivenot` = 0 |
| CL_ULPS_EXIT | LP-10 | LP-11 → CL_STOP | `cl_ulpsclknot` = 0, `cl_ulpsactivenot` = 1 **[CSI]** |
| CL_WAIT | any | LP-11 → CL_STOP | - |

Figure 4-4 shows the FSM and its settle counter.
- Each exit takes effect at the next `core_clk` edge after its condition is sampled.
- Every state except CL_INIT goes to CL_STOP on LP-11, and LP-11 takes precedence over every other
  exit ⚠️. The hold of a disabled lane in CL_INIT takes precedence over LP-11 (Table 5-6).
- Outputs not listed keep their inactive value (§5.1), except that `cl_term_en` stays 1 from
  CL_HS_PRPR to CL_HS_END and `cl_hs_en` stays 1 in CL_HS_TERM and CL_HS_CLK ⚠️. The outputs of
  Table 4-4 are registers, so the AFE controls are glitch-free.
- Aborted HS request: only an HS request that leaves CL_HS_RQST on LP-10 is aborted. It is a status
  event of Block No. 8 (§4.10) and no PPI error. An HS request that ends on LP-11, and an aborted ULPS
  entry (CL_ULPS_RQST left on LP-01), are not counted ⚠️.
- CL_INIT ends when Block No. 6 reports that the lane has seen LP-11 for `tinit_cyc` (§4.7).
- The settle counter counts `core_clk` cycles in CL_HS_TERM and restarts outside it. CL_HS_TERM lasts
  at least `clk_settle_cyc` cycles and ends once the clock is active ⚠️ (Figure 5-7): TCLK-ZERO,
  HS-0 without clock transitions, can outlast TCLK-SETTLE, and the CSI-2 Rx controller takes
  `cl_rxclkactivehs` as the only indication that `rxbyteclkhs` is running **[CSI]**; `rxbyteclkhs`
  starts within about one byte clock after it rises (§4.3) ⚠️.
- "Clock active" and "clock activity lost" come from the clock-activity detection of Block No. 1
  (§4.3). The byte-clock enable opens the clock gate of `rxbyteclkhs` (§4.3).

![Figure 4-4: Block No. 2, clock lane FSM and settle counter](figures/ftel_dphy_rx_cl_fsm.svg)

**Design note ⚠️ (TCLK-MISS, ≤ 60 ns).** At 80 Mb/s the byte clock period is 100 ns, so the loss of
the clock cannot be detected within 60 ns from `rxbyteclkhs` alone. Block No. 1 therefore also
watches toggles of the DDR clock, and `cl_rxclkactivehs` falls at most 60 ns after the last clock
edge at every rate (§4.3).

### 4.5 Data Lane Control (Block No. 3)

**Overview.** Implements CIL-SFEN: the Control-mode FSM of a unidirectional slave data lane, HS
entry, EoT hand-over and escape mode (D-PHY [1] ✅).

**Table 4-5: Data lane FSM**

| State | Line state | Exit condition → next state | Outputs / actions |
|---|---|---|---|
| DL_INIT | any | LP-11 held for `tinit_cyc` → DL_STOP | - |
| DL_STOP | LP-11 | LP-01 → DL_HS_RQST; LP-10 → DL_LP_RQST | `stopstate_x` = 1; with `PARA_STOP_DRAIN_EN` = 1 only while HS busy is Low ⚠️ |
| DL_HS_RQST | LP-01 | LP-00 → DL_HS_PRPR; other → DL_ERR | - |
| DL_HS_PRPR | LP-00 | termination enable issued → DL_HS_TERM | `term_en_x` = 1 |
| DL_HS_TERM | LP-00 → HS | `hs_settle_cyc` elapsed → DL_HS_RX | `hs_en_x` = 1 |
| DL_HS_RX | HS | LP-11 → DL_HS_EOT; `hs_rx_timeout_cyc` elapsed → DL_HS_EOT (timeout status) | Block No. 4 active, sync-search start |
| DL_HS_EOT | LP-11, or HS after the timeout | One cycle: LP-00 (the line still in HS after the HS RX timeout) → DL_HS_WAIT; other → DL_STOP ⚠️ | - (EoT requested by the fall of the sync-search start; Block No. 4 completes it on its own) |
| DL_HS_WAIT | any | LP-11 → DL_STOP | - |
| DL_LP_RQST | LP-10 | LP-00 → DL_LP_YIELD; LP-11 → DL_ERR | - |
| DL_LP_YIELD | LP-00 | LP-01 → DL_ESC_RQST; LP-10 → turnaround request, not supported → DL_ERR | - |
| DL_ESC_RQST | LP-01 | LP-00 → DL_ESC_GO; other → DL_ERR | - |
| DL_ESC_GO | LP-00 | first Mark → DL_ESC_CMD | - |
| DL_ESC_CMD | Spaced-One-Hot | 8 bits decoded (Table 4-6 ✅): ULPS `00011110` → DL_ULPS; Trigger → DL_ESC_WAIT; LPDT `11100001` → DL_ESC_WAIT (R1) with `erresc_x`; unknown → DL_ESC_WAIT with `erresc_x` | Command decoder |
| DL_ULPS | LP-00 | LP-10 (Mark-1) → DL_ULPS_EXIT | `rxulpsesc_x` = 1, `ulpsactivenot_x` = 0 |
| DL_ULPS_EXIT | LP-10 | LP-11 → DL_STOP | `rxulpsesc_x` = 1, `ulpsactivenot_x` = 1 **[CSI]** |
| DL_ESC_WAIT | any | LP-11 → DL_STOP | Trigger bit held on `rxtriggeresc_x` until Stop (D-PHY [1] ✅) |
| DL_ERR | any | LP-11 → DL_STOP | `errcontrol_x` held until the next line-state change **[CSI]** C13 |

Any state returns to DL_STOP on LP-11 (D-PHY [1] ✅: "any RX state"), except DL_INIT and DL_HS_RX
(LP-11 ends the burst: DL_HS_EOT, then DL_STOP one cycle later) ⚠️.
DL_HS_WAIT keeps the lane out of DL_STOP while the line is not in LP-11: after an HS RX timeout the
line is still in HS, and joining the sequence that follows in the middle could take the LP-01 of an
escape entry for an HS request and enable the termination ⚠️. Where a row names LP-11 or
"other" as a path to DL_ERR (DL_HS_RQST, DL_LP_RQST, DL_ESC_RQST), that row takes precedence: the
lane passes through DL_ERR, raising `errcontrol_x`, and then returns to DL_STOP ⚠️. The four trigger
entry commands of Table 4-6 map in table order: Reset-Trigger to `rxtriggeresc_x[0]`, Unknown-3 to
`[1]`, Unknown-4 to `[2]`, Unknown-5 to `[3]` ⚠️ (T1).

**Structure** (Figure 4-5). The lane FSM (Figure 4-6), a settle counter, the escape decoder
(Figure 4-7), a line-state change detector, the level synchronizer of HS busy and the output
registers.
- `term_en_x` = 1 in DL_HS_PRPR, DL_HS_TERM and DL_HS_RX; `hs_en_x` = 1 in DL_HS_TERM and DL_HS_RX.
  The only signal to Block No. 4 is the sync-search start, High in DL_HS_RX (ADR-007); its fall, on
  any exit from DL_HS_RX, is the EoT request ⚠️.
  The outputs are registers, so the AFE controls are glitch-free.
- `stopstate_x` = 1 in DL_STOP. With `PARA_STOP_DRAIN_EN` = 1 its register is also held Low while
  HS busy from Block No. 4, synchronized by two flip-flops in `core_clk`, is High (Table 4-2); the
  lane FSM does not use HS busy, so both values receive the same bursts ⚠️.
- The settle counter counts `core_clk` cycles in DL_HS_TERM and restarts outside it; DL_HS_TERM lasts
  `hs_settle_cyc` cycles ⚠️. Its end is the end of THS-SETTLE for the sync search (§4.6,
  Appendix B).
- DL_INIT ends when Block No. 6 reports that the lane has seen LP-11 for `tinit_cyc`. `dl_enable_x`
  Low holds the lane in DL_INIT, and a rising `forcerxmode_x` returns it there (§4.2). The HS RX
  timeout and the escape watchdog come from Block No. 6 (§4.7).
- `errcontrol_x` (set on entry into DL_ERR) and `erresc_x` (set by the escape decoder) stay High until
  the next line-state change (D-PHY [1] ✅); `rxtriggeresc_x` and `rxulpsesc_x` stay High until
  DL_STOP.

**Escape decoder** (Figure 4-7). A Mark-0 (LP-01) or a Mark-1 (LP-10) followed by a Space (LP-00) is
a 0 or a 1 bit (D-PHY [1] ✅): on each change to LP-00 in DL_ESC_GO or DL_ESC_CMD, the previous line
state gives the bit. Bits shift into an 8-bit register, the first bit ending in the most significant
position, and a bit counter, cleared outside these two states, marks the eighth bit. The register is
then compared with the entry codes of Table 4-6: ULPS and the four triggers; any other value, LPDT
included while `PARA_LPDT_EN` = 0, is unknown ⚠️.

**Table 4-6: Escape entry commands, first bit received first (D-PHY [1] ✅)**

| Command | Type | Entry code | Handling |
|---|---|---|---|
| Low-Power Data Transmission | mode | `11100001` | Unknown while `PARA_LPDT_EN` = 0: `erresc_x` |
| Ultra-Low Power State | mode | `00011110` | DL_ULPS |
| Undefined-1 | mode | `10011111` | Unknown: `erresc_x` |
| Undefined-2 | mode | `11011110` | Unknown: `erresc_x` |
| Reset-Trigger | trigger | `01100010` | `rxtriggeresc_x[0]` ⚠️ (T1) |
| Unknown-3 | trigger | `01011101` | `rxtriggeresc_x[1]` ⚠️ (T1) |
| Unknown-4 | trigger | `00100001` | `rxtriggeresc_x[2]` ⚠️ (T1) |
| Unknown-5 | trigger | `10100000` | `rxtriggeresc_x[3]` ⚠️ (T1) |

![Figure 4-5: Block No. 3, Data Lane Control](figures/ftel_dphy_rx_dl_ctrl.svg)

![Figure 4-6: data lane FSM of Block No. 3](figures/ftel_dphy_rx_dl_fsm.svg)

![Figure 4-7: escape decoder of Block No. 3](figures/ftel_dphy_rx_esc_decoder.svg)

**Design note ⚠️ (return to Stop after EoT, ADR-006).** DL_HS_EOT lasts one cycle, so the lane is
back in DL_STOP 30-35 ns after LP-11 at the LP-RX output, and Block No. 4 completes the EoT on its
own (§4.6). The next HS request starts with LP-01 at least THS-EXIT = 100 ns after LP-11 (D-PHY [1]
✅), so it is seen at every rate of Table 1-3. Up to v0.16 DL_HS_EOT waited for EoT done from Block
No. 4, a round trip through two crossings of 300-400 ns at 80 Mb/s: at the minimum THS-EXIT + TLPX
the lane missed bursts below about 170 Mb/s, one in two at 80 Mb/s.
- Two bursts never merge in Block No. 4: the next sync-search start rises after the hold of the EoT
  request has ended (§4.6). Between two bursts at the minimum THS-EXIT + TLPX, `rxactivehs_x` is Low
  for 330-400 ns at every rate, 3-4 byte clocks at 80 Mb/s (measured, ADR-006) ⚠️.
- Stop state at the PPI (OPEN ADR-006). The delay line separates the return to Stop from the last
  byte at the PPI by up to about 35 byte clocks, 3.5 µs at 80 Mb/s, so `stopstate_x` can mark only
  one of the two moments; `PARA_STOP_DRAIN_EN` selects which (Table 3-1).
  - 0, the default: `stopstate_x` is the Stop state of the lane, as D-PHY [1] ✅ defines it. It rises
    before the last byte reaches the PPI, by 34-35 byte clocks at 80 Mb/s, 30 at 400 Mb/s, 15-17 at
    1500 Mb/s and 11-13 at 1792 Mb/s with the minimum THS-EXIT + TLPX (measured) ⚠️, and pulses once
    between two bursts.
  - 1: `stopstate_x` also waits until HS busy falls, so it rises after the last HS output of the
    burst, `rxactivehs_x` or `rxskewcalhs_x`, has left the PPI: 2 byte clocks after the last cycle of
    `rxactivehs_x` at 80-400 Mb/s, 18-22 ns after it from 1440 Mb/s (measured) ⚠️. It gives no pulse
    between two bursts closer than the drain of the delay line: none at the minimum THS-EXIT + TLPX
    up to 1500 Mb/s with the default depth, one in every gap at 1792 Mb/s. Like the tail of the
    burst it needs `rxbyteclkhs` after the last burst: while the clock is stopped with entries in the
    delay line, `stopstate_x` stays Low (OPEN S12) ⚠️.
  - The CSI-2 Rx controller expects `stopstate_x` to rise at or after the last byte **[CSI]**, which
    1 meets. It routes `stopstate_x` to IRQ_STATUS bit 11 and LANE_STATUS only, and its Burst FSM
    opens and closes a burst on `rxactivehs_x` **[CSI]**. With 1, `rxskewcalhs_x` falls before
    `stopstate_x` rises, while C9 holds it until the return to Stop ⚠️. The CSI team is asked which
    value it needs.
- `stopstate_x` delayed with the HS outputs was rejected: the other LP outputs are not delayed, so the
  PPI could show Stop and ULPS at once, and there is no byte clock to delay it during initialization
  (ADR-006).

### 4.6 HS Receive Datapath (Block No. 4)

**Overview.** Per data lane, in `rxbyteclkhs`. Turns the words of Block No. 1, cut at an arbitrary
boundary, into aligned PPI bytes: finding the byte boundary here completes the deserialization
that Block No. 1 starts (§1).

**Function** (Figures 4-8 and 4-9).
- **Sync search.** Starts with the sync-search start from Block No. 3, raised in DL_HS_RX at the end
  of THS-SETTLE (ADR-007). The words received before it are ignored: the window registers stay at
  zero while the start is Low, so these words cannot match, start the search counter or start the
  deskew detection. D-PHY [1] ✅: the HS receiver shall ignore any Data Lane transitions before
  THS-SETTLE,min.
  - The search compares a 2-word window (two consecutive words, every byte clock) with the
    leader `…00011101` (first bit received first), accepting any single-bit error (D-PHY [1] ✅).
  - It lasts at most `PARA_SYNC_SEARCH_BYTES` byte clocks, counted from the first non-zero word after
    the start ⚠️: D-PHY [1] ✅ gives only a minimum for THS-PREPARE + THS-ZERO, so a compliant Tx
    may drive HS-0 for longer than any fixed window.
  - Exact match: the byte offset is locked; `rxsynchs_x` pulses in the **same cycle** as the first
    payload byte **[CSI]** C6.
  - Single-bit error: as above, plus a one-cycle `errsoths_x` (D-PHY [1] ✅).
  - No match within `PARA_SYNC_SEARCH_BYTES`: one-cycle `errsotsynchs_x`; no `rxsynchs_x` and no
    `rxvalidhs_x` for the rest of the burst, while `rxactivehs_x` stays asserted until EoT
    **[CSI]** C8 (Figure 5-2). The search counter stops at `PARA_SYNC_SEARCH_BYTES`, and the
    comparators stay disabled until the sync-search start falls ⚠️.
  - No match before the EoT (OPEN ADR-007): with the limit not reached and no deskew burst detected,
    for example a short packet on four lanes after a corrupted leader, `errsotsynchs_x` pulses once, in
    the last cycle of `rxactivehs_x` (EoT, below) ⚠️. The CSI-2 Rx controller is asked to confirm.
  - A leader with two or more bit errors usually matches at a wrong offset before that limit, most
    often inside the payload (about 99 % of such bursts with the default limit, model of chapter 7).
    The burst is then delivered misaligned and the CSI-2 layer rejects it (ECC, CRC);
    `errsotsynchs_x` is raised only when no offset matches ⚠️. The CSI-2 Rx controller expects it for
    every corrupted leader (OPEN ADR-007).
  - Eight comparators, one per bit offset of the window, each accept at most one differing bit, and
    the lowest matching offset is locked. The leader differs from each of its earlier shifts in at
    least three bits, so a single-bit error cannot move the lock to a wrong offset ⚠️.
- **Deskew-burst detection (R1 and R2).** A run of ≥ 16 ones after HS-0 (v1.2 skew-calibration sync,
  a run of ones [3] 🌐) asserts `rxskewcalhs_x` until after the lane has returned to Stop state; no
  `rxvalidhs_x` or `rxsynchs_x` is produced **[CSI]** C9. In R2 the burst is forwarded to Block No. 5.
  - The skew-calibration flag is set on every delay-line entry written from the detection until the held
    sync-search start falls. At the PPI `rxskewcalhs_x` therefore falls after `rxactivehs_x`, by about
    `eot_skip_bytes` byte clocks, and after `stopstate_x` rises with `PARA_STOP_DRAIN_EN` = 0
    (Figure 5-3); with 1, before it (§4.5) ⚠️. The CSI-2 Rx controller expects `rxskewcalhs_x` to
    stay asserted after `rxactivehs_x` has fallen **[CSI]**.
  - The first 1 after HS-0 is located in the first non-zero word after the sync-search start; the
    burst is a deskew burst when the 16 bits from that position, taken from three consecutive words,
    are all ones ⚠️.
  - The deskew sync also matches the leader with one bit in error (`00011111`). The detection,
    which ends up to two words after that match, cancels the lock by clearing the sync, SoT-error
    and valid flags already written into the delay line, which are in its three newest entries ⚠️.
    It also clears the lock register and keeps the comparators disabled until the sync-search start
    falls, so no later entry is marked valid ⚠️.
- **Byte alignment.** A barrel shifter (an 8-to-1 multiplexer of 8-bit slices, selected by the
  locked offset) over two consecutive words produces `rxdatahs_x` with bit 0 received first.
  `rxvalidhs_x` is asserted for every aligned byte.
- **Delay line and outputs.** Each entry of the `PARA_EOT_DELAY_BYTES` delay line holds a byte and its
  flags: valid, sync, SoT error, SoT sync error, skew calibration and active. Every PPI output of the
  lane is taken from the oldest entry, so the outputs follow the line by `PARA_EOT_DELAY_BYTES` byte
  clocks (3.2 µs at 80 Mb/s) and consecutive bursts leave in order ⚠️. `rxactivehs_x` is the active
  flag at the output: it is set for every entry written while the synchronized sync-search start,
  held as below, is High, so an HS entry aborted in DL_HS_TERM (LP-11 before THS-SETTLE ends) gives no
  `rxactivehs_x` ⚠️. The valid, sync and SoT error flags are set only on such entries, so `rxvalidhs_x`
  never stays High after `rxactivehs_x` falls ⚠️.
  - HS busy, to Block No. 3, is a register that is High while the held sync-search start is High or
    an entry with the active or the skew-calibration flag is in the delay line, so it falls one byte
    clock after the last HS output of the burst has left the lane. It is used only with
    `PARA_STOP_DRAIN_EN` = 1 (§4.5, Table 4-2) ⚠️.
- **EoT and trailer removal** (Figures 4-8 and 4-9). The sync-search start falls on LP-11, on the HS
  RX timeout or on `forcerxmode_x` in Block No. 3. Block No. 4 holds its synchronized fall for three
  byte clocks: the sync search, the active flag and the EoT request follow the held level, so the
  bytes received up to the LP-11 detection, which reach the delay line 4-5 byte clocks after their
  last bit at the line, are stored before the cut ⚠️. On the EoT request, the fall of the held level,
  the stored tail is scanned backwards (D-PHY [1] ✅):
  - the `eot_skip_bytes` newest entries are discarded: the THS-SKIP interval and the detection
    latency (Appendix B) ⚠️;
  - the newest remaining bit gives the trailer value; the newest entry that is not uniformly equal to
    it holds the last payload bit, which is its highest bit that differs;
  - if no entry of the burst differs from the trailer value (a line stuck at one level, which ends
    with the HS RX timeout), every entry of the burst still in the delay line loses its valid and
    active flags and the EoT sync error status is raised ⚠️;
  - if that bit is bit 7 the entry is the last byte; otherwise the last payload bit is not on a byte
    boundary, the entry is dropped as well and the EoT sync error status is raised (D-PHY [1] ✅;
    the PPI has no signal for it) ⚠️;
  - entries after the last byte lose their valid and active flags, so `rxactivehs_x` falls after the
    last byte. A burst without a lock, without a deskew detection and without `errsotsynchs_x` at the
    search limit gets the SoT sync error flag on its last active entry ⚠️. Block No. 3 does not wait
    for the EoT, so the hold does not delay the return to Stop (§4.5).
  - The next sync-search start rises at least THS-EXIT + TLPX + (1 + `hs_settle_cyc`) × 5 ns after
    the fall, 505 ns at 80 Mb/s with the Appendix B value: 5 byte clocks, 4 after the crossing, and
    more at the higher rates. The hold therefore ends before it ⚠️. A rise during the hold, possible
    only with a smaller `hs_settle_cyc`, ends the hold with one Low cycle, so two bursts never merge
    ⚠️.
- **Timeout.** The HS RX timeout of Block No. 3 forces the same EoT sequence, so `rxactivehs_x`
  always falls while the byte clock runs **[CSI]** C11; the lane then waits in DL_HS_WAIT until the
  line returns to LP-11 (§4.5).

![Figure 4-8: Block No. 4, HS Receive Datapath: sync search, deskew detection and byte alignment](figures/ftel_dphy_rx_hs_datapath.svg)

![Figure 4-9: EoT delay line and trailer removal of Block No. 4](figures/ftel_dphy_rx_eot.svg)

**Design note ⚠️ (start of the sync search, ADR-007).** The sync-search start and the words reach the
search with about the same delay. The start is raised on entry into DL_HS_RX in `core_clk` and
crosses into `rxbyteclkhs` in 2-3 byte clocks (§4.1). A word reaches the Block No. 1 register Λ byte
clocks after its last bit at the line (§5.2). The first word searched therefore began at the line
between Λ and Λ − 1 byte clocks before the entry into DL_HS_RX, at every line rate.
- `hs_settle_cyc` places that entry so that the search starts after THS-SETTLE,min (85 ns + 6·UI) and
  before the first 1 of a leader sent at the minimum THS-PREPARE + THS-ZERO (145 ns + 13·UI). The
  window for the entry is 60 ns − 1·UI wide, 47.5 ns at 80 Mb/s (Appendix B).
- Λ is set by the deserializer of Block No. 1 (§4.3; OPEN ADR-007 until its RTL confirms the
  value). With Λ one byte clock off, the Appendix B values
  still work from about 300 Mb/s; below that rate `hs_settle_cyc` has to be reprogrammed
  (model of chapter 7).
- At the lowest rates the search can start inside the three leading zeros of the leader. A bit error
  there is then not reported on `errsoths_x` (about 15 in 1000 single-bit errors at 80 Mb/s, none
  from 100 Mb/s); the burst is received normally.
- The HS-RX output during THS-PREPARE, and so the words, may be junk, including all ones (ADR-001). Because they are ignored,
  they cannot make the deskew detection take a normal burst for a deskew burst.

**Design note ⚠️ (EoT cut and its guaranteed range, ADR-006).** The cut is exact when the first
entry examined after the `eot_skip_bytes` skipped ones lies wholly in the trail: after the last
payload byte, and before both the junk of the line transition, which may start THS-SKIP,min = 40 ns
before LP-11 (D-PHY [1] ✅), and the HS-RX output after LP-11. Three things move that entry from burst
to burst: the phase of LP-11 within a byte (one entry), the LP-11 detection and the crossing of the
fall (one `core_clk` cycle plus one byte clock) and the length of the trail.
- `eot_skip_bytes` (Table 3-2) keeps one byte of margin to the smallest value that cuts into the
  payload, so the payload is never lost. LP-11 lies at most 29 ns plus one byte period before the
  newest entry (the 24 ns of Table 3-2, one `core_clk` cycle and one byte clock): without junk the
  cut is exact when `eot_skip_bytes` byte periods cover that, from 600 Mb/s. With 40 ns of junk the
  entry examined needs 40 ns more; of the rates of Table 4-7 only 1500 Mb/s has them, by 0.3 ns.
- A cut that misses keeps the trail bytes before the entry examined: they leave after the last
  payload byte with `rxvalidhs_x` High, at most ⌊(THS-TRAIL + 29 ns) / byte period⌋ −
  `eot_skip_bytes` of them, and the EoT sync error status is raised when the last transition is not
  on a byte boundary. With THS-TRAIL at TEOT,max this is the last column of Table 4-7, fewer than the
  bytes of the trail.
- Table 4-7 was measured on the RTL with bursts of 1 to 16 bytes on four lanes, 280 bursts per setting,
  LP-11 at every phase of the byte clock (0 to 7 extra trail bits) and of `core_clk` (400 ppm slow),
  THS-TRAIL at its minimum and at TEOT,max − 8·UI, and random bits in the last 0 or 40 ns of the
  trail. One above the Table 3-2 value lost no payload byte either; two above lost some at every rate.

**Table 4-7: Trailer removal with the Table 3-2 value of `eot_skip_bytes`**

| Line rate (Mb/s) | `eot_skip_bytes` | Smallest value that lost payload | Bursts with trailer bytes, no junk | Bursts with trailer bytes, 40 ns of junk | Trailer bytes in a burst, at most |
|---|---|---|---|---|---|
| 260 | 1 | 3 | 13 % | 99 % | 4 |
| 400 | 2 | 4 | 0.9 % | 99 % | 6 |
| 600 | 4 | 6 | 0 | 97 % | 7 |
| 800 | 6 | 8 | 0 | 80 % | 8 |
| 1000 | 9 | 11 | 0 | 3.1 % | 9 |
| 1200 | 11 | 13 | 0 | 0.3 % | 10 |
| 1440 | 13 | 15 | 0 | 1.2 % | 12 |
| 1500 | 14 | 16 | 0 | 0 | 12 |

- The removal is guaranteed from 260 Mb/s: no payload byte is lost and a burst keeps at most the
  trailer bytes of the last column of Table 4-7. Below 260 Mb/s the value is 0 and has no margin;
  without junk, 80 Mb/s delivered the payload with at most one trailer byte, which is not guaranteed
  ⚠️.
- The CSI-2 Rx controller finds the end of a packet from its Word Count; whether it ignores the bytes
  after the footer is asked (ADR-006) ⚠️. An exact removal at every rate would need the position of
  LP-11 within a byte, time-stamped in the DDR clock, and a cut at bit level; not done.

**Design note ⚠️ (delay line depth).** The tail to hold is TEOT,max (105 ns + 12·UI, D-PHY [1] ✅)
plus the LP-11 detection latency, the crossing into `rxbyteclkhs` and the hold of three byte clocks,
less the data path latency of 4-5 byte clocks: about 30 bytes at 1500 Mb/s and 35 at 1792 Mb/s. The
default `PARA_EOT_DELAY_BYTES` of 32 therefore covers R1 only.

**Design note ⚠️ (clock after the last burst, OPEN S12).** The delay line drains only while
`rxbyteclkhs` runs, and the transmitter stops the clock TCLK-POST after the last burst: after every
burst with a non-continuous clock, and with a continuous clock before the clock lane enters ULPS or
when the stream stops. At the minimum TCLK-POST (60 ns + 52·UI, D-PHY [1] ✅) the byte clock runs
about 18 byte clocks after LP-11 at 1500 Mb/s and 7 at 80 Mb/s, while Bn reaches the PPI up to about
`PARA_EOT_DELAY_BYTES` + Λ + 1 byte clocks after LP-11 at the lowest rates (Λ: §5.2) and
`rxactivehs_x` falls one byte clock later ⚠️.
- Between bursts the last bytes of a burst would wait for the next one, so this IP needs a continuous
  clock, which the CSI-2 Rx controller also requires **[CSI]** C5.
- After the last burst, at the minimum TCLK-POST, the tail of that burst, for example a Frame End
  packet, stays in the delay line with `rxactivehs_x` High until the clock runs again. D-PHY [1] ✅
  provides for this: when a receiver needs more clock cycles than TCLK-POST,min to finish reception,
  the transmitter supplies them. This IP needs the clock for `PARA_EOT_DELAY_BYTES` + Λ + 2 byte
  clocks after the last data lane enters LP-11: 288·UI in R1 and 320·UI in R2 with Λ = 2 ⚠️
  (OPEN S12, Tx side). The CSI-2 Rx controller, whose lane management also runs on `rxbyteclkhs`, is
  asked how many byte clocks it needs after the last byte; that number adds to this one.
- With `PARA_STOP_DRAIN_EN` = 1, `stopstate_x` waits for the same clock and one byte clock more, the
  register of HS busy (§4.5) ⚠️.

### 4.7 Timing & Init Control (Block No. 6)

- Holds the programmable timer values and distributes them to Blocks No. 2 and 3, and `eot_skip_bytes`
  to Block No. 4 (§4.6, Table 5-9).
- Hosts the reset synchronizers of the three clock domains (`core_clk`, the DDR clock, `rxbyteclkhs`) and of Block
  No. 4 of each data lane (§4.2), and the level synchronizers
  of `cl_enable`, `dl_enable_x` and `forcerxmode_x` (§4.1). The synchronized enables go to Block No. 7.
  A lane whose enable is Low is held in its INIT state; a data lane returns to DL_INIT when its
  synchronized `forcerxmode_x` rises ⚠️. After a disable, `cl_init_done` (`dl_init_done` of the lane)
  is Low again by the first `core_clk` edge where the synchronized enable is sampled High; the same
  holds for `dl_init_done` after the rise of the synchronized `forcerxmode_x` ⚠️ (OPEN K9).
- Initialization (D-PHY [1] ✅): after `phy_core_rst` release, enable, or a rising `forcerxmode_x`,
  a lane ignores all line states until it has observed LP-11 for `tinit_cyc`. `init_done` rises when the
  clock lane and every enabled data lane have completed initialization **[CSI]** C14, C16.
  - One counter per lane counts consecutive LP-11 cycles and restarts on any other state or on a
    lane reset; the lane is initialized when the counter reaches `tinit_cyc` ⚠️.
  - `init_done` is the registered AND of the clock lane and, for each data lane, "initialized or not
    enabled" ⚠️ (exact semantics OPEN K6).
- Hosts the HS RX and escape watchdogs (D-PHY [1] ✅): one counter each per data lane, counting
  `core_clk` cycles in the watched states and restarting outside them; expiry when the counter
  reaches `hs_rx_timeout_cyc` or `esc_timeout_cyc` ⚠️. The HS RX timeout watches DL_HS_RX.
- Escape watchdog ⚠️: runs only in DL_LP_RQST, DL_LP_YIELD, DL_ESC_RQST, DL_ESC_GO and DL_ESC_CMD,
  not in DL_ULPS, DL_ULPS_EXIT or DL_ESC_WAIT (ULPS may last indefinitely and the Mark-1 exit
  lasts TWAKEUP ≥ 1 ms). On expiry the lane goes to DL_ESC_WAIT, which waits for LP-11 without a
  PPI error, and the escape-timeout sticky flag of Block No. 8 is set.

![Figure 4-10: Block No. 6, Timing & Init Control](figures/ftel_dphy_rx_timing_init.svg)

### 4.8 Deskew Controller (Block No. 5, R2)

- Receives deskew bursts identified by Block No. 4, drives the delay taps of a delay line in front
  of the samplers of its lane, and selects the tap in the centre of the passing window.
- The algorithm, the tap resolution and the use of periodic calibration are decided in R2
  (ADR-004). The AFE has no delay line (ADR-001). One built from standard cells would have steps of
  one buffer, about 15-30 ps depending on the corner, against a UI of 558 ps at 1792 Mb/s, so its
  range and resolution drift by a factor of about 2 ⚠️.
- RxErrorCalHS is not required **[CSI]** C9.
- With `PARA_DESKEW_EN` = 0 the block is absent and the taps are held at their reset value.
- Figure 4-11 shows the boundary of the block; its content stays OPEN until ADR-004.

![Figure 4-11: Block No. 5, Deskew Controller: boundary (content OPEN ADR-004)](figures/ftel_dphy_rx_deskew.svg)

### 4.9 PPI Output Stage (Block No. 7)

- Maps internal signals to the PPI names of §5.1, so a change of the PPI contract stays inside this
  block.
- Forces the inactive value of every output of a lane whose enable is Low (D-PHY [1] ✅).
  The outputs of the `rxbyteclkhs` domain are gated combinationally with the synchronized enable,
  so their inactive values hold while the byte clock is stopped ⚠️ (crossing listed in §4.1). The
  enable may change at any time: a burst cut by a disable is not delivered when the lane is enabled
  again, because the disable also clears Block No. 4 of the lane (§4.2) ⚠️.
- Generates `rxclkesc_x` as the XOR of the synchronized LP lines for PPI completeness; no logic
  inside this IP is clocked by it (ADR-002).
- Gating (Figure 4-12): an output whose inactive value is 0 is ANDed with the synchronized enable of
  its lane; `ulpsactivenot_x`, `cl_ulpsactivenot` and `cl_ulpsclknot` (inactive value 1) are ORed
  with its inverse ⚠️. The LPDT outputs are tied to 0 (K2); `rxbyteclkhs` and `init_done` pass through.

![Figure 4-12: Block No. 7, PPI Output Stage](figures/ftel_dphy_rx_ppi_out.svg)

### 4.10 Configuration & Status (Block No. 8)

Block No. 8 is the module `m_ftel_dphy_rx_cfg_status`, an APB subordinate (§5.3) clocked by `core_clk`
(ADR-005). It sits outside the wrapper `m_ftel_dphy_rx_wrap`: the wrapper keeps the configuration
ports `cfg_*` and the status ports `sts_*`, and the integration connects them to Block No. 8 one to
one. The receiver core is therefore independent of the bus.

Configuration fields: the timer values of Table 3-2, lane polarity inversion and lane mapping (§4.3),
and a run-time deskew bypass `deskew_bypass` (R2, present only when `PARA_DESKEW_EN` = 1; holds the
taps at their reset value; R1 has no register field for it) ⚠️. Addresses, fields and reset values are in
chapter 6.

Status: the lane FSM states, and a sticky flag with a counter for each of seven events ⚠️:
- per data lane: SoT errors (`errsoths_x`), SoT sync errors (`errsotsynchs_x`), EoT sync errors, HS RX
  timeouts, escape errors and escape timeouts;
- for the clock lane: aborted HS requests of the clock lane (CL_HS_RQST left on LP-10, §4.4).

Figure 4-13 shows the block.
- The configuration fields are registers of `core_clk`, used quasi-statically by the other blocks
  (§4.1).
- Each status event arrives as a toggle through a toggle synchronizer (§4.1). It sets its sticky flag
  and adds one to its counter, which is `PARA_CNT_WIDTH` bits wide and saturates.
- The source halves of the toggle synchronizers are in the receiver core, the destination halves in
  Block No. 8. The core clears some source toggles to 0, which a destination half alone would take for
  one more event:
  - `phy_core_rst` clears all of them;
  - a disabled lane (`dl_enable_x` or `cl_enable` Low) clears the three of its Block No. 4: SoT error,
    SoT sync error and EoT sync error (§4.2).
- Block No. 8 therefore holds each destination half in reset while its source is cleared, so a clear
  is never counted. It takes `phy_core_rst`, `cl_enable` and `dl_enable_x` for this:
  - the destination halves of the three Block No. 4 events of lane x: while `phy_core_rst` is High or the
    lane is disabled. The enables pass 2-flop synchronizers and a register of their AND, as in Block
    No. 6, so the destination clear starts in the same `core_clk` cycle as the clear of Block No. 4 ⚠️;
  - the other destination halves: while `phy_core_rst` is High.

  Each clear is asserted at once and released through a reset synchronizer of `core_clk`. The source
  stays 0 after its own release until the next event, which comes at the earliest with the next HS
  burst or LP sequence, so no event is lost. The sticky flags and the counters keep their values.
- Writing 1 to a sticky flag clears the flag and its counter, at the end of the first access cycle of
  the write (§5.3). An event in the same cycle as the clear wins: the flag stays set and the counter
  becomes 1 ⚠️. Each flag is cleared on its own: a clear of one lane does not wait for the events of the
  other lanes.
- The lane FSM states are `core_clk` signals; Block No. 8 reads them without a synchronizer, so a read
  during a state change returns the old or the new state.
- Block No. 8 is reset by the APB reset `presetn`, not by `phy_core_rst`: the configuration, the flags
  and the counters survive a reset of the receiver and a disabled lane ⚠️. `presetn` resets the
  destination halves as well. A source toggle that is 1 when `presetn` is released with `phy_core_rst`
  Low is therefore counted once; when `phy_core_rst` is High at the release of `presetn`, the destination
  halves stay cleared and the source toggles are 0, so nothing is counted ⚠️.

![Figure 4-13: Block No. 8, Configuration & Status](figures/ftel_dphy_rx_cfg_status.svg)

---

## 5. Interfaces

### 5.1 PPI (to the CSI-2 Rx controller)

Direction is seen from this IP. Signal list and semantics follow the CSI-2 Rx controller **[CSI]**.

**Table 5-1: PPI signals**

| Signal | Dir | Width | Domain | Source | Inactive value | R1 |
|---|---|---|---|---|---|---|
| `cl_enable` | In | 1 | level | - | - | Yes |
| `dl_enable_x` | In | 1 | level | - | - | Yes |
| `forcerxmode_x` | In | 1 | level | - | - | Yes |
| `phy_core_rst` | In | 1 | async | - | - | Yes |
| `core_clk` | In | 1 | - | system | - | Yes |
| `init_done` | Out | 1 | `core_clk` | No.6 | 0 | Yes |
| `cl_stopstate` | Out | 1 | async | No.2 | 0 | Yes |
| `stopstate_x` | Out | 1 | async | No.3 | 0 | Yes |
| `cl_ulpsactivenot` | Out | 1 | async | No.2 | 1 | Yes |
| `ulpsactivenot_x` | Out | 1 | async | No.3 | 1 | Yes |
| `rxbyteclkhs` | Out | 1 | clock | No.1 | - | Yes |
| `cl_rxclkactivehs` | Out | 1 | async | No.2 | 0 | Yes |
| `cl_ulpsclknot` | Out | 1 | async | No.2 | 1 | Yes |
| `rxdatahs_x` | Out | 8 | `rxbyteclkhs` | No.4 | 0 | Yes |
| `rxvalidhs_x` | Out | 1 | `rxbyteclkhs` | No.4 | 0 | Yes |
| `rxactivehs_x` | Out | 1 | `rxbyteclkhs` | No.4 | 0 | Yes |
| `rxsynchs_x` | Out | 1 | `rxbyteclkhs` | No.4 | 0 | Yes |
| `rxskewcalhs_x` | Out | 1 | `rxbyteclkhs` | No.4 | 0 | Yes (detection) |
| `rxclkesc_x` | Out | 1 | clock | No.7 | 0 | Yes |
| `rxlpdtesc_x` | Out | 1 | `core_clk` | - | 0 | Tied 0 (K2) |
| `rxulpsesc_x` | Out | 1 | async | No.3 | 0 | Yes |
| `rxtriggeresc_x` | Out | 4 | async | No.3 | 0 | Yes |
| `rxdataesc_x` | Out | 8 | `core_clk` | - | 0 | Tied 0 (K2) |
| `rxvalidesc_x` | Out | 1 | `core_clk` | - | 0 | Tied 0 (K2) |
| `errsoths_x` | Out | 1 | `rxbyteclkhs` | No.4 | 0 | Yes |
| `errsotsynchs_x` | Out | 1 | `rxbyteclkhs` | No.4 | 0 | Yes |
| `erresc_x` | Out | 1 | async | No.3 | 0 | Yes |
| `errsyncesc_x` | Out | 1 | async | - | 0 | Tied 0 (no LPDT, K2) |
| `errcontrol_x` | Out | 1 | async | No.3 | 0 | Yes |

**Timing at the PPI.** Figures 5-1 to 5-8 show one data lane and the clock lane. They are not to
scale; a double slash is a time break, and a hatched area is undefined or marks a pulse that only
some bursts have.
- HS outputs. Every HS output of a lane is taken from the oldest entry of the EoT delay line (§4.6),
  so the HS outputs follow the line by `PARA_EOT_DELAY_BYTES` byte clocks.
  - `rxactivehs_x` rises at or before `rxsynchs_x`.
  - `rxsynchs_x`, and `errsoths_x` after a leader with a single-bit error, pulse in the cycle of the
    first payload byte B1 **[CSI]** C6. The lane management of the CSI-2 Rx controller writes a byte
    when `rxvalidhs_x` is High and the sync is seen in that cycle or was seen before, so it would also
    accept the pulse one cycle before B1 **[CSI]**.
  - `rxvalidhs_x` is High for every byte from B1 to Bn and falls with `rxactivehs_x` after Bn.
  - `stopstate_x` falls when LP-01 is seen, before `rxactivehs_x` rises. With `PARA_STOP_DRAIN_EN`
    = 0 it rises with the return to Stop, before Bn reaches the PPI, and pulses once between two
    bursts; with 1 it rises after `rxactivehs_x` falls (OPEN ADR-006, §4.5).
  - Between two bursts at the minimum THS-EXIT + TLPX, `rxactivehs_x` is Low for 330-400 ns at every
    rate, 3-4 byte clocks at 80 Mb/s ⚠️ (§4.5).
  - SoT sync error (Figure 5-2): one `errsotsynchs_x` pulse `PARA_SYNC_SEARCH_BYTES` byte clocks after
    the first non-zero word that follows the sync-search start, then no `rxsynchs_x` or `rxvalidhs_x`
    until the end of the burst **[CSI]** C8. A burst that ends earlier without a lock has its pulse in
    the last cycle of `rxactivehs_x` ⚠️ (§4.6).
  - Deskew burst (Figure 5-3): `rxskewcalhs_x` from the detection until about `eot_skip_bytes` byte
    clocks after `rxactivehs_x` falls; no `rxvalidhs_x` or `rxsynchs_x` **[CSI]** C9. With
    `PARA_STOP_DRAIN_EN` = 1, `stopstate_x` rises after `rxskewcalhs_x` falls ⚠️.
- LP outputs. `stopstate_x`, the escape outputs and the clock-lane outputs are registers in
  `core_clk`. They follow the line state one cycle after the LP detection latency, 25-30 ns with the
  defaults (§4.3, Appendix B); with `PARA_STOP_DRAIN_EN` = 1 the rise of `stopstate_x` after a burst
  waits for HS busy (§4.5).
  - Escape mode (Figures 5-4 and 5-5): the trigger bit, or `rxulpsesc_x` with `ulpsactivenot_x`
    Low, is set when the eighth bit of the entry command is decoded. Mark-1 raises `ulpsactivenot_x`
    **[CSI]**. `rxtriggeresc_x` and `rxulpsesc_x` fall with the return to Stop **[CSI]** C12.
  - Errors (Figure 5-6): `errcontrol_x` and `erresc_x` are held until the next line-state change
    **[CSI]** C13.
  - Clock lane (Figure 5-7): `cl_rxclkactivehs` rises once the clock is active after TCLK-SETTLE, and
    `rxbyteclkhs` starts within about one byte clock after it. `cl_rxclkactivehs` falls at most
    60 ns after the last clock edge, within TCLK-MISS (§4.3, §4.4) ⚠️.
- Initialization (Figure 5-8): after `phy_core_rst` and the enables, each lane leaves its INIT state
  after `tinit_cyc` cycles of LP-11, and `init_done` follows: it rises at the same `core_clk` edge as the
  Stop state of the lanes or later (§4.7; exact semantics OPEN K6)
  **[CSI]** C14, C16.

![Figure 5-1: HS receive at the PPI](figures/ftel_dphy_rx_wave_hs_rx.svg)

![Figure 5-2: HS receive with a SoT sync error at the PPI](figures/ftel_dphy_rx_wave_sot_sync_err.svg)

![Figure 5-3: deskew burst at the PPI](figures/ftel_dphy_rx_wave_deskew.svg)

![Figure 5-4: escape mode, Reset-Trigger, at the PPI](figures/ftel_dphy_rx_wave_trigger.svg)

![Figure 5-5: data-lane ULPS entry and exit at the PPI](figures/ftel_dphy_rx_wave_ulps.svg)

![Figure 5-6: false control and unsupported escape command at the PPI](figures/ftel_dphy_rx_wave_lp_err.svg)

![Figure 5-7: clock lane: HS clock start and stop, clock-lane ULPS](figures/ftel_dphy_rx_wave_clock_lane.svg)

![Figure 5-8: initialization of the lanes](figures/ftel_dphy_rx_wave_init.svg)

### 5.2 AFE interface (signal details OPEN ADR-001)

The AFE contains the line receivers and the termination only, as announced by the AFE team. It
delivers the HS bits of each data lane **unsampled**, one wire per lane, and the DDR clock of the
clock lane. This IP samples and deserializes the bits, generates the byte clock (§4.3) and finds the
byte boundary (§4.6).

**Table 5-2: AFE interface signals**

| Signal | Dir | Width | Domain | Description |
|---|---|---|---|---|
| `afe_lp_dp_x`, `afe_lp_dn_x` | In | 1 each | async | LP-RX outputs of data lane x |
| `afe_cl_lp_dp`, `afe_cl_lp_dn` | In | 1 each | async | LP-RX outputs of the clock lane |
| `afe_cl_hs_clk` | In | 1 | clock | HS-RX output of the clock lane: the DDR clock, line rate / 2, at CMOS levels; Low while the clock-lane HS-RX is disabled ⚠️. Its pulses while the HS-RX starts or stops are ignored (§4.3) |
| `afe_hs_bit_x` | In | 1 | `afe_cl_hs_clk`, both edges | HS-RX output of data lane x: the received bit stream at CMOS levels, not sampled; the transmitter centres each DDR clock edge in a bit (D-PHY [1] ✅). Clock-to-data delay difference and duty cycle within the budget of §4.3 ⚠️ |
| `afe_hs_en_x`, `afe_cl_hs_en` | Out | 1 each | `core_clk` | HS-RX enable |
| `afe_term_en_x`, `afe_cl_term_en` | Out | 1 each | `core_clk` | HS termination enable. An AFE with one enable for the HS-RX and the termination of a lane uses this one ⚠️ |
| `afe_dly_tap_x` | Out | `PARA_DLY_TAP_WIDTH` | `rxbyteclkhs` | Delay-line setting (R2), only with a delay line in the AFE (ADR-004) |

**Timing at the AFE interface** (Figure 5-9, not to scale; D-PHY [1] ✅).
- SoT. `afe_term_en_x` rises in DL_HS_PRPR, 25-30 ns after the start of LP-00 at the LP-RX output,
  within TD-TERM-EN (35 ns + 4·UI) when the AFE adds at most 5-10 ns + 4·UI (§4.3). `afe_hs_en_x`
  follows in DL_HS_TERM, 30-35 ns after it, and DL_HS_RX starts `hs_settle_cyc` cycles later with
  the sync-search start (Appendix B).
- Word latency Λ: byte clocks from the last bit of a word at the line to that word in the HS path
  register of Block No. 1, the HS-RX delay of the AFE included. Λ = 2, set by the deserializer of
  Block No. 1 (§4.3) ⚠️ (OPEN ADR-007 until its RTL confirms the value); `hs_settle_cyc` depends on
  it.
- The sync-search start reaches Block No. 4 2-3 byte clocks later (§4.1). The first word searched
  began at the line between Λ and Λ − 1 byte clocks before the entry into DL_HS_RX, so the words
  received during THS-PREPARE are ignored (§4.6).
- EoT. LP-11 moves the lane to DL_HS_EOT, which clears both AFE enables and lowers the sync-search
  start, and one cycle later to DL_STOP (§4.5). Block No. 4 holds the synchronized fall for three
  byte clocks before the EoT request (§4.6). The PPI outputs of the burst follow
  `PARA_EOT_DELAY_BYTES` byte clocks later (Figure 5-1).

![Figure 5-9: data lane at the AFE interface: SoT and EoT](figures/ftel_dphy_rx_wave_afe_sot_eot.svg)

### 5.3 Configuration and status interface

Block No. 8 is an APB subordinate with the signals of AMBA APB version 3 ⚠️. Every access takes three
`pclk` cycles: the setup cycle, then two access cycles, with `pready` Low in the first and High in the
second. Its address space is 128 bytes of 32-bit registers (chapter 6).

**Table 5-3: APB subordinate of Block No. 8**

| Signal | Dir | Width | Description |
|---|---|---|---|
| `pclk` | In | 1 | `core_clk` |
| `presetn` | In | 1 | APB reset, active Low: asynchronous assertion, release synchronized to `pclk` by the integration |
| `psel`, `penable`, `pwrite` | In | 1 each | APB control |
| `paddr` | In | 7 | Byte address within the block; bits 1:0 are ignored |
| `pwdata` | In | 32 | Write data |
| `prdata` | Out | 32 | Read data |
| `pready` | Out | 1 | Low in the first access cycle, High in the second: every access takes three `pclk` cycles |
| `pslverr` | Out | 1 | Low |

- A write takes effect at the end of the first access cycle. A read returns the register values of the
  first access cycle.
- A read of an address without a register returns 0; a write to it is ignored ⚠️.
- Besides the APB, Block No. 8 has the `cfg_*` outputs and the `sts_*` inputs, connected one to one to
  the ports of the wrapper of the same names, and the inputs `phy_core_rst`, `cl_enable` and
  `dl_enable_x`, the same signals as the PPI inputs of the receiver core (§4.10). Table 5-4 lists them;
  bit x, or field x, of a lane signal belongs to lane x.

**Table 5-4: Ports of Block No. 8 besides the APB**

| Signal | Dir | Width | Description |
|---|---|---|---|
| `cfg_hs_settle_cyc`, `cfg_clk_settle_cyc` | Out | 8 each | `hs_settle_cyc`, `clk_settle_cyc` (Table 6-2) |
| `cfg_tinit_cyc` | Out | 16 | `tinit_cyc` |
| `cfg_hs_rx_timeout_cyc`, `cfg_esc_timeout_cyc` | Out | 20 each | `hs_rx_timeout_cyc`, `esc_timeout_cyc` |
| `cfg_eot_skip_bytes` | Out | 6 | `eot_skip_bytes` |
| `cfg_lane_map` | Out | `PARA_NUM_LANES` × `PARA_LANE_SEL_W` | `lane_map`: field x, physical lane of logical lane x |
| `cfg_lane_pol` | Out | `PARA_NUM_LANES` | `lane_pol` |
| `sts_cl_state` | In | 4 | State of the clock-lane FSM (Table 6-3) |
| `sts_dl_state` | In | `PARA_NUM_LANES` × 5 | Field x: state of the FSM of data lane x (Table 6-3) |
| `sts_errsoths_tgl`, `sts_errsotsynchs_tgl`, `sts_erreotsync_tgl` | In | `PARA_NUM_LANES` each | Status toggles of Block No. 4: SoT error, SoT sync error, EoT sync error |
| `sts_hs_rx_timeout_tgl` | In | `PARA_NUM_LANES` | Status toggle of the HS receive timeout |
| `sts_erresc_tgl`, `sts_esc_timeout_tgl` | In | `PARA_NUM_LANES` each | Status toggles: escape error, escape timeout |
| `sts_cl_abort_tgl` | In | 1 | Status toggle: aborted HS request of the clock lane (CL_HS_RQST left on LP-10, §4.4) |
| `phy_core_rst` | In | 1 | `phy_core_rst` of the PPI (asynchronous, active High) |
| `cl_enable` | In | 1 | `cl_enable` of the PPI |
| `dl_enable` | In | `PARA_NUM_LANES` | `dl_enable_x` of the PPI |

### 5.4 Ports of the blocks of the receiver core

Tables 5-5 to 5-10 list the ports of Blocks No. 1, 2, 3, 4, 6 and 7, so that each block can be verified
on its own. Block No. 5 is not in R1 (§4.8) and the ports of Block No. 8 are in §5.3.
- A name is the name of the port without the prefix of its direction (`i_`, `o_`), so one signal can
  have a different name at each end. The column "From / to" gives the other end: a block and its port,
  a PPI signal (Table 5-1), an AFE signal (Table 5-2) or a port of Block No. 8 (Table 5-4), which the
  wrapper connects one to one.
- Bit x, or field x, of a lane signal belongs to logical lane x, except at the AFE ports of Block No. 1,
  where it belongs to physical lane x (§4.3). Blocks No. 3 and 4 have one instance per data lane: their
  ports are those of one lane and connect to bit x, or field x, of the ports of the other blocks.
- The column "Clock" names the clock of the register that drives the signal, through combinational logic
  or not, also at an input that the block synchronizes (Table 4-2). At an input from outside the IP it
  names the clock that samples the signal, or "async" when a synchronizer takes it; "-" marks a clock or a
  constant. Table 5-1 gives the domain at the PPI as the CSI-2 Rx controller sees it.
- A line state has two bits, {Dp, Dn}, in the order of the names LP-11, LP-10, LP-01 and LP-00: LP-01 is
  01 ⚠️.
- A state of the clock-lane or data-lane FSM is its code of Table 6-3.
- A status toggle is the source half of a toggle synchronizer (§4.1): it inverts at each event, and
  Block No. 8 turns each change into one event (§4.10).

**Table 5-5: Ports of Block No. 1, AFE Adapter**

| Signal | Dir | Width | Clock | From / to | Description |
|---|---|---|---|---|---|
| `core_clk` | In | 1 | - | PPI `core_clk` | Clock of the LP path and of the clock-activity detection (Table 4-1) |
| `core_rst_n` | In | 1 | `core_clk` | No.6 `core_rst_n` | Reset of the `core_clk` domain, active Low (§4.2) |
| `ddr_clk` | In | 1 | - | AFE `afe_cl_hs_clk` | DDR clock of the samplers, the deserializer, the byte-clock divider and the clock-activity toggles (Table 4-1) |
| `ddr_rst_n` | In | 1 | DDR clock | No.6 `ddr_rst_n` | Reset of the DDR-clock domain, active Low (§4.2) |
| `byte_clk` | In | 1 | - | No.1 `rxbyteclkhs` | `rxbyteclkhs` of this block, the clock of its HS path (§4.3) |
| `hs_en`, `term_en` | In | `PARA_NUM_LANES` each | `core_clk` | No.3 `hs_en`, `term_en` | Bit x: HS-RX enable and termination enable requested by the FSM of logical lane x (§4.3, §4.5) |
| `cl_hs_en`, `cl_term_en` | In | 1 each | `core_clk` | No.2 `hs_en`, `term_en` | HS-RX enable and termination enable requested by the clock-lane FSM (§4.3, Table 4-4) |
| `byteclk_en` | In | 1 | `core_clk` | No.2 `byteclk_en` | Byte-clock enable, High in CL_HS_CLK: opens the clock gate of `rxbyteclkhs` (§4.3, Table 4-2) |
| `lp_state` | Out | `PARA_NUM_LANES` × 2 | `core_clk` | No.3 `lp_state`, No.6 `lp_state` | Field x: line state of logical lane x after the synchronizer, the polarity swap and the glitch filter (§4.3) |
| `lp_sync` | Out | `PARA_NUM_LANES` × 2 | `core_clk` | No.7 `lp_sync` | Field x: LP lines {Dp, Dn} of logical lane x synchronized into `core_clk`, from which Block No. 7 makes `rxclkesc_x` (§4.9) |
| `cl_lp_state` | Out | 2 | `core_clk` | No.2 `lp_state`, No.6 `cl_lp_state` | Line state of the clock lane (§4.3) |
| `cl_clk_active` | Out | 1 | `core_clk` | No.2 `clk_active` | Clock active: a clock-activity toggle changed within the last 8 `core_clk` cycles (§4.3) |
| `hs_word` | Out | `PARA_NUM_LANES` × `PARA_DESER_RATIO` | `rxbyteclkhs` | No.4 `hs_word` | Field x: word of logical lane x from the HS path, bit 0 received first (§4.3) |
| `rxbyteclkhs` | Out | 1 | - | No.1 `byte_clk`, No.4 `byte_clk`, No.6 `byte_clk`, No.7 `rxbyteclkhs` | Byte clock, line rate / 8, through the clock gate (§4.3, Table 4-1) |
| `afe_lp_dp`, `afe_lp_dn` | In | `PARA_NUM_LANES` each | async | AFE `afe_lp_dp_x`, `afe_lp_dn_x` | Bit x: LP-RX outputs of physical lane x (Table 5-2) |
| `afe_cl_lp_dp`, `afe_cl_lp_dn` | In | 1 each | async | AFE `afe_cl_lp_dp`, `afe_cl_lp_dn` | LP-RX outputs of the clock lane (Table 5-2) |
| `afe_hs_bit` | In | `PARA_NUM_LANES` | DDR clock, both edges | AFE `afe_hs_bit_x` | Bit x: HS-RX output of physical lane x (Table 5-2, §4.3) |
| `afe_hs_en`, `afe_term_en` | Out | `PARA_NUM_LANES` each | `core_clk` | AFE `afe_hs_en_x`, `afe_term_en_x` | Bit x: enables of physical lane x, the OR of the requests of the logical lanes that select it (§4.3) |
| `afe_cl_hs_en`, `afe_cl_term_en` | Out | 1 each | `core_clk` | AFE `afe_cl_hs_en`, `afe_cl_term_en` | Enables of the clock lane: `cl_hs_en`, `cl_term_en` without a further register (§4.3) |
| `afe_dly_tap` | Out | `PARA_NUM_LANES` × `PARA_DLY_TAP_WIDTH` | - | AFE `afe_dly_tap_x` | Field x: delay taps of physical lane x (R2, ADR-004); held at their reset value while Block No. 5 is absent (§4.8) |
| `cfg_lane_map` | In | `PARA_NUM_LANES` × `PARA_LANE_SEL_W` | `core_clk` | No.8 `cfg_lane_map` | Field x: physical lane of logical lane x (§4.3), quasi-static (Table 4-2) |
| `cfg_lane_pol` | In | `PARA_NUM_LANES` | `core_clk` | No.8 `cfg_lane_pol` | Bit x: P/N polarity of physical lane x inverted (§4.3), quasi-static |

**Table 5-6: Ports of Block No. 2, Clock Lane Control**

| Signal | Dir | Width | Clock | From / to | Description |
|---|---|---|---|---|---|
| `core_clk` | In | 1 | - | PPI `core_clk` | Clock of the block (Table 4-1) |
| `core_rst_n` | In | 1 | `core_clk` | No.6 `core_rst_n` | Reset of the `core_clk` domain, active Low (§4.2) |
| `en` | In | 1 | `core_clk` | No.6 `cl_en` | `cl_enable` synchronized into `core_clk`: Low holds the FSM in CL_INIT from the next `core_clk` edge, before every exit of Table 4-4. A hold, not a reset: `core_rst_n` is the only reset of the block, and `sts_abort_tgl` keeps its value (§4.2, §4.7) |
| `init_done` | In | 1 | `core_clk` | No.6 `cl_init_done` | The clock lane has seen LP-11 for `tinit_cyc`: ends CL_INIT (§4.4, §4.7) |
| `lp_state` | In | 2 | `core_clk` | No.1 `cl_lp_state` | Line state of the clock lane (§4.3) |
| `clk_active` | In | 1 | `core_clk` | No.1 `cl_clk_active` | Clock active (§4.3, §4.4) |
| `stopstate`, `ulpsactivenot`, `ulpsclknot`, `rxclkactivehs` | Out | 1 each | `core_clk` | No.7 `cl_stopstate`, `cl_ulpsactivenot`, `cl_ulpsclknot`, `cl_rxclkactivehs` | `cl_stopstate`, `cl_ulpsactivenot`, `cl_ulpsclknot` and `cl_rxclkactivehs` of Table 4-4 |
| `sts_state` | Out | 4 | `core_clk` | No.8 `sts_cl_state` | State of the clock-lane FSM (Table 4-4, Table 6-3) |
| `sts_abort_tgl` | Out | 1 | `core_clk` | No.8 `sts_cl_abort_tgl` | Status toggle of the aborted HS requests of the clock lane, CL_HS_RQST left on LP-10 (Table 4-4, §4.10) |
| `hs_en`, `term_en` | Out | 1 each | `core_clk` | No.1 `cl_hs_en`, `cl_term_en` | `cl_hs_en` and `cl_term_en` of Table 4-4 |
| `byteclk_en` | Out | 1 | `core_clk` | No.1 `byteclk_en` | Byte-clock enable of Table 4-4 |
| `cfg_clk_settle_cyc` | In | 8 | `core_clk` | No.6 `cfg_clk_settle_cyc` | `clk_settle_cyc` (Table 3-2), quasi-static (Table 4-2) |

**Table 5-7: Ports of Block No. 3, Data Lane Control (one data lane)**

| Signal | Dir | Width | Clock | From / to | Description |
|---|---|---|---|---|---|
| `core_clk` | In | 1 | - | PPI `core_clk` | Clock of the block (Table 4-1) |
| `core_rst_n` | In | 1 | `core_clk` | No.6 `core_rst_n` | Reset of the `core_clk` domain, active Low (§4.2) |
| `en` | In | 1 | `core_clk` | No.6 `dl_en` | `dl_enable_x` synchronized into `core_clk`: Low holds the lane in DL_INIT (§4.5) |
| `force_rise` | In | 1 | `core_clk` | No.6 `force_rise` | High for one cycle at the rise of the synchronized `forcerxmode_x` ⚠️: returns the lane to DL_INIT (§4.2, §4.5) |
| `init_done` | In | 1 | `core_clk` | No.6 `dl_init_done` | The lane has seen LP-11 for `tinit_cyc`: ends DL_INIT (§4.5, §4.7) |
| `hs_rx_timeout` | In | 1 | `core_clk` | No.6 `hs_rx_timeout` | HS RX timeout expired (Table 4-5, §4.7) |
| `esc_timeout` | In | 1 | `core_clk` | No.6 `esc_timeout` | Escape watchdog expired (§4.7) |
| `hs_busy` | In | 1 | `rxbyteclkhs` | No.4 `hs_busy` | HS busy, synchronized in this block; used only with `PARA_STOP_DRAIN_EN` = 1 (§4.5, Table 4-2) |
| `lp_state` | In | 2 | `core_clk` | No.1 `lp_state` | Line state of the lane (§4.3) |
| `stopstate`, `ulpsactivenot`, `rxulpsesc`, `erresc`, `errcontrol` | Out | 1 each | `core_clk` | No.7 `stopstate`, `ulpsactivenot`, `rxulpsesc`, `erresc`, `errcontrol` | `stopstate_x`, `ulpsactivenot_x`, `rxulpsesc_x`, `erresc_x` and `errcontrol_x` of the lane (Table 4-5, §4.5) |
| `rxtriggeresc` | Out | 4 | `core_clk` | No.7 `rxtriggeresc` | `rxtriggeresc_x`, bits in the order of Table 4-6 |
| `sync_search_start` | Out | 1 | `core_clk` | No.4 `sync_search_start` | Sync-search start, High in DL_HS_RX; its fall is the EoT request (§4.5) |
| `sts_state` | Out | 5 | `core_clk` | No.6 `dl_state`, No.8 `sts_dl_state` | State of the lane FSM (Table 4-5, Table 6-3) |
| `sts_erresc_tgl` | Out | 1 | `core_clk` | No.8 `sts_erresc_tgl` | Status toggle of the escape errors (§4.10) |
| `hs_en`, `term_en` | Out | 1 each | `core_clk` | No.1 `hs_en`, `term_en` | `hs_en_x` and `term_en_x` (§4.5) |
| `cfg_hs_settle_cyc` | In | 8 | `core_clk` | No.6 `cfg_hs_settle_cyc` | `hs_settle_cyc` (Table 3-2), quasi-static (Table 4-2) |

**Table 5-8: Ports of Block No. 4, HS Receive Datapath (one data lane)**

| Signal | Dir | Width | Clock | From / to | Description |
|---|---|---|---|---|---|
| `byte_clk` | In | 1 | - | No.1 `rxbyteclkhs` | Clock of the block, `rxbyteclkhs` (Table 4-1) |
| `byte_rst_n` | In | 1 | `rxbyteclkhs` | No.6 `hs_rst_n` | Reset of Block No. 4 of the lane, active Low, also while the lane is disabled (§4.2) |
| `sync_search_start` | In | 1 | `core_clk` | No.3 `sync_search_start` | Sync-search start, synchronized in this block (Table 4-2, §4.6) |
| `hs_word` | In | 8 | `rxbyteclkhs` | No.1 `hs_word` | Word of the lane, bit 0 received first, cut at an arbitrary boundary (§4.3, §4.6) |
| `rxdatahs` | Out | 8 | `rxbyteclkhs` | No.7 `rxdatahs` | `rxdatahs_x` (§4.6) |
| `rxvalidhs`, `rxactivehs`, `rxsynchs`, `rxskewcalhs`, `errsoths`, `errsotsynchs` | Out | 1 each | `rxbyteclkhs` | No.7 `rxvalidhs`, `rxactivehs`, `rxsynchs`, `rxskewcalhs`, `errsoths`, `errsotsynchs` | `rxvalidhs_x`, `rxactivehs_x`, `rxsynchs_x`, `rxskewcalhs_x`, `errsoths_x` and `errsotsynchs_x` of the lane (§4.6) |
| `hs_busy` | Out | 1 | `rxbyteclkhs` | No.3 `hs_busy` | HS busy (§4.6) |
| `sts_errsoths_tgl`, `sts_errsotsynchs_tgl`, `sts_erreotsync_tgl` | Out | 1 each | `rxbyteclkhs` | No.8 `sts_errsoths_tgl`, `sts_errsotsynchs_tgl`, `sts_erreotsync_tgl` | Status toggles of the SoT errors, SoT sync errors and EoT sync errors (§4.6, §4.10) |
| `cfg_eot_skip_bytes` | In | 6 | `core_clk` | No.6 `cfg_eot_skip_bytes` | `eot_skip_bytes` (Table 3-2), quasi-static (Table 4-2) |

**Table 5-9: Ports of Block No. 6, Timing & Init Control**

| Signal | Dir | Width | Clock | From / to | Description |
|---|---|---|---|---|---|
| `core_clk` | In | 1 | - | PPI `core_clk` | Clock of the block and of the reset synchronizer of its domain (Table 4-1, §4.2) |
| `ddr_clk` | In | 1 | - | AFE `afe_cl_hs_clk` | Clock of the reset synchronizer of the DDR-clock domain (§4.2) |
| `byte_clk` | In | 1 | - | No.1 `rxbyteclkhs` | Clock of the reset synchronizers of the `rxbyteclkhs` domain and of Block No. 4 of each data lane (§4.2) |
| `phy_core_rst` | In | 1 | async | PPI `phy_core_rst` | Reset of the IP, active High (Table 4-3) |
| `cl_enable` | In | 1 | async | PPI `cl_enable` | Enable of the clock lane (Table 4-3), synchronized in this block (§4.7) |
| `dl_enable`, `forcerxmode` | In | `PARA_NUM_LANES` each | async | PPI `dl_enable_x`, `forcerxmode_x` | Bit x: enable and force-RX-mode of data lane x (Table 4-3), synchronized in this block (§4.7) |
| `cl_lp_state` | In | 2 | `core_clk` | No.1 `cl_lp_state` | Line state of the clock lane, for its initialization (§4.7) |
| `lp_state` | In | `PARA_NUM_LANES` × 2 | `core_clk` | No.1 `lp_state` | Field x: line state of data lane x, for its initialization (§4.7) |
| `dl_state` | In | `PARA_NUM_LANES` × 5 | `core_clk` | No.3 `sts_state` | Field x: state of the FSM of data lane x, for the watchdogs (§4.7) |
| `core_rst_n` | Out | 1 | `core_clk` | No.1, No.2, No.3 `core_rst_n` | Reset of the `core_clk` domain, active Low (§4.2) |
| `ddr_rst_n` | Out | 1 | DDR clock | No.1 `ddr_rst_n` | Reset of the DDR-clock domain, active Low (§4.2) |
| `hs_rst_n` | Out | `PARA_NUM_LANES` | `rxbyteclkhs` | No.4 `byte_rst_n` | Bit x: reset of Block No. 4 of data lane x, active Low, also while the lane is disabled (§4.2) |
| `cl_en` | Out | 1 | `core_clk` | No.2 `en`, No.7 `cl_en` | `cl_enable` synchronized (§4.7) |
| `dl_en` | Out | `PARA_NUM_LANES` | `core_clk` | No.3 `en`, No.7 `dl_en` | Bit x: `dl_enable_x` synchronized (§4.7) |
| `force_rise` | Out | `PARA_NUM_LANES` | `core_clk` | No.3 `force_rise` | Bit x: High for one cycle at the rise of the synchronized `forcerxmode_x` ⚠️ (§4.7) |
| `cl_init_done` | Out | 1 | `core_clk` | No.2 `init_done` | The clock lane is initialized (§4.7); Low again by the first edge where `cl_en` is High after a disable ⚠️ (OPEN K9) |
| `dl_init_done` | Out | `PARA_NUM_LANES` | `core_clk` | No.3 `init_done` | Bit x: data lane x is initialized (§4.7); Low again by the first edge where bit x of `dl_en` is High after a disable, and likewise after a pulse of `force_rise` ⚠️ (OPEN K9) |
| `init_done` | Out | 1 | `core_clk` | No.7 `init_done` | `init_done` (§4.7) |
| `hs_rx_timeout`, `esc_timeout` | Out | `PARA_NUM_LANES` each | `core_clk` | No.3 `hs_rx_timeout`, `esc_timeout` | Bit x: HS RX timeout and escape watchdog of data lane x expired (§4.7) |
| `cfg_hs_settle_cyc`, `cfg_clk_settle_cyc` | Out | 8 each | `core_clk` | No.3 `cfg_hs_settle_cyc`, No.2 `cfg_clk_settle_cyc` | `hs_settle_cyc` and `clk_settle_cyc` (Table 3-2) |
| `cfg_eot_skip_bytes` | Out | 6 | `core_clk` | No.4 `cfg_eot_skip_bytes` | `eot_skip_bytes` (Table 3-2) |
| `sts_hs_rx_timeout_tgl`, `sts_esc_timeout_tgl` | Out | `PARA_NUM_LANES` each | `core_clk` | No.8 `sts_hs_rx_timeout_tgl`, `sts_esc_timeout_tgl` | Bit x: status toggles of the HS RX timeouts and escape timeouts of data lane x (§4.7, §4.10) |
| `cfg_timing` | In | 78 | `core_clk` | No.8 `cfg_hs_settle_cyc` to `cfg_eot_skip_bytes` | The six fields of Table 3-2, quasi-static (Table 4-2): `hs_settle_cyc` in bits 77:70, `clk_settle_cyc` 69:62, `tinit_cyc` 61:46, `hs_rx_timeout_cyc` 45:26, `esc_timeout_cyc` 25:6 and `eot_skip_bytes` 5:0 ⚠️ |

**Table 5-10: Ports of Block No. 7, PPI Output Stage**

| Signal | Dir | Width | Clock | From / to | Description |
|---|---|---|---|---|---|
| `cl_en` | In | 1 | `core_clk` | No.6 `cl_en` | `cl_enable` synchronized: gates the clock-lane outputs (§4.9) |
| `dl_en` | In | `PARA_NUM_LANES` | `core_clk` | No.6 `dl_en` | Bit x: `dl_enable_x` synchronized: gates the outputs of lane x (§4.9) |
| `cl_stopstate`, `cl_ulpsactivenot`, `cl_ulpsclknot`, `cl_rxclkactivehs` | In | 1 each | `core_clk` | No.2 `stopstate`, `ulpsactivenot`, `ulpsclknot`, `rxclkactivehs` | Clock-lane outputs of Block No. 2 |
| `stopstate`, `ulpsactivenot`, `rxulpsesc`, `erresc`, `errcontrol` | In | `PARA_NUM_LANES` each | `core_clk` | No.3 `stopstate`, `ulpsactivenot`, `rxulpsesc`, `erresc`, `errcontrol` | Bit x: outputs of Block No. 3 of lane x |
| `rxtriggeresc` | In | `PARA_NUM_LANES` × 4 | `core_clk` | No.3 `rxtriggeresc` | Field x: trigger bits of lane x (Table 4-6) |
| `rxdatahs` | In | `PARA_NUM_LANES` × `PARA_DESER_RATIO` | `rxbyteclkhs` | No.4 `rxdatahs` | Field x: byte of lane x |
| `rxvalidhs`, `rxactivehs`, `rxsynchs`, `rxskewcalhs`, `errsoths`, `errsotsynchs` | In | `PARA_NUM_LANES` each | `rxbyteclkhs` | No.4 `rxvalidhs`, `rxactivehs`, `rxsynchs`, `rxskewcalhs`, `errsoths`, `errsotsynchs` | Bit x: HS outputs of Block No. 4 of lane x |
| `lp_sync` | In | `PARA_NUM_LANES` × 2 | `core_clk` | No.1 `lp_sync` | Field x: synchronized LP lines of lane x (§4.9) |
| `rxbyteclkhs` | In | 1 | - | No.1 `rxbyteclkhs` | Byte clock (§4.9) |
| `init_done` | In | 1 | `core_clk` | No.6 `init_done` | `init_done` (§4.7) |
| `init_done` | Out | 1 | `core_clk` | PPI `init_done` | Passed through (§4.9) |
| `cl_stopstate`, `cl_ulpsactivenot`, `cl_ulpsclknot`, `cl_rxclkactivehs` | Out | 1 each | `core_clk` | PPI `cl_stopstate`, `cl_ulpsactivenot`, `cl_ulpsclknot`, `cl_rxclkactivehs` | Gated with `cl_en` (§4.9, Table 5-1) |
| `stopstate`, `ulpsactivenot`, `rxulpsesc`, `erresc`, `errcontrol` | Out | `PARA_NUM_LANES` each | `core_clk` | PPI `stopstate_x`, `ulpsactivenot_x`, `rxulpsesc_x`, `erresc_x`, `errcontrol_x` | Bit x: gated with bit x of `dl_en` (§4.9, Table 5-1) |
| `rxtriggeresc` | Out | `PARA_NUM_LANES` × 4 | `core_clk` | PPI `rxtriggeresc_x` | Field x: gated with bit x of `dl_en` (§4.9) |
| `rxbyteclkhs` | Out | 1 | - | PPI `rxbyteclkhs` | Passed through (§4.9) |
| `rxdatahs` | Out | `PARA_NUM_LANES` × `PARA_DESER_RATIO` | `rxbyteclkhs` | PPI `rxdatahs_x` | Field x: gated with bit x of `dl_en` (§4.9) |
| `rxvalidhs`, `rxactivehs`, `rxsynchs`, `rxskewcalhs`, `errsoths`, `errsotsynchs` | Out | `PARA_NUM_LANES` each | `rxbyteclkhs` | PPI `rxvalidhs_x`, `rxactivehs_x`, `rxsynchs_x`, `rxskewcalhs_x`, `errsoths_x`, `errsotsynchs_x` | Bit x: gated with bit x of `dl_en` (§4.9) |
| `rxclkesc` | Out | `PARA_NUM_LANES` | `core_clk` | PPI `rxclkesc_x` | Bit x: XOR of the synchronized LP lines of lane x, gated with bit x of `dl_en` (§4.9) |
| `rxlpdtesc`, `rxvalidesc`, `errsyncesc` | Out | `PARA_NUM_LANES` each | - | PPI `rxlpdtesc_x`, `rxvalidesc_x`, `errsyncesc_x` | Tied to 0 (K2, §4.9) |
| `rxdataesc` | Out | `PARA_NUM_LANES` × `PARA_DESER_RATIO` | - | PPI `rxdataesc_x` | Tied to 0 (K2, §4.9) |

---

## 6. Registers

All registers are 32 bits wide, at offsets from the base address of Block No. 8 that the integration
assigns. Access: RO read only, RW read and write, RW1C read and write 1 to clear. A bit not listed reads
0 and ignores writes. Lane fields of lanes at or above `PARA_NUM_LANES` read 0 and ignore writes, after
reset too: the reset values of Table 6-1 are those of `PARA_NUM_LANES` = 4. R1 has no field for the
deskew bypass `deskew_bypass` (R2, §4.10).

**Table 6-1: Register map of Block No. 8**

| Offset | Name | Access | Reset | Description |
|---|---|---|---|---|
| 0x00 | `CFG_HS_SETTLE` | RW | 0x0000_0013 | `hs_settle_cyc` |
| 0x04 | `CFG_CLK_SETTLE` | RW | 0x0000_0021 | `clk_settle_cyc` |
| 0x08 | `CFG_TINIT` | RW | 0x0000_4E20 | `tinit_cyc` |
| 0x0C | `CFG_HS_RX_TIMEOUT` | RW | 0x0004_0000 | `hs_rx_timeout_cyc` |
| 0x10 | `CFG_ESC_TIMEOUT` | RW | 0x0004_0000 | `esc_timeout_cyc` |
| 0x14 | `CFG_EOT_SKIP` | RW | 0x0000_000E | `eot_skip_bytes` |
| 0x18 | `CFG_LANE` | RW | 0x0000_00E4 | Lane map and lane polarity (§4.3) |
| 0x1C | `STS_STATE` | RO | - | States of the clock-lane and data-lane FSMs |
| 0x20 | `STS_STICKY` | RW1C | 0x0000_0000 | Sticky event flags |
| 0x24 | `CNT_ERRSOTHS` | RO | 0x0000_0000 | SoT error counters, `PARA_CNT_WIDTH` bits per lane at bits 8x+7 to 8x |
| 0x28 | `CNT_ERRSOTSYNCHS` | RO | 0x0000_0000 | SoT sync error counters, as above |
| 0x2C | `CNT_ERREOTSYNC` | RO | 0x0000_0000 | EoT sync error counters, as above |
| 0x30 | `CNT_HS_RX_TIMEOUT` | RO | 0x0000_0000 | HS receive timeout counters, as above |
| 0x34 | `CNT_ERRESC` | RO | 0x0000_0000 | Escape error counters, as above |
| 0x38 | `CNT_ESC_TIMEOUT` | RO | 0x0000_0000 | Escape timeout counters, as above |
| 0x3C | `CNT_CL_ABORT` | RO | 0x0000_0000 | Counter of the aborted HS requests of the clock lane, bits 7:0 |

**Table 6-2: Fields of the registers of Block No. 8**

| Register | Bits | Field | Description |
|---|---|---|---|
| `CFG_HS_SETTLE` | 7:0 | `hs_settle_cyc` | `core_clk` cycles of DL_HS_TERM (Table 3-2) |
| `CFG_CLK_SETTLE` | 7:0 | `clk_settle_cyc` | `core_clk` cycles of CL_HS_TERM |
| `CFG_TINIT` | 15:0 | `tinit_cyc` | LP-11 time that ends initialization, `core_clk` cycles |
| `CFG_HS_RX_TIMEOUT` | 19:0 | `hs_rx_timeout_cyc` | HS receive timeout, `core_clk` cycles |
| `CFG_ESC_TIMEOUT` | 19:0 | `esc_timeout_cyc` | Escape mode timeout, `core_clk` cycles |
| `CFG_EOT_SKIP` | 5:0 | `eot_skip_bytes` | Newest delay-line entries discarded before the last-transition search |
| `CFG_LANE` | 7:0 | `lane_map` | Bits 2x+1 to 2x: physical lane of logical lane x. Each field keeps its low log2(`PARA_NUM_LANES`) bits (2 at 4 lanes, 1 at 2 lanes, none at 1 lane); the other bits read 0. Reset: each logical lane on the physical lane of the same number (0xE4 at 4 lanes, 0x04 at 2, 0x00 at 1) |
| `CFG_LANE` | 11:8 | `lane_pol` | Bit x: P/N polarity of physical lane x inverted |
| `STS_STATE` | 3:0 | `cl_state` | State of the clock-lane FSM (Table 6-3) |
| `STS_STATE` | 5x+12 to 5x+8 | `dl_state_x` | State of the FSM of data lane x (Table 6-3) |
| `STS_STICKY` | 3:0 | `errsoths` | Bit x: SoT error on lane x |
| `STS_STICKY` | 7:4 | `errsotsynchs` | Bit x: SoT sync error |
| `STS_STICKY` | 11:8 | `erreotsync` | Bit x: EoT sync error |
| `STS_STICKY` | 15:12 | `hs_rx_timeout` | Bit x: HS receive timeout |
| `STS_STICKY` | 19:16 | `erresc` | Bit x: escape error |
| `STS_STICKY` | 23:20 | `esc_timeout` | Bit x: escape timeout |
| `STS_STICKY` | 24 | `cl_abort` | Aborted HS request of the clock lane (CL_HS_RQST left on LP-10, §4.4) |
| `CNT_ERRSOTHS` | 8x+7 to 8x | `cnt_x` | SoT error counter of lane x: its low `PARA_CNT_WIDTH` bits count and saturate, the other bits read 0 |
| `CNT_ERRSOTSYNCHS` | 8x+7 to 8x | `cnt_x` | SoT sync error counter of lane x, as above |
| `CNT_ERREOTSYNC` | 8x+7 to 8x | `cnt_x` | EoT sync error counter of lane x, as above |
| `CNT_HS_RX_TIMEOUT` | 8x+7 to 8x | `cnt_x` | HS receive timeout counter of lane x, as above |
| `CNT_ERRESC` | 8x+7 to 8x | `cnt_x` | Escape error counter of lane x, as above |
| `CNT_ESC_TIMEOUT` | 8x+7 to 8x | `cnt_x` | Escape timeout counter of lane x, as above |
| `CNT_CL_ABORT` | 7:0 | `cnt` | Counter of the aborted HS requests of the clock lane, as above |

**Table 6-3: Codes of the lane FSM states in `STS_STATE`**

| Code | Clock lane (Table 4-4) | Data lane (Table 4-5) |
|---|---|---|
| 0 | CL_INIT | DL_INIT |
| 1 | CL_STOP | DL_STOP |
| 2 | CL_HS_RQST | DL_HS_RQST |
| 3 | CL_HS_PRPR | DL_HS_PRPR |
| 4 | CL_HS_TERM | DL_HS_TERM |
| 5 | CL_HS_CLK | DL_HS_RX |
| 6 | CL_HS_END | DL_HS_EOT |
| 7 | CL_ULPS_RQST | DL_HS_WAIT |
| 8 | CL_ULPS | DL_LP_RQST |
| 9 | CL_ULPS_EXIT | DL_LP_YIELD |
| 10 | CL_WAIT | DL_ESC_RQST |
| 11 | - | DL_ESC_GO |
| 12 | - | DL_ESC_CMD |
| 13 | - | DL_ULPS |
| 14 | - | DL_ULPS_EXIT |
| 15 | - | DL_ESC_WAIT |
| 16 | - | DL_ERR |

---

## 7. Design Decisions

Scores 1-5; weight in brackets.

### ADR-001: AFE boundary and interface (boundary A, announced by the AFE team)

**Table 7-1: ADR-001: AFE boundary options**

| Criterion (weight) | **A: AFE gives serial HS bits + DDR clock** | B: AFE gives unaligned 1:8 words + byte clock | C: hard PHY up to PPI (vendor macro) |
|---|---|---|---|
| Timing feasibility at 1.5-1.8 Gb/s (5) | 1 | 5 | 5 |
| Portability across AFE / process (3) | 3 | 4 | 1 |
| Deskew support in R2 (3) | 2 | 4 | 5 |
| Verification effort (2) | 4 | 4 | 3 |
| Protocol logic owned in RTL (3) | 5 | 5 | 1 |
| **Total** | **43** | 72 | 52 |

Boundary: option A, announced by the AFE team on 2026-10-06. The AFE contains the HS-RX, the LP-RX
and the termination switch only, and has no line-state logic. It delivers each data lane as one
unsampled bit stream and the clock lane as the DDR clock. Draft v0.12 had read an earlier
announcement, of 2026-10-03, as option B; the AFE provides neither the sampler nor the deserializer
that B needs.

A is chosen although its score is the lowest: B needs a sampler and a deserializer in the AFE, and C
replaces this IP by a vendor macro, a project decision outside this document. A moves into this IP
the samplers, the 1:8 deserializer, the byte clock and the clock-activity detection for TCLK-MISS
(§4.3); the word latency Λ is now set by this IP (§5.2).

Basis of the timing score of A: when the maximum rate is above 1 Gb/s, the receiver setup and hold
window is 0.4 UI, ±133 ps at 1.5 Gb/s (D-PHY [1] ✅). The window must hold the sampler aperture and
the difference between the clock and data delays inside the chip, which a synthesized clock tree
does not keep centred across process corners. The samplers are therefore a hand-placed structure of
this IP next to the AFE. The score was given with 130 nm cells, with which the structure fits the
window at 1.35 V and 125 °C but not at 1.2 V and 175 °C. With the 22 nm cells assumed since v0.15 it
fits in the slow corner with about ±95 ps left at 1792 Mb/s (§4.3 design note): the timing risk of A
is lower, and the choice is unchanged.

Still OPEN with the AFE team: the maximum line rate of the HS-RX; the clock-to-data delay difference
and the duty cycle of the DDR clock at the AFE outputs, which share the sampler window with this IP;
the difference between the LP-RX and HS-RX delays, which adds to the margin of `eot_skip_bytes`
(Table 3-2);
the HS-RX outputs while disabled and while starting; one enable or two per lane for the HS-RX and the
termination; termination timing; the maximum LP glitch width; a delay line for deskew (R2). OPEN with
physical design: the cell library and its body bias, the sign-off corners, and the hand placement of
the samplers and of the half-period path of the deserializer (§4.3 design note).

### ADR-002: LP and escape reception (decided in this draft: A)

**Table 7-2: ADR-002: LP and escape reception options**

| Criterion (weight) | **A: oversample LP lines in `core_clk`** | B: clock escape logic with XOR(Dp, Dn) |
|---|---|---|
| Robustness to glitches on LP lines (4) | 4 | 2 |
| STA / DFT friendliness (4) | 5 | 1 |
| Latency (2) | 3 | 5 |
| Matches the CSI-2 Rx controller (escape data in `core_clk`) (2) | 5 | 2 |
| Area (1) | 3 | 5 |
| **Total** | **55** | 31 |

Basis: every LP state lasts at least TLPX = 50 ns (D-PHY [1] ✅), i.e. ≥ 10 samples at 200 MHz.

### ADR-003: Release staging

R1 without deskew calibration, R2 with it (Table 1-3). OPEN K1.

### ADR-004: Deskew algorithm (R2)

Deferred: depends on a delay line in front of the samplers, which the AFE does not have (ADR-001,
§4.8), and on the Tx deskew behaviour (S4). Constraint
fixed now: the R1 datapath already detects deskew bursts, so R2 only adds Block No. 5.

### ADR-005: Configuration path (decided: B)

Context: the timer values depend on the line rate (Table 3-2), so software must program them. Option A
adds the fields to the register block of the CSI-2 Rx controller, B gives this IP its own APB
subordinate, C fixes them at synthesis.

**Table 7-3: ADR-005: configuration path options**

| Criterion (weight) | A: fields added to the CSI-2 controller CSR | **B: own APB subordinate** | C: synthesis parameters only |
|---|---|---|---|
| Programmability for rate changes (5) | 5 | 5 | 1 |
| Integration effort with the CSI team (3) | 2 | 4 | 5 |
| Independence and reuse of the PHY (3) | 2 | 5 | 3 |
| Area (1) | 5 | 3 | 5 |
| **Total** | 42 | **55** | 34 |

Decision: **B**, 2026-11-26.
- The first chip that integrates this IP has no CSI-2 Rx controller: the PPI leaves the chip for an
  FPGA, and the configuration reaches the IP through a serial-to-APB bridge of the integration.
- The register block of the CSI-2 Rx controller holds the PHY enables, the lane count and a PHY reset
  request, and no timer field.
- Block No. 8 sits outside the wrapper. Option A therefore stays possible later: another register
  block connects to the `cfg_*` and `sts_*` ports without a change of the receiver core.
- The CSI team is asked to confirm that its controller needs no timer field (K3, chapter 9).

### ADR-006: Trailer removal and return to Stop (decided: delay line + last transition, hold of the EoT request, no wait for the EoT, `PARA_STOP_DRAIN_EN`; OPEN: meaning of `stopstate_x`)

The PHY does not know packet lengths (it never parses content), so the only method that follows
D-PHY [1] ✅ is to buffer the tail of the burst and cut it at the last transition before the
THS-SKIP interval. Discarding a fixed number of bytes fails when the Tx trail length changes.

Reopened by the block-level design (design notes of §4.5 and §4.6). Decided in v0.16 after the
simulation of the whole receiver: Block No. 4 holds the EoT request for three byte clocks so that
the tail is stored before the cut, and `eot_skip_bytes` keeps one byte of margin to the payload; the
guaranteed range is stated in §4.6 (Table 4-7).

Return to Stop, decided in v0.17. Up to v0.16 DL_HS_EOT waited for EoT done from Block No. 4, and at
the minimum THS-EXIT + TLPX the lane missed bursts at the low rates of Table 1-3. Any wait passes
through the byte clock domain, at least two byte clocks (200 ns at 80 Mb/s), more than the minimum
THS-EXIT + TLPX of 150 ns, so the lane does not wait at all. What remains is the meaning of
`stopstate_x`: the delay line separates the return to Stop from the last byte at the PPI by up to
about 35 byte clocks at 80 Mb/s, so one signal can mark only one of the two moments (§4.5).
- A: wait for EoT done (v0.16), for comparison.
- B: no wait; `stopstate_x` is the Stop state of the lane (D-PHY [1] ✅).
- **C: B, and the synthesis parameter `PARA_STOP_DRAIN_EN`: with 1, `stopstate_x` also waits until
  no HS output of the burst is left in Block No. 4 (§4.5).**
- D: as C, selected by a run-time field.
- E: no wait; `stopstate_x` rises when EoT done arrived in v0.16.
- F: as B, with a delay-line depth that follows the line rate. The distance between the two moments
  falls to about 7-8 byte clocks at 80 Mb/s but does not vanish, since the crossing and the hold
  alone take 5-6 ⚠️; F needs a run-time field and Table 4-7 measured again.
- Excluded: `stopstate_x` delayed with the HS outputs. The other LP outputs are not delayed, so the
  PPI could show Stop and ULPS at once: at 80 Mb/s a lane can enter ULPS about 1.1 µs after LP-11,
  before a Stop delayed by about 3.5 µs. There is also no byte clock to delay it during
  initialization.

**Table 7-4: ADR-006: return to Stop after EoT**

| Criterion (weight) | A: wait (v0.16) | B: lane state | **C: B + parameter** | D: B + run-time field | E: v0.16 moment | F: depth per rate |
|---|---|---|---|---|---|---|
| Every burst received at the minimum THS-EXIT + TLPX, 80-1792 Mb/s (5) | 1 | 5 | 5 | 5 | 5 | 5 |
| No constraint on the Tx beyond D-PHY [1] (3) | 1 | 5 | 5 | 5 | 5 | 5 |
| Ready for the answer of the CSI team on `stopstate_x` (3) | 2 | 3 | 4 | 4 | 3 | 3 |
| Risk in the default configuration, 5 = lowest (4) | 5 | 4 | 4 | 3 | 3 | 2 |
| Effort, 5 = lowest (2) | 4 | 3 | 2 | 2 | 3 | 1 |
| `stopstate_x` as D-PHY [1] defines the Stop state (1) | 2 | 5 | 5 | 5 | 3 | 5 |
| Area, 5 = smallest (1) | 5 | 5 | 5 | 4 | 5 | 3 |
| **Total** | 49 | 81 | **82** | 77 | 75 | 67 |

- Readiness for the answer of the CSI team: 4 when both answers it may give, an early rise accepted
  or a rise after the last byte required, need no RTL change; 3 when the second needs one; A has 2
  because its rate limit stays whatever the answer.
- C is chosen. B and C differ by one point, within the error of the scores: C − B is the weight of
  the readiness criterion less that of the effort, so C leads unless effort weighs more. C costs
  about half a day more than B ⚠️ and with 0 behaves as B; an answer that needs `stopstate_x` after
  the last byte then needs a parameter value, not an RTL change.
- Measured on the RTL, simulated from the pads to the PPI: four lanes, 32 bursts of 1 to 64 bytes per
  lane, THS-EXIT and TLPX at their minimums, 24 settings from 80 to 1792 Mb/s, including the minimum
  THS-PREPARE + THS-ZERO, the minimum THS-TRAIL and THS-EXIT = 400 ns.
  - v0.16 received 16 of 32 bursts per lane at 80 and 120 Mb/s and 24 of 32 at 160 Mb/s; at 80 Mb/s
    THS-EXIT had to reach 300 ns. Without the wait every burst is received with its payload in all
    24 settings, with both values of `PARA_STOP_DRAIN_EN`, and the trailer bytes are those of v0.16
    (at most 3, at 220 Mb/s).
  - The PPI outputs with 0 and with 1 differ only in `stopstate_x`, whose timing is given in §4.5;
    `rxactivehs_x` is Low for 330-400 ns between two bursts.
  - A check that `stopstate_x` is never High while an HS output of the burst is still to reach the
    PPI fails with 0 and passes with 1 in all 24 settings.

Still open (CSI team): which value of `PARA_STOP_DRAIN_EN` the CSI-2 Rx controller needs, including
the order of `rxskewcalhs_x` and `stopstate_x` with 1 (C9), and whether it ignores trailer bytes
after the packet footer.

### ADR-007: Start of the sync search (decided: D)

Opened by the timing diagrams of v0.8 (Figure 5-9) and decided in v0.9 with a bit-level model of the
line, the AFE, the crossing and each option (model below). D-PHY [1] ✅ requires the HS receiver to
ignore Data Lane transitions before THS-SETTLE,min and to respond to them after THS-SETTLE,max;
until THS-SETTLE,min the HS-RX output, and so the words of Block No. 1, may be junk (ADR-001).
- A (v0.8): the search starts on entry into DL_HS_TERM, after an all-zero word.
- B: 8 zero bits followed by the leader, compared over three words; the search counter restarts on
  every all-zero word.
- C: a run-time field `hs_skip_bytes` skips the first words after the entry into DL_HS_TERM.
- **D: the search starts with the sync-search start (DL_HS_RX), and the words before it are ignored
  (§4.6).**
- E: the AFE forces its HS-RX output to zero until DL_HS_RX (a new AFE behaviour).

**Table 7-5: ADR-007: sync-search start options**

| Criterion (weight) | A | B | C | **D** | E |
|---|---|---|---|---|---|
| Ignores the words before THS-SETTLE,min and finds every leader, 80-2500 Mb/s (5) | 1 | 2 | 4 | 5 | 5 |
| Fallback without RTL change when an assumption fails (5) | 1 | 1 | 3 | 5 | 3 |
| No new obligation on another team (4) | 2 | 4 | 2 | 5 | 1 |
| No further rate-dependent field; every field does what its name says (3) | 3 | 3 | 1 | 5 | 5 |
| RTL complexity, area, timing (2) | 4 | 2 | 3 | 4 | 4 |
| Verification effort (2) | 3 | 2 | 3 | 4 | 3 |
| Behaviour after a corrupted leader (1) | 3 | 2 | 3 | 3 | 3 |
| **Total** | 44 | 50 | 61 | **104** | 76 |

Model behind the evidence below, Table 7-6 and the `hs_settle_cyc` values of Appendix B:
- Line: time 0 is the start of LP-00. The Tx sends HS-0 until THS-PREPARE + THS-ZERO (the minimum
  145 ns + 10·UI, a few UI more, or 2 µs), then the leader `00011101` with 0, 1 or 2 bit errors and a
  payload.
- AFE: until THS-SETTLE,min the HS receiver output is zero, random or all ones (three junk models,
  bounds rather than measurements). Words start at a random byte phase, and a word reaches the
  Block No. 1 register Λ byte clocks after its last bit, with Λ from 1 to 3.
- Control path: DL_HS_TERM is entered 30-40 ns after the start of LP-00 and DL_HS_RX
  `hs_settle_cyc` × 5 ns later. Each level crosses into `rxbyteclkhs` through two flip-flops, the
  first of which may resolve one cycle late.
- Search: as in §4.6, started as each option defines.
- Runs: 15 to 400 bursts per condition from 80 to 2500 Mb/s, so "no failure" is evidence, not proof.
  For D, correctness also follows from the closed-form window of Appendix B, which the model
  confirms: the passing range of `hs_settle_cyc` contains the Appendix B value at every rate and
  latency.
- Not modelled: jitter, lane skew and the EoT.

Evidence, as failures per 1000 bursts in the worst case over Λ = 1 to 3:
- With words of zero before HS-0, every option receives every leader, at 80 Mb/s too.
- With random or all-ones words up to THS-SETTLE,min:
  - A fails 1000 at every rate when HS-0 is long, and from 1 Gb/s also at the minimum HS-0.
  - B locks wrongly on 17-50 up to 1500 Mb/s, 208 at 1792 Mb/s and 1000 at 2500 Mb/s.
  - C with the v0.8 formula fails 741-1000.
  - D and E have no failure.
- C works only with values outside its v0.8 formula, and at 80-100 Mb/s with a single value,
  because it moves in steps of one byte clock. D moves in steps of 5 ns and has 10-15 passing values
  at every rate.
- D is not worse than another option on any criterion, so the order does not depend on the weights.

Corrections to v0.8: a quiet AFE causes no leader loss at low rates (v0.8 compared the arrival of the
entry into DL_HS_TERM with the line without the delay of the data path), and the words before
THS-SETTLE,min were not ignored, so `hs_settle_cyc` had no effect on the search.

**Table 7-6: ADR-007: events and fallbacks**

| Event | A | B | C | **D** | E |
|---|---|---|---|---|---|
| AFE junk up to THS-SETTLE,min, all ones included | fails | fails | new value | works | works if the AFE does it |
| Word latency Λ differs from the value assumed | works | works | new value | works from ~300 Mb/s, new value below | works |
| Junk 20-40 ns beyond THS-SETTLE,min (non-compliant AFE) | fails | fails | new value | new value | new value |
| Line rate anywhere in 80 Mb/s to 2.5 Gb/s (K1) | fails with junk | fails from 1792 Mb/s with junk | works; one or two values below 200 Mb/s | works | works |
| THS-ZERO at the minimum or much longer (S5) | fails with junk | works | works | works | works |
| No software path for PHY timing (K3) | works | works | one more field to default | works | works |
| Sync errors at bring-up | no knob | no knob | knob in byte-clock steps | `hs_settle_cyc`, 5 ns steps | depends on the AFE |

"New value": a programmed value changes, the RTL does not. Fallbacks of D, in this order:
- reprogram `hs_settle_cyc`;
- if an AFE leaves junk after THS-SETTLE,min at low rates, add the 16-bit pattern of B behind the
  start (no failure in the model; not in the RTL);
- if the AFE team provides E, D stays correct with it;
- with a vendor hard PHY (ADR-001 C), Block No. 4 is bypassed.

Still open (OPEN ADR-007): the value of Λ, now set by Block No. 1 and confirmed with its RTL; whether
the CSI-2 controller needs
`errsotsynchs_x` after a corrupted leader that matches inside the payload, and whether it accepts the
`errsotsynchs_x` at the end of a burst that ends before a lock (§4.6, CSI team).

### ADR-008: Physical partition of the AFE and the samplers (decided: A)

Context: the samplers of Block No. 1 take the unsampled HS bits of the AFE on both edges of the DDR
clock. D-PHY [1] ✅ gives a setup and hold window of 0.4 UI above 1 Gb/s. The trial synthesis of §4.3
leaves about ±115 ps at 1500 Mb/s and ±95 ps at 1792 Mb/s in the slow corner for the clock-to-data delay
differences of the AFE and of this IP together. It holds only with samplers placed by hand next to the
AFE, with the clock and data paths built from the same cells (§4.3). The AFE team builds the AFE of a
lane as a pad-pair cell: two bond pads with their ESD and the line receivers ⚠️. The physical design
of the integrating chip places and routes each D-PHY macro with its own IO and then places the other IO
at the top.

Options:
- A: the AFE pad pairs and this IP in one physical block (the receiver macro); GPIO and clock pads
  outside;
- B: every pad outside, the macro holds this IP only;
- C: every pad of the receiver, GPIO included, inside the macro.

**Table 7-7: ADR-008: physical partition options (scores 1 to 5)**

| Criterion | Weight | A | B | C |
|---|---|---|---|---|
| HS path from the AFE to the samplers in one physical database | 5 | 5 | 1 | 5 |
| Macro boundary at a synchronous interface that STA can budget (PPI side, at most 224 MHz) | 4 | 5 | 1 | 5 |
| AFE supplies and ESD kept with the AFE | 3 | 5 | 2 | 5 |
| Fit with the flow of the integrating chip (macros use their IO, the top places the other IO) | 3 | 5 | 2 | 2 |
| Freedom of placement of the macro | 1 | 2 | 5 | 1 |
| Weighted score | | 77 | 26 | 67 |

Notes on the scores:
- B cuts across the HS path: five nets of up to 896 MHz cross from the pads into the macro, and their
  skew would have to stay inside the window above across two physical databases.
- C gains nothing for low-speed pins, whose timing crosses a macro boundary easily, and lengthens the
  edge of the macro.

Decision: **A**, by the owner of this IP, 2026-11-26. The constraints of this IP keep assuming no skew
between `afe_cl_hs_clk` and `afe_hs_bit_x` at its ports; the macro places the samplers next to the AFE
pair of their lane (OPEN ADR-001 for the hand placement).

---

## 8. Verification Requirement

- **Stimulus.** A specification-compliant Tx BFM is required. An example Tx model may be reused
  only after its deviations are corrected: the trail must be the flipped last bit, THS-EXIT must be
  ≥ 100 ns, and the clock must be in quadrature with the data.
- **AFE model.** A behavioural AFE model converts the line-level stimulus to the §5.2 interface: one
  bit stream per data lane and the DDR clock, with programmable clock-to-data and lane-to-lane
  delays, duty-cycle error, and pulses at the HS-RX outputs while they start or stop.
- **Scenarios.**
  - 1/2/4 lanes, including bursts whose length is not a multiple of the lane count.
  - Rate sweep 80-1500 Mb/s (R1).
  - Samplers and deserializer (Block No. 1): every byte phase of the divider; clock-to-data delays
    across the setup and hold window on both edges, with duty-cycle error; pulses of the DDR clock
    during TCLK-SETTLE and at the HS exit of the clock lane, with no short pulse on `rxbyteclkhs`;
    clock-activity detection at 80, 800 and 1600 Mb/s, where a single toggle would alias, with
    `cl_rxclkactivehs` falling within TCLK-MISS.
  - Timing corners of THS-SETTLE, TCLK-SETTLE and the trail length; at 80 Mb/s the minimum
    THS-PREPARE + THS-ZERO, and an HS-0 much longer than the minimum (§4.6).
  - Start of the sync search (ADR-007): an HS-RX output during THS-PREPARE that is zero, random or
    all ones up to THS-SETTLE,min; word latency Λ from 1 to 3; the minimum and a long THS-PREPARE +
    THS-ZERO; every byte-clock phase. A sweep of `hs_settle_cyc` at each rate shall pass over a range
    that contains the Appendix B value (reference: the model of chapter 7).
  - SoT with a single-bit error (`errsoths_x`); with a corrupted leader that matches no offset:
    exactly one `errsotsynchs_x` and no later `rxsynchs_x` (Figure 5-2); with a corrupted leader that
    matches inside the payload: `rxsynchs_x` at that offset and no `errsotsynchs_x`; in a burst that
    ends before the search limit without a lock: one `errsotsynchs_x` in the last cycle of
    `rxactivehs_x`. An HS entry aborted in DL_HS_TERM: no PPI output.
  - Deskew burst: no `rxvalidhs_x` after the cancelled lock, and `rxskewcalhs_x` after
    `rxactivehs_x` falls (Figure 5-3); a normal burst after an all-ones HS-RX output during
    THS-PREPARE is not taken for a deskew burst.
  - Clock lane: TCLK-ZERO longer than TCLK-SETTLE + TCLK-MISS (Figure 5-7); the clock lane leaving HS
    after the last burst with TCLK-POST at its minimum (tail delayed until the clock runs again) and at
    the S12 value (tail delivered).
  - EoT on and off a byte boundary; a stored tail without a transition (stuck line, HS RX timeout).
  - EoT over the guaranteed range: 260-1500 Mb/s, THS-TRAIL from its minimum to TEOT,max, LP-11 at
    every phase of the byte clock and of `core_clk`, 0 and 40 ns of junk before LP-11; no payload byte
    lost and the trailer bytes within Table 4-7; with `eot_skip_bytes` one above Table 3-2, still no
    payload byte lost.
  - Clock-lane and data-lane ULPS entry/exit; the four triggers; unknown escape command
    (`erresc_x`); false control (`errcontrol_x`).
  - HS RX timeout with the line still in HS (`stopstate_x` only after LP-11) and escape watchdog
    expiry; at 80 Mb/s an escape entry that begins while the tail of the previous burst is still in
    Block No. 4.
  - Bursts at the minimum THS-EXIT + TLPX, 80-1792 Mb/s, with the minimum THS-PREPARE + THS-ZERO and
    the minimum THS-TRAIL (ADR-006): every burst received and no two bursts merged, with both values
    of `PARA_STOP_DRAIN_EN`; with 1, `stopstate_x` never High while an HS output of the burst is
    still to reach the PPI and High after the last burst, also after a deskew burst; with 0, the
    same check fails.
  - P/N-swapped and remapped lanes, in both HS and LP; the reset map; a map that is not a permutation.
  - Enables, also changed during a burst; `forcerxmode_x` held High until Stop has lasted TINIT, as the
    CSI-2 Rx controller does; `phy_core_rst`, TINIT and `init_done`.
  - Re-initialization at the PPI: after `cl_enable` rises again, also after a disable of a few
    `core_clk` cycles, `cl_stopstate` stays 0 until the clock lane has seen LP-11 for TINIT
    (`tinit_cyc`, §4.7).
  - Deskew burst detection (R1) and calibration (R2).
- **PPI monitor.** Checks the relations of Figures 5-1 to 5-8 on every burst and LP sequence.
- **Integration.** Co-simulation with the CSI-2 Rx controller RTL, checking the expectations of its
  lane management: inter-lane divergence ≤ 6 byte cycles (C10) and no stuck `rxactivehs_x` (C11).
- **Coverage.** Every FSM state and transition of Blocks No. 2 and 3, every PPI error output, every
  lane count, both values of `PARA_STOP_DRAIN_EN`.
- **Static timing.** The sampler window of §4.3 at the sign-off corners, with the samplers placed
  (OPEN ADR-001).

---

## 9. Open Items

**Table 9-1: Open items**

| ID | Item | Default in this draft | Owner / with |
|---|---|---|---|
| K1 | Target line rate (1500 or 1792 Mb/s) and the release of 4K staggered HDR | R1 ≤ 1500 Mb/s | CSI team |
| K2 | LPDT ports: tie-off and clock domain | Tied 0 | CSI team |
| K3 / ADR-005 | Configuration path of the timers: decided B (ADR-005); confirmation that the CSI-2 Rx controller needs no timer field | Own APB subordinate, Block No. 8, outside the wrapper | CSI team (confirmation) |
| K4 | Inter-lane byte divergence budget at the PPI | ≤ 6 byte cycles | CSI team |
| K5 | Register map of the CSI-2 Rx controller (PHY_CONFIG, PHY_STATUS, LANE_STATUS) | - | CSI team |
| K6 | `phy_core_rst` polarity and synchronicity; whether it is a reset-type port under the wrapper convention of the SoC (active-low `_n` at the wrapper); exact `init_done` and `forcerxmode_x` semantics | Active High, asynchronous; wrapper port active-low with the inverter inside `m_ftel_dphy_rx_wrap`; `forcerxmode_x` restarts initialization on its rising edge (§4.2) | CSI team |
| K8 | Longest HS burst per lane over all sensor modes and lane/rate combinations (sizes `hs_rx_timeout_cyc`) | 5802-byte line at 80 Mb/s on one lane | CSI team |
| K9 | Re-initialization inside the IP: after a disable, Block No. 6 lowers the `init_done` of the lane (`cl_init_done`, bit x of `dl_init_done`) by the first `core_clk` edge where the synchronized enable is sampled High, and lowers bit x of `dl_init_done` after a pulse of `force_rise` (§4.7, Table 5-9) | As in §4.7; checked with the verification of Block No. 6 | This IP |
| ADR-001 | AFE interface details: maximum line rate of the HS-RX, clock-to-data delay difference and duty cycle of the DDR clock at the AFE outputs, difference between the LP-RX and HS-RX delays (Table 3-2, `eot_skip_bytes`), HS-RX outputs while disabled or starting, one or two enables per lane, termination timing, maximum LP glitch width, delay line (R2); the cell library and its body bias, the sign-off corners, and the hand placement of the samplers and of the half-period path of the deserializer | Boundary: option A, announced by the AFE team (the AFE has the line receivers and the termination only; this IP samples, deserializes and aligns); details as assumed in §4.3 and §5.2 | AFE team; physical design |
| ADR-004 | Deskew algorithm, tap resolution and periodic calibration (R2) | Centre of the passing window; initial calibration only; needs a delay line, which the AFE does not have (§4.8) | This IP, after ADR-001 and S4 |
| S4 | Tx deskew behaviour (initial / periodic, exact pattern) | D-PHY v1.2 pattern [3] 🌐 | Tx side |
| S5 | Tx timing table, in particular the maximum THS-TRAIL (sizes `PARA_EOT_DELAY_BYTES`) | Specification minimums | Tx side |
| S9 | Lane order and P/N polarity on the board and package | Straight, no inversion; the data lanes can be remapped and inverted (§4.3), the clock lane cannot | Tx side |
| S12 | HS clock after the last burst, before the clock lane leaves HS (TCLK-POST) | Specification minimum: the tail of the last burst waits in the delay line until the clock runs again; this IP needs `PARA_EOT_DELAY_BYTES` + Λ + 2 byte clocks, 288·UI in R1 (§4.6) | Tx side; CSI team (its own need) |
| T1 | Mapping of the four trigger commands to `rxtriggeresc_x[3:0]` | Order of Table 4-6 (D-PHY [1]) | Specification check |
| ADR-006 | EoT: meaning of `stopstate_x` at the PPI, `PARA_STOP_DRAIN_EN`, including the order of `rxskewcalhs_x` and `stopstate_x` with 1; trailer bytes after the packet footer (Table 4-7) | No wait for the EoT and EoT request held three byte clocks (decided); `PARA_STOP_DRAIN_EN` = 0: `stopstate_x` is the Stop state of the lane and rises before the last byte, earlier than the CSI-2 Rx controller expects; 1 makes it rise after the last HS output (§4.5); trailer limits in §4.6 | CSI team |
| ADR-007 | Sync search, start decided (DL_HS_RX, option D): word latency Λ of Block No. 1, which places `hs_settle_cyc`; behaviour after a corrupted leader at the PPI, including a burst that ends before a lock | Λ = 2; `PARA_SYNC_SEARCH_BYTES` = 16; `errsotsynchs_x` at the end of a burst without a lock (§4.6) | This IP (Λ, with the RTL of Block No. 1); CSI team (corrupted leader) |

---

## Appendix A. Requirement Traceability

Q1 to Q9 are the receiver requirements of the baseline standards (§1.5). C1 to C16 are the
requirements of the CSI-2 Rx controller, the user of the PPI (**[CSI]**). Each one is stated here and
traced to the sections that implement it.

**Table A-1: Requirements of the baseline standards**

| ID | Requirement | Covered in |
|---|---|---|
| Q1 | A CSI-2 receiver uses D-PHY v1.2 (or C-PHY v1.0) [2] | §1 (v1.1 behaviour + deskew, ADR-003/004) |
| Q2 | Unidirectional slave: data lanes with HS-RX, LP-RX and CIL-SFEN, a clock lane with HS-RX, LP-RX and CIL-SCNN [2] | §4.4, §4.5 |
| Q3 | Continuous clock mandatory, non-continuous clock optional [2] | §4.4 |
| Q4 | Forward escape ULPS on every data lane [2] | §4.5 |
| Q5 | Deskew as in D-PHY v1.2, which can be bypassed at low rates or with an older transmitter [2] | §4.6, §4.8, `PARA_DESKEW_EN` |
| Q6 | An N-lane receiver works with an M-lane transmitter, M ≤ N [2] | `dl_enable_x`, §4.2 |
| Q7 | EoT, LP state and SoT between packets [2] | §4.5, §4.6 |
| Q8 | D-PHY errors reported to the protocol: SoT error, SoT sync error and false control; Stop state of each lane during initialization [2] | §4.5, §4.6, §5.1 |
| Q9 | Forward escape with ULPS and triggers on every lane; other escape functions optional; an unknown command raises the escape error [1] | §4.5 |

**Table A-2: Requirements of the CSI-2 Rx controller**

| ID | Requirement | Covered in |
|---|---|---|
| C1 | Baseline CSI-2 v1.3 and D-PHY v1.2 | §1.4 Baselines |
| C2 | One clock lane and 1, 2 or 4 data lanes; 3 and 8 lanes are not supported | §3 (#1, #2), §5.1 |
| C3 | PPI of 8 bits per lane, bit 0 received first, on one shared `rxbyteclkhs` of line rate / 8 | §3 (#1, #2), §5.1 |
| C4 | Design envelope 1792 Mb/s per lane (`rxbyteclkhs` 224 MHz); deskew calibration required above 1.5 Gb/s | §1 release plan |
| C5 | Continuous clock only; `cl_rxclkactivehs` serves diagnosis | §1, §4.4 |
| C6 | `rxsynchs_x` is a one-cycle pulse in the cycle of the first payload byte | §4.6 |
| C7 | `rxvalidhs_x` may have gaps inside a burst | §4.6 |
| C8 | After `errsotsynchs_x`: no `rxsynchs_x`, `rxvalidhs_x` Low for the rest of the burst, `rxactivehs_x` held until EoT; `errsoths_x` is a one-cycle pulse and the burst stays usable | §4.6 |
| C9 | `rxskewcalhs_x` set when the all-ones sync is seen and held until the lane returns to Stop; no `rxvalidhs_x` or `rxsynchs_x` in a deskew burst; no calibration error output | §4.6 |
| C10 | Inter-lane byte divergence at the PPI of at most 6 `rxbyteclkhs` cycles | §8 integration check, K4 |
| C11 | The controller has no timeout for a stuck `rxactivehs_x`, so `rxactivehs_x` must always fall | §4.5 (timeout), §4.6 |
| C12 | ULPS and trigger indications, asynchronous, held until the return to Stop; LPDT ports declared but unused | §4.5, §5.1 |
| C13 | LP errors (`erresc_x`, `errsyncesc_x`, `errcontrol_x`), asynchronous, held until the next line-state change | §4.5, §5.1 |
| C14 | `cl_enable`, `dl_enable_x` and `forcerxmode_x` are levels from the registers of the controller (`lite_aclk`); `phy_core_rst` lasts at least 40 `core_clk` cycles; `init_done` returns in `core_clk` | §4.1, §4.2, §4.7 |
| C15 | `core_clk` of 200 MHz, free-running, from the system | §4.1, §4.2, §4.7 |
| C16 | Bring-up uses Stop state only: reset the D-PHY, enable the lanes, wait for Stop on every lane (the Tx holds LP-11 for TINIT ≥ 100 µs) | §4.1, §4.2, §4.7 |

## Appendix B. Receiver Timing Parameters

Specification values from D-PHY [1] ✅. `core_clk` period = 5 ns. Times are counted from the start of
LP-00 at the LP-RX output; the LP-RX delay of the AFE adds to them. The LP detection latency is
(`PARA_LP_SYNC_STAGES` + `PARA_LP_FILTER_CYC`) × 5 ns plus a sampling delay of 0-5 ns, 20-25 ns with
the defaults (§4.3); each FSM state adds 5 ns, so a lane enters its HS_PRPR state 25-30 ns and its
HS_TERM state 30-35 ns after the start of LP-00.

**Table B-1: Receiver timing parameters**

| Parameter | Specification | Implementation |
|---|---|---|
| THS-SETTLE | 85 ns + 6·UI … 145 ns + 10·UI, from the start of THS-PREPARE | Ends the interval the sync search ignores (§4.6). DL_HS_RX is entered at t = 35 ns + 5 ns × `hs_settle_cyc` after the start of LP-00 (35 ns = (`PARA_LP_SYNC_STAGES` + `PARA_LP_FILTER_CYC` + 3) × 5 ns, the latest entry into DL_HS_TERM); t shall lie in [85 ns + 6·UI + Λ·8·UI, 145 ns + 13·UI + (Λ − 1)·8·UI], Λ = word latency (§5.2). `hs_settle_cyc` = round((115 ns + 9.5·UI + (Λ − 0.5)·8·UI − 35 ns) / 5 ns), the centre. With Λ = 2 ⚠️: 80 Mb/s 70, 750 Mb/s 22, 1500 Mb/s 19, 1792 Mb/s 18 |
| TCLK-SETTLE | 95 … 300 ns | `clk_settle_cyc` = (197.5 − 32.5) / 5 = 33: CL_HS_TERM is entered 30-35 ns after the start of LP-00 and lasts 33 cycles, so it ends 195-200 ns after it, at the centre of TCLK-SETTLE |
| TD-TERM-EN | ≤ 35 ns + 4·UI | `afe_term_en_x` 25-30 ns after the start of LP-00; the AFE has the remaining 5-10 ns + 4·UI for its LP-RX delay and the termination switch (§4.3) ⚠️ |
| TCLK-TERM-EN | ≤ 38 ns | `afe_cl_term_en` 25-30 ns after the start of LP-00; the AFE has the remaining 8-13 ns (§4.3) ⚠️ |
| THS-SKIP | 40 … 55 ns + 4·UI | Bits discarded before the last-transition search (Block No. 4): `eot_skip_bytes` = max(⌊(THS-TRAIL,min + 24 ns) / byte period⌋ − 2, 0), one byte of margin to the payload (Table 3-2); with the defaults 80 Mb/s 0, 750 Mb/s 6, 1500 Mb/s 14, 1792 Mb/s 17. Without junk the cut is exact from 600 Mb/s; with 40 ns of junk before LP-11 some bursts keep trailer bytes (§4.6, Table 4-7) ⚠️ |
| TCLK-MISS | ≤ 60 ns | Clock-activity detection of Block No. 1: `cl_rxclkactivehs` falls at most 60 ns after the last DDR clock edge (§4.3) ⚠️ |
| TSETUP[RX], THOLD[RX] | Each ≥ 0.15·UI when the maximum rate is 1 Gb/s, ≥ 0.2·UI above: a setup and hold window of 0.3·UI (300 ps at 1 Gb/s) or 0.4·UI (267 ps at 1500 Mb/s) | Samplers of Block No. 1 on both edges of the DDR clock, hand-placed: the window holds their aperture and the clock-to-data delay differences of the AFE and of this IP (§4.3, OPEN ADR-001) ⚠️ |
| TCLK-POST | ≥ 60 ns + 52·UI, transmitter | This IP needs the HS clock for `PARA_EOT_DELAY_BYTES` + Λ + 2 byte clocks after the last data lane enters LP-11: 288·UI in R1, 320·UI in R2 with Λ = 2 (§4.6, OPEN S12); one more for `stopstate_x` with `PARA_STOP_DRAIN_EN` = 1 ⚠️ |
| TINIT (slave) | ≥ 100 µs | `tinit_cyc` = 20 000 |
| TLPX | ≥ 50 ns | Basis of the LP oversampling (ADR-002) |
| TWAKEUP | ≥ 1 ms | Tx-side; the Rx leaves ULPS on Mark-1 then Stop, no timer needed |

## Appendix C. Acronyms

| Acronym | Description |
|---|---|
| ADR | Architecture decision record (chapter 7) |
| AFE | Analog front-end: HS-RX, LP-RX and the switched termination, outside this IP |
| APB | AMBA Advanced Peripheral Bus |
| BFM | Bus functional model (verification stimulus) |
| CIL | Lane Control and Interface Logic of a D-PHY lane module |
| CIL-SCNN | Clock lane module of the slave side (D-PHY [1]) |
| CIL-SFEN | Data lane module of the slave side: forward-only high-speed, escape mode with events only, no reverse escape |
| CRC | Cyclic redundancy check of a CSI-2 packet |
| CSI-2 | MIPI Camera Serial Interface 2 |
| [CSI] | Requirement of the CSI-2 Rx controller, the user of the PPI (Appendix A) |
| CSR | Control and status register |
| D-PHY | MIPI D-PHY physical layer |
| DDR | Double data rate (the HS clock); DDR memory in Figure 1-1 |
| DFT | Design for test |
| ECC | Error-correcting code of a CSI-2 packet header |
| EoT | End of transmission (of an HS burst) |
| FSM | Finite state machine |
| FX1 | The receiving SoC that integrates this IP |
| HAS | High-level architecture specification |
| HDR | High dynamic range |
| HS | High-speed mode of a lane |
| HS-RX, HS-TX | High-speed receiver, transmitter |
| IP | Intellectual property block |
| ISP | Image signal processor |
| LP | Low-power mode of a lane |
| LP-RX, LP-TX, LP-CD | Low-power receiver, transmitter, contention detector |
| LP-xy | Low-power line state, Dp = x and Dn = y (for example LP-11 = Stop) |
| LPDT | Low-power data transmission |
| MIPI | MIPI Alliance, owner of the CSI-2 and D-PHY specifications |
| OPEN | Open point, tracked in chapter 9: Kx with the CSI team, Sx with the Tx side, ADR-nnn a design decision |
| PCB | Printed circuit board |
| PHY | Physical layer |
| PPI | PHY-Protocol Interface between the D-PHY and the CSI-2 Rx controller |
| R1, R2 | Releases of this IP (§1.4) |
| RTL | Register-transfer level |
| SoC | System on chip |
| SoT | Start of transmission (of an HS burst) |
| STA | Static timing analysis |
| TBC | To be confirmed: an assumption or proposal of this draft, not yet agreed (marked with a warning sign in the Markdown source) |
| THS-x, TCLK-x, TLPX, TINIT, TEOT, TWAKEUP | D-PHY timing parameters (Appendix B, D-PHY [1]) |
| UI | Unit interval: one bit time on a lane |
| ULM | Universal Lane Module of D-PHY |
| ULPS | Ultra-low power state |
| VOD | Differential voltage of the HS signal |
