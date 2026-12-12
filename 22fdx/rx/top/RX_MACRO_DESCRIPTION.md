# Macro DPHY-RX: mô tả bàn giao cho PD

| Phiên bản | Ngày | Nội dung |
|---|---|---|
| 0.1 | 2026-12-09 | Bản đầu, đi cùng gói netlist D2 (bản pre 2026-12-09): cách tạo, file, clock, ràng buộc, đã kiểm gì, còn mở gì |

Tài liệu này mô tả cách dùng gói netlist của macro `m_ftel_dphy_rx_top_wrap`. Bảng chân nằm ở `RX_MACRO_PINS.md`;
chức năng và thanh ghi nằm ở HAS của macro (`doc/spec.md`).

## 1. Macro gồm gì

| Phần | Instance | Ghi chú |
|---|---|---|
| Lõi DPHY-RX (pads → PPI), 4 lane dữ liệu + 1 lane clock | `u_rx_core_0` | Giống gói lõi; 2 686 flop |
| Bộ chia clock 400 → 200 MHz | `u_clk_div` | `pll_clk` từ PLL của MIPI-TOP, ra `core_clk` |
| 5 cặp AFE (clock lane + 4 lane dữ liệu) | `u_afe_pair_cl`, `u_afe_pair_d0` tới `u_afe_pair_d3` | Mỗi cặp có 2 pad analog (`u_dont_touch_pad_p`, `u_dont_touch_pad_n`) và khối AFE `u_dont_touch_afe_core` |
| Cấu hình và trạng thái, SPI, thanh ghi top | trong macro | Đọc ghi qua SPI từ FPGA |
| GPIO out (48 chân dữ liệu + clock ra) | `u_gpio_out_0` | Clock ra đi qua clock gate `u_dont_touch_fwd_cg_0` |

- **Khối AFE là chỗ giữ:** module rỗng, đúng chân đã thống nhất với team AFE (`RX_AFE_INTERFACE.md`). Netlist có 2
  module AFE không có cell (một cho lane clock, một cho lane dữ liệu). Khi có cell thật của AFE thì thay vào cùng tên chân.
- **Pad analog:** 10 pad nằm trong macro. Tên cell pad không nằm trong repo: nó đến từ `.env` (mẫu ở `.env.example`) qua
  `local/gen_pad_cell.sh`.

## 2. Cách tạo lại netlist

```bash
cd 22fdx/rx/top && cp .env.example .env    # điền tên cell pad analog và đường dẫn model của nó
. ./set_env.sh                             # DPHY_RX_TOP_PATH, DPHY_RX_PATH; sinh local/ftel_pad_cell.vh
PD_IP_VAR=DPHY_RX_TOP_PATH PD_IP_DIR="$DPHY_RX_TOP_PATH" bash ../verification/pd/run_pd.sh all
```

- `run_pd.sh` dùng flow DC và Formality của SoC (`FU3_WORKSPACE` trong `verification/.env`), không DFT.
- Đầu vào: `logical/filelist.f` (view sign-off, define `FTEL_SIGNOFF`), `sdc/constraint.sdc`, `ip_config.yaml`.
- Đạt khi DC không còn cell chưa map và Formality báo "Verification SUCCEEDED".

## 3. File của gói bàn giao

| File | Nội dung |
|---|---|
| `m_ftel_dphy_rx_top_wrap.function.sv` | Netlist |
| `m_ftel_dphy_rx_top_wrap.function.sdc` | sdc do DC ghi ra |
| `constraint_input.sdc` | sdc đầu vào (`sdc/m_ftel_dphy_rx_top_wrap.sdc`) |
| `sampler_dont_touch.tcl` | 8 sampler, clock inverter và clock gate của lõi, 10 pad, 5 khối AFE, clock gate GPIO |
| `reports/` | qor, area, timing, check_design, check_timing, clock, clock crossing, dont_touch, LEC |
| `gca/`, `RX_MACRO_GCA.md` | Báo cáo kiểm tra ràng buộc (GCA) và lý do giữ từng cảnh báo (từ bản r2, 2026-12-12) |
| `source.txt`, `MANIFEST.sha256` | Phiên bản nguồn và sha256 từng file |

Gói nằm ngoài repo vì netlist chứa tên cell của thư viện.

## 4. Clock và mode timing

| Clock | Chu kỳ mặc định | Định nghĩa |
|---|---|---|
| `pll_clk` | 2,5 ns (400 MHz) | chân `i_dphy_rx_top_pll_clk` |
| `core_clk` | 5 ns | generated, chia 2, trên `u_clk_div/reg_core_clk_reg/Q` |
| `ddr_clk` | 1,116 ns (1 792 Mb/s) | chân `o_hs` của `u_afe_pair_cl/u_dont_touch_afe_core` |
| `byte_clk` | 4,464 ns | generated, chia 4, tại clock gate của lõi |
| `byte_clk_fwd` | 4,464 ns | generated, ra chân `o_dphy_rx_top_rxbyteclkhs` |

- Biến ở đầu sdc: `DPHY_RX_LINE_RATE_MBPS` (mặc định 1 792), `DPHY_RX_HS_SKEW_NS` (0 tới khi team AFE cho số),
  `DPHY_RX_TOP_PLL_PERIOD_NS` (2,5), `DPHY_RX_TOP_GPIO_SKEW_NS` (1).
- Chân GPIO được ràng buộc ở mọi tốc độ: dữ liệu trong cửa sổ ±1 ns quanh cạnh lên của clock ra.
- Lõi có dư timing lớn ở `core_clk`: đo ở 2,5 ns và 2,0 ns vẫn đạt (`review/core_freq_dc.md`).

## 5. Ràng buộc cho PD

- **Tên instance đã chốt** (sdc và placement dùng): xem bảng §1 và `sampler_dont_touch.tcl`.
- **Đặt tay:** mỗi lane đặt cụm 2 pad + khối AFE + 2 sampler (cạnh lên, cạnh xuống) sát nhau; đường clock (clock inverter,
  clock gate của lõi) dùng cùng loại cell. Cửa sổ lấy mẫu khoảng ±95 ps ở 1 792 Mb/s (corner chậm).
- **Dont touch:** mọi cell `u_dont_touch_*` và 8 sampler trong `sampler_dont_touch.tcl`.
- **Khối AFE giữ chỗ:** coi là hard macro chưa có abstract; kích thước do team AFE cho.
- **Pad analog:** mỗi pad chỉ nối 2 chân (`PAD`, `DATA_B`); các chân còn lại để hở, chờ PD xác nhận cách tie-off.
- **Netlist pre-DFT:** không chèn scan vào sampler, đường clock DDR, bộ chia clock hay clock gate GPIO.

## 6. Đã kiểm

| Kiểm | Kết quả | Cách chạy |
|---|---|---|
| DC | 0 cell chưa map; 0 vi phạm; slack nhỏ nhất `ddr_clk` 44,67 ps | §2 |
| Formality RTL so với netlist | SUCCEEDED, 3 685 điểm | §2 |
| Bench macro (HAS chương 8, V1 tới V7) | 19/19 PASS; selftest 15/15 lỗi cài bị bắt | testlist `L1-rx-top-bench`, `L1-rx-top-bench-selftest` |
| VCS lint (từng module, view mô phỏng, view sign-off) | 0 error, 0 warning | `L0-rx-top-lint` |
| SpyGlass lint, CDC, RDC | 0 mục chưa waive thuộc phần top | `run_spyglass.sh lint\|cdc\|rdc` |
| check_timing | 2 mục, đã giải thích (dưới) | report của DC |

check_timing:
- 4 chân vào không có input delay theo clock: `i_dphy_rx_top_rst_n` (false path, reset bất đồng bộ) và 3 chân SPI (qua
  bộ đồng bộ, giới hạn bằng `set_max_delay`).
- 1 điểm cuối không có ràng buộc max: `o_dphy_rx_top_rxbyteclkhs`. Đây là chân nguồn của clock `byte_clk_fwd` (chân clock,
  không mang dữ liệu); các chân dữ liệu GPIO được ràng buộc theo clock này.

## 7. Chưa kiểm hoặc còn mở

- Tần số chính xác và dung sai của PLL (mặc định 400 MHz).
- Cell, abstract và kích thước thật của AFE; chênh lệch trễ clock và data của AFE (`DPHY_RX_HS_SKEW_NS`).
- Họ pad analog dùng cho macro và cách tie-off các chân pad để hở.
- Mô phỏng gate-level và timing sau layout: chưa làm.
