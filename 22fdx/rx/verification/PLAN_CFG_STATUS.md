# Plan P4: unit đầu `cfg_status` (Block No. 8) qua flow (2026-11-28)

> - Repo `fu3_dphy`, branch `rx_top_verif`, HEAD `adf4db0` (đã push lên `origin/rx_top_verif`). `dev` không đụng tới.
> - Đây là bước P4 của plan tổng đã duyệt (`22fdx/rx/verification/PLAN_VERIF_FLOW.md` §4). Plan này chỉ thêm chi tiết,
>   và xử lý điểm dừng mà plan tổng đã báo trước (§6 rủi ro 2: generator CSR lệch HAS thì dừng, đưa phương án).
> - Bản này là repo copy của plan đã duyệt ngày 2026-11-28 (plan mode), bỏ tên flow, tên generator và tên IP tham chiếu.
> - Ký hiệu: ✅ đã kiểm · ⚠️ ước lượng hoặc đề xuất · 🔍 kiểm khi làm.

## 0. Context

**Vì sao.** Block No. 8 (`m_ftel_dphy_rx_cfg_status`) là unit đầu tiên đi qua flow. Kết quả cần có:
- RTL nằm trong `digital/logical/`, có Gate 5 do bạn ký;
- bench của unit nằm trong `verification/cfg_status/` và vào testlist ở level L1;
- bản viết tay ở S2 được đem so, rồi xoá.

Probe ở P3 cho thấy register file do generator sinh ra lệch HAS ở 9 điểm (F1 tới F9).

**Quyết định của bạn (2026-11-28):** "trong checkout của flow có bộ generator chuẩn, cứ dùng thôi, nên dùng công cụ có sẵn, rồi thiếu gì thì sửa RTL một tí là được".
- Generator đã probe ở P3 chính là bộ chuẩn đó: nằm trong checkout của flow, bản 3.4, commit `ab26e96` ✅.

**Cách mình hiểu chữ "sửa RTL":**
- Phần thiếu được bù bằng glue nằm trong module của unit, do agent RTL viết.
- File sinh ra không bao giờ bị sửa tay, vì ba lý do:
  - nó được sinh lại từ register map;
  - nó được khoá bằng sha256 khi đưa vào root;
  - mutation bỏ qua nó.
- Riêng F1 thì không glue nào bù được: một wait state không thể bỏ từ bên ngoài. Vì vậy HAS theo generator ở điểm này, như IP tham chiếu đã làm (HAS của IP đó ghi một wait state, 3 chu kỳ mỗi transfer ✅).

**Đã kiểm ✅:**

| # | Sự kiện | Nguồn |
|---|---|---|
| 1 | Bus APB của Block No. 8 do SPI subordinate (Block No. 4 của RX top) điều khiển. Đó là phần của mình, không team nào khác dùng bus này | HAS top §4.6; ADR-005 |
| 2 | Generator 3.4 có tuỳ chọn "Register Event Sideband": xung `o_reg_wr_en`/`o_reg_rd_en` một chu kỳ, kèm địa chỉ, cho các lần ghi đã nhận vào thanh ghi có field ghi được. Generator không có tuỳ chọn bỏ wait state | README của generator |
| 3 | Field W1C có cặp port `i_hw_wdata_*`/`i_hw_we_*` cho mỗi field. Ưu tiên phần cứng tính theo field, nên tách field theo bit thì ưu tiên tính theo bit | RTL sinh ra ở `verification/work/csr/`; probe F3 |
| 4 | `rule_check.py` đọc mọi `src/rtl/*.sv`, gồm cả file sinh ra, nên 19 tên dài (F7) sẽ thành finding ở Phase 3R | `flow/rule_check.py` dòng 33 |
| 5 | Có 35 REQ của Block No. 8: REQ-008, 029, 054, 055, 057; 210 tới 216 (trừ 213); 393 tới 416. REQ-211 là R2 (`deskew_bypass`) và ra khỏi unit. REQ-299 là câu hỏi cho team CSI, không thuộc RTL | `digital/req/structured_spec.json` |
| 6 | Port của wrapper: 8 `i_dphy_rx_cfg_*` và 9 `o_dphy_rx_sts_*`. Mỗi lane của `lane_map` rộng `f_lane_sel_w(N)` bit (bằng 1 khi N ≤ 2). Wrapper không có port `deskew_bypass` (R2, `C_DESKEW_EN` = 0) | `m_ftel_dphy_rx_wrap.sv` dòng 86 tới 117 |
| 7 | `PARA_NUM_LANES` chỉ nhận 1, 2 hoặc 4. `PARA_CNT_WIDTH` ghi "Configurable", không có dải, trong khi layout của `CNT_*` chỉ có 8 bit mỗi lane | HAS Bảng 3-1 hàng 1 và 12; Bảng 6-1 |
| 8 | Bản viết tay của S2 nằm ở `$FTEL_RTL_WORK/_handwritten/` (1 file RTL, 1 patch, README), ngoài mọi design root | `ls` |

## 1. Từng finding và cách xử lý

| # | Lệch | Xử lý | Ở đâu | REQ đổi |
|---|---|---|---|---|
| F1 | 3 chu kỳ mỗi lần truy cập | **HAS theo generator:** `pready` Low một chu kỳ, mỗi lần truy cập 3 chu kỳ. Câu về chu kỳ ghi và chu kỳ đọc lấy từ số đo của probe. HAS top: §4.5 sửa theo; SPI manager (§4.6) chờ `pready` | HAS digital §5.3; HAS top §4.5, §4.6 | 401, 404, 405 |
| F2 | `paddr[1:0]` không bị bỏ qua | Glue buộc `paddr[1:0]` = 0 trước khi vào generator. HAS giữ nguyên | glue | không |
| F3 | W1C ưu tiên theo field | Register map tách `STS_STICKY` thành field 1 bit cho mỗi lane (25 field). Bảng 6-2 vẫn ghi nhóm 4 bit; `csr_gen --check` ánh xạ hai cách ghi | regmap, `csr_gen.py` | không |
| F4 | Không có sự kiện ghi để clear counter | Bật Register Event Sideband. Glue clear counter của các bit được ghi 1 vào `STS_STICKY`, đúng ở chu kỳ có xung ghi. Probe đo xem xung có trùng cạnh cập nhật field không 🔍 | regmap, glue, probe | không (nếu trùng cạnh) |
| F5 | Không có tham số lane | Field RO và W1C của lane ≥ N đọc 0 vì input của chúng buộc 0. Riêng `CFG_LANE` có mask khi đọc. `lane_map` chỉ giữ `$clog2(N)` bit mỗi lane (0 bit khi N = 1), các bit còn lại đọc 0. HAS ghi reset theo N: 0xE4 khi 4 lane, 0x04 khi 2, 0x00 khi 1 | HAS chương 6, glue | 408, 413 |
| F6 | Có port APB4 ngoài Bảng 5-3 | Glue buộc: `i_clk_reg` = `pclk`, `i_rst_n_reg` = `presetn`, `pstrb` 4'hF, `pprot` 0, `i_protect_en` 0, `i_slverr_en` 0, `PARA_ASYNCHRONOUS` 0 | glue | không |
| F7 | 19 tên dài hơn 30 ký tự | **RD-16 mới (bạn duyệt cùng plan này):** `rule_check.py` bỏ qua file GIVEN của `src/rtl/` khi sha256 của file khớp record của root, và in tên các file đã bỏ qua. File sinh ra được kiểm bằng `csr_gen` `check_csr`, probe và regression của unit | `flow/rule_check.py`, RULE_DELTA 0.3 | không |
| F8 | Bảng 6-2 không có dòng cho `CNT_*` | Thêm 7 dòng. Field của lane x ở bit 8x+W-1 tới 8x, với W = `PARA_CNT_WIDTH`. `PARA_CNT_WIDTH` có dải 1 tới 8; glue nối counter W bit vào field 8 bit | HAS Bảng 3-1, 6-2 | 393, 411 |
| F9 | `deskew_bypass` không có trong chương 6 | Chương 6 ghi: R1 không có field này (R2, REQ-211). Unit không làm REQ-211 | HAS chương 6 | không |
| #1 | HAS không có bảng port `cfg_*`/`sts_*` | Thêm Bảng 5-4 "Ports of Block No. 8 besides the APB": 8 `cfg_*`, 9 `sts_*`, `phy_core_rst`, `cl_enable`, `dl_enable_x`, kèm độ rộng theo N và W. `flow_spec` cần bảng này | HAS §5.3 | 407 |

Cả hai HAS đều đổi theo kiểu "text first": sửa câu chữ, rồi sửa hình nếu hình có ghi số chu kỳ 🔍.

## 2. Unit (đưa vào block file, agent RTL viết theo spec)

- **Top `m_ftel_dphy_rx_cfg_status`:**
  - port APB theo RD-3 (`i_clk_apb`, `i_rst_n_apb`, `i_apb_*`, `o_apb_*`);
  - port của Bảng 5-4;
  - tham số `PARA_NUM_LANES`, `PARA_CNT_WIDTH` (RD-6: không dùng package).
- **GIVEN, read-only:** file register sinh ra `m_ftel_dphy_rx_csr` và `m_ftel_dphy_rx_csr_sync`. Cell của IP: `m_ftel_dphy_rx_sync` và `m_ftel_dphy_rx_rst_sync`.
- **Glue và logic sự kiện:**
  - các xử lý F2, F4, F5, F6;
  - nửa đích của toggle cho 6×N + 1 sự kiện;
  - clear nửa đích khi `phy_core_rst` hoặc lane bị tắt (REQ-394, 396 tới 398);
  - set cờ sticky qua `hw_we` của từng bit;
  - counter bão hoà (REQ-215);
  - giữ qua reset của lõi (REQ-400).
- **Theo RD-13 (b):** Block No. 8 nằm ngoài wrapper và chưa vào `filelist_rtl.f` (việc tích hợp thuộc P6). Vì vậy P4 không phải sửa define của `syn/` hay SpyGlass.

## 3. Các bước

| Bước | Việc | Cổng: sai thì dừng và báo | Ước lượng ⚠️ |
|---|---|---|---|
| S0 | **Phase 0** (phiên này):<br>a. regmap + `csr_gen.py`: setting Event Sideband, tách bit của `STS_STICKY`, port kỳ vọng mới trong `check_csr`; selftest thêm 2 lỗi cài sẵn; ghi lại entry LOCK kèm lý do;<br>b. probe thêm 3 mục: W1C theo bit, xung ghi so với cạnh cập nhật field, `rule_check` trên file sinh ra (đếm theo rule);<br>c. `rule_check.py` bỏ qua file GIVEN (F7): lỗi cài sẵn là file GIVEN bị sửa thì vẫn bị kiểm; RULE_DELTA 0.3 thêm RD-16;<br>d. HAS digital v0.21 theo §1; HAS top v0.3 (§4.5, §4.6); req flow P1/P2/P3a chạy lại có state, resync các REQ đổi;<br>e. block file `digital/doc/blocks/ftel_dphy_rx_cfg_status.md`: manifest và phần thiết kế | • `csr_gen --check` PASS; selftest PASS;<br>• probe đo đủ, F3 thành bằng;<br>• `check_spec`, `check_figures` 0; docx `--validate` PASS (digital, top);<br>• `flow_spec --check` PASS;<br>• **Gate 0: bạn duyệt diff HAS, block file và số đo** | 1 ngày |
| S1 | `make_root.py cfg_status`: worktree trên branch `dphy/cfg_status` ở `$FTEL_RTL_WORK/cfg_status`, không push; spec của unit; file sinh ra vào dạng GIVEN.<br>• Phase 1: `work/build_structured_spec.py`, dùng REQ-ID của IP (RD-12 a);<br>• Phase 2: `build_config.py`, N thuộc {1, 2, 4}, W là 8 và một giá trị nhỏ hơn | Record hợp lệ với schema. **Gate 1, Gate 2: bạn duyệt** | 0,3 ngày |
| S2 | • **Phase 3R:** subagent RTL riêng, theo `RTL_PROMPT.md`: lint 0, `rule_check` "0 findings";<br>• **Phase 3a** (phiên này, không đọc RTL): contract và testplan;<br>• **Phase 3b và 4:** subagent khác, không đọc RTL: checker và bench. Phủ: reset, RW và RW1C của mọi thanh ghi, W1C theo bit khi có event cùng chu kỳ, counter bão hoà và clear, clear nửa đích không bị đếm, N = 1, 2, 4, APB 3 chu kỳ, địa chỉ không có thanh ghi, `paddr[1:0]` | • File đọc của mỗi agent nằm trong ranh giới đã cho;<br>• `make sva-compile`, `make tb-compile` PASS;<br>• **Gate 3a, Gate 3b: bạn duyệt** | 1 ngày |
| S3 | **Phase 5:** `make dut-compile regression mutation JOBS=4 coverage inspection report dashboard`. Mutation chỉ trên file agent viết, file sinh ra nằm trong `skip_files`; mỗi anomaly ghi vào `gate5_evidence.md` | • Dashboard eligible n/n; mutation ≥ 0,85;<br>• **Gate 5: chỉ bạn ký, bằng lời nói rõ** | 0,5 ngày + máy |
| S4 | **Import:** `flow_import.py cfg_status`, rồi `--check`.<br>• RTL, file sinh ra và `filelist_cfg_status.f` vào `digital/logical/`;<br>• bench vào `verification/cfg_status/`.<br>RULE_DELTA §4 mục 1: `check_rtl_rules` bỏ qua file của `import.json`; thêm test L0 chạy `rule_check` của flow trên chính các file đó. `rtl_scope`: bỏ loại trừ REQ-054, 055, 394 (🔍 P3a có truy được chúng trong file import không). Testlist thêm `L1-cfg_status` (dựng lại root bằng `--update`, rồi regression) | • `--check` PASS;<br>• L0-dash, L0-tokens, L0-names 0;<br>• `L1-cfg_status` PASS | 0,4 ngày |
| S5 | **So với bản viết tay:** chạy bench của unit trên một bản chép đổi tên của bản tay, trong root tạm. Bản tay theo HAS v0.19, nên các test về chu kỳ fail là điều đã biết; mọi khác biệt khác thành finding của bên này hoặc bên kia. Sau đó đề xuất xoá `_handwritten/`, mỗi file kèm lý do | **Bạn duyệt việc xoá** | 0,2 ngày |
| S6 | Smoke; dòng P4 ở §8 của `PLAN_VERIF_FLOW`; README (số test L1); memory | Smoke PASS | 0,2 ngày |

- **Tổng:** khoảng 3,6 ngày công (plan tổng ghi 3), cộng khoảng 1 giờ máy cho Phase 5 ⚠️.
- **Token:** IP tham chiếu tốn khoảng 15 triệu cho một unit ⚠️.
- **Không chạy full 507 run:** P4 không đổi lõi, bench L2 hay `filelist_rtl.f`.
- **Commit, chỉ khi bạn bảo:** `docs:` cho HAS v0.21 cùng req, `feat:` cho kit, unit và import.

## 4. Rủi ro

1. **Xung ghi không trùng cạnh cập nhật field (F4).** Khi đó cờ và counter lệch nhau ở trường hợp "event cùng chu kỳ thắng". Probe ở S0b đo. Lệch thì glue bù một chu kỳ, hoặc HAS ghi đúng hành vi; bạn chọn.
2. **Agent đọc ra ngoài ranh giới.** Mỗi agent báo danh sách file đã đọc; phiên này đối chiếu. Phiên này đã đọc bản viết tay, nên không viết RTL và không viết bench.
3. **File sinh ra trong `logical/`** sẽ gặp SpyGlass và CDC khi tích hợp ở P6. Lúc đó xử lý theo RULE_DELTA §4 mục 3.
4. **Checkout của flow dùng chung.** Worktree của phiên khác vẫn để yên; không bao giờ chạy `git worktree prune`.
5. **Mỗi lúc một run nặng.** Phase 5 không chạy song song với regression khác.

## 5. Kiểm chứng end-to-end

- S0: `csr_gen --check` và selftest; probe; `check_spec`, `check_figures`, docx; `flow_spec --check`; `lock.py`.
- S3: dashboard eligible n/n, mutation, coverage, inspection có positive control.
- S4: `flow_import --check`; `L1-cfg_status`; các lần quét.
- S6: `regress.py run --tier smoke` PASS.

## 6. Độ tin cậy

- **HIGH:** cách xử lý F2, F5, F6, F8, F9 và bảng port. Mọi điểm đều đã kiểm trong HAS, wrapper và RTL sinh ra.
- **MED:** F3 (tách bit trong regmap), F4 (căn xung ghi), cơ chế của RD-16; tổng công 3,6 ngày.
- **LOW:** số finding mà Phase 5 sẽ tìm ra.

## 7. Kết quả

| Bước | Ngày | Kết quả |
|---|---|---|
| S0 | 2026-11-28 | **Xong. Gate 0 bạn duyệt ngày 2026-11-30:** A xác nhận cơ chế `src/reuse/` của RD-16; B chọn (a), `presetn` reset cả nửa đích, HAS §4.10 thêm một câu (vẫn v0.21, chưa commit), REQ-441 mới, REQ-400 sinh lại giữ ID; 421 REQ, P1, P2, P3a 0 conflict; docx XSD PASS.<br>• **Kit:** `csr_gen.py` (Event Sideband, `per_bit`, `lanes_of`; selftest 16/16), probe 19 mục (5 lệch, cả 5 có cách xử lý), `flow_spec.py` (`has.pin_prefix` theo PRT-01; chương level 2 được hạ một cấp khi chép), `make_root.py` và `flow_import.py` (key `reuse`, `given` của manifest).<br>• **F7 đổi cơ chế so với plan (chờ bạn xác nhận):** file GIVEN vào `src/reuse/` của design root ở dạng read-only, ngoài phạm vi `rule_check`, inspection và mutation, thay vì để `rule_check.py` bỏ qua theo sha256. RULE_DELTA 0.3, RD-16.<br>• **HAS:** digital v0.21 (APB 3 chu kỳ; Bảng 5-4; dòng `CNT_*` của Bảng 6-2; `PARA_CNT_WIDTH` 1 tới 8; tham số dẫn xuất mới `PARA_LANE_SEL_W`; R1 không có field deskew), top v0.3. `EXPECTED` v0.21 của `spec_inventory.py` được thêm sau khi sửa spec, trái với README.<br>• **Req:** 420 REQ; 8 REQ sinh lại giữ ID; REQ-404 và REQ-405 retire; mới REQ-419 tới REQ-440. P1, P2, P3a 0 conflict, có state. `config_pkg` sinh lại (2 dòng comment), nên lint VCS và SpyGlass chạy lại: PASS.<br>• **Block file:** `digital/doc/blocks/ftel_dphy_rx_cfg_status.md`; `flow_spec --check` PASS, 28 port.<br>• **Cổng:** docx XSD PASS (digital, top); smoke L0 19/19 (`20261128-185755-smoke-p4-s0`); `L0-csr`, `L1-flow-kit`, lock và các lần quét 7/7 (`20261128-185901-full-p4-s0-kit`) |
| S1 | 2026-11-30 | **Xong. Gate 1 và Gate 2 bạn duyệt ngày 2026-12-01:** record Phase 1 như dưới, 13 cờ giữ nguyên (testplan ghi là assumed); Gate 2 chọn (a), ba cấu hình (4,8), (2,3), (1,1). Hai builder ghi `GATE = ("approved", "2026-12-01")`; record chỉ đổi các trường của gate. Cũng ngày đó: `inspect_rtl.py` chép lại theo kit (sửa lỗi check "instances" với module chỉ có trong generate loop), entry LOCK ghi lại riêng, lock PASS; root làm lại bằng `make_root --update` sau khi RTL bỏ `` `default_nettype `` (bản copy `sync`, `rst_sync` ở `src/reuse/`).<br>• `make_root.py cfg_status`: worktree `dphy/cfg_status` tại `b786e33` (không push); 4 file GIVEN read-only ở `src/reuse/`; spec của unit 462 dòng.<br>• **Phase 1** `work/build_structured_spec.py`: 57 REQ, giữ REQ-ID của IP (RD-12 a). Luật chọn: REQ của Block No. 8 có quote trong spec của unit, trừ REQ-211 (R2), REQ-299 (câu hỏi cho team CSI), REQ-416 (bản ghi ADR-005); cộng REQ-030 (Part 5) và REQ-054, 055, 394, 059, 060, 061 (Part 6, crossing và cell kết thúc ở block này). 13 REQ bị flag (ambiguity > 0,3, đều là ⚠️ của HAS). Builder dừng nếu record của IP không khớp HAS.<br>• **Phase 2** `work/build_config.py`: tham số ở giá trị mặc định (4, 8, 2), 3 constraint khi elaborate, 6 feature, 3 cấu hình verify (4, 8), (2, 3), (1, 1).<br>• `make_root --update` dựng lại ra record y hệt; smoke L0 19/19 (`20261130-143510-smoke-p4-s1`); lock PASS, 3 NOTE vì kit nguồn đổi sau khi chép |
| S2 | 2026-12-01 | **Xong.** Phase 3R: agent RTL riêng chạy theo `flow/RTL_PROMPT.md` (biến môi trường mở sẵn trong prompt); `Makefile` của unit ở `verification/cfg_status/flow/` chép vào root. Phase 3a (phiên này, không đọc RTL): `work/build_contract.py`, 57 dòng contract, 13 test (TC-001 tới TC-013), 13 property (SVA-001 tới SVA-013), 4 REQ kiểm bằng inspection, 3 REQ thêm phép elaboration âm ở Phase 5; `verification/cfg_status/flow/unit.json` (unit-check PASS). Gate 3a bạn duyệt ngày 2026-12-01 (contract `approved`, `gate_3a_at` ghi trong `unit.json`). Phase 3R xong lúc 11:26: 3 module (top, `_evt`, `_clr`), lint VCS 0 ở cả 3, elaboration 62 instance, 5/5 bộ tham số đúng kỳ vọng (2 bộ hợp lệ sạch, 3 bộ cấm dừng bằng `$fatal`), `rule_check` 0 finding; phiên này chạy lại và thấy đúng. `check_rtl_rules.py` của IP trên 3 file: 186 vi phạm, phần lớn đã báo trước ở `RULE_DELTA` §4; K5, T2, P10 chưa có dòng RD nào, để S4 quyết. Phase 3b và 4 xong: checker 13 property (SVA-001 tới SVA-013, đủ 57 REQ), bench có model tham chiếu riêng, 13 test; `sva-compile`, `tb-compile`, `tb-compile-configs` (3 cấu hình) exit 0, 0 Error, 0 Warning, 0 Lint (phiên này kiểm log). Agent tự viết một model hành vi từ spec ở `work/verif/selfcheck/` (không phải sản phẩm): 13/13 PASS ở (4,8), (2,3), (1,1) và ở cách đọc `presetn` thứ hai; 13/14 lỗi cài sẵn bị bắt (lỗi còn lại không thấy được bằng kích thích hợp lệ). **Gate 3b bạn duyệt ngày 2026-12-01**, điểm mở 1 theo (a): khoảng ngay sau khi `presetn` nhả (spec không nói `presetn` có reset các cell tạo clear không) ghi vào `not_verified` của REQ-441 trong `unit.json`, câu chữ HAS sửa ở lần sửa HAS tới rồi siết bench. `not_verified` đổi sang dạng list, như `inspect_rtl.py` và `gate5_dashboard.py` đọc. Xong |
| S3 | 2026-12-01 | **Xong.** Phase 5 chạy hết: regression (4,8) 13/13, ba cấu hình 39/39, 0 lỗi SVA; elaboration âm 10/10 (`work/explore/neg_elab.sh`); coverage line 100, condition 94,21, toggle 95,46, branch 100; mutation 30/36 thô, 6 tương đương (23, 24 suy luận; 33 tới 36 không elaborate ở N = 4, bị giết ở (2,3) và (1,1)), điểm 1,0; inspection 3/4, REQ-395 FAIL do hai check của `inspect_rtl.py` mâu thuẫn nhau; `work/gate5_evidence.md` 7 mục. Ba giá trị của `unit.json` sửa cho khớp tool (metric, `skip_files`, `not_verified`). Bạn chọn sửa cả hai lỗi tool (2026-12-01): `inspect_rtl.py` `no_foreign_instance` so tập module, `build_report.py` không cho REQ có inspection FAIL eligible; hai entry LOCK thành `adapted`, ghi riêng, `lock.py` PASS; control: report trên inspection cũ ra 56/57, module lạ cài sẵn làm REQ-395 FAIL; flow selftest PASS, `toy_e2e` 26/26. Sau sửa: inspection 4/4, dashboard 57/57 eligible. Bạn yêu cầu review checker và bench so với spec (2026-12-01): không lỗi nào ở checker hay bench; sửa hai mục evidence của phiên này (E4: hàng condition chưa phủ không thể xảy ra vì register file sinh ra chỉ đưa địa chỉ write cùng enable; E5: REQ-441 "đếm một lần" có kiểm ở TC-012, chỉ timing trong cửa sổ là chưa), thêm E8 (`phy_core_rst` sát một thay đổi toggle không được kích thích, spec không định nghĩa). Evidence 8 mục, sha256 d65b8789be8d2533. **Gate 5 bạn ký ngày 2026-12-01** ("ký gate 5", không loại REQ nào; Phase 6 không chạy trong flow, synthesis do `syn/` và PD của IP sau import): `work/gate5_signoff.json`, `schemas/rtm.json` gate_5_approved, 57/57 signed off. Xong |
| S4 | 2026-12-01 | **Xong** (plan chi tiết ở §8, bạn duyệt cùng ngày; RD-17, RD-18, RD-19 theo Flow, Block No. 8 ngoài scope P3a, phép đọc thử P10 làm ngay).<br>• **S4.1 tool:** `flow_import.py` bỏ hậu tố ` (user)` của Author và có mode `--rules` (selftest 20 ca, 2 ca mới); `check_rtl_rules.py` bỏ qua file của record import (option `--import-record`, selftest 61/61, 4 ca mới), P3a cũng vậy; `sim/vcs_lint.sh` thêm 3 run `cfg_status_n4_w8`, `_n2_w3`, `_n1_w1`; tool mới `flow/unit_regress.py` và probe `flow/probe/fatal_read.sh`; RULE_DELTA 0.5, RTL_PROMPT, RUNBOOK §4, `rtl_rule.md` 1.8; LOCK ghi lại từng entry (21 file, PASS, 2 NOTE cũ). Cổng: flow selftests 5/5, `toy_e2e` 26/26.<br>• **S4.2 P10:** DC X-2025.06-SP5 elaborate (4,8,2), dừng (3,8,2) ở `ELAB-2050`; Vivado 2025.2 `synth_design -rtl` đọc (4,8,2), dừng (3,8,2) ở `Synth 8-6058`; cả hai in thông báo của check. Ghi ở RD-19.<br>• **S4.3 import:** 44 file (flow b786e33, 17 pattern token, 0 hit), `--check` PASS, `--rules` 3 file 0 finding; Author không còn hậu tố.<br>• **S4.4 req flow:** `rtl_scope.json` bỏ REQ-054, 055, 394 khỏi exclusion, Block No. 8 trace bằng RTM của unit; VCS lint 7/7 sạch; SpyGlass 0 Fatal, 0 Error, 0 Warning; P1, P2, P3a 0 conflict (306/306 REQ trong scope có tag), REQ-054, 055, 394 `rtl_traced`.<br>• **S4.5 test:** testlist thêm `L0-import` (smoke, full), `L1-cfg_status` (smoke, full, 50 REQ), `L1-cfg_status-full` (full, 57 REQ). 15/15 PASS: L0-dash, L0-tokens (374 file, 0 hit), L0-names, L0-rtl-rules (22 file kiểm, 5 file import bỏ qua, 0 vi phạm) và selftest, L0-vcs-lint, L0-spyglass-lint, L0-req-P1/P2/P3a, L0-flow-selftest, L0-import, L1-flow-kit, L1-cfg_status (8/8 bước: 13/13, 39/39, 16 s), L1-cfg_status-full (14/14 bước: mutation 30/36 thô, 6 tương đương, coverage condition 94,21, inspection PASS, elaboration âm PASS, gate và kết quả bằng record import, eligible 57/57, 45 s).<br>• **Trước commit:** `L0-flow-lock` fail vì `flow/import.json` (record của import) không có trong LOCK; S4.5 đã không chạy lại test này sau import. Bạn chọn: `lock.py` bỏ qua `import.json` (record, `L0-import` kiểm từng sha); entry `lock.py` ghi lại riêng, lock và lock selftest PASS.<br>• **Ghi nhận:** DC báo `VER-318` (signed to unsigned) ở 5 dòng của RTL và file register, chỉ là warning khi đọc; xem lại khi block vào `syn/` hoặc PD |

## 8. Chi tiết S4 (bạn duyệt ngày 2026-12-01)

**Bạn đã quyết:**
1. K5, T2, P10 thành RD-17, RD-18, RD-19: unit theo rule của Flow. RTL giữ nguyên, chữ ký Gate 5 còn hiệu lực. P10 kèm phép đọc thử bằng DC và Vivado.
2. Block No. 8 **không** vào scope trace của req flow P3a; trace bằng RTM của unit. Bỏ ba exclusion cũ (REQ-054, 055, 394).
3. Phép đọc thử P10 làm ngay trong S4.

| Bước | Việc | Cổng: sai thì dừng và báo |
|---|---|---|
| S4.1 | **Sửa tool trước khi import:**<br>a. `flow/flow_import.py`: `rewrite()` bỏ hậu tố ` (user)` ở dòng Author (RD-11); mode `--rules <unit>` chép RTL đã import (không gồm file sinh ra) vào root tạm `src/rtl/` kèm `filelist.f` (top cuối) rồi chạy `flow/rule_check.py`; selftest thêm 2 ca cài sẵn (Author được làm sạch; một `casex` làm `--rules` fail).<br>b. `digital/req_flow/check_rtl_rules.py`: `run()` bỏ qua file trong `import.json` (stage imported), in số file bỏ qua; P3a đi qua `run()`; option `--import-record` cho selftest; selftest: file có trong record bị bỏ qua, cùng file không có trong record bị bắt.<br>c. `digital/sim/vcs_lint.sh`: có `filelist_cfg_status.f` thì thêm 3 run `cfg_status_n4_w8`, `_n2_w3`, `_n1_w1` (sync, rst_sync của `filelist_rtl.f` cộng file của `filelist_cfg_status.f`; top `m_ftel_dphy_rx_cfg_status`; tham số qua `-pvalue`).<br>d. Tool mới `flow/unit_regress.py <unit> [--full]` (LOCK kind new), theo mẫu `toy_e2e`: root detached trong thư mục tạm từ bản import; `make unit-check dut-compile regression regression-configs`; `--full` thêm mutation JOBS=4, coverage, inspection, report, `neg_elab.sh`, so với kết quả trong `import.json`; cuối cùng gỡ worktree.<br>e. Docs: RULE_DELTA 0.5 (RD-17 K5, RD-18 T2, RD-19 P10 kèm kết quả S4.2; ghi chú RD-11; §4 mục 1 và 4 xong); RTL_PROMPT (Author không hậu tố); RUNBOOK §4 (`--rules`, test L1); `rtl_rule.md` 1.8.<br>f. Ghi lại từng entry LOCK riêng | `lock.py` PASS; flow selftests PASS; `check_rtl_rules --selftest-negative` PASS; `toy_e2e` PASS |
| S4.2 | **Đọc thử P10:** probe `flow/probe/fatal_read.sh`, trong scratch, một tool mỗi lúc: DC (`analyze` + `elaborate`) và Vivado (`synth_design -rtl`) đọc `m_ftel_dphy_rx_cfg_status` ở (4,8,2) và ở bộ cấm (3,8,2); kết quả vào RD-19 | Bộ hợp lệ đọc được, bộ cấm dừng ở cả hai tool; khác thế thì dừng, đưa phương án |
| S4.3 | **Import:** `flow_import.py cfg_status --flow-root $FTEL_RTL_WORK/cfg_status --tokens $FTEL_PRIVATE_TOKENS`, rồi `--check` và `--rules` | Không bị từ chối; `--check` PASS; `--rules` "0 findings"; bị từ chối thì không sửa RTL đã ký, báo lại |
| S4.4 | **Req flow:** `req/rtl_scope.json` bỏ 3 exclusion, câu "why" ghi Block No. 8 trace bằng RTM của unit (`verification/cfg_status/flow/schemas/rtm.json`, Gate 5 2026-12-01); `vcs_lint.sh` (3 run mới) và SpyGlass lint; P1, P2, P3a có ghi state | P1, P2, P3a 0 conflict; `req/rtm.json` ghi REQ-054, 055, 394 là `rtl_traced` |
| S4.5 | **Testlist:** `L0-import` (smoke, full), `L1-cfg_status` (smoke, full, 39 run, `reqs:` là REQ của unit), `L1-cfg_status-full` (full). Chạy `regress.py run --tier full --only` mỗi lúc một job nặng: L0-dash, L0-tokens, L0-names, L0-rtl-rules (và selftest), L0-vcs-lint, L0-spyglass-lint, L0-req-P1/P2/P3a, L0-import, L0-flow-selftest, L1-flow-kit, L1-cfg_status, L1-cfg_status-full | Tất cả PASS |
| S4.6 | Dòng S4 ở §7; memory | |

- **Ước lượng ⚠️:** S4.1 khoảng 3 giờ, S4.2 khoảng 20 phút, S4.3 và S4.4 khoảng 1 giờ (cả SpyGlass), S4.5 khoảng 1 giờ; tổng khoảng 0,7 ngày (plan P4 ghi 0,4).
- **Không làm ở S4:** SpyGlass lint, CDC, RDC và PD của Block No. 8 (khi block vào `filelist_rtl.f` hoặc RX top, RULE_DELTA §4 mục 3); S5; S6.
- **Rủi ro:** DC hoặc Vivado không đọc được `$fatal` trong generate (dừng ở S4.2; phương án: bọc check bằng macro lúc import, hoặc đổi RD-19); SpyGlass không lint Block No. 8 (P3a chỉ kiểm theo thời điểm report, giới hạn có chủ đích); `unit_regress.py` cần checkout của flow (máy không có thì N/A như `L1-flow-kit`); file import bị sửa tay không bị luật IP bắt, bù bằng `L0-import --check` so sha.
- **Độ tin cậy:** HIGH dry-run import sạch, cơ chế bỏ qua file và tác động lên P3a; MED DC và Vivado đọc P10, thời gian.
