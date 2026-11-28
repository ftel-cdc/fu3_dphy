# ftel_dphy_rx toy - HAS of the toy unit of the flow kit

**DRAFT v0.1** - used only by verification/flow/selftest/toy_e2e.py to test the flow kit; not a block of the IP.

## Conventions

The mark ⚠️ is a proposal of the draft. The mark ✅ is a rule checked against its source.

## 1. Overview

### 1.1 References

- [1] IEEE Standard for SystemVerilog, IEEE 1800-2017.

## 2. Block Diagram

**Table 2-1: Blocks of the toy**

| No. | Block | Module |
|---|---|---|
| 1 | Toy counter | `m_ftel_dphy_rx_toy` |

## 4. Functions

### 4.1 Toy counter (Block No. 1)

The block counts the cycles in which its enable is High (Table 5-1).

- `en` may come from another clock domain: it passes a synchronizer of two flip-flops of `clk`, so the counter
  sees it two cycles later (Q2).
- `count` is 8 bits wide. It is 0 after the reset (Q1) and wraps from 255 to 0 (Q2).
- `clr` clears `count` at the next rising edge of `clk`, before any count, without a synchronizer (Q3).
- `wrap` is High for one cycle after a count from 255 to 0, never after a clear (Q4).
- Every output is a flip-flop of `clk`; the reset `rst_n` is asynchronous and active Low (Q5).

## 5. Interfaces

### 5.1 Pins

**Table 5-1: Pins of the toy counter**

| Signal | Dir | Width | Description |
|---|---|---|---|
| `clk` | In | 1 | Clock |
| `rst_n` | In | 1 | Reset, active Low, asynchronous assertion |
| `en` | In | 1 | Count enable |
| `clr` | In | 1 | Clear |
| `count` | Out | 8 | Count |
| `wrap` | Out | 1 | Wrap pulse |

## 9. Open Items

**Table 9-1: Open items of the toy**

| ID | Item | Default |
|---|---|---|
| T1 | Width of `count` | 8 bits |

## Appendix A. Requirements

**Table A-1: Requirements of the toy counter**

| ID | Requirement |
|---|---|
| Q1 | After the reset, `count` is 0 and `wrap` is Low. |
| Q2 | With `en` High two cycles before and `clr` Low, `count` adds 1 per cycle, modulo 256. |
| Q3 | With `clr` High, `count` is 0 at the next cycle, whatever `en`. |
| Q4 | `wrap` is High for one cycle exactly when `count` goes from 255 to 0 by a count. |
| Q5 | Every output is a flip-flop of `clk` with the asynchronous reset `rst_n`. |
