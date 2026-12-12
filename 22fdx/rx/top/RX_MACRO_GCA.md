# Kiểm tra ràng buộc (GCA) của macro DPHY-RX và lõi

| Mục | Nội dung |
|---|---|
| Phiên bản | 1.0, 2026-12-12 |
| Công cụ | PrimeTime ở chế độ kiểm ràng buộc (`pt_shell -constraints`), script GCA của flow SoC (`hw/asic/flow/gca/gca.tcl`) |
| Đầu vào | netlist và sdc do DC ghi ra (`<top>.function.sv`, `<top>.function.sdc`), flow DC của SoC, không DFT |
| Thiết kế | macro `m_ftel_dphy_rx_top_wrap` (gói bàn giao 16/12) và lõi `m_ftel_dphy_rx_wrap` |

Team PD chạy GCA trên lõi lấy từ repo và gửi danh sách cảnh báo. File này ghi kết quả chạy lại, những gì đã sửa trong sdc,
lý do giữ từng cảnh báo còn lại, và việc cần team PD quyết.

## 1. Kết quả

| Thiết kế | sdc cũ | sdc mới | Đã hết |
|---|---|---|---|
| Lõi `m_ftel_dphy_rx_wrap` | 173 cảnh báo, 0 lỗi | 168 cảnh báo, 0 lỗi | EXC_0002 (1), EXD_0003 (4) |
| Macro `m_ftel_dphy_rx_top_wrap` | 191 cảnh báo, 2 info, 0 lỗi | 184 cảnh báo, 2 info, 0 lỗi | EXC_0003 (2), EXC_0004 (1), 4 mục HIER_001 |

- Báo cáo của team PD trên lõi có 172 cảnh báo: NTL_0001 ít hơn đúng 1 bit (`o_dphy_rx_sts_cl_state[3]`). Bản nguồn của
  team PD cũ hơn và DC tối ưu bit đó khác đi. Các rule còn lại giống nhau, kể cả dòng 351 của EXC_0002.
- Chạy lại DC và LEC với sdc mới:
  - **Macro:** netlist giống hệt bản 09/12, chỉ khác dòng ngày. LEC đạt (Verification SUCCEEDED, 3 685 điểm). Slack
    không đổi.
  - **Lõi:** cùng số cell và diện tích (9 691 cell, 2 686 flop, 5 883,8), chỉ khác thứ tự đánh số instance. LEC đạt
    (2 854 điểm). Setup không vi phạm. Nhóm reg2out còn slack 2 002 ps vì 4 chân `rxclkesc` nay đã có ràng buộc.
  - **check_timing của lõi:** còn 1 điểm cuối không ràng buộc là chân clock `o_dphy_rx_rxbyteclkhs` (trước là 5).

## 2. Đã sửa trong sdc

| sdc | Thay đổi | Rule hết |
|---|---|---|
| Lõi, bản 0.2 | `o_dphy_rx_errsyncesc[3:0]` bị buộc 0 (lõi không có LPDT) nên không phải điểm cuối timing. Đã bỏ khỏi `set_false_path -to` (dòng 351 của sdc do DC ghi) | EXC_0002 |
| Lõi, bản 0.2 | `o_dphy_rx_rxclkesc[3:0]` là XOR của 2 đường LP đã đồng bộ: flop `core_clk` đi qua 1 cổng. Nay nằm trong nhóm output của `core_clk` (output delay 40 % chu kỳ), như các chân escape khác | EXD_0003 |
| Macro, bản 0.3 | False path của đường LP chuyển sang chân LP vào của lõi (`u_rx_core_0/i_dphy_rx_afe_lp_d*`, `u_rx_core_0/i_dphy_rx_afe_cl_lp_d*`), thay cho chân ra của khối AFE giữ chỗ. Chân của module rỗng không phải điểm đầu; cell AFE thật cũng có thể mô hình chân LP theo cách khác | EXC_0003 |
| Macro, bản 0.3 | Bỏ false path tới `i_dly_tap` của khối AFE: AFE không có delay line, chân này không kết thúc ở kiểm tra timing nào | EXC_0004 |

## 3. Cảnh báo còn lại

Waiver ghi theo rule và đối tượng, không theo số dòng, vì số dòng của sdc do DC ghi đổi sau mỗi lần sửa.

| Rule | Lõi / macro | Đối tượng | Lý do giữ | Cần team PD |
|---|---|---|---|---|
| NTL_0001 | 50 / 2 | Lõi: `o_dphy_rx_rxbyteclkhs`, `o_dphy_rx_sts_*`. Macro: `o_dphy_rx_top_spi_miso`, `o_dphy_rx_top_spi_miso_oe` | Net của chân ra còn nối vào logic bên trong (thanh ghi trạng thái, flop đảo, cây clock byte). Trong macro, các chân trạng thái của lõi nối vào thanh ghi nội bộ nên không còn là chân ra | Macro là hard macro: nên đặt buffer cách ly ở chân ra để tải bên ngoài không đổi timing bên trong. Xin team PD chọn |
| CLK_0015 | 1 / 2 | `byte_clk` tại chân vào clock gate của lõi (`.../u_byte_clk_0/u_dont_touch_cg_0/i_clk`). Macro thêm `ddr_clk` tại chân `o_hs` của khối AFE giữ chỗ clock lane | Cố ý: `byte_clk` đặt ở chân vào clock gate để clock không lan vào logic đếm của bộ chia. Module này là dont_touch nên chân còn sau tổng hợp. `ddr_clk` sẽ nằm trên chân của cell AFE thật | Giữ hierarchy `u_dont_touch_cg_0` |
| CSL_0004 | 1 / 3 | `byte_clk`; macro thêm `core_clk`, `byte_clk_fwd` | Clock lý tưởng trước CTS | Không. Sau CTS dùng clock propagated |
| DRV_0001 | 116 / 15 | Mọi chân vào. Macro: 10 chân pad, `pll_clk`, `rst_n`, 3 chân SPI | Flow DC của SoC không đặt driving cell hay input transition cho IP nào. sdc chỉ ghi ý đồ thiết kế | Đặt trong flow của PD, theo ngữ cảnh của chip |
| CLK_0026 | - / 1 | `core_clk` | Bộ chia 2 là flop đảo: Q quay về D qua 1 cổng đảo, `core_clk` định nghĩa trên Q. PrimeTime không tính timing đường quay về này ("No constrained paths") | Đường chỉ gồm 1 flop và 1 cổng đảo trong 1 chu kỳ `pll_clk` (2,5 ns). Xin xem lại setup và hold của flop `u_clk_div/reg_core_clk_reg` sau CTS |
| EXD_0001 | - / 3 | `i_dphy_rx_top_spi_sck`, `i_dphy_rx_top_spi_cs_n`, `i_dphy_rx_top_spi_mosi` | 3 chân SPI vào bộ đồng bộ 2 flop của `core_clk`. sdc giới hạn trễ tới flop đầu bằng `set_max_delay` nửa chu kỳ `core_clk` để giữ lệch giữa 3 chân, nên không có input delay theo clock | Không |
| EXC_0010 (info) | - / 1 | `set_max_delay` của 3 chân SPI | Như EXD_0001: chỉ cần giới hạn trên | Không |
| EXD_0010 | - / 48 | `o_dphy_rx_top_lane_data*`, `o_dphy_rx_top_lane_code*`, `o_dphy_rx_top_lane_stop*` | Chân GPIO phải đổi trong cửa sổ ±1 ns quanh cạnh lên của clock ra. Vì vậy output delay max = chu kỳ byte - 1 ns, khoảng 78 % chu kỳ. Cố ý | Không |
| HIER_001 | - / 110 | 100 chân reset, enable, cấu hình và 10 chân LP vào của lõi `u_rx_core_0` | False path `-through` chân của lõi: cấu hình gần như tĩnh, LP không đồng bộ. Không đặt `-from` thanh ghi cấu hình được, vì thanh ghi còn đường đọc lại qua SPI là đường thật | Xin giữ hierarchy `u_rx_core_0`. Nếu làm phẳng thì các false path này mất; timing sẽ bi quan hơn chứ không lạc quan hơn |
| UNT_0003 (info) | - / 1 | Thư viện | Thư viện IO và thư viện cell chuẩn dùng đơn vị khác nhau; sdc có `set_units` | Không |

## 4. Còn mở

- **Hold của bộ chia 2 và giới hạn của SPI:** sau CTS, latency của clock bắt làm giới hạn `set_max_delay` của SPI lỏng
  hơn; bên em xem có cần `-ignore_clock_latency` không. Phần bộ chia 2 xin team PD kiểm như ở bảng trên.
- **Khi có cell AFE thật:** xem lại clock `ddr_clk` và input delay trên chân `o_hs`.
- **`rxclkesc`:** nếu sau này bên nhận dùng nó làm clock thì cần một clock riêng trên chân đó.
- **`errsyncesc`:** đưa lại vào false path khi lõi có LPDT.

## 5. Cách chạy lại

Đặt `WORK_SPACE` là workspace SoC, `GCA_DESIGN` là tên top, `GCA_SYN_OUT` là thư mục `outputs` của lần chạy DC,
`GCA_RUN_DIR` là thư mục kết quả, `GCA_LIB_SETUP` là bản chép `setup_lib.tcl` của DC và `PHYSICAL_AWARE=0`. Sau đó:

```bash
pt_shell -constraints -no_gui -file "$WORK_SPACE/hw/asic/flow/gca/gca.tcl"
```

Kết quả nằm trong `$GCA_RUN_DIR/reports/` (`report_constraint_analysis_summary.rpt`, `..._full.rpt`). Trong workspace
SoC, `hw/asic/fe_work/gca_test/run_gca.sh <IP>` làm đúng các bước này.
