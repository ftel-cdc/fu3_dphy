# ftel_dphy_rx_top - MIPI D-PHY Receiver Macro High-Level Architecture Specification

**DRAFT v0.6**: architecture level. Items that are not yet agreed are marked **OPEN** with the
default assumption used by this draft; they are tracked in chapter 9.

## Revision and History

| Version | Date | Author | Description of Change |
|---|---|---|---|
| v0.1 (draft) | 2026-11-26 | Ho Khanh Linh | First draft: the receiver macro with its high-speed pads, the receiver core, the configuration and status registers behind an SPI subordinate, and the debug output of the PPI on GPIO pins; macro pins, register map, decisions and open items |
| v0.2 (draft) | 2026-11-27 | Ho Khanh Linh | Module names take the FX1 prefix of the SoC physical-design flow (`m_ftel_dphy_rx_top_wrap` and its blocks) and the sign-off define is `FTEL_SIGNOFF`; no technical change |
| v0.3 (draft) | 2026-11-28 | Ho Khanh Linh | Block No. 3 takes the access of its generated register file: every APB access takes three `core_clk` cycles, with `pready` Low in the first access cycle; the SPI subordinate waits for `pready` (§4.5, §4.6). Chapter 6 as the receiver core: lane-map fields by the lane count, counter fields `cnt_x` with their low `PARA_CNT_WIDTH` bits; `PARA_CNT_WIDTH` 1 to 8 (Table 3-1) |
| v0.4 (draft) | 2026-12-07 | Ho Khanh Linh | The status event of the clock lane is the aborted HS request only: an HS request ended by LP-11 and an aborted ULPS entry are not counted (§4.5, Tables 6-1 and 6-4) |
| v0.5 (draft) | 2026-12-09 | Ho Khanh Linh | MIPI-TOP has no 200 MHz clock: the macro takes the PLL clock of about 400 MHz on pin `i_dphy_rx_top_pll_clk` and divides it by two into `core_clk` (§4.1, §4.2, Table 5-1, Appendix B); OPEN T1 becomes the exact PLL frequency |
| v0.6 (draft) | 2026-12-09 | Ho Khanh Linh | Errata from the review of the first RTL of the macro: the codes of a deskew burst on the GPIO pins (§4.7, §5.2); the last High phase of the forwarded clock before it stops, and `gpio_out_en` cleared before a PHY reset (§4.7, §5.2); an SoT sync error or an HS receive timeout also counts as an EoT sync error (§4.5); instance names fixed for physical design (Table A-1, P7); software writes `PPI_CTRL` only while `gpio_out_en` = 0, and Table 4-2 lists the two crossings of the receiver core into Block No. 6 that this rule covers (§4.6, §4.7, Table 4-2). No change of function |

## Conventions

| Mark | Meaning |
|---|---|
| ✅ | Required by the baseline standard [1] (section 1.3) and checked against it |
| ⚠️ | Assumption or proposal of this draft, not yet agreed |
| **OPEN Tx** | Open point; the text states the default this draft assumes; listed in chapter 9 |
| **Px**, **Gx** | Requirement of the physical-design flow (P) or of the system direction (G), Appendix A |
| **Vx** | Verification requirement, chapter 8 |

Signal names are written as `name`, synthesis parameters as `PARA_NAME`, registers in capitals
(`PPI_CTRL`). A per-lane signal has the suffix `_x`, x = 0 to 3. Ports of the macro carry the prefix
`i_dphy_rx_top_`, `o_dphy_rx_top_` or `io_dphy_rx_top_` (Table 5-1); the text drops the prefix.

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
- [Appendix B. Timing Parameters](#appendix-b-timing-parameters)
- [Appendix C. Acronyms](#appendix-c-acronyms)

---

## 1. Overview

`ftel_dphy_rx_top` is the D-PHY receiver macro of MIPI-TOP: one clock lane and four data lanes. It
receives the D-PHY lines on its own ten high-speed pads, recovers the bytes with the receiver core
`ftel_dphy_rx`, and puts the PHY-Protocol Interface (PPI) of the core out on 54 low-speed GPIO pins of
MIPI-TOP for an FPGA, which does the rest of the receive chain **G1**, **G2**. Software reads and writes
the configuration and status of the receiver over a four-wire SPI on the same GPIO pins.

Outside this macro: the GPIO pads, the PLL that delivers `pll_clk` and the chip reset (MIPI-TOP); the
D-PHY transmitter macro (a separate macro of MIPI-TOP, **G4**); the CSI-2 receive chain (on the FPGA).

The macro is placed and routed as one block **P6**: its high-speed pads, the analog front-end (AFE) of
each pad pair and the hand-placed samplers of the receiver core are in the same physical database
(ADR-001).

### 1.1 System context

**Table 1-1: Where the signals of the macro go**

| Signal group | From | To | Pins of the chip |
|---|---|---|---|
| D-PHY lines: clock lane and data lanes 0 to 3, P and N | Transmitter (camera or test transmitter) | High-speed pads of this macro | 10 |
| PPI debug output: 8 data, 3 code and 1 Stop pin per lane, byte clock | This macro | GPIO pads of MIPI-TOP, then the FPGA | 49 |
| SPI: SCK, CS_N, MOSI, MISO | FPGA (SPI controller) | GPIO pads of MIPI-TOP, then this macro | 4 |
| Reset `rst_n` | FPGA or board | GPIO pad of MIPI-TOP, then this macro | 1 |
| `pll_clk`, 400 MHz | PLL of MIPI-TOP (OPEN T1) | This macro, divided by two into `core_clk` | - |

### 1.2 Baselines and release plan

- The D-PHY lines follow D-PHY [1] ✅, through the receiver core `ftel_dphy_rx`.
- The GPIO pins carry the PPI of `ftel_dphy_rx` in the encoded form of section 4.7. They follow the PPI
  of the core one byte clock per pin update, so they show every byte only while the byte clock is at most
  50 MHz, a line rate of at most 400 Mb/s per lane **G2**. Above that rate the pins are switched off
  (`gpio_out_en`) and the receiver is observed through its status registers.
- The SPI is the common mode-0 serial interface; it is not a MIPI standard.

**Table 1-2: Releases**

| Release | Content |
|---|---|
| R1 | This draft: AFE pairs as a mockup (two analog IO pads and an AFE placeholder per lane, OPEN T2), receiver core, configuration and status, SPI, GPIO output |
| R2 | The AFE pad-pair cell of the AFE team in place of the mockup; no change to the ports of the macro other than the power and ground pads of the AFE (OPEN T2) |

### 1.3 References

This document states every rule and value it uses; [1] is the baseline standard of the D-PHY lines.

- [1] MIPI Alliance, Specification for D-PHY, version 1.1.

---

## 2. Block Diagram

The macro holds six blocks. The receiver core is used unchanged; its configuration and status ports
are served by Block No. 3. The high-speed pads enter on the left; the pins towards the GPIO pads of
MIPI-TOP leave on the right and at the bottom (Figure 2-1).

![Figure 2-1: Block diagram of the macro](figures/ftel_dphy_rx_top_top.svg)

**Table 2-1: Blocks of the macro**

| No. | Block | Module | Release | Function |
|---|---|---|---|---|
| 1 | AFE Pair (×5) | `m_ftel_dphy_rx_top_afe_pair` | R1 mockup, R2 AFE cell | Two bond pads of one lane, their ESD, the LP-RX of each line, the HS-RX and the switched termination |
| 2 | Receiver Core | `m_ftel_dphy_rx_wrap` (`ftel_dphy_rx`) | R1 | D-PHY lane control, sampling, deserialization, byte alignment; PPI |
| 3 | Configuration & Status | `m_ftel_dphy_rx_cfg_status` | R1 | APB subordinate: timing fields, lane map and polarity of the receiver core; lane states, sticky error flags and counters |
| 4 | SPI Subordinate | `m_ftel_dphy_rx_top_spi` | R1 | SPI subordinate sampled by `core_clk`, APB manager of Blocks No. 3 and 5 |
| 5 | Top Registers | `m_ftel_dphy_rx_top_regs` | R1 | APB subordinate: PPI enables, PHY reset request, GPIO output enable, PPI status |
| 6 | GPIO Output | `m_ftel_dphy_rx_top_gpio_out` | R1 | Per lane: code of the HS flags, multiplexer of the data pins, Stop pin; output registers and the forwarded byte clock |

The wrapper `m_ftel_dphy_rx_top_wrap` instantiates the six blocks, the clock divider of section 4.1, the
reset synchronizers of section 4.2 and nothing else **P1**.

---

## 3. Parameters

**Table 3-1: Synthesis parameters**

| # | Parameter | Value | Type | Description |
|---|---|---|---|---|
| 1 | `PARA_NUM_LANES` | 4 | Fixed | Data lanes of the macro; the pins of Table 5-1 are sized for 4. Passed to the receiver core |
| 2 | `PARA_SYNC_STAGES` | 2 | Fixed | Flip-flops of every synchronizer of this macro (sections 4.1, 4.6) |
| 3 | `PARA_PHY_RST_CYCLES` | 64 ⚠️ | Configurable | Width of the PHY reset that `PHY_RST` requests, in `core_clk` cycles; at least 40 |
| 4 | `PARA_CNT_WIDTH` | 8 ⚠️ | Configurable | Width of each error counter of Block No. 3, 1 to 8 (a counter field has 8 bits); the counters saturate |
| 5 | `PARA_ID` | 0x4452_0001 ⚠️ | Fixed | Value of register `ID`: "DR" and the version of the register map |

The receiver core keeps its own parameters at their defaults, except `PARA_NUM_LANES`.

---

## 4. Functions

### 4.1 Clock

**Table 4-1: Clocks**

| Clock | Source | Frequency | Used by |
|---|---|---|---|
| `pll_clk` | Pin `i_dphy_rx_top_pll_clk` | 400 MHz, free-running (OPEN T1) | The clock divider only |
| `core_clk` | Clock divider of the macro: `pll_clk` divided by two | 200 MHz, 50 % duty cycle | Receiver core (LP path, lane control, timers); Blocks No. 3, 4, 5; the sampling of the SPI pins |
| DDR clock | Clock-lane HS-RX of Block No. 1 | Line rate / 2, at most 896 MHz | Samplers and deserializer of the receiver core only |
| `rxbyteclkhs` | Receiver core | Line rate / 8, at most 224 MHz; at most 50 MHz while the GPIO output is used | HS outputs of the receiver core; Block No. 6; forwarded to pin `o_dphy_rx_top_rxbyteclkhs` |

**Clock divider** `m_ftel_dphy_rx_top_clk_div` (instance `u_clk_div` of the wrapper): one flip-flop on `pll_clk`
that inverts at every rising edge; its output is `core_clk`. Its reset is `rst_n` through a reset synchronizer
of `PARA_SYNC_STAGES` flip-flops on `pll_clk`: `core_clk` is Low while `rst_n` is Low and starts with its first
rising edge two `pll_clk` periods after the release of that synchronizer. The receiver core is built for a
`core_clk` of 200 MHz: a PLL frequency other than 400 MHz needs a review of the timing fields of chapter 6 ⚠️
(OPEN T1).

SCK is not a clock of the macro: Block No. 4 samples it with `core_clk` (ADR-002). `rxbyteclkhs` runs
only while the clock lane is in HS mode; the receiver supports continuous clock only.

**Table 4-2: Clock-domain crossings of the macro (the receiver core has its own, unchanged)**

| From → to | Signals | Method |
|---|---|---|
| Pins → `core_clk` | `spi_sck`, `spi_cs_n`, `spi_mosi` | `PARA_SYNC_STAGES` flip-flops each, equal for the three, so their relative timing is kept to one `core_clk` cycle |
| `core_clk` / level → `rxbyteclkhs` | LP flags and `stopstate_x` of the PPI; `gpio_out_en` | `PARA_SYNC_STAGES` flip-flops each; levels. The receiver core gates each LP flag and `stopstate_x` with its synchronized `dl_enable_x`, so a flag can glitch on the `core_clk` edge where `dl_enable_x` falls; the rule of section 4.7 holds the pins at 0 then |
| `core_clk` / level → `core_clk` | PPI status of register `PPI_STATUS`, `PPI_ESC_STATUS` | `PARA_SYNC_STAGES` flip-flops each; levels |
| `rxbyteclkhs` or `core_clk` → `core_clk` | Status toggles `sts_*_tgl` of the receiver core | Toggle synchronizer: `PARA_SYNC_STAGES` flip-flops and an edge detector, one event per toggle |
| `core_clk` → receiver core | Timing fields, lane map, lane polarity | Quasi-static: software changes them only while the lanes they affect are disabled |
| `core_clk` → receiver core | `cl_enable`, `dl_enable_x`, `forcerxmode_x` | Levels; synchronized inside the receiver core |
| Receiver core → `rxbyteclkhs` registers of Block No. 6 | HS flags and `rxdatahs_x`: gated inside the receiver core with its `core_clk` copy of `dl_enable_x`, and cleared when `cl_enable` or `dl_enable_x` falls | None: they change apart from `rxbyteclkhs` only after a write of `PPI_CTRL`; the rule of section 4.7 holds the pins at 0 then |

### 4.2 Reset

- Pin `rst_n` resets the whole macro: asynchronous assertion, release synchronized to each clock by a
  reset synchronizer of `PARA_SYNC_STAGES` flip-flops (one for `pll_clk`, which resets the clock divider,
  one for `core_clk`, one for `rxbyteclkhs`).
- While `rxbyteclkhs` is stopped, the reset of Block No. 6 is asserted asynchronously and released on its
  second byte clock edge after `rst_n` rises; the GPIO outputs are Low until then.
- The receiver core takes `phy_core_rst_n` = `rst_n` AND NOT `phy_rst_pulse`. `phy_rst_pulse` is High
  for `PARA_PHY_RST_CYCLES` cycles of `core_clk` after software writes 1 to `PHY_RST.phy_rst` (section
  4.6). The receiver core synchronizes the release itself.
- A PHY reset requested by software keeps the registers of Blocks No. 3 and 5: the configuration
  survives, and so do the sticky flags and the counters ⚠️.

### 4.3 AFE Pair (Block No. 1)

One instance per lane: the clock lane (`PARA_CLOCK_LANE` = 1) and data lanes 0 to 3. Ports: the two bond
pads `pad_p` and `pad_n`, and the AFE signals of Table 5-2.

- **R2, the AFE cell:** the pad-pair cell of the AFE team, two bond pads with their ESD, the LP-RX of
  each line, the HS-RX with its termination, and the level shifters to the core supply (OPEN T2).
- **R1, the mockup (sign-off view, define `FTEL_SIGNOFF`):**
  - two analog IO pads of the SoC IO library carry the lines to two analog nets;
  - an AFE placeholder module `m_ftel_dphy_rx_top_afe_core` takes the two analog nets and drives the AFE
    signals;
  - the placeholder has no logic: it is a black box in synthesis, and PD gives it an area of the size of
    the AFE cell (OPEN T2).
- **Simulation and lint view (no define):** the pads connect straight to the analog nets. A behavioural
  model of `m_ftel_dphy_rx_top_afe_core`, outside the design sources, reads the line levels and drives the
  AFE signals.
- The names of the IO library and of its cells never appear in the design sources: the sign-off view
  takes them from the local environment of the user ⚠️.
- The two analog nets of a lane and the AFE signals of a lane stay inside the macro. The samplers of the
  receiver core are placed by hand next to the AFE pair of their lane, with the clock and data paths
  built from the same cells: the window left for the clock-to-data delay difference is about ±95 ps at
  1792 Mb/s in the slow corner ⚠️ (ADR-001).

### 4.4 Receiver Core (Block No. 2)

`ftel_dphy_rx`, wrapper `m_ftel_dphy_rx_wrap`, used without change. Its ports connect as follows:

- AFE ports to the five AFE pairs (Table 5-2).
- Configuration ports `cfg_*` from Block No. 3; status ports `sts_*` to Block No. 3.
- PPI inputs `cl_enable`, `dl_enable_x`, `forcerxmode_x` from Block No. 5; `phy_core_rst_n` from the
  reset logic of section 4.2.
- PPI outputs: HS outputs and the LP flags to Block No. 6; the LP and clock-lane status to Block No. 5.
- LPDT outputs (`rxlpdtesc_x`, `rxdataesc_x`, `rxvalidesc_x`, `rxclkesc_x`) stay unconnected: the core
  ties them inactive (LPDT not built).

### 4.5 Configuration & Status (Block No. 3)

APB subordinate at base address 0x080 (Table 6-1), clocked by `core_clk`.

- **Configuration:** the fields of Table 6-3 drive the `cfg_*` ports of the receiver core. Reset values are
  those of the core: `hs_settle_cyc` 19, `clk_settle_cyc` 33, `tinit_cyc` 20000, `hs_rx_timeout_cyc` and
  `esc_timeout_cyc` 262144, `eot_skip_bytes` 14, identity lane map, polarity 0.
  - Software programs the values of the line rate before it enables the lanes, and changes them only while
    the lanes they affect are disabled.
- **Lane states:** `sts_cl_state` and `sts_dl_state_x` are `core_clk` signals of the core; register `STS_STATE`
  reads them directly (Table 6-4).
- **Events:** each status toggle of the core passes a toggle synchronizer (Table 4-2). Each event:
  - sets its sticky flag in `STS_STICKY`;
  - adds one to its counter, which saturates at 2^`PARA_CNT_WIDTH` - 1.

  The seven event types are:
  - six per lane: SoT error (`sts_errsoths_tgl`), SoT sync error (`sts_errsotsynchs_tgl`), EoT sync
    error (`sts_erreotsync_tgl`), HS receive timeout (`sts_hs_rx_timeout_tgl`), escape error
    (`sts_erresc_tgl`) and escape timeout (`sts_esc_timeout_tgl`);
  - one for the clock lane: aborted HS request of the clock lane, LP-10 after the LP-01 of an HS request
    (`sts_cl_abort_tgl`); an HS request ended by LP-11 and an aborted ULPS entry are not counted.
  - A burst that the receiver core ends with an SoT sync error or with an HS receive timeout also gives
    an EoT sync error of that lane, so both events of that burst are counted.
- **Clear:** writing 1 to a bit of `STS_STICKY` clears that flag and its counter. An event in the same
  cycle as the clear wins: the flag stays set and the counter becomes 1 ⚠️.
- **Clear of the toggles:** the core clears its status toggles on a PHY reset, and those of the SoT, SoT
  sync and EoT sync errors of a lane while the lane is disabled. Block No. 3 takes `phy_core_rst`
  (`phy_core_rst_n` inverted), `cl_enable` and `dl_enable_x` from Block No. 5 and holds the matching
  toggle synchronizers in reset at the same time, so these clears are not counted; flags and counters
  keep their values.
- Every access takes three `core_clk` cycles: the setup cycle, then two access cycles, with `pready` Low in
  the first and High in the second; `pslverr` = 0. A read of
  an address that holds no register returns 0; a write to it is ignored ⚠️.

### 4.6 SPI Subordinate (Block No. 4) and Top Registers (Block No. 5)

**SPI subordinate** (frame format in section 5.4):
- Samples `spi_sck`, `spi_cs_n` and `spi_mosi` with `core_clk` after `PARA_SYNC_STAGES` flip-flops, and
  detects the edges of the synchronized `spi_sck`.
- A frame starts at the falling edge of the synchronized `spi_cs_n`, which clears the bit counter.
- On each detected rising edge of `spi_sck`, it shifts in `spi_mosi`, then shifts out the next bit to
  `spi_miso`.
- After the command byte of a read, it issues the APB read and ends it when `pready` is High. The data goes
  out on `spi_miso` after the eight turnaround bits.
- After the 32nd data bit of a write, it issues the APB write and ends it when `pready` is High.
- A frame that ends before its last bit, when `spi_cs_n` rises early, issues no write. Bits after the
  last bit of a frame are ignored and `spi_miso` stays Low.
- `spi_miso_oe` is High while the synchronized `spi_cs_n` is Low: MIPI-TOP drives the MISO pad only
  then.
- APB: one manager, two subordinates. The address decoder selects Block No. 5 for byte addresses 0x000
  to 0x07C and Block No. 3 for 0x080 to 0x0FC. Above 0x0FC, reads return 0 and writes are ignored ⚠️.

**Top registers** (Table 6-2), clocked by `core_clk`:
- `PPI_CTRL` drives `cl_enable`, `dl_enable_x` and `forcerxmode_x`. All are Low at reset, so the receiver
  stays disabled until software enables it ⚠️. Software writes it only while `gpio_out_en` = 0 (section 4.7).
- `PHY_RST`: a write of 1 to `phy_rst` starts `phy_rst_pulse` for `PARA_PHY_RST_CYCLES` cycles. The bit
  reads 1 until the pulse ends; a write during the pulse restarts the count.
- `GPIO_CTRL.gpio_out_en`, High at reset ⚠️, enables the GPIO output (section 4.7).
- `PPI_STATUS` and `PPI_ESC_STATUS` read the synchronized PPI status (Table 4-2).

### 4.7 GPIO Output (Block No. 6)

One slice per data lane x, clocked by `rxbyteclkhs`, and the forwarded byte clock.

- **Code of the HS flags.** Each byte clock, the six HS flags of the lane give a 3-bit code (Table 4-3).
  Bit 2 of the code is `rxvalidhs_x`. Any combination missing from the table gives code 111.
- **Data pins.** With code 1xx except 111 (a valid byte), the 8 data pins carry `rxdatahs_x[7:0]`. With
  any other code, they carry the 8 LP flags of the lane (Table 4-4), synchronized into `rxbyteclkhs`
  (ADR-003).
- **Stop pin.** Carries `stopstate_x`, synchronized into `rxbyteclkhs`.
- **Output registers.** Data, code and Stop of all lanes are registered together. Each pin changes only
  just after a rising edge of `rxbyteclkhs`.
  - Latency from the PPI: 2 byte clocks for the bytes and the code;
    `PARA_SYNC_STAGES` + 2 for the LP flags and Stop ⚠️.
- **Forwarded clock.** `rxbyteclkhs` goes to pin `o_dphy_rx_top_rxbyteclkhs` through the clock-gating cell of
  the receiver core, not inverted. The FPGA samples the pins on the falling edge of that pin ⚠️.
  - When `rxbyteclkhs` stops (the clock lane leaves HS, or a PHY reset), its last High phase can be
    shorter than half a period: the receiver core stops its byte-clock divider at any phase. The sample
    at that last falling edge is not valid. Before it writes `PHY_RST` or `PPI_CTRL`, software clears
    `gpio_out_en`, so the GPIO output stops without a glitch first, and it sets `gpio_out_en` again in a
    later SPI frame. A write of `PPI_CTRL` while `gpio_out_en` = 1 can give one wrong sample on the pins
    of a lane whose enable falls (Table 4-2).
- **`gpio_out_en` = 0**, synchronized into `rxbyteclkhs`, does three things:
  - holds every output register at 0;
  - stops the forwarded clock Low, without a glitch, through the clock-gating cell;
  - keeps the pins of the GPIO output still at rates above 400 Mb/s.
- While `rxbyteclkhs` is stopped, the clock lane in LP, the pins keep their last value. Software reads
  the LP status through `PPI_STATUS` and `PPI_ESC_STATUS`.

**Table 4-3: Code of the HS flags of one lane**

| Code | HS flags High (the others Low) | Data pins carry |
|---|---|---|
| 000 | none | LP flags |
| 001 | `rxactivehs_x` | LP flags |
| 010 | `rxskewcalhs_x` | LP flags |
| 011 | `rxactivehs_x`, `errsotsynchs_x` | LP flags |
| 100 | `rxactivehs_x`, `rxvalidhs_x` | byte |
| 101 | `rxactivehs_x`, `rxvalidhs_x`, `rxsynchs_x` | byte |
| 110 | `rxactivehs_x`, `rxvalidhs_x`, `rxsynchs_x`, `errsoths_x` | byte |
| 111 | any other combination | LP flags |

**Deskew burst.** The receiver core raises `rxskewcalhs_x` inside the burst and lowers it after
`rxactivehs_x` falls. A deskew burst therefore shows code 001 until the detection, then 111
(`rxactivehs_x` and `rxskewcalhs_x` High together, LP flags on the data pins), then 010 until
`rxskewcalhs_x` falls. It carries no byte.

**Table 4-4: LP flags on the data pins of lane x (8 of the 9 LP flags; `stopstate_x` has its own pin)**

| Data pin | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---|---|---|---|---|---|---|---|---|
| LP flag | `errcontrol_x` | `erresc_x` | `rxtriggeresc_x[3]` | `rxtriggeresc_x[2]` | `rxtriggeresc_x[1]` | `rxtriggeresc_x[0]` | `rxulpsesc_x` | `ulpsactivenot_x` |

---

## 5. Interfaces

### 5.1 Pins of the macro

**Table 5-1: Pins of `m_ftel_dphy_rx_top_wrap`**

| Port | Dir | Width | Domain | Connects to |
|---|---|---|---|---|
| `io_dphy_rx_top_pad_cl_p`, `io_dphy_rx_top_pad_cl_n` | Inout | 1 each | analog | Bond pads of the clock lane, inside the macro |
| `io_dphy_rx_top_pad_dp`, `io_dphy_rx_top_pad_dn` | Inout | 4 each | analog | Bond pads of data lanes 0 to 3, inside the macro |
| `i_dphy_rx_top_pll_clk` | In | 1 | clock | PLL of MIPI-TOP, 400 MHz, divided by two inside the macro (OPEN T1) |
| `i_dphy_rx_top_rst_n` | In | 1 | async | GPIO pad: reset, active Low |
| `o_dphy_rx_top_rxbyteclkhs` | Out | 1 | clock | GPIO pad: forwarded byte clock |
| `o_dphy_rx_top_lane_data` | Out | 4 × 8 | `rxbyteclkhs` | GPIO pads: data pins of each lane |
| `o_dphy_rx_top_lane_code` | Out | 4 × 3 | `rxbyteclkhs` | GPIO pads: code pins of each lane |
| `o_dphy_rx_top_lane_stop` | Out | 4 | `rxbyteclkhs` | GPIO pads: Stop pin of each lane |
| `i_dphy_rx_top_spi_sck`, `i_dphy_rx_top_spi_cs_n`, `i_dphy_rx_top_spi_mosi` | In | 1 each | async | GPIO pads: SPI from the FPGA |
| `o_dphy_rx_top_spi_miso` | Out | 1 | `core_clk` | GPIO pad: SPI to the FPGA |
| `o_dphy_rx_top_spi_miso_oe` | Out | 1 | `core_clk` | Output enable of the MISO GPIO pad (not a chip pin) |

- 10 high-speed pins of the chip are pads of this macro.
- 54 chip pins go through GPIO pads of MIPI-TOP: 48 lane pins, the byte clock, the reset and 4 SPI
  pins **G3**.
- The power and ground pads of the AFE pairs are not counted (OPEN T2).

### 5.2 GPIO output

- Every pin of `lane_data`, `lane_code` and `lane_stop` changes within the clock-to-output delay of
  the output registers after a rising edge of `rxbyteclkhs`.
- The forwarded clock leaves the macro through the clock-gating cell from the same clock.
- The receiver of the FPGA samples on the falling edge of `o_dphy_rx_top_rxbyteclkhs`. At a byte clock of
  50 MHz this leaves 10 ns on each side, less the skew between the pins (Appendix B) ⚠️.
- The FPGA rebuilds the PPI of each lane from the code (Table 4-3):
  - a cycle with code 100, 101 or 110 carries one byte on the data pins;
  - 101 and 110 mark the first byte of a burst (`rxsynchs_x`), and 110 also an SoT error;
  - a burst lasts while the code holds `rxactivehs_x`: codes 001, 011, 100, 101 and 110. Code 001 inside a
    burst is a gap of `rxvalidhs_x`, and code 011 a burst without sync (`errsotsynchs_x`);
  - a deskew burst shows 001, then a run of 111, then 010 (section 4.7). The FPGA reads 111 inside a burst
    as the deskew part of it, and 010 after the burst as its end; neither carries a byte;
  - the sample at the last falling edge before the forwarded clock stops is not valid (section 4.7).
- Figure 5-1 shows the pins of lane x during a short burst with one gap of `rxvalidhs_x`. The code and
  the data pins follow the PPI 2 byte clocks later; the Stop pin follows `stopstate_x`
  `PARA_SYNC_STAGES` + 2 byte clocks later (section 4.7).

![Figure 5-1: GPIO pins of lane x during an HS burst](figures/ftel_dphy_rx_top_wave_gpio_burst.svg)

### 5.3 AFE pair interface (inside the macro)

**Table 5-2: Signals between an AFE pair and the receiver core**

| Signal | Dir (AFE pair) | Width | Domain | Description |
|---|---|---|---|---|
| `afe_lp_dp_x`, `afe_lp_dn_x` | Out | 1 each | async | LP-RX outputs of data lane x |
| `afe_cl_lp_dp`, `afe_cl_lp_dn` | Out | 1 each | async | LP-RX outputs of the clock lane |
| `afe_cl_hs_clk` | Out | 1 | clock | HS-RX output of the clock lane: the DDR clock at CMOS levels; Low while disabled |
| `afe_hs_bit_x` | Out | 1 | `afe_cl_hs_clk`, both edges | HS-RX output of data lane x: the received bits, not sampled |
| `afe_hs_en_x`, `afe_cl_hs_en` | In | 1 each | `core_clk` | HS-RX enable |
| `afe_term_en_x`, `afe_cl_term_en` | In | 1 each | `core_clk` | HS termination enable |
| `afe_dly_tap_x` | In | 1 | `rxbyteclkhs` | Delay-line setting; unused, the AFE has no delay line |

The receiver core sets the timing of these signals; this macro adds no logic between them.

### 5.4 SPI

**Table 5-3: SPI frames (mode 0: SCK idle Low, MOSI sampled and MISO changed by the subordinate after the rising edge; MSB first)**

| Frame | Bits on MOSI | Bits on MISO | Length |
|---|---|---|---|
| Write | `0`, word address A[6:0], data D[31:0] | Low | 40 SCK cycles |
| Read | `1`, word address A[6:0], 8 turnaround bits (ignored), 32 bits (ignored) | Low for 16 bits, then data D[31:0] | 48 SCK cycles |

- The byte address of word A is 4 × A: words 0 to 31 are Block No. 5, words 32 to 63 are Block No. 3.
- `spi_cs_n` is Low for exactly one frame. A second frame needs `spi_cs_n` High in between.
- Timing limits are in Table B-1. The FPGA as SPI controller keeps SCK at or below 25 MHz ⚠️ (OPEN T5).
- Figure 5-2 shows a write frame and a read frame. In a read, the APB read starts at the SCK rising edge
  that samples A0 and ends within the turnaround bits; `spi_miso` carries D31 from the bit after the
  turnaround. `spi_miso_oe` follows `spi_cs_n` after the synchronizer of section 4.6.

![Figure 5-2: SPI write frame and read frame](figures/ftel_dphy_rx_top_wave_spi_frames.svg)

---

## 6. Registers

All registers are 32 bits wide, little endian, on byte addresses that are multiples of 4. Access: RO
read only, RW read and write, RW1C read and write 1 to clear, RWSC read and write, self-clearing. A bit
not listed reads 0 and ignores writes.

**Table 6-1: Register map**

| Address | Name | Access | Reset | Block | Description |
|---|---|---|---|---|---|
| 0x000 | `ID` | RO | `PARA_ID` | 5 | Identification and version of the register map |
| 0x004 | `PPI_CTRL` | RW | 0x0000_0000 | 5 | PPI enables of the receiver core |
| 0x008 | `PHY_RST` | RWSC | 0x0000_0000 | 5 | PHY reset request |
| 0x00C | `GPIO_CTRL` | RW | 0x0000_0001 | 5 | GPIO output enable |
| 0x010 | `PPI_STATUS` | RO | - | 5 | Lane and clock-lane status of the PPI |
| 0x014 | `PPI_ESC_STATUS` | RO | - | 5 | Escape status and LP errors of the PPI |
| 0x080 | `CFG_HS_SETTLE` | RW | 0x0000_0013 | 3 | `hs_settle_cyc` |
| 0x084 | `CFG_CLK_SETTLE` | RW | 0x0000_0021 | 3 | `clk_settle_cyc` |
| 0x088 | `CFG_TINIT` | RW | 0x0000_4E20 | 3 | `tinit_cyc` |
| 0x08C | `CFG_HS_RX_TIMEOUT` | RW | 0x0004_0000 | 3 | `hs_rx_timeout_cyc` |
| 0x090 | `CFG_ESC_TIMEOUT` | RW | 0x0004_0000 | 3 | `esc_timeout_cyc` |
| 0x094 | `CFG_EOT_SKIP` | RW | 0x0000_000E | 3 | `eot_skip_bytes` |
| 0x098 | `CFG_LANE` | RW | 0x0000_00E4 | 3 | Lane map and lane polarity |
| 0x09C | `STS_STATE` | RO | - | 3 | State of the clock-lane and data-lane FSMs |
| 0x0A0 | `STS_STICKY` | RW1C | 0x0000_0000 | 3 | Sticky event flags |
| 0x0A4 | `CNT_ERRSOTHS` | RO | 0x0000_0000 | 3 | SoT error counters, one byte per lane |
| 0x0A8 | `CNT_ERRSOTSYNCHS` | RO | 0x0000_0000 | 3 | SoT sync error counters |
| 0x0AC | `CNT_ERREOTSYNC` | RO | 0x0000_0000 | 3 | EoT sync error counters |
| 0x0B0 | `CNT_HS_RX_TIMEOUT` | RO | 0x0000_0000 | 3 | HS receive timeout counters |
| 0x0B4 | `CNT_ERRESC` | RO | 0x0000_0000 | 3 | Escape error counters |
| 0x0B8 | `CNT_ESC_TIMEOUT` | RO | 0x0000_0000 | 3 | Escape timeout counters |
| 0x0BC | `CNT_CL_ABORT` | RO | 0x0000_0000 | 3 | Counter of the aborted HS requests of the clock lane |

**Table 6-2: Fields of the top registers**

| Register | Bits | Field | Description |
|---|---|---|---|
| `ID` | 31:0 | `id` | `PARA_ID` |
| `PPI_CTRL` | 0 | `cl_enable` | Enable of the clock lane |
| `PPI_CTRL` | 7:4 | `dl_enable` | Bit x: `dl_enable_x` |
| `PPI_CTRL` | 11:8 | `forcerxmode` | Bit x: `forcerxmode_x` |
| `PHY_RST` | 0 | `phy_rst` | Write 1: PHY reset of `PARA_PHY_RST_CYCLES` cycles; reads 1 until it ends |
| `GPIO_CTRL` | 0 | `gpio_out_en` | 1: GPIO output on; 0: lane pins Low, forwarded clock stopped |
| `PPI_STATUS` | 0 | `init_done` | |
| `PPI_STATUS` | 1 | `cl_stopstate` | |
| `PPI_STATUS` | 2 | `cl_ulpsactivenot` | |
| `PPI_STATUS` | 3 | `cl_rxclkactivehs` | |
| `PPI_STATUS` | 4 | `cl_ulpsclknot` | |
| `PPI_STATUS` | 11:8 | `stopstate` | Bit x: `stopstate_x` |
| `PPI_STATUS` | 15:12 | `ulpsactivenot` | Bit x: `ulpsactivenot_x` |
| `PPI_STATUS` | 19:16 | `rxulpsesc` | Bit x: `rxulpsesc_x` |
| `PPI_ESC_STATUS` | 15:0 | `rxtriggeresc` | Bits 4x+3 to 4x: `rxtriggeresc_x[3:0]` |
| `PPI_ESC_STATUS` | 19:16 | `erresc` | Bit x: `erresc_x` |
| `PPI_ESC_STATUS` | 23:20 | `errcontrol` | Bit x: `errcontrol_x` |
| `PPI_ESC_STATUS` | 27:24 | `errsyncesc` | Bit x: `errsyncesc_x` |

**Table 6-3: Fields of the configuration registers**

| Register | Bits | Field | Unit | Description |
|---|---|---|---|---|
| `CFG_HS_SETTLE` | 7:0 | `hs_settle_cyc` | `core_clk` cycles | Length of the HS settle wait of a data lane before the sync search |
| `CFG_CLK_SETTLE` | 7:0 | `clk_settle_cyc` | `core_clk` cycles | Length of the settle wait of the clock lane |
| `CFG_TINIT` | 15:0 | `tinit_cyc` | `core_clk` cycles | LP-11 time that ends initialization; 20000 is 100 µs, the minimum TINIT of D-PHY [1] ✅ |
| `CFG_HS_RX_TIMEOUT` | 19:0 | `hs_rx_timeout_cyc` | `core_clk` cycles | HS receive timeout |
| `CFG_ESC_TIMEOUT` | 19:0 | `esc_timeout_cyc` | `core_clk` cycles | Escape mode timeout |
| `CFG_EOT_SKIP` | 5:0 | `eot_skip_bytes` | bytes | Newest delay-line entries discarded before the EoT search |
| `CFG_LANE` | 7:0 | `lane_map` | - | Bits 2x+1 to 2x: physical lane of logical lane x. Each field keeps its low log2(`PARA_NUM_LANES`) bits (2 at 4 lanes, 1 at 2 lanes, none at 1 lane); the other bits read 0. Reset: each logical lane on the physical lane of the same number (0xE4 at 4 lanes, 0x04 at 2, 0x00 at 1) |
| `CFG_LANE` | 11:8 | `lane_pol` | - | Bit x: P/N polarity of physical lane x inverted |

The values for a line rate come with the receiver core; the bring-up sequence is in section 8.

**Table 6-4: Fields of the status registers**

| Register | Bits | Field | Description |
|---|---|---|---|
| `STS_STATE` | 3:0 | `cl_state` | State of the clock-lane FSM (Table 6-5) |
| `STS_STATE` | 5x+12 to 5x+8 | `dl_state_x` | State of the FSM of data lane x (Table 6-5) |
| `STS_STICKY` | 3:0 | `errsoths` | Bit x: SoT error seen on lane x |
| `STS_STICKY` | 7:4 | `errsotsynchs` | Bit x: SoT sync error |
| `STS_STICKY` | 11:8 | `erreotsync` | Bit x: EoT sync error |
| `STS_STICKY` | 15:12 | `hs_rx_timeout` | Bit x: HS receive timeout |
| `STS_STICKY` | 19:16 | `erresc` | Bit x: escape error |
| `STS_STICKY` | 23:20 | `esc_timeout` | Bit x: escape timeout |
| `STS_STICKY` | 24 | `cl_abort` | Aborted HS request of the clock lane |
| `CNT_*` (per lane) | 8x+7 to 8x | `cnt_x` | Events of lane x since the last clear: the low `PARA_CNT_WIDTH` bits count and saturate, the other bits read 0 |
| `CNT_CL_ABORT` | 7:0 | `cnt` | Aborted HS requests of the clock lane since the last clear, as above |

**Table 6-5: Codes of the lane FSM states**

| Code | Clock lane | Data lane |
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

### ADR-001: Physical partition of the high-speed pads (decided: A)

Context: PD places and routes the receiver and the transmitter as two macros of MIPI-TOP and then places
the remaining IO at the top **P6**. The receiver core samples the unsampled HS bits of the AFE with
flip-flops on both edges of the DDR clock. D-PHY [1] ✅ gives a setup and hold window of 0.4 UI above 1 Gb/s.
The trial synthesis of the receiver core in the slow corner of the target library shows the budget left
for the clock-to-data delay difference of the AFE and of the core together: about ±115 ps at 1500 Mb/s and
±95 ps at 1792 Mb/s. The core reaches this only with hand-placed samplers whose clock and data paths are
built from the same cells next to the AFE.

Options:
- A: the AFE pad pairs inside the receiver macro, the GPIO and clock pads at MIPI-TOP;
- B: every pad at MIPI-TOP, the macro digital only;
- C: every pad of the receiver, GPIO included, inside the macro.

**Table 7-1: ADR-001 options (scores 1 to 5)**

| Criterion | Weight | A | B | C |
|---|---|---|---|---|
| HS capture path (AFE to samplers) in one physical database | 5 | 5 | 1 | 5 |
| Macro boundary at a synchronous interface that STA can budget (PPI side, at most 224 MHz) | 4 | 5 | 1 | 5 |
| AFE supplies and ESD kept with the AFE | 3 | 5 | 2 | 5 |
| Fit with the MIPI-TOP flow (macros use their IO, the top places the other IO) | 3 | 5 | 2 | 2 |
| Freedom of placement of the macro | 1 | 2 | 5 | 1 |
| Weighted score | | 77 | 26 | 67 |

Notes on the scores:
- B cuts across the HS capture path: five nets of up to 896 MHz cross from the pads at the top into the
  macro. Their skew would have to stay inside the window above across two databases, and the constraints
  of the core assume a skew of 0.
- C gains nothing for the GPIO pins, whose 50 MHz budget crosses a macro boundary easily. It lengthens
  the edge of the macro by 54 pads.

Decision: **A**, by the owner of the receiver, 2026-11-26. The macro sits at the edge of the die (OPEN
T3).

### ADR-002: Transport of the configuration (decided: A)

Context: no CSI-2 controller is on the chip **G1**, so the configuration and status of the receiver need
their own path to the FPGA, over the GPIO pins **G2**.

Options:
- A: SPI subordinate sampled by `core_clk`, with the registers on `core_clk`;
- B: SPI shift register clocked by SCK, with a crossing to `core_clk`;
- C: no run-time access, fields fixed at their reset values.

**Table 7-2: ADR-002 options (scores 1 to 5)**

| Criterion | Weight | A | B | C |
|---|---|---|---|---|
| Run-time programming of the rate-dependent fields and reading of the status | 5 | 5 | 5 | 1 |
| One clock domain for all registers (crossings, STA, scan) | 4 | 5 | 2 | 5 |
| Highest SCK | 2 | 3 | 5 | 5 |
| Area | 1 | 4 | 4 | 5 |
| Weighted score | | 55 | 47 | 40 |

A limits SCK to `core_clk` / 8 = 25 MHz: each half period must hold the synchronizer and the edge
detector. A debug access of 48 bits then takes about 2 µs.

Decision: **A** ⚠️.

### ADR-003: Data pins outside a valid byte (decided: A)

Context: the data pins carry a byte only with codes 100, 101 and 110. With the other codes they could
carry the LP flags, keep the last byte, or be Low.

Options:
- A: LP flags with every code that is not a byte code;
- B: LP flags with code 000 only, the last byte held otherwise;
- C: Low.

**Table 7-3: ADR-003 options (scores 1 to 5)**

| Criterion | Weight | A | B | C |
|---|---|---|---|---|
| LP flags visible on the pins | 3 | 5 | 3 | 1 |
| Pins defined by the code alone (simple decoder in the FPGA) | 3 | 5 | 4 | 5 |
| Logic | 1 | 4 | 3 | 5 |
| Weighted score | | 34 | 24 | 23 |

Decision: **A** ⚠️.

---

## 8. Verification Requirement

**Table 8-1: Verification requirements**

| Id | Requirement | Method |
|---|---|---|
| V1 | Every register of Table 6-1 reads its reset value. RW fields keep what is written. RW1C clears only the bits written with 1. Addresses without a register read 0 | Unit simulation over SPI and APB |
| V2 | SPI write and read frames at 25 MHz with the shortest SCK High and Low. Back-to-back frames. A frame cut by `spi_cs_n` makes no write. `spi_miso_oe` follows `spi_cs_n` | Unit simulation |
| V3 | All 64 combinations of the six HS flags give the code of Table 4-3. The data pins carry what Table 4-3 and Table 4-4 say | Unit simulation, exhaustive |
| V4 | From the pads to the pins: a D-PHY line generator and the AFE model drive the macro. A decoder of the pins rebuilds bytes and flags, equal to the payload sent, at 80, 200 and 400 Mb/s with 1, 2 and 4 lanes, after configuration over SPI | Simulation of the macro |
| V5 | An injected SoT sync error sets `STS_STICKY.errsotsynchs` and its counter, read over SPI. A clear resets both | Simulation of the macro |
| V6 | `PHY_RST` resets the receiver core for `PARA_PHY_RST_CYCLES` cycles. The configuration registers keep their values | Simulation of the macro |
| V7 | With `gpio_out_en` = 0 the lane pins are Low and the forwarded clock is Low without a glitch | Simulation of the macro |
| V8 | The receiver core is unchanged: its regressions give the same outputs as before this macro | Rerun and compare |
| V9 | The sign-off view synthesizes in the PD flow: 10 analog pads, 5 AFE placeholders, no other unmapped cell; the equivalence check passes | PD synthesis and equivalence flow |

Bring-up sequence that V4 follows:
1. Release `rst_n`.
2. Write the configuration of the line rate.
3. Write `PPI_CTRL` to enable the clock lane and the data lanes.
4. Wait for `PPI_STATUS.init_done`.
5. Start the transmitter.

---

## 9. Open Items

**Table 9-1: Open items**

| Id | Item | Default of this draft | Owner | Needed by |
|---|---|---|---|---|
| T1 | Exact frequency and tolerance of the PLL clock: MIPI-TOP has no 200 MHz clock; the PLL gives about 400 MHz (MIPI-TOP lead, 2026-12-09) | 400 MHz on pin `i_dphy_rx_top_pll_clk`, divided by two inside the macro | MIPI-TOP integration (PLL) | Floorplan of MIPI-TOP |
| T2 | AFE pad-pair cell: name, pins, abstract, size, power and ground pads | Mockup of section 4.3 | AFE team | R2 |
| T3 | Position of the macro on the die edge and order of the high-speed pads | Set by PD with the AFE team | Physical design | Floorplan of MIPI-TOP |
| T4 | Design for test of the macro, including the hand-placed samplers | No scan chain in this draft | Physical design | Before sign-off |
| T5 | SPI timing of the FPGA controller | SCK at most 25 MHz, Table B-1 | FPGA team | First FPGA test |

---

## Appendix A. Requirement Traceability

**Table A-1: Requirements of the physical-design flow and of the system direction**

| Id | Requirement | Met by |
|---|---|---|
| P1 | The macro wrapper is named `m_ftel_<ip>_wrap`, here `m_ftel_dphy_rx_top_wrap` | Chapter 2 |
| P2 | The sources of the macro are listed in its filelist for synthesis and equivalence checking, under a folder variable of the IP | Release package ⚠️ |
| P3 | The timing constraints of the macro are one constraint file of the IP | Release package ⚠️ |
| P4 | Synthesis and equivalence checking define `FTEL_SIGNOFF`; the sign-off view instantiates library cells | Section 4.3; the clock cells of the receiver core |
| P5 | Cells that synthesis must not touch are named `u_dont_touch_*` | Receiver core; samplers (OPEN T4) |
| P6 | Each D-PHY macro is placed and routed with its own IO; MIPI-TOP places the other IO | ADR-001 |
| P7 | Instance names that the constraint file and the placement use are fixed: `u_clk_div`; `u_afe_pair_cl`, `u_afe_pair_d0` to `u_afe_pair_d3`, each with `u_dont_touch_pad_p`, `u_dont_touch_pad_n` and `u_dont_touch_afe_core`; `u_rx_core_0`; `u_gpio_out_0/u_dont_touch_fwd_cg_0`. They do not take the index suffix of the other instances | Sections 4.1, 4.3, 4.7 |
| G1 | No CSI-2 controller on the chip: the PPI goes out for an FPGA | Sections 1, 4.7 |
| G2 | The PPI pins are plain GPIO of about 50 MHz, for debug; the FPGA does the rest | Sections 1.2, 4.7 |
| G3 | Four data lanes on 54 GPIO pins | Table 5-1 |
| G4 | The transmitter is a separate macro with its own pins | Section 1 |

---

## Appendix B. Timing Parameters

**Table B-1: Timing at the pins of the macro**

| Parameter | Min | Max | Unit | Condition |
|---|---|---|---|---|
| `pll_clk` period | 2.5 | 2.5 | ns | 400 MHz (OPEN T1) |
| `core_clk` period | 5.0 | 5.0 | ns | `pll_clk` / 2 |
| `rxbyteclkhs` period while the GPIO output is used | 20 | - | ns | Line rate at most 400 Mb/s |
| Skew at the macro pins between `o_dphy_rx_top_rxbyteclkhs` and each pin of `lane_data`, `lane_code`, `lane_stop` | - | 1.0 | ns | Budget of the macro ⚠️; the GPIO pads, the board and the FPGA share the rest of the 10 ns half period |
| SCK period | 40 | - | ns | 25 MHz ⚠️ |
| SCK High, SCK Low | 15 | - | ns | 3 `core_clk` cycles ⚠️ |
| MOSI setup and hold around the SCK rising edge | 10 | - | ns | ⚠️ |
| MISO valid after the SCK rising edge | - | 25 | ns | 4 `core_clk` cycles plus the pad ⚠️ |
| `spi_cs_n` Low to the first SCK rising edge | 20 | - | ns | ⚠️ |
| Last SCK falling edge to `spi_cs_n` High | 20 | - | ns | ⚠️ |
| `spi_cs_n` High between frames | 40 | - | ns | ⚠️ |
| `rst_n` Low | 2 | - | `core_clk` cycles | Plus the reset of the receiver core |
| PHY reset by `PHY_RST` | 64 | 64 | `core_clk` cycles | `PARA_PHY_RST_CYCLES` |

---

## Appendix C. Acronyms

| Acronym | Description |
|---|---|
| ADR | Architecture decision record (chapter 7) |
| AFE | Analog front-end: HS-RX, LP-RX and the switched termination of a lane |
| APB | AMBA Advanced Peripheral Bus |
| CS_N | Chip select of the SPI, active Low |
| CSI-2 | MIPI Camera Serial Interface 2 |
| D-PHY | MIPI D-PHY physical layer |
| DDR | Double data rate |
| EoT | End of transmission (of an HS burst) |
| ESD | Electrostatic discharge protection |
| FPGA | Field-programmable gate array |
| FSM | Finite state machine |
| GPIO | General-purpose input and output pad |
| HAS | High-level architecture specification |
| HS | High-speed mode of a lane |
| HS-RX | High-speed receiver |
| IO | Input and output pad |
| LP | Low-power mode of a lane |
| LP-RX | Low-power receiver |
| LPDT | Low-power data transmission |
| MIPI | MIPI Alliance, owner of the D-PHY specification |
| MIPI-TOP | The block of the chip that holds the D-PHY transmitter and receiver macros, their IO and the top logic |
| MISO, MOSI | SPI data from the subordinate, to the subordinate |
| OPEN | Open point, tracked in chapter 9 |
| PD | Physical design |
| PPI | PHY-Protocol Interface of the receiver core |
| R1, R2 | Releases of this macro (section 1.2) |
| SCK | Clock of the SPI |
| SoT | Start of transmission (of an HS burst) |
| SPI | Serial peripheral interface |
| STA | Static timing analysis |
| TBC | To be confirmed: an assumption or proposal of this draft, not yet agreed (marked with a warning sign in the Markdown source) |
| UI | Unit interval: one bit time on a lane |
| ULPS | Ultra-low power state |
