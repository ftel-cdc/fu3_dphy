# RULE_DELTA: rule của flow so với luật của IP, cho các unit làm bằng flow

| Mục | Giá trị |
|---|---|
| Phiên bản | 0.7 (2026-12-01): RD-20 sửa theo số đo của probe P5.1 (`flow/probe/core_probe.py`): thêm `top_structural` vào các check không gán, điều kiện cho `clock_edges`, `one_clock_domain`, `no_reset_sync`, `reset_all`, `outputs_registered`; `lint_clean` dùng được; bạn duyệt ngày 2026-12-01. 0.6 (2026-12-01): RD-20, unit RTL tại chỗ cho lõi (hướng B của P5, `verification/PLAN_P5_CORE.md`), bạn duyệt ngày 2026-12-01; §3 dòng Block No. 1 theo. 0.5 (2026-12-01): RD-17, RD-18, RD-19 (K5, T2, P10; bạn chọn theo Flow ở plan S4 của P4), RD-11 thêm việc import bỏ hậu tố `(user)`, §4 mục 1 và 4 xong. 0.4 (2026-12-01): RD-10 không còn lệch, IP bỏ `` `default_nettype `` (`rtl_rule` 1.4.1, theo yêu cầu của team FPGA). 0.3 (2026-11-28): RD-16, file register sinh ra (plan P4, `verification/PLAN_CFG_STATUS.md`), cơ chế `src/reuse/` được bạn xác nhận ngày 2026-11-30. 0.2 (2026-11-28): bạn duyệt cả 15 departure, RD-12 chọn (a), RD-13 chọn (b). 0.1 (2026-11-28): nháp, bước S5 của `verification/PLAN_FLOW_KIT.md` |
| So sánh | Rule file RTL v2 của flow (`$FTEL_RTL_RULE` trong design root, 74 rule và P1 tới P30) với `digital/doc/rtl_rule.md` 1.6 (RD-17 tới RD-19: 1.8), HAS `digital/doc/spec.md` v0.20 và quy tắc PD của fu3 |
| Áp dụng cho | RTL mà flow sinh rồi import vào `digital/logical/` hoặc `top/logical/` (`verification/flow/import.json`). RTL viết tay vẫn theo `rtl_rule.md`, kể cả khi flow verify nó tại chỗ (RD-20) |
| Trạng thái | **Đã duyệt 2026-11-28** (cột Duyệt). Đổi một dòng thì cần bạn duyệt lại dòng đó, rồi sửa `RTL_PROMPT.md` theo |

Ký hiệu: ✅ đã kiểm trong code của kit, trong file luật hoặc trong flow của IP · ⚠️ giả định · 🔍 cần kiểm. Cột Duyệt
ghi ngày bạn duyệt.

## 1. Nguyên tắc

- Unit làm bằng flow theo rule của flow, vì các tool của Phase 5 kiểm đúng rule đó: `rule_check.py`, các check
  của `inspect_rtl.py`, `mutate.py` (đọc tag `REQ-`) ✅. Viết theo luật của IP thì unit không qua được Gate 5
  của chính nó.
- Ngoại lệ là khi luật của IP đến từ nguồn ưu tiên cao hơn (Wrapper Guideline, quy tắc PD; `rtl_rule.md` §1) và
  tool của flow chấp nhận được. Khi đó luật của IP thắng.
- Phần ranh giới với RTL viết tay (tên port nối với wrapper, define của PD) theo IP.
- Mỗi chỗ hai bên khác nhau là một dòng ở §2, kèm tool kiểm nó.

## 2. Departure

| # | Chủ đề | Rule của flow | Luật của IP | Unit trong flow theo | Kiểm bởi | Duyệt |
|---|---|---|---|---|---|---|
| RD-1 | Tên module | `m_<function>` (bảng đặt tên) | N1 [M]: `m_ftel_dphy_rx_<block>` (Wrapper Guideline, PD) | **IP**: `m_ftel_dphy_rx_<unit>[_<function>]`, coi `ftel_dphy_rx_<unit>` là `<function>`. Còn 15 ký tự cho phần chức năng dưới NAM-07 (30 ký tự) | `rule_check.py` NAM-07; `flow_import.py` (tên file) | 2026-11-28 |
| RD-2 | Tên instance | `u_<module bỏ m_>`; thêm `_<index>` chỉ khi lặp trong một parent (HIE-04) | N6 [M]: `u_<name>_<n>`, luôn có số | **Flow**: `u_ftel_dphy_rx_<...>`, theo check `instances` của inspection | `inspect_rtl.py` `instances` | 2026-11-28 |
| RD-3 | Clock và reset của unit | `i_clk_<domain>`, `i_rst_n_<domain>`; bus theo PRT-02 (`i_clk_apb`, `i_rst_n_apb`) | N11 [M]: `i_<domain>_clk`, `i_<domain>_rst_n`, domain theo K1 | **Flow**, domain theo K1 (`i_clk_core`, `i_rst_n_core`); unit là subordinate của bus thì theo PRT-02. Check `clock_reset_ports` chỉ nhận tên bắt đầu bằng `i_clk` hoặc `i_rst` ✅ | `inspect_rtl.py` `clock_reset_ports` | 2026-11-28 |
| RD-4 | localparam | `LPARA_<NAME>` | N9 [M]: `C_<NAME>` | **Flow** | `rule_check.py` naming; inspection `localparam_names` | 2026-11-28 |
| RD-5 | Nhãn | `p_com_`, `p_ff_`, `gen_`; SVA không nằm trong RTL (P19) | N13 [M]: `p_<name>`, `g_<name>`, `a_<name>` | **Flow** | `rule_check.py` label; inspection `block_names` | 2026-11-28 |
| RD-6 | Kiểu và package | Kiểu nội bộ module `<name>_type_def`, thành viên `ENUM_...`; cấm `package`, `import` (TYP-05, P11) | N12 [M], R12: package `ftel_dphy_rx_pkg`, kiểu `_t` | **Flow**. Unit không import `ftel_dphy_rx_pkg` hay `ftel_dphy_rx_config_pkg`; hằng của IP (ví dụ `PARA_NUM_LANES`, `PARA_CNT_WIDTH`) vào bằng parameter do parent truyền | `rule_check.py` P11 | 2026-11-28 |
| RD-7 | FSM | `reg_fsm_<f>_current_state`, `w_fsm_<f>_nxt_state`, `ENUM_ST_<X>`, thanh ghi state ở `always_ff` riêng (ENM-04 tới ENM-06) | R12: `reg_state`, `w_state_nxt` | **Flow** | `rule_check.py` ENM-06 | 2026-11-28 |
| RD-8 | Parameter | `parameter logic [31:0] PARA_<NAME>`, ba dòng comment phía trên (PAR-01, PAR-02); cấm `int` (P21) | N2 [M]: `PARA_<NAME>`; R7 cho phép `int` ở parameter | **Flow**. Parent truyền giá trị không dấu, vừa 32 bit | Review ở Phase 4 | 2026-11-28 |
| RD-9 | `wire` | `input wire`, `output logic` (TYP-02) | R7 [M]: cấm `wire` | **Flow** | `rule_check.py` P20 wire, FIL-05 | 2026-11-28 |
| RD-10 | `` `default_nettype `` | Không dùng trong RTL (TYP-03); net ngầm định do lint bắt | Từ `rtl_rule` 1.4.1 (2026-12-01), F2 [M] và P5 [M] cũng không dùng: Vivado không đọc được port `input logic` dưới `none` (Synth 8-6735). Net ngầm định do lint L1 bắt (VCS `Lint-[IWU]`). Trước đó: `none` ở đầu, `wire` ở cuối | **Không còn lệch** từ 2026-12-01: hai luật trùng nhau. Net ngầm định do VCS `+lint` (Phase 5, L1) và SpyGlass của IP (`L0-spyglass-lint`, khi unit vào `filelist_rtl.f`) bắt | `rule_check.py` TYP-03; `check_rtl_rules.py` F2, P5 | 2026-11-28; 2026-12-01 |
| RD-11 | Header | Project, Author, AI Flow, AI Flow Page, Date, Description (FIL-01) | F3 [M]: Module, Description, HAS, Clock domains, REQ-IDs, OPEN, Evolution History; copyright | **Flow**, cộng copyright FPT do import thêm; import ghi lại hai trường AI Flow ✅. Author là tên người, không có hậu tố `(user)`; agent RTL của flow vẫn thêm hậu tố này, nên import bỏ nó đi (`rewrite()`, ca cài sẵn trong selftest, 2026-12-01). Mục HAS và REQ truy vết qua spec của unit và record import, không qua header | `rule_check.py` FIL-01; `flow_import.py` | 2026-11-28 |
| RD-12 | REQ-ID trong tag | `REQ-nnn` đánh số theo unit (`schemas/structured_spec.json` của root) | T6 [M]: REQ-ID phải có trong `digital/req/structured_spec.json` (cả IP) | **IP**, phương án (a) bạn chọn: builder Phase 1 của unit lấy luôn REQ-ID của IP (`digital/req/structured_spec.json`) cho các requirement của block, nên tag khớp T6 và `regress.py rtm` không cần bảng ánh xạ. Schema của flow nhận `^REQ-[0-9]{3,}$`, REQ-ID của IP là REQ-001 tới REQ-418 ở HAS v0.20, tới REQ-441 ở v0.21 ✅; `mutate.py` đọc tag dạng `REQ-` cộng 3 chữ số ✅, đủ tới REQ-999. Không chọn: (b) số theo unit cộng bảng ánh xạ | `mutate.py` (đọc tag), `check_rtl_rules.py` T6 | 2026-11-28 |
| RD-13 | Macro mô phỏng | Nhánh mô phỏng nằm trong `` `ifndef <FLOW>_SYNTHESIS `` (SCP-03); import đổi thành `FTEL_SIGNOFF` ✅ | P2, P10: kiểm tĩnh và system task trong `` `ifndef SYNTHESIS ``; K10: `FTEL_SIGNOFF` chọn cell của lib SoC cho PD | **IP**, phương án (b) bạn chọn: giữ `FTEL_SIGNOFF`; import đổi macro của flow thành `FTEL_SIGNOFF` ✅. Flow PD của fu3 define nó ✅. Flow nào không define thì đọc nhánh mô phỏng, nhánh này được dùng P1, P2, P6, P14, P20, P27 (SCP-03) ✅. Các flow chưa define: `syn/` (`syn/tech.tcl` chỉ define tên cell) ✅, SpyGlass lint, CDC, RDC qua tool flow của IP (mode `rtl` không define gì; mode `signoff` vẫn define tên cũ `FPT_SIGNOFF`) ✅, tổng hợp Vivado của `digital/fpga/` ✅. Việc kéo theo ở §4. Không chọn: (a) đổi thành `SYNTHESIS` | `flow_import.py` `rewrite()` | 2026-11-28 |
| RD-14 | Viết tắt | Bảng NAM-08; tên do spec cố định giữ nguyên (NAM-02) | N15: chỉ các viết tắt HAS đã dùng | **Flow**: NAM-02 trước (tên tín hiệu của HAS giữ nguyên), NAM-08 cho phần còn lại | Review ở Phase 4 | 2026-11-28 |
| RD-15 | Độ dài tên, comment | NAM-07 tối đa 30 ký tự; CMT-05 dòng comment tối đa 100 ký tự | Không giới hạn | **Flow** (chặt hơn IP, không mâu thuẫn). File register sinh ra không theo dòng này; xem RD-16 | `rule_check.py` NAM-07, CMT-05 | 2026-11-28 |
| RD-16 | File register sinh ra | Mọi RTL của unit nằm ở `src/rtl/`, theo rule v2; `rule_check.py`, inspection và mutation quét cả thư mục đó | Không có luật riêng | **Generator chuẩn của flow** (bạn chọn ngày 2026-11-28): `m_ftel_dphy_rx_csr` và `_csr_sync` không bao giờ sửa tay. Chúng nằm read-only ở `src/reuse/` của root, như cell của IP, nên rule check, inspection và mutation không quét chúng. Số đo trên file sinh ra ✅: 80 finding của `rule_check` (NAM-07 57, CMT-05 13, nhãn `g_` 4, FIL-05 4, P30 2), lint VCS 0 | `csr_gen.py` (header, port, offset, ưu tiên phần cứng của W1C, xung sự kiện); probe; test của unit ở port; `make_root.py` và `flow_import.py` so file với một lần sinh mới, và import ghi sha256 | 2026-11-28 cùng plan P4; cơ chế đổi so với plan (plan ghi `rule_check.py` bỏ qua file GIVEN), bạn xác nhận ở Gate 0 ngày 2026-11-30 |
| RD-17 | Tag của crossing | Crossing chỉ qua module riêng (CLK-01, CLK-02, HIE-07); comment chức năng trước mỗi nhóm instance nói tín hiệu, clock đích và reset của cell (CMT-01) | K5 [M]: mỗi instance của cell sync có tag `// CDC_CROSSING: <src> -> <dst>: <signal> (HAS §4.1, Table 4-2)` | **Flow** (bạn chọn ngày 2026-12-01). Cell là đúng ba cell của IP, read-only trong `src/reuse/`, khoá sha256 (§3) ✅. Block No. 8 có 5 instance như vậy (`_clr` 4, `_evt` 1), comment của mỗi instance theo CMT-01 ✅. Tag dạng IP cần khi block vào CDC của IP (§4 mục 3) | `inspect_rtl.py` (`no_foreign_instance`, `instances`); CDC của IP khi block vào RX top | 2026-12-01 |
| RD-18 | Tag REQ trên từng khối | Comment chức năng trước mỗi khối hoặc nhóm (CMT-01); REQ-ID nằm trong comment của cấu trúc bao nó (một generate block, một nhóm instance) | T2 [M]: mỗi `always`, nhóm `assign` hoặc instance cài một REQ có `// REQ-xxx` ngay trên hoặc cùng dòng | **Flow** (bạn chọn ngày 2026-12-01). Truy vết của unit là RTM của nó (`verification/cfg_status/flow/schemas/rtm.json`, 57/57 ở Gate 5), không qua tag của từng nhóm. Block No. 8 có 7 chỗ không có tag riêng: 4 nhóm `assign` và 1 instance trong top, 2 instance trong `_clr`; REQ của chúng ghi ở comment của generate block bao ngoài ✅ | RTM của unit (`build_report.py`); `mutate.py` đọc tag `REQ-` | 2026-12-01 |
| RD-19 | Kiểm tham số lúc elaboration | `$fatal` trong generate block, ngoài mọi macro: system task của elaboration, không phải code mô phỏng (SCP-03 chỉ giới hạn code mô phỏng; `rule_check.py` không cấm) | P10 [M]: system task ngoài `` `ifndef SYNTHESIS `` bị cấm; chỉ cho TB và kiểm tra tĩnh | **Flow** (bạn chọn ngày 2026-12-01): ba check của REQ-030, REQ-393, REQ-419 phải dừng mọi tool, kể cả tổng hợp, nên đứng ngoài macro. Đọc thử ở S4.2 (`flow/probe/fatal_read.sh`), bộ hợp lệ (4, 8, 2) và bộ cấm (3, 8, 2): DC X-2025.06-SP5 (`analyze` và `elaborate` như `syn/dc_syn.tcl`) elaborate bộ hợp lệ, dừng bộ cấm ở `ELAB-2050` với thông báo của check ✅; Vivado 2025.2 (`synth_design -rtl`) đọc bộ hợp lệ, dừng bộ cấm ở `Synth 8-6058` với thông báo của check ✅; VCS: elaboration âm 10/10 (E7 của Gate 5) ✅ | `flow/probe/fatal_read.sh`; `work/explore/neg_elab.sh` của unit (`L1-cfg_status-full`) | 2026-12-01 |
| RD-20 | Unit RTL tại chỗ (RTL có sẵn, flow chỉ verify) | RTL của unit do agent sinh, hoặc do bộ chuyển style đổi từ RTL có sẵn (Phase 3R), theo rule v2. `rule_check.py` và các check style của inspection là bằng chứng. Flow cho DUT có sẵn vào qua adapter contract tới RTL; bộ chuyển style được để rule không hợp chưa đạt ✅ | `rtl_rule.md` 1.x cho RTL viết tay; RTL chỉ đổi khi có bug hoặc đổi chức năng | **IP** (bạn chọn hướng B của P5 ngày 2026-12-01). RTL của lõi (Block No. 1 tới 7) giữ nguyên từng byte: không Phase 3R, không chuyển style.<br>• `src/rtl/` của root là bản chép read-only; `make_root.py` và `flow_import.py` so sha256 với `digital/logical/`. Import không ghi RTL, record ghi `rtl_in_place`.<br>• `check_rtl_rules.py` vẫn kiểm các file này. `rule_check.py` của flow không làm cổng cho chúng.<br>• Không gán cho REQ nào các check style của inspection: `block_names`, `internal_names`, `localparam_names`, `rule_check`, `no_parameter`, `clock_reset_ports` (RD-3), `instances` (RD-2), `top_structural` (top của lõi có logic; flow để top chỉ nối dây). `lint_clean` dùng được: probe P5.1 đo 15/15 module lint `+lint=all,noVCDE` exit 0, 0 message ✅.<br>• Check gán có điều kiện (0.7, bạn duyệt ngày 2026-12-01): `clock_edges`, `one_clock_domain` chỉ cho unit một clock (`cl_ctrl`, `dl_ctrl`, `hs_datapath`, `ppi_out`); `no_reset_sync` không cho `timing_init`, `afe_adapter` (tạo reset theo thiết kế, HAS Table 4-3); `reset_all` chỉ khi mọi flop không reset có trong `no_reset_regs`, mỗi flop một lý do theo K4; `outputs_registered` chỉ khi HAS đòi output qua thanh ghi.<br>• `inspect_rtl.py` đọc được style của lõi qua 4 sửa (P5.2, bạn duyệt ngày 2026-12-01): parameter kiểu `int` (R7), hằng của package và tiền tố `pkg::`, sensitivity viết `or`, positive control chỉ cho các check unit dùng.<br>• Vẫn áp dụng: RD-12 (REQ-ID của IP), RD-16 (`src/reuse/`). Không áp dụng: RD-1 tới RD-11, RD-13 tới RD-15, RD-17 tới RD-19, vì chúng nói về RTL do flow viết | `make_root.py`, `flow_import.py --check` (sha256), `check_rtl_rules.py` (`L0-rtl-rules`), `L0-import` | 2026-12-01 |

## 3. Không đổi: hai bên cùng ý

| Chủ đề | Rule của flow | Luật của IP |
|---|---|---|
| Đồng bộ qua module riêng | CLK-01, CLK-02, HIE-07 | K5 [M]: chỉ qua `m_ftel_dphy_rx_sync`, `_tsync`, `_rst_sync`. Kit đưa các cell này vào `src/reuse/` dạng read-only, khoá bằng sha256 ✅ |
| Cell của lib và macro | NAM-09 `u_dont_touch_<function>` | Quy tắc PD `u_dont_touch*`; K12. Unit của flow không đặt cell clock (K12 chỉ cho `m_ftel_dphy_rx_byte_clk`) |
| Reset | RST-01, RST-02, SEQ-04 | K3, K4: assert bất đồng bộ, release đồng bộ; flop dữ liệu được bỏ reset khi có cờ valid |
| Cấm `initial`, `casex`, `defparam`, delay, latch, nối theo vị trí | P1 tới P4, P6, P7, P13 | P1 tới P4, P6, P7, F6 |
| Clock | P15, P16, SEQ-03 | K2, P12: không gate clock, không cạnh xuống (ngoại lệ chỉ ở Block No. 1, viết tay) |
| Sampler đặt tay, cấu trúc clock của Block No. 1 | Không áp dụng | Block No. 1 viết tay; P5 chỉ verify nó bằng flow, RTL không đổi (RD-20) |

## 4. Việc kéo theo cho P4 (không làm ở P3)

1. `digital/req_flow/check_rtl_rules.py` (`L0-rtl-rules`) quét cả `logical/`. Các file import từ flow sẽ vi phạm
   F2, F3, N6, N9, N13, R7, T1 theo các departure trên. Cần cho tool đó bỏ qua file có trong
   `verification/flow/import.json`, và chạy `rule_check.py` của flow trên chính các file đó, để không file nào
   thoát kiểm.

   **Xong** (S4 của P4, 2026-12-01; `rtl_rule.md` 1.8): `check_rtl_rules.py` bỏ qua file của record ở stage
   `imported`, in số file bỏ qua; P3a của req flow gọi cùng hàm nên cũng bỏ qua; `flow_import.py <unit> --rules`
   chạy `rule_check.py` của flow trên RTL đã import, trừ file sinh ra (test `L0-import`). Trên 3 file RTL của
   Block No. 8, luật của IP báo 186 finding, mỗi rule có dòng của nó ✅: F3 21 và T1 69 (RD-11), N2 23 và N9 1
   (RD-4, `LPARA_`), N6 9 (RD-2), N11 6 (RD-3), N13 11 (RD-5), R7 31 (RD-9), K5 5 (RD-17), T2 7 (RD-18), P10 3
   (RD-19). F2 không còn từ RD-10.
2. RD-12 (a): builder Phase 1 của Block No. 8 lấy REQ-ID của block từ `digital/req/structured_spec.json`.
3. RD-13 (b): mọi flow không phải mô phỏng phải define `FTEL_SIGNOFF` khi đọc file của flow. Nhưng `FTEL_SIGNOFF`
   còn chọn cell clock của lib SoC trong `m_ftel_dphy_rx_cg` và `m_ftel_dphy_rx_clk_inv` (K10) ✅. Vì vậy chỉ flow
   có lib SoC hoặc thay hai cell này mới define được cho cả filelist:
   - `syn/`: thêm vào define của `analyze`. Hai cell clock của `syn/` lấy từ `syn/cells/`, không rẽ nhánh theo
     define nào ✅, nên netlist trước và sau phải bằng nhau 🔍;
   - SpyGlass lint, CDC, RDC (mode `rtl`): đọc `logical/filelist.f`, tức `filelist_rtl.f` cùng hai cell clock ✅.
     Define cho cả filelist thì hai cell này gọi cell của lib SoC, mà mode `rtl` không nạp lib đó. Cần define
     riêng cho file của flow, hoặc chấp nhận đọc nhánh mô phỏng và giải trình từng message 🔍;
   - Vivado của `digital/fpga/`: mỗi script đọc danh sách file của nó, không qua `filelist_rtl.f` ✅. Define
     `FTEL_SIGNOFF` cho file của flow khi script đọc chúng 🔍.

   Quyết khi Block No. 8 vào `filelist_rtl.f`.
4. RD-3 cho Block No. 8: HAS ghi `pclk`, `presetn` (Bảng 5-3). Tên port của unit đi theo dòng duyệt của RD-3.

   **Xong:** unit là subordinate APB nên dùng `i_clk_apb`, `i_rst_n_apb` (PRT-02; `unit.json` `clock`, `reset`);
   inspection 4/4 PASS ở Gate 5 ✅. Tên của HAS (`pclk`, `presetn`) đến ở wrapper hoặc RX top khi tích hợp.
