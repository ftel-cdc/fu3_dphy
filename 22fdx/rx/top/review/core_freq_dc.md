# DC của lõi DPHY-RX ở core_clk 5 / 2,5 / 2,0 ns (2026-12-09)

Theo yêu cầu "chạy DC ở 2,5 ns và 2,0 ns để có số đo" (sau tin PLL ~400 MHz). Chỉ là phép đo: RTL lõi không đổi
(HEAD 79926b6 + bản sửa EoT HS-3), sdc lõi chỉ đổi T_CORE; output delay của core_clk = 0,4 × T_CORE, uncertainty
200 ps mọi clock (flow SoC), corner chậm, trước layout. Run ngoài repo: `$FTEL_RTL_WORK/core_freq/runs_f400`, `runs_f500`.

| core_clk | reg2reg (core_clk) | reg2out (core_clk) | reg2icg (core_clk) | Diện tích | Vi phạm |
|---|---|---|---|---|---|
| 5,0 ns (200 MHz, hiện tại) | +3194 ps | +2129 ps | | 5883,84 | 0 |
| 2,5 ns (400 MHz) | +688 ps | +629 ps | +693 ps | 5883,84 | 0 |
| 2,0 ns (500 MHz) | +186 ps | +329 ps | +192 ps | 5883,84 | 0 |

- Đường xấu nhất ở 2,0 ns: FSM của dl_ctrl (lane 2) tới cờ lỗi escape; arrival 1553 ps + setup 61 ps + uncertainty
  200 ps = 1814 ps, tức khoảng 550 MHz trước layout.
- Diện tích bằng nhau từng chữ số: DC không phải tăng cỡ cell nào.
- Đường HS (ddr_clk, byte_clk) không đổi: không phụ thuộc core_clk.
- Timing không phải giới hạn. Chạy lõi thẳng ở 400 MHz vẫn cần sửa RTL vì các tham số đếm theo chu kỳ core_clk
  (cửa sổ phát hiện clock, lọc LP, cắt EoT); hiện tại giữ 200 MHz bằng bộ chia 2 trong macro.
