# RULE_DELTA: rule của flow so với luật của IP, cho các unit làm bằng flow

| Mục | Giá trị |
|---|---|
| Phiên bản | 0.2 (2026-11-28): bạn duyệt cả 15 departure, RD-12 chọn (a), RD-13 chọn (b). 0.1 (2026-11-28): nháp, bước S5 của `verification/PLAN_FLOW_KIT.md` |
| So sánh | Rule file RTL v2 của flow (`$FTEL_RTL_RULE` trong design root, 74 rule và P1 tới P30) với `digital/doc/rtl_rule.md` 1.6, HAS `digital/doc/spec.md` v0.20 và quy tắc PD của fu3 |
| Áp dụng cho | RTL mà flow sinh rồi import vào `digital/logical/` hoặc `top/logical/` (`verification/flow/import.json`). RTL viết tay vẫn theo `rtl_rule.md` |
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
| RD-10 | `` `default_nettype `` | Không dùng trong RTL (TYP-03); net ngầm định do lint bắt | F2 [M], P5 [M]: `` `default_nettype none `` ở đầu, `wire` ở cuối | **Flow**. Net ngầm định do VCS `+lint` (Phase 5) và SpyGlass của IP (`L0-spyglass-lint`, khi unit vào `filelist_rtl.f`) bắt | `rule_check.py` TYP-03 | 2026-11-28 |
| RD-11 | Header | Project, Author, AI Flow, AI Flow Page, Date, Description (FIL-01) | F3 [M]: Module, Description, HAS, Clock domains, REQ-IDs, OPEN, Evolution History; copyright | **Flow**, cộng copyright FPT do import thêm; import ghi lại hai trường AI Flow ✅. Author là tên người, không có hậu tố `(user)`. Mục HAS và REQ truy vết qua spec của unit và record import, không qua header | `rule_check.py` FIL-01; `flow_import.py` | 2026-11-28 |
| RD-12 | REQ-ID trong tag | `REQ-nnn` đánh số theo unit (`schemas/structured_spec.json` của root) | T6 [M]: REQ-ID phải có trong `digital/req/structured_spec.json` (cả IP) | **IP**, phương án (a) bạn chọn: builder Phase 1 của unit lấy luôn REQ-ID của IP (`digital/req/structured_spec.json`) cho các requirement của block, nên tag khớp T6 và `regress.py rtm` không cần bảng ánh xạ. Schema của flow nhận `^REQ-[0-9]{3,}$`, REQ-ID của IP hiện là REQ-001 tới REQ-418 ✅; `mutate.py` đọc tag dạng `REQ-` cộng 3 chữ số ✅, đủ tới REQ-999. Không chọn: (b) số theo unit cộng bảng ánh xạ | `mutate.py` (đọc tag), `check_rtl_rules.py` T6 | 2026-11-28 |
| RD-13 | Macro mô phỏng | Nhánh mô phỏng nằm trong `` `ifndef <FLOW>_SYNTHESIS `` (SCP-03); import đổi thành `FTEL_SIGNOFF` ✅ | P2, P10: kiểm tĩnh và system task trong `` `ifndef SYNTHESIS ``; K10: `FTEL_SIGNOFF` chọn cell của lib SoC cho PD | **IP**, phương án (b) bạn chọn: giữ `FTEL_SIGNOFF`; import đổi macro của flow thành `FTEL_SIGNOFF` ✅. Flow PD của fu3 define nó ✅. Flow nào không define thì đọc nhánh mô phỏng, nhánh này được dùng P1, P2, P6, P14, P20, P27 (SCP-03) ✅. Các flow chưa define: `syn/` (`syn/tech.tcl` chỉ define tên cell) ✅, SpyGlass lint, CDC, RDC qua tool flow của IP (mode `rtl` không define gì; mode `signoff` vẫn define tên cũ `FPT_SIGNOFF`) ✅, tổng hợp Vivado của `digital/fpga/` ✅. Việc kéo theo ở §4. Không chọn: (a) đổi thành `SYNTHESIS` | `flow_import.py` `rewrite()` | 2026-11-28 |
| RD-14 | Viết tắt | Bảng NAM-08; tên do spec cố định giữ nguyên (NAM-02) | N15: chỉ các viết tắt HAS đã dùng | **Flow**: NAM-02 trước (tên tín hiệu của HAS giữ nguyên), NAM-08 cho phần còn lại | Review ở Phase 4 | 2026-11-28 |
| RD-15 | Độ dài tên, comment | NAM-07 tối đa 30 ký tự; CMT-05 dòng comment tối đa 100 ký tự | Không giới hạn | **Flow** (chặt hơn IP, không mâu thuẫn). Register file sinh ra hiện có 19 tên dài hơn 30 ký tự (finding F7 của `PLAN_FLOW_KIT.md` §6) | `rule_check.py` NAM-07, CMT-05 | 2026-11-28 |

## 3. Không đổi: hai bên cùng ý

| Chủ đề | Rule của flow | Luật của IP |
|---|---|---|
| Đồng bộ qua module riêng | CLK-01, CLK-02, HIE-07 | K5 [M]: chỉ qua `m_ftel_dphy_rx_sync`, `_tsync`, `_rst_sync`. Kit đưa các cell này vào `src/reuse/` dạng read-only, khoá bằng sha256 ✅ |
| Cell của lib và macro | NAM-09 `u_dont_touch_<function>` | Quy tắc PD `u_dont_touch*`; K12. Unit của flow không đặt cell clock (K12 chỉ cho `m_ftel_dphy_rx_byte_clk`) |
| Reset | RST-01, RST-02, SEQ-04 | K3, K4: assert bất đồng bộ, release đồng bộ; flop dữ liệu được bỏ reset khi có cờ valid |
| Cấm `initial`, `casex`, `defparam`, delay, latch, nối theo vị trí | P1 tới P4, P6, P7, P13 | P1 tới P4, P6, P7, F6 |
| Clock | P15, P16, SEQ-03 | K2, P12: không gate clock, không cạnh xuống (ngoại lệ chỉ ở Block No. 1, viết tay) |
| Sampler đặt tay, cấu trúc clock của Block No. 1 | Không áp dụng | Block No. 1 viết tay, không làm bằng flow |

## 4. Việc kéo theo cho P4 (không làm ở P3)

1. `digital/req_flow/check_rtl_rules.py` (`L0-rtl-rules`) quét cả `logical/`. Các file import từ flow sẽ vi phạm
   F2, F3, N6, N9, N13, R7, T1 theo các departure trên. Cần cho tool đó bỏ qua file có trong
   `verification/flow/import.json`, và chạy `rule_check.py` của flow trên chính các file đó, để không file nào
   thoát kiểm.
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
