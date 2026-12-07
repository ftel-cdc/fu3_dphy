# Plan: bước F, HAS digital v0.23 (sau Gate 5 của `cl_ctrl`, trước Gate 1 của `timing_init`), 2026-12-07

> - Repo `fu3_dphy`, nhánh `rx_top_verif` (= `dev` = `e19ec19`). Commit chỉ trên `rx_top_verif`; `dev` không đụng.
> - Ký hiệu: ✅ đã kiểm · ⚠️ ước lượng · 🔍 kiểm khi làm.
> - Bản này là repo copy của plan đã duyệt ngày 2026-12-07 (plan mode); §7 ghi trạng thái. Không commit, không push khi bạn chưa bảo.

## 0. Context

**Vì sao làm bây giờ.**
- Quyết định D10 của Gate 3a (5/5, bạn duyệt 2026-12-05) hẹn các errata vào HAS v0.23 **sau Gate 5 của `cl_ctrl`** (đã ký 2026-12-07) **và trước Gate 1 của unit lõi kế tiếp** (`timing_init`).
- Sau đó spec của `cl_ctrl` được sinh lại và so; record được refresh; `L1-cl_ctrl-full` chạy lại. **Nếu oracle đã ghi bị đổi thì mở lại Gate 3a.**

**Nguồn của nội dung** ✅. HAS v0.22 ở `af6b563`, chưa đổi từ đó.
- **8 erratum** của `ERRATA` trong `verification/cl_ctrl/flow/work/build_contract.py` (l.249 lúc lập plan). Do các agent không đọc RTL viết, bạn đã duyệt.

| # | Chỗ sửa trong HAS | Nội dung |
|---|---|---|
| 1 | Figure 4-4 (`figures/ftel_dphy_rx_cl_fsm.drawio`) | Bộ đếm settle (đếm từ lúc vào trạng thái, so sánh và bão hoà như Table 3-2); input `en` và cung `en`/reset về CL_INIT; byte-clock enable; ghi chú: ULPS entry bị hủy không bật cờ |
| 2 | §4.4 | "each exit takes effect at the next `core_clk` edge"; LP-11 ưu tiên hơn mọi lối ra, trừ ở CL_INIT |
| 3 | Table 4-3 (l.349), Table 5-6 (l.1161) | FSM giữ ở CL_INIT từ cạnh `core_clk` kế tiếp; `core_rst_n` là reset duy nhất; status toggle không thuộc phần giữ đó |
| 4 | l.1003 và Figure 5-8 (`wave_init.json5`) | `init_done` lên cùng cạnh với Stop state hoặc muộn hơn |
| 5 | §4.7, Table 5-9, **một dòng mới của Table 9-1, chủ là IP này** | Block No. 6 hạ `cl_init_done` (`dl_init_done`) chậm nhất ở cạnh đầu tiên lấy mẫu thấy enable High lại sau khi disable (và sau `force_rise`) |
| 6 | §4.10 (l.888), Table 5-4 (l.1102), Table 5-6 (l.1167), Table 6-1 (l.1289), Table 6-2 (l.1311, l.1318) | Đổi thành "aborted HS requests of the clock lane (CL_HS_RQST left on LP-10)", và một câu: HS request kết thúc bằng LP-11 không được đếm |
| 7 | §4.4, ghi chú Figure 4-1 (l.324, l.915) | "The outputs of Table 4-4 are registers"; ghi chú về trạng thái FSM khớp Table 4-2 và §4.10 |
| 8 | Chương 8 | Mục kiểm PPI mức IP khi init lại: `cl_stopstate` giữ 0 sau khi `cl_enable` lên, cho tới khi LP-11 đủ TINIT (l.825) |

- **Luật D6** (chỉ HS request bị hủy là sự kiện status) đã nằm sẵn trong erratum 1 và 6. Nó đóng N-5 của `rtl_notes` ở phía HAS.
- **E10:** record Phase 1 của `cl_ctrl` sửa ở lần build lại sau v0.23 (bước F6).
- **Bạn chọn thêm** (2026-12-07): sửa danh sách OPEN của ADR-001. §7 và Table 9-1 chưa liệt kê chênh lệch delay giữa LP-RX và HS-RX, dù Table 3-2 (l.295) đã đánh OPEN ADR-001. **Không** thêm mục glitch của chương 8, **không** thêm OPEN cho CL_HS_END.
- **REQ mới của v0.23:** loại khỏi phạm vi tag RTL, mỗi REQ một lý do (bạn chọn, như P5.3). **RTL không đổi.**

**Những gì đã đo** ✅
- `config_pkg` header ghi HAS v0.21; P2 bỏ qua dòng version (`same_package()`, từ P5.3), nên đổi version HAS không làm package cũ đi. `logical/*.sv` không đổi, nên sources hash của evidence L2 không đổi: **không cần chạy lại 507 run**.
- Một dòng Open Items mới thì REQ của dòng đó thành `open` (`derive_rules.py`), mà REQ `open` trong phạm vi thì CF-TAG đòi tag `// OPEN` trong RTL. Đưa vào exclusions thì không phải sửa RTL.
- `make_root.py <unit> --update` chạy lại builder Phase 1, 2, 3a trong root và so từng record với bản trong repo (`verification/flow/make_root.py`, l.40 lúc lập plan).
- `build_contract.py` có 127 trích dẫn dạng "l.NNN" theo dòng của v0.22 (chữ tự do, không tool nào kiểm). Sau v0.23 các số dòng này lệch.
- Spec RX top v0.3 có cùng câu "Aborted clock-lane request" (l.228, 421, 473, 475). Theo S11 (một tên cho một thứ), phải đổi theo.

## 1. Luật khi viết

- **Câu chữ chỉ lấy từ 8 erratum, từ luật D6 và từ danh sách ADR-001.** Không câu nào lấy từ RTL: tôi đã đọc RTL, nên chỉ chép quyết định, không thêm hành vi.
- **HAS đứng một mình** (S1):
  - không nhắc tới file, `rtl_notes`, hay mã nội bộ của Gate 3a (D1-D10, E10);
  - D-PHY chỉ nêu tên;
  - không có em/en dash; marker ⚠️ ✅ dùng như các bản trước.
- **Câu "HS request kết thúc bằng LP-11 không được đếm"** đặt ở §4.4, cạnh Table 4-4 (Block No. 2 định nghĩa sự kiện). §4.10 và chương 6 chỉ gọi tên sự kiện. Như vậy tập REQ của Block No. 8 không đổi. Đây là cách đặt câu, không đổi nội dung của erratum 6.
- **Chạm tới team khác** (kiểm từng mục, không quyết hộ):
  - *Team CSI*, erratum 4 ở l.1003 (dòng **[CSI]** C14, C16): chỉ nói lại điều §4.7 l.826-831 đã có (`init_done` là AND có thanh ghi của các lane đã init). Giữ nguyên "OPEN K6" và tag **[CSI]**; file câu hỏi cho CSI không đổi.
  - *Team CSI*, erratum 6: nghĩa của bộ đếm hẹp lại, nhưng Block No. 8 nằm ngoài wrapper và do phần mềm SoC đọc, không phải controller CSI (K3).
  - *Team AFE*: ADR-001 chỉ liệt kê điểm đã OPEN (câu A12 đã có).
  - *Team Tx, team FPGA*: không có gì.

## 2. Các bước

| Bước | Việc | Cổng: sai thì dừng và báo |
|---|---|---|
| **F0** | **Kiểm trước:**<br>• tree sạch, đang ở `rx_top_verif`, máy rảnh;<br>• ghi sha256 của `digital/logical/*.sv` làm mốc;<br>• root `$FTEL_RTL_WORK/{cl_ctrl,cfg_status}` có và khớp record (`flow_import --check`) | Sạch, `--check` PASS |
| **F1** | **Answer key trước khi sửa spec** (luật của `req_flow/README.md`): `EXPECTED["v0.23"]` trong `spec_inventory.py`, `open` +1 hoặc +2 (dòng Table 9-1 mới; ADR-001 nếu thêm dòng), các số khác giữ nguyên. Ghi lý do ở comment | `--selftest` trên v0.22 vẫn PASS |
| **F2** | **HAS v0.23** (`digital/doc/spec.md`):<br>• 8 erratum ở đúng chỗ của bảng §0;<br>• ADR-001 (§7, Table 9-1);<br>• dòng Revision v0.23 (liệt kê section đổi, "no change of function of the RTL"; ghi "bộ đếm abort chỉ đếm HS request bị hủy" như một chỉnh lời);<br>• **hình** (skill ftel-block-diagram, ftel-waveform): Figure 4-4 (drawio, render offline, nhìn PNG), Figure 5-8 (json5), ghi chú Figure 4-1 nếu nằm trong hình | `check_spec` 0, `check_figures` 0, `md2docx --validate` PASS (docx chỉ build local, `commit_docx: false`) |
| **F3** | **Spec RX top v0.4** (`top/doc/spec.md`): 4 dòng abort theo câu chữ của v0.23, dòng Revision | `L0-spec-top`, `L0-figures-top` PASS |
| **F4** | **Req flow resync** (README "Spec changed"):<br>• `spec_old.md` lấy từ HEAD; `P1` đổi tên thành `P1_v22`;<br>• `rebase_req.py --old-json`, ra worklist;<br>• sinh lại chỉ các mục trong worklist: câu trích nguyên văn, mục nói lại yêu cầu cũ mang `prev_req_id` để giữ id;<br>• `assemble_req.py`; `validate_req.py` 0 issue; `spec_inventory --selftest` v0.23;<br>• `rtl_scope.json`: REQ mới vào `exclusions`, mỗi REQ một lý do;<br>• `flow_check` P1, P2, P3a | 0 conflict; **không REQ nào RTL đang tag bị retire**; `rtm` cập nhật |
| **F5** | **Doc phía RTL:** `rtl_notes` N-5 và D-14 ghi "HAS v0.23 nêu rõ" (chỉ doc). `has_ports.py` (bảng §5.4 so với RTL); `flow_spec --check` 6/6 | PASS; `logical/*.sv` bằng mốc F0 |
| **F6** | **Refresh `cl_ctrl` theo D10:**<br>• `make_root.py cl_ctrl --update`, rồi xem diff từng record;<br>• **Phase 1 (builder của tôi):**<br>&nbsp;&nbsp;- REQ mới của Block No. 2: chọn, OUT_OF_UNIT hoặc NOT_PICKED, mỗi REQ một lý do (builder dừng nếu còn REQ chưa xếp);<br>&nbsp;&nbsp;- E10: REQ-092, 446, 477, 098 trích câu đã sửa của v0.23; các dòng D9 (REQ-086, 088, 090, 091, 093, 094) mang cờ ambiguity ghi rõ quyết định D9 (HAS không đổi cho D9);<br>• **Phase 2:** dự kiến không đổi;<br>• **Phase 3a: agent không đọc RTL** (resume tác giả 3a của Gate 3a, nếu không được thì agent mới cùng ranh giới đọc), rebuild contract:<br>&nbsp;&nbsp;(i) REQ mới được chọn thì map vào check/test đã có; chỉ thêm hành vi khi v0.23 thật sự đòi;<br>&nbsp;&nbsp;(ii) erratum 1-8 ghi "made in v0.23";<br>&nbsp;&nbsp;(iii) các trích dẫn "l.NNN" ghi rõ là dòng của v0.22, hoặc đổi sang v0.23;<br>&nbsp;&nbsp;(iv) đóng ghi chú E10.<br>• Tôi audit ranh giới đọc, rồi chứng minh oracle (kỳ vọng, check, test, SVA) bằng trước hay không, như script của `c957718`;<br>• Phase 5 chạy lại: `make regression mutation coverage inspection report dashboard`; `gate5_evidence` E6 đóng | **Dừng cho bạn:**<br>• Gate 1 phần delta (REQ mới, cờ E10);<br>• Gate 3a phần delta. **Nếu oracle đổi thì Gate 3a mở lại đúng như D10**, kèm diff;<br>• Gate 5: ký REQ mới, hoặc giữ chữ ký nếu tập REQ không đổi |
| **F7** | **Refresh `cfg_status`:**<br>• `make_root.py cfg_status --update`;<br>• diff dự kiến: revision, sha, số dòng, và chữ trích của các REQ Table 5-4, 6-1, 6-2 vừa đổi;<br>• chứng minh oracle không đổi (contract không trích chữ "aborted": 0 lần ✅);<br>• import lại (`--check`, `--rules`) | **Dừng cho bạn:** giữ Gate 5 của 2026-12-01 hay không (RUNBOOK §6 bắt hỏi lại khi chữ trích đổi) |
| **F8** | **Import và regress:**<br>• `flow_import` `cl_ctrl` và `cfg_status`, `--check`, `--rules`; chép `unit.json` của từng unit nếu đổi;<br>• regress full: tất cả L0 (17), `L1-flow-kit`, `L1-cfg_status(-full)`, `L1-cl_ctrl(-full)`, rồi `--tier smoke` (PATH `anaconda3/bin`) | Mọi test PASS; `logical/*.sv` bằng mốc F0; L2 không cần chạy lại (sources hash không đổi) |
| **F9** | **Ghi nhận:**<br>• `PLAN_P5_CORE` §9 thêm dòng "P5.4 F";<br>• `RUNBOOK` §6 nếu cách refresh có gì mới; memory.<br>**Commit chỉ khi bạn bảo**, đề xuất 2 commit:<br>(1) `docs:` HAS v0.23, RX top v0.4, answer key (ghi trong message), req flow, `rtl_notes`;<br>(2) `fix:` record của `cl_ctrl` và `cfg_status` refresh theo v0.23, kèm PLAN | |

## 3. File

- **Repo, sửa:**
  - `digital/doc/spec.md`;
  - `digital/doc/figures/ftel_dphy_rx_cl_fsm.{drawio,svg}`, `ftel_dphy_rx_wave_init.{json5,svg}` (cùng hình của Figure 4-1 nếu ghi chú nằm trong hình);
  - `top/doc/spec.md`;
  - `digital/req_flow/spec_inventory.py` (`EXPECTED`);
  - `digital/req/{structured_spec,rtm,rtl_scope,flow_state,conflicts_P*}.json`, `req/_work/` (P1, worklist);
  - `digital/doc/rtl_notes.md`;
  - `verification/{cl_ctrl,cfg_status}/flow/**` (record do import ghi);
  - `verification/flow/import.json`, `verification/PLAN_P5_CORE.md`.
- **Root (ngoài repo):** `$FTEL_RTL_WORK/{cl_ctrl,cfg_status}` (`--update`, Phase 5 của `cl_ctrl`).
- **Không đổi:** `digital/logical/**` (kiểm bằng sha), `digital/fpga/**`, testlist (trừ khi có gì mới).

## 4. Kiểm chứng end-to-end

- **Spec:** `check_spec` 0 và `check_figures` 0 cho cả hai HAS; docx `--validate` PASS; nhìn PNG của Figure 4-4 và 5-8.
- **Req:** `validate_req` 0; `spec_inventory --selftest` v0.23; P1, P2, P3a 0 conflict; mọi REQ mới có trong `rtl_scope` (exclusions có lý do); không id nào đang được tag bị retire.
- **Unit:** `make_root --update` ra diff đã phân loại hết; chứng minh oracle (bằng nhau, hoặc delta bạn đã duyệt); `L1-cl_ctrl-full` và `L1-cfg_status-full` PASS; `flow_import --check` PASS.
- **RTL không đổi:** sha256 của `digital/logical/*.sv` bằng mốc F0; `git diff --quiet origin/dev -- 22fdx/rx/digital/logical`.
- **Regress:** L0 17/17, L1, smoke.

## 5. Thời gian ⚠️

- F1-F3 (spec và hình): 3-4 giờ.
- F4: 1-2 giờ.
- F6: 2-4 giờ, cộng thời gian bạn duyệt các gate delta.
- F7: 30 phút.
- F8: khoảng 20 phút máy.

## 6. Độ tin cậy

- **HIGH:**
  - phạm vi (8 erratum, E10, ADR-001) và chỗ sửa trong HAS, đối chiếu từng dòng;
  - RTL không đổi, nên L2 không phải chạy lại;
  - cơ chế refresh (`make_root --update`), như lần `c957718`.
- **MED:**
  - số REQ mới và có REQ nào của Block No. 2 cần test mới hay không (chỉ biết sau F4, F6);
  - công vẽ Figure 4-4 (drawio vẽ tay, thêm 4 phần tử);
  - tác giả 3a còn resume được hay phải dùng agent mới.

## 7. Trạng thái (2026-12-07)

| Bước | Trạng thái |
|---|---|
| F0-F5 | ✅ Xong. HAS v0.23, RX top v0.4, answer key v0.23, req flow (536 REQ; REQ-549 tới REQ-556 mới, 6 REQ vào `exclusions` của `rtl_scope.json`), `rtl_notes` D-14 và N-5, block files. `logical/*.sv` không đổi. L0 full 26/26 PASS, có `L0-pd-dc` và `L0-pd-lec` (`20261207-140544-full-has-v023-l0`) |
| F7 | ✅ Xong. `cfg_status`: bạn giữ Gate 5 của 2026-12-01; `L1-cfg_status-full` PASS |
| F6 | ✅ Xong. Gate 1 delta: bạn duyệt 2026-12-07. Gate 2: giữ. Gate 3a delta 1 (contract revision 0.3, 4 dòng mới REQ-549 tới REQ-552, oracle không đổi): bạn duyệt 2026-12-07, kèm điều kiện đo REQ-550 ở Phase 5 |
| F6, REQ-550 | ✅ Probe ở port của adapter (13 test x 3 seed): `en` Low cùng LP-11 ở một cạnh có 385 lần ở CL_STOP và 0 lần ở 9 trạng thái còn lại. Delta 2: tác giả 3a (không đọc RTL) thêm phần có hướng vào TC-003 và một COVBIN; Y thêm vào bench; Gate 3a và 3b delta bạn duyệt 2026-12-07, revision giữ 0.3. Positive control: 9/9 lỗi bench cũ bỏ lọt, bench mới bắt. Nhãn REQ của bench cập nhật theo contract (chỉ nhãn). Phase 5: 13/13, mutation 78/78, 84/84 coverage point; probe 6 cạnh ở mỗi trạng thái trong 10 |
| F6, Gate 5 | ✅ Bạn ký lại 2026-12-07 ("tôi ký Gate 5 này") cho 44 REQ; `gate5_signoff.json` ghi danh sách REQ và giữ chữ ký cũ ở `previous`. Sửa kit (report chỉ ký REQ của record) để sau, plan riêng |
| F8 | ✅ Import `cl_ctrl` 43 file, `--check` và `--rules` PASS; testlist `L1-cl_ctrl(-full)` 44 REQ. Full L0 và L1 `20261207-155159-full-has-v023-f8` 31/31 PASS (có `L0-pd-dc`, `L0-pd-lec`); smoke `20261207-160835-smoke-has-v023-f8-smoke` 29/29 PASS; `logical/` bằng `origin/dev` |
| F9 | ✅ `PLAN_P5_CORE` §9 dòng "P5.4 F"; RUNBOOK §6 thêm 2 bài học, entry LOCK của RUNBOOK ghi lại riêng; memory. Commit chờ bạn bảo |
