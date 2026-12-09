# Macro DPHY-RX: bảng chân cho PD

| Phiên bản | Ngày | Nội dung |
|---|---|---|
| 0.1 | 2026-11-26 | Bản đầu, để lên floorplan MIPI-TOP trước khi có netlist và sdc |
| 0.2 | 2026-11-27 | Tên macro và tên module theo tiền tố `m_ftel_` mà flow PD hiện dùng (wrapper `m_ftel_dphy_rx_top_wrap`); chân không đổi |
| 0.3 | 2026-12-09 | MIPI-TOP không có clock 200 MHz: chân clock là `i_dphy_rx_top_pll_clk`, nhận clock PLL khoảng 400 MHz, macro tự chia đôi thành `core_clk` |

Em gửi anh bảng chân bản đầu của macro DPHY-RX để anh lên floorplan MIPI-TOP trước; netlist và sdc
em gửi sau.

**Macro:** `m_ftel_dphy_rx_top_wrap`, gồm 1 clock lane và 4 data lane.

## 1. 10 chân HS: pad nằm bên trong macro

- `io_dphy_rx_top_pad_cl_p`, `io_dphy_rx_top_pad_cl_n`: clock lane.
- `io_dphy_rx_top_pad_dp[3:0]`, `io_dphy_rx_top_pad_dn[3:0]`: data lane 0 đến 3.
- Pad phải nằm trong macro vì sampler của receiver phải đặt sát phần AFE của từng lane. Cửa sổ lấy
  mẫu chỉ khoảng ±95 ps ở 1792 Mb/s, nên pad, AFE và sampler phải nằm chung một database PnR. Do đó
  macro phải đặt ở mép die.
- Bản đầu là mockup. Mỗi lane gồm 2 pad analog có sẵn của thư viện IO và 1 khối AFE rỗng
  (`m_ftel_dphy_rx_top_afe_core`, black box); anh chừa diện tích cho khối này.
- Cell pad thật, kích thước và số pad nguồn/ground của AFE do team AFE chốt sau. Khi đó port tín hiệu
  của macro không đổi, chỉ thêm pad nguồn.

## 2. 54 chân đi ra pad GPIO ở MIPI-TOP

| Port | Hướng | Số chân | Ghi chú |
|---|---|---|---|
| `o_dphy_rx_top_lane_data` | out | 32 (4 lane × 8) | Đổi ngay sau cạnh lên của `rxbyteclkhs` |
| `o_dphy_rx_top_lane_code` | out | 12 (4 lane × 3) | Như trên |
| `o_dphy_rx_top_lane_stop` | out | 4 | Như trên |
| `o_dphy_rx_top_rxbyteclkhs` | out | 1 | Byte clock đưa ra ngoài, ≤ 50 MHz khi dùng các chân này |
| `i_dphy_rx_top_rst_n` | in | 1 | Reset tích cực mức thấp, bất đồng bộ |
| `i_dphy_rx_top_spi_sck`, `i_dphy_rx_top_spi_cs_n`, `i_dphy_rx_top_spi_mosi` | in | 3 | SPI từ FPGA, SCK ≤ 25 MHz |
| `o_dphy_rx_top_spi_miso` | out | 1 | SPI về FPGA |

Thêm một port không phải chân chip: `o_dphy_rx_top_spi_miso_oe`. Port này nối vào output enable của
pad MISO (pad bidir), mức cao khi CS_N thấp.

## 3. Clock

`i_dphy_rx_top_pll_clk` nhận clock PLL khoảng 400 MHz chạy liên tục; macro chia đôi thành `core_clk` 200 MHz
bên trong (một flop chia, reset qua bộ đồng bộ reset trên `pll_clk`). Cần chốt tần số chính xác của PLL.

## 4. Timing, để anh biết trước khi có sdc

- 48 chân lane và chân `rxbyteclkhs` cùng một clock. FPGA lấy mẫu ở cạnh xuống, nên ở 50 MHz mỗi
  phía có 10 ns.
- Phần dành cho macro là độ lệch ≤ 1 ns giữa chân `rxbyteclkhs` và từng chân lane tại biên macro.
  Phần còn lại dành cho pad, board và FPGA.
- SPI không tạo clock trong macro: macro lấy mẫu SCK, CS_N, MOSI bằng `core_clk`, nên sdc không có
  clock SCK.
- `rst_n` bất đồng bộ, đã có reset synchronizer bên trong macro.


## 5. Cần chốt cùng mọi người

1. Tần số chính xác và dung sai của clock PLL (mặc định 400 MHz; macro chia đôi thành `core_clk`).
2. Vị trí macro ở mép die và thứ tự 10 pad HS (cùng team AFE).
