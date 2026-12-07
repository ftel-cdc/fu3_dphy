# Plan P5 hướng B: Gate 5 cho lõi (Block No. 1 tới 7) trên RTL giữ nguyên (2026-12-01)

> - Repo `fu3_dphy`, nhánh `rx_top_verif`, HEAD 2e647a5 (đi trước origin 4 commit). `dev` không đụng tới.
> - Đây là bước P5 của plan tổng (`22fdx/rx/verification/PLAN_VERIF_FLOW.md` §4). Plan tổng để P5 tới P8 mỗi bước
>   một plan riêng; plan này là plan đó.
> - Bản này là repo copy của plan đã duyệt ngày 2026-12-01 (plan mode), bỏ tên lệnh của flow.
> - Ký hiệu: ✅ đã kiểm · ⚠️ ước lượng hoặc đề xuất · 🔍 kiểm khi làm. Không commit, không push khi bạn chưa bảo.

## 0. Context

**Vì sao.** P5 cũ đưa lõi qua bộ chuyển style của flow rồi mới làm Gate 5. Bạn hỏi việc đó có đụng lõi không, vì bản FPGA đang chạy tốt, rồi chọn **hướng B**:
- Gate 5 chạy trên RTL lõi giữ nguyên từng byte;
- chỉ bench, checker và record đi vào repo;
- RTL chỉ đổi khi có bug và bạn đồng ý.

Hướng này hợp quy tắc "RTL change only for bugs".

**Mục tiêu.** Mỗi block của lõi có bằng chứng Gate 5 riêng:
- contract lấy từ HAS;
- SVA và bench độc lập, không đọc RTL;
- mutation và coverage.

Những góc mà FPGA và L2 (TN1, TN2) không chạm tới (1 hay 2 lane, cấu hình, reset, đường lỗi) được kiểm ở mức block. Bản FPGA không bị đụng.

**Quyết định đã có** (bạn chọn B ngày 2026-12-01; điểm 1 tới 5, 5 là tốt nhất):

| Tiêu chí (trọng số) | A: chuyển style rồi Gate 5 | **B: Gate 5 trên RTL giữ nguyên** | C: hoãn P5 |
|---|---|---|---|
| Không đụng RTL đã test trên FPGA (0,30) | 2: đổi chữ, cần L2 full + LEC mỗi unit | **5**: sha256 bằng nhau | 5 |
| Hợp quy tắc "RTL change only for bugs" (0,20) | 1 | **5** | 5 |
| Bằng chứng mức block (0,30) | 5 | **5** | 1 |
| Công và máy (0,10) | 2: thêm 5 lần L2 full (khoảng 30 giờ máy) | **4**: thêm tool in-place, khoảng 1 ngày | 5 |
| Thay đổi cho FPGA và PD khi merge (0,10) | 1: build lại | **5**: không có | 5 |
| **Tổng** | 2,6 | **4,9** | 3,8 |

## 1. Sự kiện đã kiểm ✅

| # | Sự kiện | Nguồn |
|---|---|---|
| 1 | `origin/dev` = cf56c3d là tổ tiên của HEAD. Trong `digital/logical/`, HEAD chỉ khác dev ở các file mới của `cfg_status` và 2 dòng header của `ftel_dphy_rx_config_pkg.sv`. Block No. 1 tới 7 giống từng byte | `git diff --stat origin/dev..HEAD -- digital/logical` |
| 2 | Map block sang file, xem bảng dưới §1 | header của file; `m_ftel_dphy_rx.sv` 175-314 |
| 3 | Block No. 2 và Block No. 3 không nối trực tiếp với nhau: cả hai nhận `lp_state` từ Block No. 1. Một unit của flow chỉ có một top module (check `top_structural`); gom 2 + 3 sẽ cần một wrapper mà RTL không có | `m_ftel_dphy_rx.sv` 248-293; `inspect_rtl.py` |
| 4 | Số REQ theo block: No.1 62, No.2 28, No.3 62, No.4 86, No.6 15, No.7 10. Có 82 REQ "all" và 16 REQ "top" thuộc nhiều block. Block No. 5 có 7 REQ, là R2 và không được instance (`PARA_DESKEW_EN` 0) | `digital/req/structured_spec.json` |
| 5 | **HAS v0.21 chỉ có bảng port cho Block No. 8** (Table 5-3, 5-4). Block 1 tới 7 chưa có bảng giao diện. Contract và check `ports_match_spec` của flow cần bảng này (`spec/..._spec.md`, dạng `` | `x` | input | n | ``) | `grep '^**Table'` của HAS; `inspect_rtl.py` main |
| 6 | Flow cho phép DUT có sẵn: "Integrate the generated or converted DUT through a contract-to-RTL adapter"; bộ chuyển style "may leave incompatible style rules unmet"; "A style-conversion report is not Gate 5 evidence" | lệnh chạy cả flow, bước 4 và 6 (flow `b786e33`) |
| 7 | Phase 5 không bắt buộc rule style:<br>• `inspect_rtl.py` chỉ chạy các check mà `unit.json` gán cho từng REQ;<br>• `build_report.py` chỉ chặn REQ có inspection FAIL;<br>• `mutate.py` đọc `always_ff` và `always_comb`, bỏ file trong `skip_files` và `src/reuse/`.<br>Ngoại lệ:<br>• check `lint_clean` đọc `work/rtl/lint_*.rc` của nhánh RTL (`+lint=all`);<br>• positive control của inspection cài lỗi vào bản chép RTL, nên phải đo trên lõi 🔍 | `verif.mk` 76-135; `inspect_rtl.py` 331-339, 570-612, 625-690 |
| 8 | Lõi đã theo style gần với flow: `always_ff` có tên block, `reg_`, `i_`, `o_`. Nhưng lõi dùng `parameter`, nên check `no_parameter` không dùng được | `m_ftel_dphy_rx_lp_filter.sv` 37-84 |
| 9 | Tool hiện tại chỉ có import ghi RTL vào `logical/` (`flow_import.py`: `--check`, `--sources-only`, `--rewrite`, `--rules`). `make_root.py` chỉ mang RTL về root cho unit đã import. Chưa có mode "RTL tại chỗ" | argparse của hai tool |

**Map block sang file:**

| Block | Module (file trong `digital/logical/`) | Clock | Dòng |
|---|---|---|---|
| No.1 AFE Adapter | `afe_adapter`, `byte_clk`, `clk_act`, `hs_deser`, `lp_filter`; cell `cg`, `clk_inv`, `sync`, `rst_sync` | DDR, `rxbyteclkhs`, `core_clk` | khoảng 720 |
| No.2 Clock Lane Control | `cl_ctrl` | `core_clk` | 189 |
| No.3 Data Lane Control | `dl_ctrl`, `esc_decoder`; cell `sync` | `core_clk` | 424 |
| No.4 HS Receive Datapath | `hs_datapath`, `sync_search`, `eot`; cell `sync` | `rxbyteclkhs` (+ một crossing) | 680 |
| No.6 Timing & Init | `timing_init`; cell `rst_sync`, `sync` | `core_clk` (+ reset cho DDR và byte) | 333 |
| No.7 PPI Output Stage | `ppi_out`, không có flop | không có | 137 |

## 2. Phương pháp B

1. **RTL tại chỗ (in-place).**
   - `src/rtl/` của root là bản chép từng byte của các file của unit từ `digital/logical/`, read-only, ghi sha256.
   - Package và cell vào `src/reuse/` như RD-16.
   - Không có Phase 3R: không agent RTL, không bộ chuyển style.
   - sha256 được kiểm trước và sau Phase 5, và lúc import.
2. **Contract tới RTL qua adapter.** Bench nối contract với port của RTL bằng một adapter chỉ nối dây (bước 6 của flow). Port không khớp là lỗi.
3. **Luật.**
   - Lõi giữ `rtl_rule.md` 1.x; `check_rtl_rules.py` vẫn kiểm các file này (không bỏ qua như file import).
   - `rule_check.py` của flow không làm cổng cho unit in-place.
   - Inspection chỉ gán các check không phụ thuộc style. Không dùng `block_names`, `internal_names`, `localparam_names`, `rule_check`, `no_parameter`; dùng `lint_clean` chỉ khi probe cho thấy dùng được.
   - Ghi ở RULE_DELTA 0.6, RD-20.
4. **Import in-place.**
   - `flow_import.py` ghi bench, checker, adapter và record vào `verification/<unit>/`.
   - Với RTL: so root với `logical/` từng byte, chỉ ghi sha vào record (`rtl_in_place`), không ghi gì vào `logical/`.
   - `L0-import` kiểm sha đó. Sau này RTL lõi đổi (sửa bug, merge từ dev) thì `L0-import` fail, buộc chạy lại `L1-<unit>-full`.
5. **Độc lập** (đổi so với §3 của PLAN_VERIF_FLOW).
   - Phiên này đã viết và đọc RTL lõi, nên **Phase 3a cũng do một subagent riêng làm**. Agent đó chỉ đọc HAS, spec của unit và các record Phase 1 và 2.
   - Phiên này chỉ kiểm hình thức (`make unit-check`, schema).
   - 3b và 4 do một subagent khác, không đọc RTL, như P4.
6. **Bảng giao diện trong HAS (Phase 0).**
   - Tên, hướng, độ rộng, clock lấy từ port của RTL (sự kiện).
   - Ý nghĩa trích từ văn bản HAS đã có.
   - Không thêm hành vi nào từ RTL. Chỗ HAS im lặng thành OPEN item hoặc câu HAS mới do bạn duyệt.
7. **Finding.**
   - **"RTL sai"** (phân xử theo HAS, có log và trích HAS): dừng unit đó, báo bạn. Không sửa trong P5. Bạn chọn: loại REQ khỏi Gate 5 và mở bug, hoặc một plan sửa riêng (L2 full, báo team FPGA, merge sang dev do bạn làm).
   - **Luồng sửa nhỏ** (thêm 2026-12-07, sau finding D6 của `cl_ctrl`; bạn thấy plan riêng cho 1 dòng là quá nặng). Áp dụng khi đủ cả 4 điều kiện:
     - nguyên nhân đã chứng minh bằng thí nghiệm "what-if" trên bản chép trong `work/explore/` (bản sửa pass mọi test);
     - sửa vài dòng, không đổi port, timing hay giao diện;
     - đã đo được rằng các bench L2 không quan sát chỗ sửa;
     - bạn đồng ý ngay trong phiên.

     Khi đó: sửa trong `logical/` cùng `rtl_notes`, chạy `make_root --update`, Phase 5 chạy tiếp, smoke trước commit. L2 full và PD gộp vào full tier ở P5.10; merge sang `dev` và báo team FPGA do bạn làm, gộp một lần. Không đủ điều kiện thì làm plan riêng.
   - **HAS mơ hồ:** thành mục cho lần sửa HAS.
   - **Bench sai:** sửa trong bench, có evidence.

## 3. Unit và thứ tự (đề xuất)

Mỗi unit là một module top có sẵn. Không gom 2 + 3, theo sự kiện #3.

| # | Unit | Block | REQ | Lý do của thứ tự |
|---|---|---|---|---|
| 1 | `cl_ctrl` | No.2 | 28 | Nhỏ nhất, một clock: pilot cho tool in-place và cách làm |
| 2 | `timing_init` | No.6 | 15 | Nhỏ, chủ yếu `core_clk`; reset cho các domain khác |
| 3 | `dl_ctrl` | No.3 | 62 | Một clock; FSM và escape decoder |
| 4 | `ppi_out` | No.7 | 10 | Tổ hợp, rẻ |
| 5 | `hs_datapath` | No.4 | 86 | Lớn nhất về REQ; `rxbyteclkhs` cùng một crossing |
| 6 | `afe_adapter` | No.1 | 62 | Nhiều clock (DDR, byte, core), gần FPGA nhất. Làm cuối; probe ở P5.1 quyết có khả thi không |

**Ngoài các unit:**
- core top `m_ftel_dphy_rx.sv`, wrap, các cell;
- 82 REQ "all" và 16 REQ "top": ở lại L2 (TN1, TN2) và req flow;
- Block No. 5 (R2): không làm.

## 4. Các bước

| Bước | Việc | Cổng: sai thì dừng và báo | Ước lượng ⚠️ |
|---|---|---|---|
| P5.0 | **Ghi nhận:**<br>• chép plan này vào `verification/PLAN_P5_CORE.md`;<br>• `PLAN_VERIF_FLOW.md`: §3 sửa câu "lõi chuyển sang rule đó qua bộ chuyển style ở P5" thành B, và `rtl_rule.md` 1.x giữ cho lõi; §4 dòng P5; §5 bằng chứng giữ nguyên lõi là sha256;<br>• `RULE_DELTA.md` 0.6 thêm RD-20 (unit in-place, §2.3) | **Bạn duyệt RD-20** | 0,3 ngày |
| P5.1 | **Probe** (root nháp `$FTEL_RTL_WORK/_probe_p5`, repo không đổi), cho 6 unit:<br>• VCS compile tập file của unit đứng riêng, 0 message;<br>• `mutate.py` trên bản chép: số mutant theo file, lỗi parse;<br>• positive control của `inspect_rtl.py` với các check không phụ thuộc style;<br>• lint `+lint=all` (số message, `lint_clean` dùng được không). | Bảng đo đủ 6 unit; chỗ nào chặn thì báo trước khi viết tool | 0,5 ngày |
| P5.2 | **Tool in-place:**<br>• `make_root.py`: manifest có `rtl_in_place` thì chép file từ `logical/`, read-only, ghi sha;<br>• `flow_import.py`: RTL so sánh, không ghi; record `rtl_in_place`; `--check` kiểm sha;<br>• `check_rtl_rules.py` không bỏ qua file in-place; `--rules` không áp `rule_check` của flow cho chúng;<br>• selftest với lỗi cài sẵn: RTL trong root bị sửa thì import từ chối; `logical/` đổi sau import thì `--check` fail; file in-place vẫn bị `check_rtl_rules` kiểm;<br>• `toy_e2e` thêm biến thể in-place;<br>• LOCK ghi riêng từng entry | Selftest của từng tool PASS, lỗi cài sẵn bị bắt; `toy_e2e` PASS; smoke PASS | 1 ngày |
| P5.3 | **Phase 0 cho cả 6 unit:**<br>• HAS digital v0.22: một bảng giao diện cho mỗi unit (§2.6), OPEN item cho chỗ HAS im lặng;<br>• 6 block file `digital/doc/blocks/ftel_dphy_rx_<unit>.md` (manifest: `rtl_in_place`, `reuse`, `given`);<br>• req flow P1/P2/P3a chạy lại | `check_spec`, `check_figures` 0; docx `--validate` PASS; P1/P2/P3a 0 conflict; **Gate 0: bạn duyệt một lần cho cả 6 bảng** | 1,5 ngày |
| P5.4 tới P5.9 | **Mỗi unit theo thứ tự §3:**<br>• `make_root.py <unit>`; Phase 1, 2;<br>• 3a (subagent X, không đọc RTL);<br>• 3b và 4 (subagent Y, không đọc RTL);<br>• Phase 5 (`make dut-compile regression mutation JOBS=4 coverage inspection report dashboard`) và `gate5_evidence.md`;<br>• import in-place;<br>• testlist thêm `L1-<unit>` (smoke, full) và `L1-<unit>-full` (full);<br>• smoke; dòng trạng thái | • **Gate 1, 2, 3a, 3b: bạn duyệt**;<br>• dashboard eligible n/n, mutation ≥ 0,85;<br>• **Gate 5: chỉ bạn ký**;<br>• sha RTL bằng nhau trước và sau;<br>• smoke PASS | `cl_ctrl` 1,5; `timing_init` 1,5; `dl_ctrl` 2; `ppi_out` 1; `hs_datapath` 2,5; `afe_adapter` 3 ngày |
| P5.10 | **Đóng P5:**<br>• `PLAN_VERIF_FLOW` §8 dòng P5; README (số test L1); memory;<br>• **full tier trước khi push** (khoảng 5 giờ, lúc máy rảnh) | Full PASS; `git diff origin/dev -- <file của Block 1 tới 7>` chỉ còn các bản sửa của luồng sửa nhỏ, mỗi bản có mục evidence (§2.7) | 0,5 ngày + 5 giờ máy |

**Tổng:**
- Khoảng 15 ngày công ⚠️. A trước đây ước 12 ngày cộng 5 lần L2 full, nhưng chưa tính bảng giao diện của Phase 0.
- Token khoảng 15 triệu cho mỗi unit lớn (số của IP tham chiếu), tức khoảng 70 tới 90 triệu ⚠️.
- **Commit, chỉ khi bạn bảo:** `docs:` (P5.0, P5.3), `feat:` (P5.2), `feat:` từng unit.
- Mỗi unit có thể dừng sau Gate 5 để bạn quyết có làm unit tiếp không.

## 5. File chính

- **Mới:**
  - `verification/PLAN_P5_CORE.md`;
  - `digital/doc/blocks/ftel_dphy_rx_{cl_ctrl,timing_init,dl_ctrl,ppi_out,hs_datapath,afe_adapter}.md`;
  - `verification/<unit>/` (bench, checker, adapter, record; do import ghi).
- **Sửa:**
  - `verification/flow/{make_root.py, flow_import.py, unit_regress.py, LOCK.json, RULE_DELTA.md, RUNBOOK.md}` và `selftest/`;
  - `digital/req_flow/check_rtl_rules.py`;
  - `digital/doc/spec.md` (v0.22);
  - `verification/testlist.yaml`, `PLAN_VERIF_FLOW.md`, `README.md`.
- **Dùng lại:**
  - cả bộ Phase 5 (`verif.mk`, `mutate.py`, `run_mutation.py`, `cov_summary.py`, `inspect_rtl.py`, `build_report.py`, `gate5_dashboard.py`);
  - `unit_regress.py`; `flow_spec.py`; RD-16 (`src/reuse/`);
  - cách làm của P4 (`PLAN_CFG_STATUS.md` §3).
- **Không ghi vào:** mọi file RTL của `digital/logical/`.

## 6. Rủi ro

1. **Tool giả định style của flow** (lint `+lint=all`, positive control của inspection, parser của mutation với generate và mảng packed). P5.1 đo trước khi viết tool.
2. **Bảng giao diện lấy tên từ RTL** có thể kéo hành vi của RTL vào oracle. Chặn bằng ba lớp:
   - bảng chỉ có tên, hướng, độ rộng, clock;
   - hành vi lấy từ văn bản HAS;
   - 3a do subagent không đọc RTL; Gate 0 bạn duyệt.
3. **Tìm ra bug thật.** Có tác động FPGA, nên dừng và báo; sửa theo plan riêng; dev không đụng.
4. **Unit nhiều clock** (Block 1, một phần Block 4 và 6): bench của flow thường một clock. Block 1 làm cuối, có thể dừng nếu probe cho thấy không khả thi.
5. **Nhiều chỗ HAS im lặng** thành OPEN item: HAS sửa theo từng mục, bạn duyệt.
6. **Mutation sống sót do tham số** (`PARA_NUM_LANES`, ...): Phase 2 chọn cấu hình verify như P4.
7. **Máy dùng chung** (Vivado của người khác): mỗi lần một run nặng, kiểm RAM trước.

## 7. Kiểm chứng end-to-end

- **Mỗi unit:**
  - dashboard Gate 5 do bạn ký;
  - `L1-<unit>` và `L1-<unit>-full` PASS qua `regress.py`;
  - `flow_import --check` PASS.
- **RTL lõi không đổi:**
  - sha của record bằng `logical/`;
  - `git diff origin/dev` trên các file của Block 1 tới 7 chỉ còn các bản sửa có evidence (§2.7; `cl_ctrl`: 1 dòng, finding D6);
  - `check_rtl_rules` 0 vi phạm.
- **Tool:** selftest với lỗi cài sẵn; `toy_e2e` in-place.
- **Cuối P5:** smoke rồi full tier PASS; quét `L0-dash`, `L0-tokens`, `L0-names` 0.

## 8. Độ tin cậy

- **HIGH:** các sự kiện ở §1; B không đụng RTL (kiểm bằng sha); thứ tự unit theo kích thước và số clock.
- **MED:** tool Phase 5 chạy được trên style của lõi (chờ P5.1); ước lượng công và token.
- **LOW:** công cho `afe_adapter` (nhiều clock, gần AFE).

## 9. Kết quả

| Bước | Ngày | Kết quả |
|---|---|---|
| P5.0 | 2026-12-01 | Plan duyệt (plan mode). Repo copy này; `PLAN_VERIF_FLOW.md` §3, §4 dòng P5, §5, §6 mục 1 theo hướng B; `flow/RULE_DELTA.md` 0.6 thêm RD-20, **bạn duyệt ngày 2026-12-01**; entry LOCK của `RULE_DELTA.md` ghi lại riêng; `L0-flow-lock`, `L0-dash`, `L0-tokens`, `L0-names` PASS |
| P5.1 | 2026-12-01 | **Probe xong** (`flow/probe/core_probe.py`, kết quả ở `$FTEL_RTL_WORK/_probe_p5/probe.md` và `probe_patched.md`; `logical/` không đổi ở cả 6 unit, kiểm bằng sha256).<br>• **Lint** `+lint=all,noVCDE`, mỗi module là top: 15/15 module exit 0, 0 Error, 0 Warning, 0 Lint. Check `lint_clean` dùng được.<br>• **Mutation:** `mutate.py` chạy được trên cả 6 unit, package và cell ở `--skip`: `cl_ctrl` 80, `timing_init` 86, `dl_ctrl` 199, `ppi_out` 26, `hs_datapath` 282, `afe_adapter` 71 mutant; 0 dropped, 0 dòng không có site, 0 mutant không có REQ; bản mutant compile exit 0.<br>• **Inspection, tool như hiện tại:** `Design` dừng ở cả 6 unit (`NameError`), vì (1) regex `lp_values` chỉ đọc `parameter logic [..] X` (RD-8), không đọc `parameter int X` (R7 của IP); (2) hằng của package không vào namespace.<br>• **Inspection, vá trong bộ nhớ** (đọc `int`, nạp hằng của 2 package, bỏ `pkg::`; file tool không đổi): parser chạy được ở cả 6. Kết quả:<br>  - dùng được ở cả 6: `no_other_process`, `lint_clean`, `module_files`, `port_names`, `no_signed`; `no_foreign_instance` khi `hierarchy` khai các cell (probe để trống nên fail ở 4 unit);<br>  - `ports_match_spec`: chờ bảng giao diện của Phase 0;<br>  - `clock_edges`, `one_clock_domain`: fail vì flow so chuỗi `posedge clk, negedge rst`, lõi viết `or` (style). Sau khi coi `or` bằng dấu phẩy thì dùng được cho unit một clock (`cl_ctrl`, `dl_ctrl`, `hs_datapath`); không cho `timing_init` (reset nội `w_core_rst_n`) và `afe_adapter` (DDR, byte, core);<br>  - `reset_all`: fail ở `timing_init` (parser đọc reset của khai báo, block dùng reset nội), `hs_datapath` (`eot.reg_data`), `afe_adapter` (bộ chia của `byte_clk`, `reg_hs_word`): cần `no_reset_regs` có lý do theo K4, hoặc không gán;<br>  - `outputs_registered`: fail ở 4 unit (output qua dây hoặc logic tổ hợp); chỉ gán khi HAS đòi output qua thanh ghi;<br>  - `no_reset_sync`: `timing_init`, `afe_adapter` tạo reset theo thiết kế (Table 4-3); không gán cho hai unit này;<br>  - `top_structural`: fail ở cả 6 (top của lõi có logic); là kiến trúc của flow, cần thêm vào danh sách loại của RD-20;<br>  - 7 check style của RD-20: như dự kiến.<br>• **Lỗi của tool:** positive control cài lỗi cho mọi họ check, trái docstring của chính nó ("for the families of checks the unit uses"). Lỗi "instance renamed" của `instances` không bị bắt ở 4 unit, và inspection exit 1 dù unit không dùng check đó.<br>• **Hệ quả cho P5.2:** thêm `inspect_rtl.py` (4 sửa: `int`, package, `or`, control theo check dùng) vào danh sách tool; RD-20 thêm `top_structural` và điều kiện của các check trên. **Bạn duyệt ngày 2026-12-01** (4 sửa; RD-20 sửa theo ở `flow/RULE_DELTA.md` 0.7) |
| P5.2 | 2026-12-04 | **Tool in-place xong** (RTL tại chỗ, RD-20).<br>• **`inspect_rtl.py`**, 4 sửa đã duyệt: đọc `parameter int`; nạp hằng của 2 package (`package_values`), bỏ `pkg::`; coi `or` trong sensitivity như dấu phẩy; positive control chỉ cài lỗi cho họ check mà unit dùng. Đối chứng trên `cfg_status`: inspection theo REQ và design facts như cũ. Với tool thật, `Design` dựng được ở cả 6 unit của lõi.<br>• **`flow_import.py`**: manifest có `rtl_in_place` thì RTL của root được so từng byte với `<target>/logical/`, không ghi, sha256 vào record (`rtl_in_place`); `--check` kiểm sha đó; `--rules` báo luật của IP áp dụng; 2 package chỉ cho unit in-place. Selftest 29/29 (8 ca mới).<br>• **`make_root.py`**: unit in-place nhận RTL từ `logical/` từng byte và read-only, package và cell vào `src/reuse/`, filelist có package trước; unit đã import thì từng file phải bằng sha của record và manifest phải khớp record. Selftest 21/21 (9 ca mới, 6 lỗi cài sẵn).<br>• **`check_rtl_rules.py`**: không sửa code (chỉ bỏ qua `files` của record). Selftest thêm 1 ca, file trong `rtl_in_place` vẫn bị kiểm: 62/62. `digital/logical`: 22 file, 0 vi phạm.<br>• **`toy_e2e.py`**: thêm biến thể in-place, toy viết theo style lõi ở `flow/selftest/toy/in_place/` (package, `parameter int`, `or`). 54/54 bước, 29 của in-place: mutation 16/16, inspection 8 check với 5/5 lỗi cài sẵn bị bắt, `ports_match_spec` đọc độ rộng từ package; RTL sửa trong root thì import từ chối, `logical/` đổi sau Gate 5 thì `--check` fail. `L1-flow-kit` chạy cả hai biến thể (1 phút).<br>• **Phát hiện:** `unit.json` của unit in-place phải liệt kê 2 package trong `mutation.skip_files` (`mutate.py` từ chối file ngoài `src/rtl/` không được skip). Ghi ở `flow/RUNBOOK.md` §4.<br>• **LOCK** ghi riêng từng entry: `inspect_rtl.py`, `flow_import.py`, `make_root.py` (diff so với đúng nguồn đã ghi, tìm thấy trong lịch sử của kit), `flow_spec.py` và `unit_regress.py` (docstring), `RUNBOOK.md`. Lock PASS, 22 file, 2 NOTE cũ.<br>• **Smoke** `20261204-103255-smoke-p5-2`: 28/28 PASS.<br>• **Mở cho P5.3 (Gate 0):** regex port của `Design` chỉ đọc port khai báo `wire` hoặc `logic`; port kiểu typedef (`lp_state_t`, `cl_state_t`, `dl_state_t`, `cfg_timing_t`) ở `cl_ctrl`, `timing_init`, `dl_ctrl`, `afe_adapter` bị `ports_match_spec` bỏ sót |
| P5.3 | 2026-12-04 | **Phase 0 xong, Gate 0 bạn duyệt 2026-12-05.**<br>• **HAS digital v0.22 (draft):** §5.4 mới, Table 5-5 tới 5-10 (Block No. 1, 2, 3, 4, 6, 7), cột Signal, Dir, Width, Clock, From / to, Description. Tên, hướng, độ rộng, clock và đầu kia lấy từ port của RTL; ý nghĩa trích từ văn bản HAS. Quy ước ở đầu §5.4: tên không có prefix hướng; bit x là lane logic x (lane vật lý ở cổng AFE của Block No. 1); cột Clock là clock của thanh ghi lái tín hiệu, "async" khi một synchronizer nhận nó, "-" là clock hoặc hằng; line state {Dp, Dn}; mã FSM của Table 6-3; status toggle. Câu mới có ⚠️: thứ tự bit của line state, `force_rise` cao một chu kỳ, các trường bit của `cfg_timing`. §4.7: Block No. 6 cấp cả `eot_skip_bytes` cho Block No. 4. `check_spec` 0, `check_figures` 0, docx `--validate` PASS (145 (TBC), XSD PASS).<br>• **`flow/probe/has_ports.py`** (mới): kiểm các bảng với RTL (tên, hướng, độ rộng ở 1, 2, 4 lane, độ rộng kiểu typedef từ package, đầu kia theo net của `m_ftel_dphy_rx.sv`): 6 bảng, 154 port, 164 đầu kia, PASS; selftest 3 lỗi cài sẵn bị bắt.<br>• **6 block file** `digital/doc/blocks/ftel_dphy_rx_<unit>.md` (`rtl_in_place`, `reuse` có 2 package và cell): `flow_spec.py --check` 6/6 PASS.<br>• **`flow_spec.py`** (bạn chọn "Sửa flow_spec"): bảng pin có cột From / to thì port ghi "port of Table 5-x" và đầu kia thật thay cho chữ Pin, cả clock và reset; khoá theo pin và hướng (Block No. 7 có input và output cùng tên: lỗi của bản sửa đầu, thấy khi soát bảng `ppi_out`). Selftest thêm 1 ca, bắt được lỗi đó khi cài lại; spec của `cfg_status` sinh ra không đổi từng byte.<br>• **Req flow:** rebase 420 REQ giữ nguyên, REQ-189 (§4.7) sinh lại giữ id; delta v0.22 có 108 REQ, sinh tất định từ các bảng (`req/_work/gen_v22_delta.py`); assemble 528 REQ, 107 mới (REQ-442 tới REQ-548), 0 retired; `validate_req` 0 issue. `spec_inventory` v0.22 đăng ký sau khi sửa spec, như v0.21 (không bảng chấm điểm nào đổi). `req/rtl_scope.json`: 107 REQ của §5.4 vào `exclusions`, mỗi REQ có lý do (bạn chọn "Loại khỏi phạm vi tag"). P1, P2, P3a 0 conflict; P2 (bạn chọn "P2 bỏ dòng version"): package khác bản sinh lại đúng 2 dòng HAS revision, `same_package()` của `validate_config.py`, ca âm P2-3b.<br>• **LOCK** ghi riêng: `flow_spec.py` (adapted, diff 522 thành 552 dòng, thêm lý do P5.3), `probe/has_ports.py` (new). Lock PASS, 23 file, 2 NOTE cũ.<br>• **L0** `20261204-171458-full-p5-3-l0`: 16/17 PASS. `L0-req-selftest` FAIL, **lỗi có từ P4**: chạy lại trên nội dung HEAD a8158dc cũng FAIL đúng ca "P3a baseline run is clean". Bản chép nháp không mang record import, nên RTL `cfg_status` đã import bị kiểm theo `rtl_rule.md` 1.x. Ngoài phạm vi P5.3; cần sửa trước full tier của P5.10.<br>• **Sửa 2026-12-05** (plan riêng, bạn duyệt): P3a của `flow_check.py` đọc record import của chính cây nó kiểm (`paths()["import_record"]`, với cây thật đúng là `IMPORT_RECORD` của `check_rtl_rules.py`); bản nháp của selftest có bố cục như `22fdx/rx` (`<work>/digital`) và mang bản chép của record. 2 ca mới: P3a-0 (record của cây thật là record của `check_rtl_rules`), P3a-12 (bỏ record trong bản nháp thì RTL đã import bị CF-LINT). Selftest 31/31; lỗi cài sẵn (bỏ đối số record) làm ca baseline FAIL lại. P3a của cây thật không đổi: 0 conflict, `info` bằng nhau, `rtm` bằng `req/rtm.json` từng byte. L0 `20261205-104602-full-fix-l0-req-selftest` 17/17 PASS.<br>• **Còn mở:** input của P3a trong `flow_state.json` chưa có `import.json`; import thêm một unit qua bộ chuyển style sẽ đổi tập file bỏ qua mà P3a không báo drift. Unit in-place (P5.4 tới P5.9) không gây ra việc này |
| P5.4 `cl_ctrl` | 2026-12-05 | **Phase 1 và 2 xong. Gate 1 và Gate 2 bạn duyệt ngày 2026-12-05** (giữ giá trị 0).<br>• `make_root.py cl_ctrl`: worktree `dphy/cl_ctrl` tại `b786e33` (không push); RTL và 2 package read-only từng byte từ `logical/`.<br>• **Phát hiện ở Phase 0:** spec của unit không chép 6 câu quy ước đầu §5.4 (thứ tự bit {Dp, Dn} của line state, mã FSM, status toggle), nên bench không đọc RTL sẽ không biết LP-01 khác LP-10, và Phase 1 không chọn được REQ quy ước. Sửa bằng key có sẵn `links_section: "5.4"` của `flow_spec.py` cùng các mục `external` mà phần chép thêm nhắc tới; cả 6 block file lên v0.2 (bạn chọn sửa luôn 5 file kia). HAS không đổi; `flow_spec --check` 6/6 PASS, số port không đổi; 6 spec đều có câu {Dp, Dn}.<br>• **Phase 1** `work/build_structured_spec.py`: 40 REQ, giữ REQ-ID của IP (RD-12 a). Luật chọn: REQ của Block No. 2 có câu trích ở Part 2 tới 4 (32: REQ-084 tới 103, REQ-469 tới 480); quy ước §5.4 áp vào port của block (REQ-442, 444, 445, 446); ngữ cảnh Part 6 về clock, reset, crossing ở port (REQ-047, 057, 061, 063). `OUT_OF_UNIT` 8 (REQ-015, 224, 226, 229, 230, 255, 287, 337), `NOT_PICKED` 6 (REQ-443, 448, 481, 482, 129, 415), mỗi REQ một lý do; builder dừng khi một REQ chưa được xếp loại (2 lỗi cài sẵn bị bắt). 8 REQ bị flag, giữ nguyên.<br>• **Phase 2** `work/build_config.py`: không tham số, 1 cấu hình; `runtime_values`: `cfg_clk_settle_cyc` 33 (chính: coverage, mutation), 1, 255, 0, chỉ đổi khi `en` Low (REQ-057); luật là `rtl_rule.md` của IP (RD-20), đường dẫn tương đối.<br>• Record hợp lệ với schema, dựng lại giống từng byte; sau gate record chỉ đổi các trường gate. Scan và `L0-flow-selftest` 4/4 PASS (`20261205-140145-full-p5-4-blocks-v02`).<br>• **Phase 3a** (subagent riêng, không đọc RTL): bản nháp có 8 điểm mở. Hai vòng phản biện nghiêm, 4 agent; mỗi phương án có lý do, ảnh hưởng và câu giải thích sẵn. Bạn lấy kết quả thống nhất của vòng 2 làm quyết định (2026-12-05), không hỏi team CSI: D1 A, D2 A, D3 A, D4 NEW-2, D5 A (hold đồng bộ), D6 A, D7 NEW-1, D8 NEW-2 (kiểm theo từng port), D9 giữ "không thoát", D10 (a). Lỗi E1 tới E16 sửa; E10 hoãn tới lần build lại theo HAS v0.23 (sau Gate 5 của `cl_ctrl`, trước Gate 1 của unit lõi kế tiếp).<br>• **Encode:** tác giả 3a encode vào `decisions` và 10 nguồn `user_decision`. Kiểm hình thức 21/21, rebuild giống từng byte. 4 agent kiểm phần của mình: 7 chỗ lệch, sửa, cả 4 xác nhận; thêm 2 câu chữ. Audit ranh giới sạch ở mọi lượt. Tài liệu review ở `$FTEL_RTL_WORK/cl_ctrl/work/gate3a_review/` (không import). **Gate 3a duyệt 2026-12-05:** contract `approved`, chỉ các trường gate đổi.<br>• **Kit (D8, E12; plan riêng đã duyệt):** `inspect_rtl.py` đọc port có kiểu typedef; luật driver theo flop thật; key `registered_ports`; positive control cài trên port có tên, chỉ tính khi dòng của chính port đó fail; lệnh `selftest` 41/41 (file cũ fail 25/37). LOCK ghi riêng `inspect_rtl.py` (diff 54 thành 384 dòng, 9 lý do) và sha của `RULE_DELTA.md`, `RUNBOOK.md`; RULE_DELTA 0.8; RUNBOOK §6; `L0-flow-selftest` có `inspect_rtl`. Port của 6 top bằng `has_ports.py`: lần đầu 5/6 (file cũ 1/6), vì range của `i_cfg_lane_map` (`afe_adapter`) gọi hàm `f_lane_sel_w` của package mà `const()` không tính được (không có hàm, không có `?:`). **Sửa 2026-12-07:** `const()` đọc `?:` (lồng, kết hợp phải); `package_values()` đọc hàm hằng một lệnh `return` của package; hàm dạng khác vẫn unresolved. Kết quả 6/6, 154 port; `f_lane_sel_w` ra 1, 1, 2 ở 1, 2, 4 lane, khớp SV; 3 ca mới fail trên bản trước khi sửa. Regress `20261205-174829-full-p5-4-kit-registered-ports` 3/4 PASS: `L1-cfg_status-full` FAIL. **Nguyên nhân (đo 2026-12-07):** record của `cfg_status` trích HAS theo revision, sha256 và số dòng; HAS v0.22 (af6b563) đổi sha và đẩy dòng lệch 1 tới 2. Body spec của unit bằng record (`sha256_body` 3c69735b); dựng lại thì chỉ khác 3 trường revision/sha và 57 số dòng trích, không giá trị nào khác. Có từ af6b563, vì commit đó không chạy tier full. **Sửa 2026-12-07** (bạn chọn refresh, giữ Gate 5 của 2026-12-01): `make_root.py cfg_status --update`, import lại (`--check` 44 file PASS, `--rules` 0 finding); repo chỉ đổi 3 record và `import.json` (sha của 3 record, `spec.sha256`; `sha256_body`, gates, results giữ nguyên); so với HEAD chỉ đổi revision/sha và 57 số dòng trích (lệch 1, 2, 155), chữ câu trích và mọi trường khác giữ nguyên. RUNBOOK §6 thêm 1 gạch: commit đổi HAS phải chạy `L1-<unit>-full` của mọi unit đã import. Regress `20261207-101036-full-p5-4-cfg-status-refresh` 9/9 PASS (scan, lock, selftest, import, kit, `L1-cfg_status`, `L1-cfg_status-full` 14/14 bước).<br>• `unit.json` và Makefile của root (phần RTL-facing: 1 module, clock `i_core_clk`, reset `i_core_rst_n`); `make unit-check` PASS.<br>• **Phase 3b và 4 xong 2026-12-07** (subagent riêng, không đọc RTL; dừng giữa chừng vì giới hạn usage, rồi resume): contract shell, checker `cl_ctrl_sva` 481 dòng (SVA-001 tới 012), bench `tb_cl_ctrl` 1044 dòng (reference model, model Block No. 6 trễ 0/1/2 cạnh), 13 test. `sva-compile` và `tb-compile` 0 lỗi; giữ 1 warning gcc của stub DPI, giống `cfg_status`. Self-check trên model hành vi viết từ contract: 39/39 PASS (3 seed); 28/28 lỗi cài bị bắt; 83/83 coverage point đóng. Audit ranh giới 90 tool call sạch. Báo cáo ở `$FTEL_RTL_WORK/cl_ctrl/work/gate3b_review/` (không import). 10 điểm mở, không điểm nào đổi verdict trên thiết kế đúng.<br>• **Gate 3b duyệt 2026-12-07**, giữ cả 10 cách đọc của báo cáo (`unit.json` `report.gate_3b_at`); các điểm đó vào `work/gate5_evidence.md` ở Phase 5, như `cfg_status`.<br>• **Phase 5 (2026-12-07, plan duyệt):** file phía RTL do phiên này viết, Y không thấy: `dut_adapter.sv` (chỉ nối dây và 2 cast `lp_state_t`, `cl_state_t`), `filelist_adapter.f`, `cm_hier.cfg`, `rtl.mk` (recipe chép nguyên từ `cfg_status`, 1 module). Lint 0, `dut-compile` 0 lỗi.<br>• **Finding D6:** regression đầu trên RTL sha256 31dec311 fail 6/13 (tc_001, 002, 003, 009, 011, 013), chỉ SVA-008 và SVA-009, mọi dòng scoreboard là `sts_abort_tgl`. Nguyên nhân duy nhất: `w_abort` đảo toggle ở mọi lần vào CL_WAIT, cả khi ULPS entry bị hủy; HAS (Table 4-4: "status flag" chỉ ở dòng CL_HS_RQST; lịch sử v0.4, v0.6) và D6 chỉ tính HS request bị hủy; `rtl_notes` D-14/N-5 đã đọc câu chung "aborted clock-lane request" thành cả hai. Đối chứng: bản nháp sửa 1 dòng trong `work/explore` 13/13, `src/rtl/` không đổi; RTL trước khi sửa (từ git c957718) fail đúng 6 test đó. Bench L2 (TN1, TN2a, TN2b, `tb_afe_adapter`) để hở port toggle (đo).<br>• **Bạn quyết 2026-12-07:** sửa thẳng 1 dòng, không plan riêng ("sửa có 1 dòng rtl thôi mà cũng phải lập plan"); quy trình thêm luồng sửa nhỏ §2.7 và cổng P5.10 tương ứng. `m_ftel_dphy_rx_cl_ctrl.sv` 31dec311 thành 250f6e2e (dòng `w_abort` và comment), `rtl_notes` D-14 viết lại, N-5 đóng; root nhận file qua `make_root.py cl_ctrl --update`, record Phase 1 tới 3a không đổi (sha256). Chỉ toggle, cờ `cl_abort` và bộ đếm `CNT_CL_ABORT` của Block No. 8 đổi (ULPS entry bị hủy không còn được đếm); PPI và output AFE không đổi.<br>• **Sau sửa:** regression 13/13; coverage 39 run (seed 1, 2, 3): condition 100, toggle 168/168, FSM 100, line 98,15 và branch 96,43 (lỗ duy nhất là `default` của case trạng thái kế, không xảy ra được: thanh ghi chỉ nhận 11 mã). Mutation 80, giết 78 (raw 0,975); 2 mutant sống (74, 75: giá trị reset của bộ đếm settle, dòng 172) tương đương "a value reloaded before it is read", vẫn sống khi `-xprop=tmerge`, ghi ở `mutation_equivalent.json`; điểm 78/78 (global 1,0). Inspection 16 REQ PASS, `outputs_registered` 8 port, control 4/4 bị bắt, `o_sts_state` trong `not_verified` (D8).<br>• **Lỗi tool thấy trên đường:** inspection đếm 17 flip-flop thay cho 20, vì thanh ghi có kiểu enum của package tính là 1 bit. Sửa `declarations` của `inspect_rtl.py` (độ rộng kiểu nhân số chiều packed; kiểu lạ thì unresolved); selftest 42/42, ca mới fail trên bản trước; trên 6 unit lõi chỉ `cl_ctrl` (17 thành 20) và `dl_ctrl` (23 thành 28) đổi, không verdict nào đổi. LOCK ghi riêng entry `inspect_rtl.py` (diff 405 dòng, 10 lý do); lock PASS.<br>• **Gate 5 bạn ký 2026-12-07** ("tôi ký Gate 5 của cl_ctrl"), không loại REQ nào; Phase 6 ghi là chạy ở syn/ và PD của IP trong full tier P5.10. Evidence E1 tới E6 ở `work/gate5_evidence.md`; dashboard 40/40 eligible và signed off.<br>• **Import:** `flow_import.py cl_ctrl` 40 file, `rtl_in_place` sha 250f6e2e, `--check` và `--rules` PASS; `verification/cl_ctrl/flow/unit.json` chép tay từ root (repo giữ file này, RUNBOOK §1). Testlist thêm `L1-cl_ctrl` (smoke, full) và `L1-cl_ctrl-full` (full), 40 REQ. Regress `20261207-105613-full-p5-4-cl-ctrl-gate5c`: `L1-cl_ctrl` 7/7 bước, `L1-cl_ctrl-full` 12/12 bước, kết quả bằng record import; scan và `L0-import` PASS (`20261207-105605`); `L1-cfg_status-full` PASS (`20261207-105309`). Smoke `20261207-105652-smoke-p5-4-cl-ctrl-smoke` 29/29 PASS.<br>• **Còn mở:** bước F (HAS v0.23: errata D4, D6, E10, luật "chỉ HS request bị hủy" của finding D6, đóng N-5 trong HAS), plan riêng, trước Gate 1 của `timing_init`; full tier P5.10 (L2 full, PD) với bản sửa; merge sang `dev` và báo team FPGA: bạn quyết |
| P5.4 F | 2026-12-07 | **HAS v0.23 xong** (plan riêng `PLAN_HAS_V023.md`, duyệt 2026-12-07 trong plan mode).<br>• **HAS digital v0.23:** 8 erratum của Gate 3a và luật D6 (chỉ HS request bị hủy, CL_HS_RQST rời trên LP-10, là sự kiện status; §4.4, §4.10, Table 5-4, 5-6, 6-1, 6-2); K9 mới (Table 9-1, chủ là IP này); danh sách OPEN của ADR-001 thêm chênh lệch delay LP-RX và HS-RX; Figure 4-1, 4-4, 5-8 sửa. RX top v0.4 (4 chỗ cùng câu). Answer key v0.23 ghi trước khi sửa spec. Req flow: 536 REQ, REQ-549 tới REQ-556 mới, 17 REQ viết lại giữ id, 6 REQ mới vào `exclusions` của `rtl_scope.json`; P1, P2, P3a 0 conflict. `rtl_notes` D-14 và N-5; block files thêm K9. **RTL không đổi** (`logical/` bằng `origin/dev`).<br>• **`cfg_status`:** refresh theo v0.23, bạn giữ Gate 5 của 2026-12-01.<br>• **`cl_ctrl`:** Phase 1 dựng lại (44 REQ, REQ-549 tới REQ-552 mới, cờ E10 cho REQ-446 và các dòng D9); Gate 1 delta bạn duyệt, Gate 2 giữ. Contract revision 0.3, delta 1 (4 dòng mới map vào check và test có sẵn, oracle không đổi): Gate 3a bạn duyệt, kèm điều kiện đo REQ-550 ở Phase 5. Probe ở port: `en` Low cùng LP-11 có 385 cạnh ở CL_STOP và 0 ở 9 trạng thái kia. Delta 2: TC-003 thêm phần có hướng cho 10 trạng thái và một COVBIN mới (tác giả 3a và Y, không đọc RTL); Gate 3a và 3b delta bạn duyệt; positive control: 9/9 lỗi bench cũ bỏ lọt, bench mới bắt. Nhãn REQ của bench cập nhật (chỉ nhãn, chứng minh bằng phép so sau khi bỏ token REQ). Phase 5: 13/13, mutation 78/78, 84/84 coverage point, probe 6 cạnh mỗi trạng thái. **Gate 5 bạn ký lại 2026-12-07** ("tôi ký Gate 5 này") cho 44 REQ; record ghi danh sách REQ (E8: chữ ký trước không có danh sách). Import 43 file, `--check` và `--rules` PASS; testlist 44 REQ.<br>• **Regress:** L0 `20261207-140544-full-has-v023-l0` 26/26; full L0 và L1 `20261207-155159-full-has-v023-f8` 31/31 (có `L0-pd-dc`, `L0-pd-lec`); smoke `20261207-160835-smoke-has-v023-f8-smoke` 29/29. RUNBOOK §6 thêm 2 bài học (ký lại Gate 5 khi tập REQ đổi; đo REQ mới bằng probe ở port), entry LOCK của RUNBOOK ghi lại riêng.<br>• **Còn mở:** sửa kit để `build_report.py` chỉ ký các REQ có trong record (plan riêng); comment trên các khối property của checker còn danh sách REQ của revision 0.2 (không tool nào đọc); Gate 1 của `timing_init` |
