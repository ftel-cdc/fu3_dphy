# Plan: một quy trình RTL và verification cho D-PHY RX (flow mới, Gate 5 cho mọi khối, tên về m_ftel_) (2026-11-27)

> - Bản chép của plan bạn duyệt ngày 2026-11-27 (bước P0). Tên và địa chỉ của flow nội bộ, của IP tham chiếu và của vendor đã bỏ.
> - Repo `fu3_dphy` (public), branch `dev`, HEAD `5d3a691`; phần S2 chưa commit.
> - Ký hiệu: ✅ đã kiểm (đọc file, chạy lệnh) · ⚠️ đề xuất hoặc ước lượng · 🔍 kiểm khi làm.
> - Plan này thay các bước S2 tới S8 của `22fdx/rx/top/PLAN_RX_TOP.md`. Các phần S1 và S1b của plan đó (spec RX top, bảng chân) vẫn giữ.
> - Các địa chỉ riêng tư nằm trong `.env` (gitignore), không nằm trong repo.

## 0. Context

**Vì sao làm.** Bạn nêu ba vấn đề với S2:
1. RTL mới phải qua regression, không chỉ qua lint.
2. Cách sinh RTL phải theo flow mà IP tham chiếu đang dùng.
3. Test hiện bị phân mảnh. Bạn muốn **một quy trình test rõ ràng**.

**Quyết định của bạn ngày 27/11:**
- Làm ở fu3_dphy. Design root của flow nằm ngoài repo, rồi import vào (A). Bản sao riêng tư cũ của IP chậm 16 commit nên không dùng.
- Đủ bốn tầng test (Gate 5 từng unit, TN1/TN2, top từ pad tới chân, model TX), nhưng gom trong một quy trình.
- Block No. 8 do agent RTL sinh lại.
- Tên quay dần về `m_ftel_`.
- Bộ tool flow chép vào fu3_dphy.
- Làm luôn Gate 5 cho lõi (Block No. 1 tới 7).

**Đã kiểm khi lập plan:**

| # | Sự kiện | Nguồn | Dấu |
|---|---|---|---|
| 1 | Bản sao riêng tư cũ của IP chậm fu3_dphy 16 commit (3 commit đổi RTL). Test của nó nằm gọn trong fu3_dphy, trừ model TX D-PHY ở `ref/` của nó | `git log 66f9f39..dev`, `ls` | ✅ HIGH |
| 2 | Model TX: Verilog, dùng iverilog (máy này không có); pad là bus 3 bit cho mỗi chân P/N; checker so pixel (Pxclk/Vsync/Hsync/Stb/Data); README ghi tên một vendor | `sim/Makefile`, `rtl/*.v` | ✅ |
| 3 | **Flow PD của SoC chỉ define `FTEL_SIGNOFF`** (script DC và script LEC) và ghi wrapper của IP tham chiếu với tiền tố `m_ftel_`. Nhánh `ifdef FPT_SIGNOFF` của 2 clock cell D-PHY sẽ không được chọn: lỗi sign-off thật | Workspace SoC, bản ngày 25/11 | ✅ đọc, 🔍 xác nhận bằng một lần chạy DC |
| 4 | Flow nội bộ, bản `b786e33`. Gate 1 tới 5. Nhánh RTL và nhánh verification độc lập (contract, SVA, TB không đọc RTL). `--rtl-source` cùng bộ chuyển style giữ nguyên topology và hành vi, chỉ đổi tên, comment, format. Báo cáo chuyển style không phải bằng chứng Gate 5 | Hướng dẫn và các command của flow | ✅ HIGH |
| 5 | Bộ tool của IP tham chiếu:<br>• phần dùng chung của tool flow: khoảng 2.700 dòng, gần như không dính tên IP;<br>• flow_spec, import, reuse, csr_gen: khoảng 2.200 dòng, dính nhiều;<br>• unit mẫu `cfg_status`: 13 test, 25 property, mutation 39/43 (4 equivalent), toggle 63 %;<br>• register file lấy từ tool CSR 3.4 (APB4, phần cứng thắng ở W1C), không do agent sinh | Tool, `unit.json` và dashboard Gate 5 của IP tham chiếu | ✅ |
| 6 | Test D-PHY hiện có khoảng 12 điểm chạy rời nhau:<br>• `run_exp1.sh`, `run_exp2.sh`, `run_exp2b.sh`, mỗi script nhiều mode;<br>• 3 script `tn*_evidence.py`;<br>• `compare_runs.py`, `fpga/rtl/run_rtl.sh`, `sim/tb_afe_adapter/run.sh`, `sim/vcs_lint.sh`;<br>• `req_flow`, `validate_config`;<br>• SpyGlass qua tool_flow; DC.<br>`req/rtm.json` chỉ có cột "RTL traced", chưa có cột test | `fpga/README.md`, `ls` | ✅ |

## 1. Đích: một quy trình test

**Năm tầng, một danh sách, một lệnh, một kết quả, một RTM.**

| Tầng | Nội dung | Pass khi |
|---|---|---|
| L0 tĩnh | Rule check; VCS lint; SpyGlass lint, CDC, RDC; req flow P1/P2/P3a; `validate_config`; check_spec và check_figures; dash check; quét token | 0 vi phạm |
| L1 unit | Gate 5 của từng unit của flow: test, SVA, mutation ≥ 85 %, coverage baseline, inspection | Dashboard eligible n/n, bạn đã ký |
| L2 IP | Lõi tại PPI:<br>• TN1, TN2a, TN2b (XSIM, đối chiếu với IP của AMD);<br>• B7, act_gate | Kết quả từng scenario; evidence 9/9, 10/10, 12/12; 0 khác so với baseline (`compare_runs.py`) |
| L3 macro | RX top: pad, rồi AFE model, rồi macro, rồi chân GPIO và SPI (bench mới, VCS) | Byte và cờ khớp truth 100 %, counter đúng |
| L4 hệ thống | Model TX, rồi RX top, rồi controller CSI-2 của team CSI, rồi checker pixel. Nguồn riêng tư lấy qua biến môi trường | Checker PASS ở mọi tổ hợp của matrix; thiếu nguồn thì N/A |

**Cơ chế (tất cả trong `22fdx/rx/verification/`):**
- **`testlist.yaml`:** mỗi test một mục, gồm:
  - id, tầng, unit hoặc block, tool, lệnh;
  - tier `smoke` hoặc `full`, thời gian ước lượng;
  - luật pass máy kiểm được;
  - thứ nó cần (tool, biến môi trường);
  - REQ-ID nó phủ.

  Bench cũ **giữ nguyên chỗ**, vì tài liệu bàn giao cho team FPGA trỏ tới đó. Testlist chỉ gọi chúng.
- **`regress.py`:** `--tier smoke|full`, `--level`, `--only`, `--list`, `baseline --save`.
  - Chạy lần lượt, mỗi lúc một run nặng.
  - Ghi ra `work/regress/<stamp>/` (gitignore): log từng test, `summary.json`, `summary.md`.
  - Có test fail thì exit khác 0. Thiếu tool hay nguồn thì ghi **N/A, không bao giờ ghi pass**.
- **`regress.py rtm`** gộp ba nguồn: `req/rtm.json` (RTL trace), `verification_report.json` của mọi unit (L1) và REQ-ID trong testlist (L0, L2 tới L4). Kết quả là `rtm_status.md` (file sinh): với mỗi REQ, nó có trace không, được kiểm ở tầng nào, đạt hay chưa, lý do nếu chưa kiểm.
- **Tier:**
  - smoke: L0, regression của L1 (không mutation), một scenario cho mỗi TN, B7. Khoảng 20 phút ⚠️.
  - full: mọi thứ, gồm 507 run, mutation, coverage, L3, L4. Khoảng 6 tới 8 giờ máy ⚠️.
- **Luật của quy trình** (ghi trong `verification/README.md`, tiếng Anh):
  1. Chỉ test có trong testlist mới được tính là bằng chứng.
  2. Luật pass phải do máy kiểm. "Xem log thấy ổn" không được tính.
  3. Thiếu tool thì ghi N/A.
  4. Đổi RTL: chạy smoke trước khi commit, full trước khi push hoặc bàn giao.
  5. Khối mới chỉ vào repo qua import của flow, khi Gate 5 đã ký.
  6. Kết quả chỉ ở một chỗ.

## 2. Tên về `m_ftel_`, và `FTEL_SIGNOFF`

- **Đổi một lần, làm cơ học, ở P2,** theo cách của `PLAN_RENAME_FPT.md` nhưng ngược chiều:
  - `git mv` cộng `sed`: `m_fpt_dphy_rx_*` thành `m_ftel_dphy_rx_*`, `FPT_SIGNOFF` thành `FTEL_SIGNOFF`;
  - giữ các dòng lịch sử; sinh lại file sinh;
  - HAS lên v0.20.
- **Vì sao không đổi dần từng unit:**
  - sự kiện #3: nhánh sign-off hiện sai so với flow PD;
  - mọi unit vào flow với tên cuối cùng, nên record của flow không phải đổi tên lần hai.

  Nếu bạn muốn đổi theo từng unit, P2 chỉ còn đổi macro `FTEL_SIGNOFF`.
- **Bằng chứng:** L2 full cho kết quả giống từng byte; DC và LEC qua với `FTEL_SIGNOFF`.
- Unit mới và RX top dùng `m_ftel_dphy_rx_*` và `m_ftel_dphy_rx_top_wrap`. `RX_MACRO_PINS.md` lên 0.2 với tên mới; bạn gửi PD.

## 3. Flow cho D-PHY

- **Design root:** `$FTEL_RTL_WORK/<unit>`, ngoài repo.
  - Là worktree của repo flow ở `b786e33`, branch `dphy/<unit>`, không bao giờ push.
  - Biến `FTEL_RTL_FLOW`, `FTEL_RTL_WORK`, `FTEL_CSR_GEN`, `FTEL_PRIVATE_TOKENS` nằm trong `.env`. `.env.example` chỉ có tên biến.
- **Tool chép vào `22fdx/rx/verification/flow/`:**
  - phần dùng chung của tool flow của IP tham chiếu, và các bản tương đương của flow_spec, import, reuse, csr_gen;
  - sửa cho D-PHY: tên IP, `$DPHY_RX_PATH`, hai đích RTL (`digital/logical`, `top/logical`), đích verification `verification/<unit>/`;
  - `flow/LOCK.json` ghi sha256 của từng file nguồn và commit nguồn. Đường dẫn nguồn để trong `.env`;
  - `flow/RUNBOOK.md` cho D-PHY.
- **Rule:**
  - Khối mới theo rule v2 của flow, cộng `verification/flow/RULE_DELTA.md`. Delta gồm: tên `m_ftel_dphy_rx_*`, nhánh `FTEL_SIGNOFF` của clock cell, dùng lại các cell sync/rst_sync/cg/clk_inv của IP, `u_dont_touch*` và sampler đặt tay giữ nguyên.
  - Lõi không chuyển style (hướng B của P5, bạn chọn ngày 2026-12-01, [`PLAN_P5_CORE.md`](PLAN_P5_CORE.md)): RTL lõi giữ nguyên từng byte và giữ `rtl_rule.md` 1.x; flow chỉ verify nó (RTL tại chỗ, `RULE_DELTA.md` RD-20).
- **Register file** của Block No. 8 và Block No. 5 (top) lấy từ tool CSR 3.4. Register map nằm trong `config/`, có script kiểm nó với bảng chương 6 của HAS. Logic quanh register file (event, counter, reset của toggle) do agent RTL sinh ⚠️.
- **Ai chạy gì:**
  - Phiên này: Phase 0 tới 2 và 3a (contract), hỏi bạn ở mỗi gate. Ở P5, 3a cũng do một subagent không đọc RTL làm, vì phiên này đã viết RTL lõi.
  - **Nhánh RTL** (agent sinh cho khối mới; lõi không có nhánh RTL, RTL tại chỗ): một subagent riêng cho mỗi unit.
  - **SVA và TB (3b, 4):** một subagent khác, không được đọc RTL.

  Lý do: phiên này đã đọc RTL của lõi và đã tự viết Block No. 8, nên không độc lập. **Duyệt plan này nghĩa là bạn đồng ý chạy các subagent đó.**
- **Req flow cũ (P1/P2/P3a) giữ ở L0,** làm nền REQ cấp IP. File block của mỗi unit khai các REQ-ID cấp IP nó phủ. `flow_spec --check` kiểm phần này 🔍.

## 4. Các bước

| Bước | Việc | Cổng: sai thì dừng và báo | Ước lượng ⚠️ |
|---|---|---|---|
| P0 | **Dọn S2:**<br>• chuyển `m_fpt_dphy_rx_cfg_status.sv` sang `$FTEL_RTL_WORK/_handwritten/`, nằm ngoài mọi design root; chỉ dùng so sánh sau Gate 5, rồi xoá có lý do;<br>• trả `ftel_dphy_rx_pkg.sv` và `filelist_rtl.f` về HEAD;<br>• bỏ ngoại lệ R1 của Block No. 8 trong `rtl_rule.md`;<br>• `rtl_scope`: REQ của No.8 thành "pending flow import";<br>• giữ HAS v0.19, spec và hình RX top, req v0.19, `CNT_WIDTH`/CFG-18, kit 1.0.2, comment K3 trong lõi.<br>Chép plan (đã bỏ tên riêng) vào `22fdx/rx/verification/PLAN_VERIF_FLOW.md`; `PLAN_RX_TOP.md` lên 0.2, trỏ sang plan này | P3a 0, check_spec 0, VCS lint của wrapper 0 | 0,3 ngày |
| P1 | **Runner bản 1** chỉ với test sẵn có (L0, L2): `testlist.yaml`, `regress.py` cùng selftest, `README.md`, `rtm` (map REQ cho các check của TN). Lưu baseline, rồi chạy full: đây là S6 cũ | full = 507/507 giống baseline; evidence 9/9, 10/10, 12/12; `regress.py` selftest pass, có một lỗi cài sẵn bị bắt | 2,5 ngày + 5 giờ máy |
| P2 | **Đổi tên về `m_ftel_` và `FTEL_SIGNOFF`** (§2); HAS v0.20; `RX_MACRO_PINS.md` 0.2 | `regress.py full` 0 khác baseline; DC và LEC của PD qua; quét `m_fpt_`/`FPT_SIGNOFF` còn 0 (trừ dòng lịch sử) | 1 ngày + 5 giờ máy |
| P3 | **Bộ tool flow** (§3): chép, sửa, LOCK, RUNBOOK, RULE_DELTA, hook CSR | Selftest và positive control của từng tool qua; quét token 0 | 2 ngày |
| P4 | **Unit đầu: `cfg_status` (Block No. 8)**, Phase 0 tới 5:<br>• Phase 0: file block và bảng giao diện trong HAS, bạn duyệt;<br>• Phase 5: bạn ký Gate 5;<br>• import, rồi vào testlist (L1).<br>So với bản viết tay rồi xoá bản tay | Dashboard eligible n/n, bạn ký; smoke pass | 3 ngày |
| P5 | **Lõi, Block No. 1 tới 7, hướng B: Gate 5 trên RTL giữ nguyên** ([`PLAN_P5_CORE.md`](PLAN_P5_CORE.md), bạn duyệt ngày 2026-12-01; bản trước: chuyển style với `--rtl-source`, gom Block 2 + 3).<br>• Tool RTL tại chỗ (RD-20), probe trước;<br>• HAS v0.22: bảng giao diện của 6 unit, Gate 0 một lần;<br>• unit theo thứ tự: `cl_ctrl` (Block 2), `timing_init` (6), `dl_ctrl` (3), `ppi_out` (7), `hs_datapath` (4), `afe_adapter` (1). Mỗi unit: Phase 1, 2, 3a (subagent), 3b/4 (subagent), Gate 5, import tại chỗ, L1.<br>Bug tìm ra ghi thành finding; RTL chỉ sửa theo plan riêng khi bạn OK | Mỗi unit: Gate 5 bạn ký; sha256 của RTL bằng record và bằng `origin/dev`; smoke pass. Cuối P5: full tier | khoảng 15 ngày ⚠️ |
| P6 | **Unit của RX top:**<br>• spi + regs (CSR 3.4);<br>• gpio_out;<br>• `afe_pair` (cấu trúc pad, chỉ inspection);<br>• top wrap sinh bằng emacs AUTOINST như IP tham chiếu.<br>Bench L3 ở `verification/top/`, viết từ spec, không đọc RTL | Gate 5 từng unit; L3: 80/200/400 Mb/s × 1/2/4 lane, byte 100 %, counter qua SPI đúng | 8 ngày |
| P7 | **L4 ở `verification/system/`:**<br>• port model TX sang VCS;<br>• adapter từ pad 3 bit sang AFE model;<br>• glue tới controller CSI-2 (6 điểm đã biết) nằm trong bench;<br>• code của team CSI và model TX không chép vào repo | Matrix PASS ở mọi tổ hợp; lỗi ở phía CSI thì báo bạn, không sửa | 3 ngày |
| P8 | **PD và bàn giao:**<br>• DC và LEC của RX top (10 cell pad, 5 hộp đen AFE);<br>• `RX_MACRO_DESCRIPTION.md`, README;<br>• câu hỏi cho team AFE (A13) và team CSI (K3);<br>• cập nhật memory | Netlist đúng số cell, LEC đạt, quét mã nội bộ trong tài liệu cho PD còn 0 | 1,5 ngày |

- **Tổng:** khoảng 33 ngày công cùng khoảng 30 giờ máy ⚠️.
- **Token:** IP tham chiếu đo khoảng 15 triệu (có trọng số giá) cho một unit. 8 unit ở đây là khoảng 120 triệu ⚠️.
- **Phạm vi lần duyệt này:** quy trình (§1 tới 3) và các bước P0 tới P4. P5 tới P8 mỗi bước có một plan ngắn riêng (cách gom unit, thứ tự), viết trong plan mode trước khi làm.
- **Commit, chỉ khi bạn bảo:**
  1. `docs:` phần S2 giữ lại (spec, req);
  2. `feat:` runner;
  3. `refactor:` đổi tên;
  4. `feat:` bộ tool flow;
  5. `feat:` từng unit.

## 5. Kiểm chứng

- **Mỗi bước có cổng riêng** (bảng ở §4), chạy qua `regress.py` ngay từ P1.
- **Bằng chứng giữ nguyên lõi:** P2: mọi capture của L2 giống từng byte (bỏ dòng `sources`) và LEC đạt. P5 (hướng B): sha256 của từng file RTL lõi bằng record import tại chỗ và bằng `origin/dev`.
- **Bằng chứng khối mới:** dashboard Gate 5 do bạn ký, cộng L3/L4 qua runner.
- **Quét trước mỗi commit:** token riêng tư (`$FTEL_PRIVATE_TOKENS`), dash check, `m_fpt_` (sau P2).

## 6. Rủi ro

1. **Bộ chuyển style đổi chữ của RTL lõi.** Lưới an toàn là L2 giống từng byte cộng LEC RTL với RTL. Lệch thì dừng. Không còn từ hướng B của P5 (2026-12-01): RTL lõi không đổi.
2. **CSR 3.4 có thể lệch HAS v0.19** (W1C và event thắng, đọc địa chỉ không map, `pslverr`). Khi đó dừng, đưa phương án sửa HAS hoặc thêm logic quanh register file.
3. **Lộ tên trong repo public** (flow, IP tham chiếu, vendor của model TX). Quét token ở L0 và lúc import.
4. **Độc lập:** đã xử lý ở §3. SVA và TB do một subagent không đọc RTL viết.
5. **L4 phụ thuộc code của team CSI** và việc port model TX sang VCS. Lỗi phía họ chỉ báo, không sửa.
6. **Flow PD có thể đổi nữa.** Bạn hỏi lại PD về `FTEL_SIGNOFF` và tên wrap trước P8 🔍.
7. **Công và token lớn.** Duyệt theo từng nhóm bước (§4).

## 7. Độ tin cậy

- **HIGH:** các sự kiện #1 tới #6; cách chia tầng; L2 làm lưới an toàn cho lõi.
- **MED:** ước lượng công và token; CSR 3.4 khớp HAS; độ khó khi port bộ tool sang D-PHY.
- **LOW:** L4 (model TX ở mức pad, controller của CSI); thời gian của P5.

## 8. Trạng thái

| Bước | Ngày | Kết quả |
|---|---|---|
| P0 | 2026-11-27 | Bản RTL viết tay của Block No. 8 chuyển ra ngoài repo (sha256 trùng bản gốc), cùng patch của các file trả về HEAD (`ftel_dphy_rx_pkg.sv`, `filelist_rtl.f`). `rtl_rule.md` 1.5 bỏ ngoại lệ R1 và K3 của Block No. 8. `rtl_scope`: No.8 ra khỏi rule; REQ-054, REQ-055, REQ-394 loại trừ cho tới khi import. `rtl_notes` D-31 tách quyết định ở mức spec khỏi lựa chọn của bản tay. Cổng: P3a 0 (303/303 traced), `check_rtl_rules` 0 (22 file), VCS lint 0/0/0 (wrapper, 4 run), SpyGlass lint 0 Fatal/Error/Warning, check_spec 0 (digital, top), check_figures 0 |
| P1 | 2026-11-27 | Runner trong `verification/`: `testlist.yaml` 45 test (smoke 22, full 41), `regress.py` selftest 26/26, `token_scan.py`. Baseline `_base_p1` là 507 run ngày 2026-11-04. Smoke PASS 22/22. Full (`20261127-115714-full-p1`): 36 PASS, 2 FAIL, 3 BLOCKED. Hai FAIL (`L2-TN1-skew`, `L2-TN1-drain`) là lỗi của testlist: mode trả về exit code của scenario cuối, là scenario NEG cố ý fail, nên exit 1; luật pass sửa thành exit 1 cộng dòng NEG phải có. Chạy lại phần bị chặn (`20261127-155341-full-p1rerun`) PASS 5/5. Cổng: TN1 evidence 9/9, TN2a 10/10, TN2b 12/12, ba evselftest PASS, 507/507 run giống baseline từng byte (0 missing, 0 not made again, 0 differences). RTM gộp hai run: 25 VERIFIED, 0 FAILED, 375 NO TEST. Tìm ra khi chạy: Python 3.11 trên login PATH (runner ép interpreter của chính nó), thiếu `-noIncrComp` ở 3 script VCS (kết quả VCS lint của P0 có thể rỗng; `L0-vcs-lint` của full run này thay cho nó). Công việc nằm ở branch `rx_top_verif`; `dev` giữ RTL đang test trên FPGA |
| P2 | 2026-11-27 | Tên module về `m_ftel_`, define `FTEL_SIGNOFF` ([`PLAN_RENAME_FTEL.md`](PLAN_RENAME_FTEL.md)). Công cụ mới: `name_scan.py` (kiểm, đổi, selftest; allowlist `name_scan_allow.yaml`) và `pd/run_pd.sh` (bản chép flow PD của fu3). Testlist thêm `L0-names`, `L0-names-selftest`, `L0-pd-dc`, `L0-pd-lec` (49 test: smoke 24, full 45); luật pass của 8 test chỉ dựa vào exit code hoặc quá lỏng (SpyGlass) được siết, thử trên log thật và log cài lỗi. Đổi: 25 file `git mv`, 83 file đổi chữ; HAS v0.20 (không đổi kỹ thuật), `rtl_rule` 1.6, `rtl_notes` D-32 (thay D-29), HAS RX top v0.2; req P1 resync REQ-302 và REQ-395. Mốc trước (tên cũ, flow PD hiện hành): PD DC còn 8 cell generic, LEC không link được. Cổng: smoke PASS 24/24 (`20261127-193852-smoke-p2`); DC của mình trùng bản trước khi đổi tên (4 netlist, 72 output chữ, ngoài tên, ngày và khoảng trắng ở chỗ ngắt dòng); PD DC 0 cell generic, 0 LINT-61, LEC SUCCEEDED (2854 điểm, 0 hỏng); full (`20261127-200103-full-p2`) PASS 45/45: 507/507 run giống baseline (TN1, TN2a không cần thay tên; TN2b sau `--subst`, chỉ 31 dòng ghi tên khối chỉnh), evidence 9/9, 10/10, 12/12, ba evselftest PASS; 0/33 project Vivado còn tên cũ; `rtm.json` trùng ngoài tên và mã băm; RTM của run: 25 VERIFIED, 0 FAILED, 375 NO TEST; docx XSD PASS (digital, top). Tìm ra khi làm: lần đổi tên cơ học viết lại ba ghi chép ngày 2026-11-04 không phải dòng lịch sử (sửa thành ghi cả tên cũ lẫn tên mới); script LEC của fu3 log lỗi FM-036 cho mọi IP (vấn đề của flow PD) |
| P3 | 2026-11-28 | Bộ tool của flow ở `flow/` ([`PLAN_FLOW_KIT.md`](PLAN_FLOW_KIT.md)). Chép từ kit của IP tham chiếu: 9 tool chung loại copy (bằng nguồn theo AST sau bảng tên) và 5 file loại adapted (`compare_import.py`, `make_root.py`, `flow_spec.py`, `flow_import.py`, `csr_gen.py`; chỉ khác nguồn bằng diff đã ghi, kèm lý do). Viết mới: `lock.py`, `probe/csr_probe.py`, `RUNBOOK.md`, `RULE_DELTA.md` (nháp), `RTL_PROMPT.md` và cây `selftest/` (unit đồ chơi, `toy_e2e.py`). Register map `digital/config/ftel_dphy_rx_regmap.yaml` (16 thanh ghi, 45 field); register file sinh ra chỉ nằm ở `work/csr/` cho tới P4. Danh sách token (ngoài repo) thêm các pattern của kit, theo phương án A bạn chọn. `regress.py` thêm khoá `needs.python` (selftest 28/28). Testlist thêm `L0-flow-lock`, `L0-flow-selftest` (smoke, full), `L0-csr`, `L1-flow-kit` (full): 53 test, smoke 26, full 49. Cổng: lock PASS (19 file, positive control bắt được; 1 NOTE: `inspect_rtl.py` bên tham chiếu có thay đổi chưa commit, bản của mình giữ nguyên); selftest lock 11, flow_spec 14 (`--index` cả hai HAS), flow_import 15, make_root 9, csr_gen 13; `toy_e2e` 26/26 trên VCS (root, Phase 5 với mutation 16/16 killed và inspection 16/16 lỗi cài sẵn bị bắt, sign-off, import, `--check`, `--update` 28 file bằng nhau, 6 lỗi cài sẵn đều bị bắt, checkout của flow không còn worktree hay branch của lần chạy); probe register file 19 mục, 10 lệch HAS, ghi thành finding F1 tới F9 (`PLAN_FLOW_KIT.md` §6), chưa sửa; smoke PASS 26/26 (`20261128-150331-smoke-p3b`); 4 test mới PASS ở tier full (`20261128-150040-full-p3new`; `L0-flow-lock` chạy lại ở `20261128-150122-full-p3lock`, sau khi thêm 3 tài liệu vào LOCK); quét token, dash, `name_scan` 0. Tìm ra khi làm: full import của kit ghi đè lên work in progress của một lần `--sources-only` trước đó (đã sửa: import từ chối, liệt kê file cho `git rm`, không ghi gì); VCS trả exit 0 sau `$fatal` (bench gọi `exit` qua DPI); schema report của flow cố định ngưỡng mutation là 0,85. RULE_DELTA 0.2: bạn duyệt cả 15 departure ngày 2026-11-28, RD-12 chọn (a) (REQ-ID của IP), RD-13 chọn (b) (giữ `FTEL_SIGNOFF`; việc kéo theo cho các flow không phải mô phỏng ở §4 của nó) |
| P4 | 2026-12-01 | Unit đầu `cfg_status` (Block No. 8) đi hết flow, S0 tới S6 của [`PLAN_CFG_STATUS.md`](PLAN_CFG_STATUS.md). HAS digital v0.21 (REQ-441 mới; 421 REQ; P1, P2, P3a 0 conflict) và HAS top v0.3. Register file sinh bằng `csr_gen.py`; logic quanh nó do một agent RTL riêng viết; contract, SVA và bench do một subagent khác viết, không đọc RTL. Gate 0, 1, 2, 3a, 3b bạn duyệt; **Gate 5 bạn ký ngày 2026-12-01**: regression (4,8) 13/13, ba cấu hình (4,8), (2,3), (1,1) 39/39, 0 lỗi SVA; mutation 30/36 thô, 6 tương đương, điểm 1,0; coverage line 100, condition 94,21, toggle 95,46, branch 100; inspection 4/4; dashboard 57/57 eligible. Import: 44 file vào `digital/logical/` và `verification/cfg_status/`, `--check` PASS, 0 hit token; `check_rtl_rules.py` bỏ qua file import, `flow_import.py --rules` kiểm chúng (`rtl_rule.md` 1.8, RULE_DELTA 0.5). Testlist thêm `L0-import`, `L1-cfg_status` (smoke, full) và `L1-cfg_status-full` (full): 56 test, smoke 28, full 52. So với bản viết tay (S5, [`hand_compare/REPORT.md`](hand_compare/REPORT.md)): danh sách khác biệt đăng ký trước và đóng băng; đối chứng âm 0 lệch, dương bắt 30/30 mutant; 0 lệch không giải thích, không có finding "unit sai"; bản tay nén lưu ngoài repo rồi xoá, bạn duyệt. Lõi (Block No. 1 tới 7) không đổi, nên không chạy 507 run. Tìm ra khi làm: hai lỗi của `inspect_rtl.py` và `build_report.py` (sửa, entry LOCK `adapted`); `L0-flow-lock` fail sau import vì `flow/import.json` (bạn chọn: `lock.py` bỏ qua record này). Cổng: Gate 5 ký; smoke PASS 28/28 (`20261201-172729-smoke-s6-p4b`; lần đầu `20261201-172103-smoke-s6-p4` INCOMPLETE với 2 N/A vì `python3` của shell là một env conda không có `jsonschema`, README ghi thêm module này). Commit 68fc518, a368e80, chưa push. Ghi nhận: DC báo `VER-318` ở 5 dòng, xem lại ở `syn/` hoặc PD |
