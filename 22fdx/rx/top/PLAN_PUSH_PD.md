# Plan: đẩy nhanh netlist cho PD (chế độ chạy liên tục, 2026-12-09)

| Phiên bản | Ngày | Nội dung |
|---|---|---|
| 0.1 | 2026-12-09 | Bản đầu, theo yêu cầu của bạn ngày 2026-12-09: không chờ người duyệt; mọi quyết định cần bạn đi qua một vòng critic rồi lấy khuyến nghị sau critic |
| 0.2 | 2026-12-09 | Sau critic một vòng (9 quyết định AGREE WITH CHANGES, báo cáo ngoài repo `$FTEL_RTL_WORK/rx_top/explore/plan_critic.md`): xem §7; §7 thắng các mục cũ khi khác nhau |
| 0.3 | 2026-12-09 | Theo bạn (2026-12-09, sau D2-pre): đưa vào repo mọi thứ đưa được. RTL top, filelist, sdc, script cell pad, `.env.example`, `.gitignore`, `set_env.sh`, bench macro (`sim/`), setup lint/CDC/RDC (`lint/`, `cdc/`, `rdc/`, `run_spyglass.sh`), ghi chú review (`review/`) nằm ở `22fdx/rx/top/`; testlist thêm `L0-rx-top-lint`, `L1-rx-top-bench`, `L1-rx-top-bench-selftest`. Ngoài repo: netlist, gói bàn giao, run PD, `.env`, `local/*.vh`. Luật 5 của PLAN_VERIF_FLOW (khối mới vào repo qua import sau Gate 5) không áp cho top: top không đi flow P5, kiểm chứng bằng bench macro, lint, CDC/RDC, PD |
| 0.4 | 2026-12-11 | Mốc mới đã thống nhất với bạn và báo ra ngoài: **16/12** netlist top DPHY-RX với AFE mockup (D2), **20/12** netlist + sdc MIPI-TOP (D3). Các ngày 11/12, 14/12, 15/12, 17/12 ở bản cũ không còn áp dụng. Việc theo mốc mới: §8 |

## 0. Bối cảnh

- PD (PnR của DPHY-RX và MIPI-TOP) cần TO trong tháng 2/2027, trừ Tết. PD xin **trước tiên netlist + sdc của DPHY-RX bản
  synth đầy đủ** để PnR trước, rồi mới tới netlist của MIPI-TOP (RX + TX) để tính diện tích chung với FU3 và khối analog.
- Bạn đã báo PD: TOP của RX (AFE mockup) 25/12, chậm nhất 31/12; MIPI-TOP khoảng 5/1/2027. PD thấy quá chậm; bạn hứa đẩy liền.
- Bạn (2026-12-09): chạy liên tục, không human in the loop; quyết định cần bạn thì chạy một vòng critic rồi lấy khuyến
  nghị sau critic; chạy tới khi có kết quả bàn giao.
- Hiện trạng ✅: lõi (`m_ftel_dphy_rx_wrap`) có netlist PD DC + LEC PASS hôm nay (bản sửa HS-3, diện tích cell 5 883,8,
  chân không đổi); RX top chỉ có spec (HAS top v0.4, `doc/spec.md`, V1 tới V9 ở chương 8) và bảng chân; Block No. 3
  (`m_ftel_dphy_rx_cfg_status`) đã có, Gate 5 ký 2026-12-01; chưa có RTL của SPI, thanh ghi top, GPIO out, cặp AFE, wrap
  top, sdc top. TX v2 (`~/Documents/DPHY_TX/DPHY_TX_v2`, VHDL, ngoài repo): lõi ASIC `mipi_csi2_tx` + 2 SRAM 1024×32;
  8 file lõi qua vhdlan 0 lỗi.

## 1. Sản phẩm bàn giao và thứ tự

| # | Sản phẩm | Nội dung | Mục tiêu ⚠️ |
|---|---|---|---|
| D1 | Netlist + sdc lõi DPHY-RX | Netlist DC của flow PD (RTL hiện tại), sdc đầu vào và sdc DC ghi ra, tóm tắt area/timing, bảng chân | Hôm nay, khi full tier PASS |
| D2 | **Netlist + sdc macro DPHY-RX (bản synth đầy đủ)** | `m_ftel_dphy_rx_top_wrap`: lõi + Block No. 3 + SPI + thanh ghi top + GPIO out + 10 pad analog + 5 AFE placeholder; DC 0 cell chưa map ngoài 5 placeholder, LEC đạt; tài liệu bàn giao | **Thứ Tư 16/12** (bản pre xong 09/12) |
| D3 | Netlist MIPI-TOP sơ bộ | Macro RX + lõi TX + chỗ trống cho phần chưa chốt (driver TX analog, nguồn clock, pad); bảng giả định | **Chủ nhật 20/12**, làm xong trước cuối Thứ Sáu 18/12 (khung xong 09/12) |

Netlist có tên cell của PDK: **không bao giờ vào repo public**. Gói bàn giao nằm ngoài repo (`$FTEL_RTL_WORK/handover/<ngày>/`),
bạn gửi PD qua kênh nội bộ. Repo chỉ nhận RTL, sdc, filelist, tài liệu (không tên PDK, tên cell pad qua `.env`).

## 2. Cách làm D2 (đường găng)

| Bước | Việc | Ai | Cổng |
|---|---|---|---|
| R1 | RTL top theo HAS top v0.4: `m_ftel_dphy_rx_top_wrap`, `_top_afe_pair` (nhánh `FTEL_SIGNOFF`: 2 pad analog + `_top_afe_core` rỗng; không define: nối thẳng), `_top_spi`, `_top_regs` (sinh bằng `csr_gen` nếu map vừa, như Block No. 3), `_top_gpio_out`; reset synchronizer dùng lại; filelist (rtl, PD, sim), `sdc/m_ftel_dphy_rx_top_wrap.sdc` + `constraint.sdc`, `set_env.sh`, `ip_config.yaml` | Agent RTL (không phải phiên viết spec), đọc HAS top, HAS lõi phần giao diện, `rtl_rule.md` | `check_rtl_rules` 0, VCS lint 0, SpyGlass lint_rtl 0/0/0 |
| R2 | Bench theo V1 tới V7 (spec chương 8): unit SPI/thanh ghi, GPIO out 64 tổ hợp, macro từ pad tới chân với dphy_line_gen + afe_model ở 80/200/400 Mb/s × 1/2/4 lane, SoT sync error, PHY_RST, gpio_out_en | Agent bench, **không đọc RTL**, viết song song với R1 | Self-check trên model đơn giản nếu kịp; chạy trên RTL do phiên chính |
| R3 | Chạy bench trên RTL; mỗi chỗ lệch: phiên chính phân loại (bench sai, RTL sai, spec hở); sửa RTL hoặc bench; chỗ cần quyết thì một vòng critic rồi lấy khuyến nghị | Phiên chính | V1 tới V7 PASS |
| R4 | Flow PD cho top: `run_pd.sh` thêm biến IP (`DPHY_RX_TOP_PATH`) hoặc bản sao cho top; tên cell pad qua `.env`; AFE placeholder: thử (a) module rỗng tên `u_dont_touch_*`; nếu DC xoá hay buộc hằng logic phía sau thì (b) Liberty stub của placeholder (lc_shell, nằm ngoài repo, giao kèm netlist) | Phiên chính | V9: 10 pad analog, 5 placeholder, 0 cell chưa map khác, LEC SUCCEEDED |
| R5 | V8: lõi không đổi (sha256 logical/ của lõi bằng trước); smoke | Phiên chính | PASS |
| R6 | Gói D2 + `22fdx/rx/top/RX_MACRO_DESCRIPTION.md` (bảng chân, file, cách chạy, ràng buộc: sampler đặt tay, dont-touch, placeholder AFE cần kích thước; những gì đã kiểm và chưa kiểm) | Phiên chính | Quét token/tên PDK trong repo 0 |

Nếu V1 tới V7 chưa PASS hết vào hạn 11/12: vẫn giao D2 bản "pre" với danh sách lỗi đã biết, vì PnR cần chân và diện tích
nhiều hơn chức năng đúng từng bit; bản sửa sau là ECO logic, chân giữ nguyên.

## 3. Việc chạy song song, không chặn D2

- **P5 (kiểm chứng lõi):** tiếp tục; quyết định thay bạn theo khuyến nghị sau critic (TI-3: phương án E). Gate 5 vẫn là
  chữ ký của bạn, không chặn bàn giao. Bug lõi tìm ra: sửa theo luồng sửa nhỏ nếu critic khuyến nghị, rồi giao lại netlist
  (ECO, chân không đổi).
- **P6 (flow cho các khối top):** dời sau D2; RTL của R1 thành bản "handwritten" để so như Block No. 3 hồi P4, hoặc đi
  thẳng vào flow tại chỗ (RD-20) nếu critic khuyến nghị.
- **D3:** sau D2. Các điểm của team khác (driver TX analog, nguồn clock 200/216 MHz, cấu hình TX, chân sensor của TX,
  wrapper port TX) không tự quyết: dựng chỗ trống và ghi giả định; câu hỏi cho các team do bạn gửi.

## 4. Tài nguyên

- Tối đa 3 agent: agent RTL, agent bench, X/Y của `timing_init` (TI-3). Một lần chạy nặng; DC của top khoảng 15 phút.
- Máy dùng chung: RAM trống khoảng 14 GB lúc 14:23 (2 job DC của người khác).

## 5. Rủi ro

1. DC với AFE placeholder (R4): phương án (b) làm thêm khoảng nửa ngày.
2. Bench tìm lỗi lớn ở RTL top: giao bản "pre" kèm danh sách lỗi.
3. Bỏ qua Gate 5 của P6 cho các khối top khi giao D2: đánh đổi có chủ ý, ghi rõ trong tài liệu bàn giao; flow chạy sau.
4. Netlist lọt vào repo public: gói nằm ngoài repo, quét token trước mọi lần bạn commit.

## 6. Độ tin cậy

- HIGH: D1 (đã có netlist và LEC PASS).
- MED: D2 vào 11/12 (RTL khoảng 6 module, spec đã đủ); 15/12 nếu R4 cần phương án (b) hoặc bench lộ lỗi.
- LOW: D3 (phụ thuộc team khác).

## 7. Sau critic (0.2, áp dụng ngay)

- **D1** là gói "floorplan" của lõi (không phải macro): netlist + sdc lõi, area, danh sách sampler/ICG/inverter, bảng chân
  0.2, manifest sha256 (bản sửa HS-3 chưa commit). Ghi rõ "lõi, không phải macro".
- **RTL top nằm ngoài repo** (`$FTEL_RTL_WORK/rx_top/`) tới Gate 5 (luật 5 của PLAN_VERIF_FLOW) [thay ở 0.3: ở `22fdx/rx/top/`]; agent RTL riêng, ngân sách
  0,5 ngày; thanh ghi top **viết tay** (`csr_gen` không có RWSC); clock ra chân qua ICG thứ hai tên `u_dont_touch_*`.
- **Bench không đọc RTL**, ưu tiên V3, V1, V2, V7, V4 (400 Mb/s × 4 lane), V6, V5; giờ đầu kiểm `dphy_line_gen`/`afe_model`
  trên VCS.
- **Placeholder AFE:** thử nghiệm DC + LEC nhỏ ngay hôm nay cho module rỗng, module không định nghĩa, (Liberty stub nếu
  cả hai hỏng); phép kiểm thêm: số flop và area của lõi trong netlist macro bằng D1 (2 686 flop, 5 883,8).
- **D2-pre 11/12 là mốc chính**, ngưỡng: V9 + bất biến flop/area lõi, V8, sdc kiểm (`check_timing`, 4 clock), port đúng
  RX_MACRO_PINS 0.2, V1/V2/V3, một điểm V4; chân và tên instance đóng băng từ bản pre. **D2 final 15/12** (đủ V1..V7, CDC/RDC).
- **sdc macro mới** (không chép sdc lõi): clock và arrival trên chân output của placeholder, `core_clk` trên port, clock ra
  chân là generated clock qua ICG, skew GPIO ≤ 1 ns, SPI/rst_n vào synchronizer; **hai mode** qua
  `DPHY_RX_LINE_RATE_MBPS`: 1792 (GPIO false path, `gpio_out_en` = 0) và 400 (timing GPIO).
- **Giao PD thêm:** danh sách instance 8 sampler + clock inverter + ICG theo lane và file tcl dont-touch/size-only, ngân sách
  ±95 ps (`DPHY_RX_HS_SKEW_NS` mặc định 0 tới khi team AFE trả lời); bảng chân placeholder; ghi chú pre-DFT; câu hỏi cho
  PD (dạng khối analog, abstract placeholder, DFT, hai mode, pad ring, họ pad IO) do bạn gửi.
- **`run_pd.sh`** nhận biến IP và top (PD_IP_VAR, PD_IP_DIR, PD_TOP, PD_ENV_FILE, PD_EXTRA_DB, PD_WORK); luật pass V9 đếm
  5 placeholder theo tên và 10 pad.
- **D3:** TX là black box theo port của entity, không synth TX; nguồn TX không bao giờ vào repo. Khung D3 14/12, D3 17/12.
- **P5:** sha lõi của D2 đóng băng ở bản HS-3, sửa sau gom vào drop kế; P5 tối đa 1 agent; regression Phase 5 của
  `hs_datapath` trước D2-pre; mục §2.2 c không ủy quyền.

## 8. Mốc 16/12 và 20/12 (0.4)

| Ngày | Việc | Cần có |
|---|---|---|
| Thứ Bảy 12/12 | PD gửi kết quả GCA của lõi. Đã sửa sdc lõi 0.2 và macro 0.3, chạy lại DC + LEC + GCA: lõi 173 → 168, macro 191 → 184 cảnh báo, 0 lỗi; netlist macro không đổi. Gói D2 bản r2 và gói lõi r2 ở ngoài repo; ghi chú `RX_MACRO_GCA.md` | Team PD quyết 3 việc: buffer cách ly chân ra, giữ hierarchy `u_rx_core_0`, driving cell trong flow |
| Thứ Hai 14/12 | Bạn gửi câu hỏi cho team TX, team PLL, team AFE và PD (tin nhắn đã soạn, ngoài repo) | |
| Thứ Tư 16/12 | Giao D2: netlist + sdc top DPHY-RX với AFE mockup. RTL như bản pre; README sửa phần hold (bản pre chỉ nói setup) | PD trả lời về pad thì chạy lại DC và LEC; không thì giao như bản pre |
| Thứ Tư 16/12 | Hạn nhận trả lời của team TX để kịp D3 | Ranh giới TX, clock TX, diện tích TX kèm SRAM, netlist hoặc port của TX |
| Thứ Sáu 18/12 | D3 xong: netlist + sdc MIPI-TOP. Đã dựng thử ngày 11/12 ngoài repo, có cả phần TX: link sạch, 0 vi phạm setup | D2 và câu trả lời trên. Thiếu thì TX vẫn là hộp đen và sdc không có ràng buộc TX |
| Chủ nhật 20/12 | Hạn D3 đã báo | |
