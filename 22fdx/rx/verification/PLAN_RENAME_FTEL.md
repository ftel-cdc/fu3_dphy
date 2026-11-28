# Plan P2: tên về `m_ftel_`, define `FTEL_SIGNOFF` (2026-11-27)

> - Repo `fu3_dphy`, branch `rx_top_verif`.
>   - HEAD `cef1407`, có thêm 1 file chưa commit: dòng P1 ở §8 của `PLAN_VERIF_FLOW.md`.
>   - `dev` (`5d3a691`) không đụng tới: đó là bản team FPGA đang test.
> - Đây là bước P2 của plan tổng đã duyệt (bản trong repo: `22fdx/rx/verification/PLAN_VERIF_FLOW.md`). Plan này
>   chỉ thêm chi tiết.
> - Ký hiệu: ✅ đã kiểm · ⚠️ ước lượng hoặc giả định · 🔍 kiểm khi làm.

## 0. Context

**Vì sao.** Bạn quyết ngày 27/11 cho tên quay về `m_ftel_`. `m_fpt_` chỉ là để theo flow PD lúc PD chưa đổi. Từ
đó tới nay fu3 đã đổi cả ba thứ:

| # | Sự kiện | Nguồn | Dấu |
|---|---|---|---|
| 1 | Flow PD chỉ define `FTEL_SIGNOFF`: DC ở `dc_main.tcl:37`, LEC ở `run_lec_rtl_w_preDFT.tcl:11` | fu3 `6df31da` (25/11) | ✅ |
| 2 | Bảng top của DC và của LEC: phần lớn IP nay là `m_ftel_<ip>_wrap`, vài IP còn `m_fpt_`; D-PHY chưa có dòng | `user_setup.tcl:13-32`, `fm/scripts/user.tcl:49+` | ✅ |
| 3 | Lib fu3 đổi `fpt` thành `ftel`: `m_ftel_lib_cg` (i_clk, i_en, o_clk), `m_ftel_lib_clk_inv` (i_in, o_out). Port không đổi, nhánh của lib là `FTEL_SIGNOFF`. Lib không còn cell `m_fpt_` nào | lib fu3 `b685d2b` (20/11) | ✅ |
| 4 | Lib fu2 vẫn dùng `m_fpt_lib_*`. Cell reset sync của fu2 và fu3 cùng port | fu2 `90cbcd19` | ✅ |

**Hệ quả:**
- Nhánh sign-off của `dev` đang gãy ở hai chỗ:
  - `ifdef FPT_SIGNOFF` không bao giờ được chọn;
  - `m_fpt_lib_cg` và `m_fpt_lib_clk_inv` không còn tồn tại.
- Flow PD hiện hành vì vậy sẽ để hai cell clock ở dạng behavioural, dưới dont-touch, nên không được map. Đây đúng là
  lỗi đã sửa ngày 04/11 (D-30).
- Lỗi này không ảnh hưởng FPGA.

**Phạm vi đo được ✅:**
- `m_fpt_`: 86 file, 973 chỗ. `FPT_SIGNOFF`: 16 file, 51 chỗ.
- 25 file có tên chứa `m_fpt_` (`git mv`), cộng symlink `sdc/constraint.sdc`.
- 2 hình có tên module. Cả hai do script sinh: `ftel_dphy_rx_cfg_status` từ `gen_cfg_status.py`,
  `ftel_dphy_rx_top_top` từ `gen_figures.py`.

**Kết quả mong muốn:**
- Mọi tên là `m_ftel_`, define là `FTEL_SIGNOFF`.
- Chức năng không đổi, chứng minh bằng chạy lại.
- Flow PD hiện hành của fu3 qua DC (0 cell chưa map) và LEC.

## 1. Quy tắc đổi

| Nhóm | Hiện tại | Mới | Cách |
|---|---|---|---|
| A. Module của mình | `m_fpt_dphy_rx*`, `m_fpt_ppi_act_gate`, `m_fpt_dphy_rx_top_*` (chỉ có trong tài liệu RX top) | `m_ftel_...` | `git mv` + thay chữ |
| B. Cell lib fu3 | `m_fpt_lib_cg`, `m_fpt_lib_clk_inv`, `m_fpt_lib_reset_sync_...` (nhánh sign-off, `filelist.f`, `set_env.sh`, header `rst_sync`, tài liệu) | `m_ftel_lib_*` (sự kiện #3, #4) | thay chữ |
| C. Define | `FPT_SIGNOFF` | `FTEL_SIGNOFF` | thay chữ |
| D. Câu nói về lib fu2 (giữ) | `rtl_rule` nguồn 3, dòng header "cell `m_fpt_lib_*` (FX1 lib)", K10 "port của cell lib fu2"; `rtl_notes` dòng `m_fpt_lib_dff_falling_...` | không đổi: đó là tên thật ở fu2 | allowlist |
| E. Lịch sử (giữ) | • dòng revision và history: spec v0.18, rtl_rule 1.4, TN2_REPORT 04/11, TN3_SPEC v0.3, ghi chú phiên bản của TN1/TN2 description, mục đổi tên trong README của bench;<br>• dòng có cả tên cũ lẫn tên mới;<br>• cả file `fpga/PLAN_RENAME_FPT.md`;<br>• `req/spec_review.md` §7.18 | không đổi | allowlist |
| F. Sửa tay | • `rtl_rule` N1 (tiền tố `m_ftel`) và nguồn 2 (quy tắc PD hiện hành: flow 25/11, `m_ftel_<ip>_wrap`, `FTEL_SIGNOFF`), thêm revision 1.6 ghi lại bản 04/11;<br>• hàng "Module names" của README;<br>• comment ở `ip_config.yaml`: `top_module` nay trùng mặc định của tool_flow, vẫn giữ cho rõ;<br>• luật `NAME` của `validate_req.py`: tên bị thay nay là `m_fpt_` (v0.18 tới v0.19). Đây là cập nhật theo quyết định, không phải nới luật;<br>• thông báo của `set_env.sh` | | tay |

- Các plan cũ (`PLAN_PD_SIGNOFF.md`, `PLAN_EOT_NOWAIT.md`, ...) được thay chữ như lần 04/11, theo lệ "đổi tên làm
  cơ học", để đường dẫn trong đó vẫn trỏ đúng file. Trừ nhóm E.
- **Công cụ mới `verification/name_scan.py`:** quét file đã track tìm `m_fpt_` và `FPT_SIGNOFF`. Chỉ cho phép ở các
  dòng khớp allowlist `verification/name_scan_allow.yaml` (file, regex dòng, lý do), gồm nhóm D và E.
  - `--rename --dry-run`: in mọi dòng sẽ đổi và mọi dòng được giữ, để bạn xem trước.
  - `--rename`: ghi.
  - Không có option: kiểm, thành test mới `L0-names`, chạy ở mọi tier.
  - Selftest với một dòng cài sẵn. Dùng chung allowlist cho lần đổi và cho lần kiểm, nên hai bên không lệch nhau.
- **File sinh không sửa tay, mà sinh lại:**
  - `config_pkg`;
  - `req/*.json` (`flow_check` P1/P2/P3a, chạy có state);
  - 2 hình: chạy lại script sinh hình rồi render.

## 2. Runner PD trong repo (mới): `verification/pd/run_pd.sh`

- **Đầu vào:**
  - đọc `FU3_WORKSPACE` từ `.env`, thêm tên biến vào `.env.example`;
  - source `set_env.sh` của fu3, rồi `digital/set_env.sh`.
- **Cách chạy:**
  - chép `$FU3_WORKSPACE/hw/asic/flow/{dc,fm}` vào `verification/work/pd/<stamp>/` (gitignored);
  - thêm dòng `DPHY_RX` vào hai bảng (DC `user_setup.tcl`, LEC `user.tcl`) của bản chép;
  - chạy DC theo mặc định của `fe_work/syn/run.csh` (`-no_dft`), rồi LEC `rtl_w_preDFT` so với netlist và SVF của
    chính lần DC đó.
- **Không bao giờ ghi vào checkout fu3.** Script không chứa tên nào của PDK: các tên đó lấy từ env và từ chính
  flow.
- **Tóm tắt:** số `LINT-61` (cell chưa map), diện tích, slack từng path group, trạng thái LEC và số điểm so.
- **Testlist:** `L0-pd-dc`, `L0-pd-lec`, ở tier full.
  - Cần: `dc_shell`, `fm_shell`, `FU3_WORKSPACE`, `LIB_PATH`. Thiếu thì N/A.
  - Pass: 0 `LINT-61`; `Verification SUCCEEDED`.
  - QoR so với lần 06/11 (6021,03 µm²; slack 248,08 / 940,52 / 2851,75 ps) chỉ để tham khảo, vì flow và lib của fu3
    đã đổi. Lệch lớn thì phân tích 🔍.

## 3. Các bước

| Bước | Việc | Cổng: sai thì dừng và báo | Ước lượng ⚠️ |
|---|---|---|---|
| S0 | Chép plan này vào `22fdx/rx/verification/PLAN_RENAME_FTEL.md`, bỏ tên IP tham chiếu | Quét token 0, dash 0 | 0,02 ngày |
| S1 | • `name_scan.py` + allowlist + selftest; runner PD;<br>• **trước khi đổi tên:** chạy DC của mình (`syn/run_syn.sh`), chép output sang `syn/work/_pre_p2/`; chạy PD DC + LEC trên tên cũ | • selftest `name_scan` qua;<br>• PD DC trên tên cũ dự kiến báo `LINT-61` > 0 ⚠️: đó là positive control cho thấy lỗi #1 + #3, ghi lại, không sửa | 0,2 ngày + khoảng 30 phút máy |
| S2 | • `name_scan.py --rename --dry-run`: **bạn xem danh sách các dòng giữ lại**, rồi ghi;<br>• `git mv` 25 file; trỏ lại symlink `constraint.sdc`;<br>• sửa tay nhóm F;<br>• `touch` `exp1.tcl`, `exp2.tcl`, `exp2b.tcl` (project Vivado giữ tên file cũ: phát hiện 4 của lần 04/11);<br>• sinh lại 2 hình | `name_scan` 0 hit ngoài allowlist; `git status` thấy 25 file rename | 0,15 ngày |
| S3 | Sinh lại và kiểm tĩnh:<br>• `config_pkg`;<br>• HAS v0.20: dòng revision "no technical change", K6 ghi tên wrapper, `EXPECTED` v0.20 đăng ký trước;<br>• HAS RX top v0.2; `RX_MACRO_PINS.md` 0.2;<br>• req P1 resync (dự kiến REQ-302), P2, P3a có state;<br>• `regress.py run --tier smoke` | • smoke PASS, gồm mọi test L0 và `L0-names`;<br>• `rtm.json` trùng bản cũ sau khi thay tên;<br>• docx XSD PASS (digital, top) | 0,15 ngày |
| S4 | • DC của mình so với `_pre_p2`: bỏ khoảng trắng, gộp đường kẻ (`m_ftel_` dài hơn `m_fpt_` một ký tự: phát hiện 6 của lần 04/11);<br>• PD DC + LEC sau khi đổi | • DC trùng sau khi thay tên;<br>• PD: 0 `LINT-61`, LEC SUCCEEDED | khoảng 30 phút máy |
| S5 | `regress.py run --tier full --streams 2 --tag p2`, chạy nền, **một run trọn vẹn**. Lệnh so dùng thêm `--subst m_fpt_=m_ftel_` (`compare_runs.py:173`, áp lên bản copy của baseline; chỉ `tb.txt` của TN2b mang tên module) vì `_base_p1` có trước lần đổi tên | Verdict PASS; 507/507 0 differences; evidence 9/9, 10/10, 12/12; ba evselftest PASS; `L0-pd-dc` và `L0-pd-lec` PASS | khoảng 4 giờ máy |
| S6 | Trong lúc S5 chạy, chỉ sửa các `.md` mà bench không đọc:<br>• `TN1_DESCRIPTION` 1.5, `TN2_DESCRIPTION` 1.4, các dòng của `TN1_REPORT` và `TN2_REPORT`, `TN3_SPEC` v0.4;<br>• câu hỏi cho team CSI, AFE, Tx;<br>• các README;<br>• `rtl_notes` D-29/D-30 (lib fu3, define);<br>• §8 dòng P2 của `PLAN_VERIF_FLOW.md`; memory | Quét token 0, dash 0, `name_scan` 0 | 0,15 ngày |

- **Tổng:** khoảng 0,8 ngày công cộng khoảng 5 giờ máy ⚠️. Mỗi lúc chỉ một run nặng: S1 và S4 (DC/LEC) không chạy
  song song với S5.
- **Commit, chỉ khi bạn bảo, trên `rx_top_verif`:**
  1. `refactor:` đổi tên, file sinh lại, HAS v0.20, RX top, `name_scan`, testlist;
  2. `feat:` runner PD;
  3. `docs:` tài liệu bàn giao.

## 4. Rủi ro

1. **Thay nhầm chỗ phải giữ** (lib fu2, lịch sử): allowlist cộng dry run để bạn xem trước.
2. **Cache Vivado:** `touch` tcl, build lại từ đầu.
3. **Output DC lệch vì độ dài tên:** so sau khi bỏ khoảng trắng.
4. **Bảng top của flow PD là của team PD:** mình chỉ sửa bản chép. Việc báo PD là của bạn: dòng D-PHY trong hai
   bảng, tên wrapper mới, và vấn đề `$env(...)` không có guard (đã ghi ngày 06/11).
5. **Flow hoặc lib của fu3 đổi tiếp:** runner PD đọc HEAD hiện tại của fu3, và ghi commit đó vào tóm tắt.
6. **Team FPGA và team CSI** đang cầm tài liệu tên cũ. `dev` không đổi; dòng phiên bản ghi lần đổi tên.

## 5. Ngoài plan: báo bạn, bạn quyết

1. **Hygiene ở repo public:** `rtl_notes.md:313` ghi tên một process và một cell của PDK. Câu này đã được push.
   - Đề xuất: viết lại không có hai tên đó trong S6 (sửa nội dung).
   - Việc xoá khỏi history là việc riêng, bạn quyết.
2. **fu3 có `hw/utils/check_ip_filelists.py`** (kiểm filelist của IP theo quy tắc PD). Có thể đưa vào L0 sau 🔍.
3. **Ba câu hỏi cũ vẫn chờ:** danh sách token, Python ≥ 3.12 cho `tn2b_evidence.py`, CDC/RDC.

## 6. Kiểm chứng end-to-end

- **Tên:** `name_scan.py` 0 hit ngoài allowlist (test `L0-names`); `git status` thấy 25 file rename;
  `readlink sdc/constraint.sdc` = `m_ftel_dphy_rx_wrap.sdc`.
- **Chức năng không đổi:**
  - một run full PASS, 507/507 giống baseline từng byte;
  - `rtm.json` và DC của mình trùng sau khi thay tên.
- **Sign-off:** PD DC 0 cell chưa map (S1 là mốc trước: > 0); LEC SUCCEEDED.
- **Tĩnh:** smoke PASS (L0 đủ); `check_spec` và `check_figures` 0; docx XSD PASS.

## 7. Độ tin cậy

- **HIGH:** phạm vi, các sự kiện của fu3, cách làm (theo lần 04/11, có các cổng).
- **MED:** công làm runner PD (flow đã đổi từ 06/11); số REQ phải resync.

## 8. Kết quả (2026-11-27)

| Bước | Kết quả |
|---|---|
| S0 | Plan chép vào repo; quét token 0, dash 0 |
| S1 | • `name_scan.py` selftest PASS; runner `pd/run_pd.sh` chạy được trên flow fu3 `6df31da`.<br>• DC của mình trước khi đổi tên: 4 góc, 0 lỗi, bản chép ở `digital/syn/work/_pre_p2/`.<br>• Mốc trước, flow PD trên tên cũ: DC còn 8 cell generic (hai cell clock ở dạng hành vi: 4 `GTECH_*` cổng, 2 `GTECH_BUF`, 1 `SELECT_OP`, 1 `**SEQGEN**`), 0 `LINT-61`, diện tích 5873,96 µm²; LEC không link được netlist. Plan dự kiến `LINT-61` > 0: thực tế lỗi hiện ra ở số cell generic, runner đếm cả hai |
| S2 | Dry run 940 token, 864 dòng, 83 file, 25 file đổi tên; danh sách giữ lại được duyệt ngày 2026-11-27. Sau khi ghi: `name_scan` 0 hit, `git status` 25 rename, `readlink sdc/constraint.sdc` = `m_ftel_dphy_rx_wrap.sdc` |
| S3 | `config_pkg` sinh lại; HAS v0.20 (không đổi kỹ thuật); HAS RX top v0.2, `RX_MACRO_PINS.md` 0.2; req P1 resync REQ-302 và REQ-395, P2 và P3a có state. Smoke PASS 24/24 (`20261127-193852-smoke-p2`). `req/rtm.json` trùng bản HEAD ngoài tên và mã băm file. docx XSD PASS (digital, top) |
| S4 | • DC của mình: 4 netlist trùng `_pre_p2` sau khi thay tên, bỏ ngày và khoảng trắng ở chỗ ngắt dòng (tên dài hơn một ký tự nên DC ngắt dòng khác); 72 output chữ khác trùng, ngoài thời gian chạy trong `qor.rpt`.<br>• Flow PD trên tên mới: DC 0 cell generic, 0 `LINT-61`, hai cell clock của lib fu3 có trong netlist; diện tích 5876,12 µm²; slack in2reg 44,67, reg2icg 710,57, reg2out 2129,30, reg2reg 227,79 ps; 0 vi phạm. LEC SUCCEEDED: 2854 điểm đạt, 0 hỏng; 40 điểm unmatched đều là latch clock gate do DC chèn |
| S5 | Full (`20261127-200103-full-p2`, 20:01 tới 23:22) PASS 45/45. 507/507 run giống `_base_p1` từng byte: TN1 và TN2a không cần thay tên; TN2b 449 file sau `--subst m_fpt_=m_ftel_`, không có nó thì đúng 31 file `tb.txt` khác một dòng, dòng ghi tên khối chỉnh. Evidence 9/9, 10/10, 12/12; evselftest 19, 13 và 20 ca đúng. 0/33 project Vivado còn tên cũ. RTM của run: 25 VERIFIED, 0 FAILED, 375 NO TEST, như P1 |
| S6 | `TN1_DESCRIPTION` 1.5, `TN2_DESCRIPTION` 1.4, `TN3_SPEC` v0.4, `TN1_REPORT` 1.4, `TN2_REPORT` 1.2, câu hỏi cho team CSI (dòng ngày), README của `fpga/` và của ba bench, `rtl_notes` D-32. Câu hỏi cho team AFE và Tx không nêu tên module, không đổi. Quét cuối: `name_scan` 0 hit, token 0, dash 0 |

**Phát hiện:**
1. Lần đổi tên cơ học cũng viết lại bốn ghi chép ngày 2026-11-04 không phải dòng lịch sử, làm chúng sai về lịch sử và
   mâu thuẫn với ghi chú mới ngay cạnh: ghi chú trong `fpga/README.md`, ghi chú lần chạy trong `fpga/exp1/README.md`,
   dòng D-23 "fu3 (checked 2026-11-04)" của `rtl_notes`, dòng ngày của câu hỏi cho team CSI. Cả bốn được sửa thành ghi
   cả tên cũ lẫn tên mới. Các plan cũ và các mô tả trong `rtl_notes` (D-30) mang tên mới theo lệ đổi tên cơ học.
2. Luật pass của P1 quá lỏng ở 8 test: SpyGlass PASS cả khi có lỗi, 7 test chỉ dựa vào exit code. Đã siết, thử trên
   log thật và log cài lỗi.
3. Script LEC của fu3 gắn cứng `set_dont_verify_points` vào top của SoC, nên mọi IP chạy riêng đều log 14 lỗi FM-036.
   Đây là vấn đề của flow PD; báo team PD hay không là việc bạn quyết.
4. QoR không so thẳng được với lần 2026-11-06 (6021,03 µm²; slack theo clock 248 / 940 / 2852 ps): flow fu3 nay báo
   slack theo nhóm path, và flow lẫn lib đã đổi. Path in2reg xấu nhất (44,67 ps) đi từ `i_dphy_rx_afe_hs_bit[0]` tới
   sampler ở `ddr_clk`, với input delay theo budget I/O trong SDC của mình; số này như trước khi đổi tên.
5. `syn/netlist/` của DC của mình còn netlist tên cũ của lần S1 (gitignored, có bản chép ở `_pre_p2`); chưa xoá.
