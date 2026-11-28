# Plan P3: bộ tool của flow cho D-PHY RX (2026-11-28)

> - Bản chép của plan bạn duyệt ngày 2026-11-28 (bước S0). Tên và địa chỉ của flow nội bộ, của IP tham chiếu và của
>   generator CSR không ghi ở đây; chúng chỉ nằm trong `.env` (gitignore).
> - Repo `fu3_dphy`, branch `rx_top_verif`, HEAD `56b0ff4`, working tree sạch. `dev` không đụng tới.
> - Đây là bước P3 của plan tổng đã duyệt (`22fdx/rx/verification/PLAN_VERIF_FLOW.md` §3, §4). Plan này chỉ
>   thêm chi tiết. Không đổi RTL, không đổi bench nào.
> - Ký hiệu: ✅ đã kiểm · ⚠️ ước lượng hoặc đề xuất · 🔍 kiểm khi làm.

## 0. Context

**Vì sao.** P4 (unit đầu, Block No. 8) và các bước sau cần bộ tool để:
- dựng design root;
- sinh spec của unit từ HAS;
- chạy Phase 5 (regression, mutation, coverage, inspection, report, dashboard);
- import về repo;
- sinh register file.

Plan tổng chọn chép bộ tool của IP tham chiếu (đã dùng cho nhiều unit) rồi sửa cho D-PHY. Cổng P3 là: selftest
và positive control của từng tool qua, quét token 0.

**Đã kiểm ✅:**

| # | Sự kiện | Nguồn |
|---|---|---|
| 1 | Kit của IP tham chiếu có 3 phần:<br>• **chung** (10 file, khoảng 2.000 dòng): `unit.py`, `verif.mk`, `mutate.py`, `run_mutation.py`, `cov_summary.py`, `inspect_rtl.py`, `rule_check.py`, `build_report.py`, `gate5_dashboard.py`, `compare_import.py`;<br>• **theo IP**: `make_root.py` 384, `flow_spec` 500, `import` 476, `csr_gen` 415, `reuse` 337, `core_gen` 441, `model_tables` 281 dòng;<br>• tài liệu: `RUNBOOK.md`, `RTL_PROMPT.md`, `PICK_PROMPT.md` | `wc`, docstring |
| 2 | Tool chung vẫn chứa tên IP tham chiếu, trong string và comment (`m_ftel_<ip>`, `<IP>_PATH`, `Project : ftel_<ip>`), và tên unit của nó trong comment | `grep` |
| 3 | **Danh sách token chưa bắt được:**<br>• tên của generator CSR;<br>• prefix module do generator sinh;<br>• tên unit và thuật ngữ của IP tham chiếu.<br>Chép tool sang mà không bổ sung thì lần quét có thể lọt. (Sửa ngày 2026-11-28, sau khi duyệt: tên IP tham chiếu viết hoa đã bị bắt, vì scanner so khớp không phân biệt hoa thường; lần thử đầu thiếu cờ đó) | thử 14 chuỗi với 18 pattern, cờ `re.I` của `token_scan.py` |
| 4 | Checkout của flow: `b786e33`, sạch, chưa có worktree nào. Có rule v2 (485 dòng, 14 họ rule), rule verification, generator CSR 3.4, thư viện RTL chung (FIFO, bridge APB bất đồng bộ, ...) | `git`, `ls` |
| 5 | **Generator CSR 3.4 là APB4:**<br>• có `pstrb`, `pprot`, `i_slverr_en`, `i_protect_en`;<br>• hai clock `clk_apb`/`clk_reg`;<br>• `pready` sinh từ ack.<br>**HAS §5.3 ghi APB3:** không wait state, `pslverr` Low, đọc địa chỉ không có thanh ghi trả 0 (⚠️ trong HAS) | README, RTL ví dụ của generator; HAS v0.20 |
| 6 | **HAS chưa có bảng nào liệt kê các port `cfg_*`/`sts_*` nối wrapper với Block No. 8**, chỉ có câu "nối một-một". `flow_spec` cần một bảng link hoặc bảng port để sinh port của unit | HAS §4.10, §5.3; wrapper |
| 7 | **Python:**<br>• `python3` của shell là 3.13, thiếu `jsonschema`;<br>• một Python 3.12 khác trên máy có đủ `jsonschema`, `openpyxl`, PyYAML; đường dẫn của nó vào `.env` (`FTEL_PYTHON`) | chạy thử import |
| 8 | Bảng 6-1: `CFG_LANE` có reset 0x0000_00E4 (bốn lane), nhưng câu đầu chương 6 ghi "lane field của lane ≥ `PARA_NUM_LANES` đọc 0". Với 2 lane, hai câu này mâu thuẫn | HAS chương 6 |

## 1. Phạm vi

**Chép và sửa:**

| Tool | Vào | Sửa gì |
|---|---|---|
| 10 tool chung | `verification/flow/` | Chỉ đổi tên (bảng tên ở §2) và viết lại comment, bỏ tên unit của IP tham chiếu. Logic giữ nguyên, chứng minh bằng AST (§2) |
| `make_root.py` | `verification/flow/` | Worktree `dphy/<unit>` ở `$FTEL_RTL_WORK/<unit>`. Hai đích RTL (`digital/logical`, `top/logical`). Cell của IP (`sync`, `rst_sync`, `cg`, `clk_inv`) đưa vào root ở dạng read-only và khoá bằng sha256. Bỏ phần model table và vector Python (D-PHY không có model bit-true) |
| `flow_spec.py` | `verification/flow/` | Đọc **hai HAS**: block file nằm ở `digital/doc/blocks/` thì đọc `digital/doc/spec.md`, ở `top/doc/blocks/` thì đọc `top/doc/spec.md`. Giữ cả hai cách lấy port (bảng link và bảng pin). Caption và heading theo doc kit chung, cùng định dạng 🔍 |
| `flow_import.py` | `verification/flow/` | RTL vào `digital/logical/` hoặc `top/logical/`, kèm `filelist_<unit>.f`. Không sửa `filelist_rtl.f`: việc tích hợp thuộc P4/P6. Verification vào `verification/<unit>/`, record vào `verification/flow/import.json`. Copyright và header, macro thành `FTEL_SIGNOFF`, quét token dùng lại pattern của `token_scan.py` |
| `csr_gen.py` | `verification/flow/` | Nguồn là `digital/config/ftel_dphy_rx_regmap.yaml` (mới, dạng máy của chương 6). Generator 3.4 ghim bằng sha256. Module đổi tên thành `m_ftel_dphy_rx_csr`. Có kiểm yaml so với Bảng 6-1/6-2 |
| `RUNBOOK.md`, `RTL_PROMPT.md` | `verification/flow/` | Viết lại cho D-PHY: hai HAS, gate hỏi bạn trong phiên (không có issue/PR), Gate 5 chỉ ghi chữ ký khi bạn nói rõ, testlist L1 sau import. Mục "lỗi đã trả giá" giữ nội dung, bỏ tên unit của IP tham chiếu |
| `RULE_DELTA.md` (mới) | `verification/flow/` | Đối chiếu từng rule của rule v2 với `rtl_rule` 1.6 và HAS:<br>• tiền tố `m_ftel_dphy_rx_`;<br>• nhánh `FTEL_SIGNOFF` của clock cell;<br>• dùng cell của IP;<br>• `u_dont_touch*`;<br>• sampler đặt tay.<br>**Mỗi departure cần bạn duyệt** |

**Không chép** (lý do; chép khi cần):
- `reuse`: chưa unit nào cần thư viện của flow. Cell của IP đi qua cơ chế "given" ở trên. Chép khi một unit cần
  module của thư viện, ví dụ bridge APB bất đồng bộ.
- `core_gen`: lõi D-PHY là RTL viết tay; P5 đi bằng `--rtl-source`.
- `model_tables`: chỉ dành cho ROM sinh từ model.
- `PICK_PROMPT`: D-PHY không có hàng đợi issue.

**Register file sinh ra** chỉ nằm ở `verification/work/csr/` (gitignored). Nó vào `digital/logical/` cùng lần
import của P4.

## 2. Chứng minh bản port, khoá nguồn (`flow/lock.py`, `flow/LOCK.json`)

- **Bảng tên:** prefix module, prefix file, biến repo (`<IP>_PATH` thành `DPHY_RX_ROOT`) và đường dẫn tool.
  - Tên phía IP tham chiếu chỉ đọc từ `.env` (`FTEL_FLOW_KIT_SRC`, `FTEL_FLOW_KIT_NAME`).
  - `LOCK.json` ghi tên đó dưới dạng placeholder, nên trong repo không có tên IP tham chiếu.
- **File loại "copy":** áp bảng tên lên nguồn, bỏ docstring và comment, so `ast.dump` với bản của mình. Phải bằng
  nhau.
- **File loại "adapted":** ghi sha256 của diff code đã chuẩn hoá, kèm lý do từng hunk. Có thêm thay đổi nào ngoài đó
  thì lần check fail.
- **Luôn kiểm:** sha256 của mọi file trong kit, và sha256 nguồn lúc chép. Có `.env` thì kiểm thêm nguồn hiện tại,
  để biết bên tham chiếu đã đổi hay chưa. Commit nguồn chỉ ghi mã băm.
- **Positive control:** cài một thay đổi logic vào một file "copy" trên bản chép; lần check phải bắt được.

## 3. Các bước

| Bước | Việc | Cổng: sai thì dừng và báo | Ước lượng ⚠️ |
|---|---|---|---|
| S0 | • Chép plan vào `22fdx/rx/verification/PLAN_FLOW_KIT.md`, bỏ tên flow và tên IP tham chiếu;<br>• **bổ sung danh sách token** (file riêng của bạn, ngoài repo), trước khi chép bất cứ gì: tên IP tham chiếu mọi kiểu chữ, tên generator CSR, prefix module của generator, tên unit và thuật ngữ đặc trưng của IP tham chiếu. Bạn duyệt cùng plan này | 12 chuỗi thử (sự kiện #3) đều bị bắt; quét repo vẫn 0 hit | 0,05 ngày |
| S1 | • 10 tool chung: chép, đổi tên, viết lại comment;<br>• `lock.py` + `LOCK.json` | • `lock.py --check` PASS: file "copy" bằng AST, file "adapted" khớp diff đã ghi;<br>• positive control bị bắt;<br>• quét token, dash, `name_scan` 0 | 0,5 ngày |
| S2 | `make_root.py`, `flow_spec.py`, `flow_import.py`: sửa theo §1. Mỗi tool có `selftest`, không cần VCS, với các lỗi cài sẵn:<br>• `flow_spec`: thiếu bảng; dòng không có; port lệch độ rộng; output cũ hơn nguồn; `--index` đọc được mọi mục và mọi bảng của cả hai HAS;<br>• `flow_import`: file đã import bị sửa thì `--check` fail; token cài sẵn thì import dừng, không ghi gì; chưa có Gate 5 thì không import RTL;<br>• `make_root`: cell given bị sửa thì dừng | Ba selftest PASS, mọi lỗi cài sẵn bị bắt | 1 ngày |
| S3 | **Hook CSR:**<br>• `ftel_dphy_rx_regmap.yaml`;<br>• `csr_gen.py`: yaml, rồi workbook, rồi generator 3.4, rồi RTL; kiểm offset, reset, quyền truy cập, port, phần cứng thắng ở W1C;<br>• kiểm yaml so với Bảng 6-1/6-2, có lỗi cài sẵn.<br>**Probe** (VCS, `verification/flow/probe/`, không phải bằng chứng Gate 5) đo register file sinh ra theo §5.3 của HAS:<br>• số chu kỳ mỗi lần đọc/ghi;<br>• đọc/ghi địa chỉ không có thanh ghi;<br>• `pslverr`;<br>• buộc `pstrb`/`pprot` cho APB3;<br>• field lane khi `PARA_NUM_LANES` < 4 | • Check PASS, lỗi cài sẵn bị bắt;<br>• probe chạy hết;<br>• **mọi chỗ lệch HAS thành finding cho Phase 0 của P4, không sửa ở P3** | 0,5 ngày |
| S4 | **Unit đồ chơi end-to-end** (`flow/selftest/toy/`: counter nhỏ, 3 test, vài property, record Phase 1 tới 3a viết sẵn và hợp lệ với schema của flow):<br>• `make_root` vào worktree detached tạm, xoá sau khi chạy;<br>• chuỗi `verif.mk` trên VCS;<br>• import vào một bản chép tạm của repo, `--check`;<br>• `make_root --update` cho ra lại đúng các file.<br>Lỗi cài sẵn:<br>• một test hỏng thì regression FAIL;<br>• bỏ một test thì xuất hiện mutant sống;<br>• không có file signoff thì `signed_off` là false;<br>• sửa một file đã import thì `--check` FAIL | Mọi bước PASS, mọi lỗi cài sẵn bị bắt. Checkout của flow không còn worktree hay branch nào của lần chạy | 0,7 ngày + khoảng 15 phút máy |
| S5 | **Tích hợp và tài liệu:**<br>• `RUNBOOK.md`, `RULE_DELTA.md`, `RTL_PROMPT.md`;<br>• `.env.example` thêm `FTEL_FLOW_KIT_SRC`, `FTEL_FLOW_KIT_NAME`, `FTEL_PYTHON`;<br>• `regress.py`: thêm khoá `needs.python` (module Python; thiếu thì N/A), kèm selftest;<br>• testlist:<br>&nbsp;&nbsp;◦ `L0-flow-lock` (smoke);<br>&nbsp;&nbsp;◦ `L0-flow-selftest` (smoke);<br>&nbsp;&nbsp;◦ `L0-csr` (cần `FTEL_CSR_GEN`);<br>&nbsp;&nbsp;◦ `L1-flow-kit` (unit đồ chơi, full; cần VCS và `FTEL_RTL_FLOW`);<br>• README; dòng P3 ở §8 của `PLAN_VERIF_FLOW`; memory | • smoke PASS;<br>• 4 test mới PASS ở tier full;<br>• quét token, dash, `name_scan` 0;<br>• RULE_DELTA: bạn duyệt từng departure | 0,4 ngày |

- **Tổng:** khoảng 3 ngày công cùng khoảng 30 phút máy ⚠️. Plan tổng ghi 2 ngày; phần thêm là selftest, unit đồ
  chơi và probe CSR.
- **Không chạy full 507 run:** P3 không đổi RTL, bench hay `filelist`. Smoke cộng các test mới là đủ.
- **Commit, chỉ khi bạn bảo:** `feat:` bộ tool của flow, một commit.

## 4. Rủi ro

1. **Lộ tên qua kit chép sang.** Lớp chặn: S0 bổ sung token trước, S1 viết lại comment, quét token ở mọi cổng.
2. **`flow_spec` lệch cấu trúc HAS của D-PHY.** Selftest `--index` trên cả hai HAS chạy ngay ở S2.
3. **Generator lệch HAS** (sự kiện #5, #8). Probe đo và ghi finding; quyết định thuộc Phase 0 của P4. Nếu phía APB
   chạm sang SoC hoặc team khác, phương án và tác động lên từng team để bạn quyết rồi hỏi họ.
4. **Checkout của flow dùng chung với IP tham chiếu.** Selftest chỉ dùng worktree detached rồi xoá. Branch
   `dphy/<unit>` chỉ xuất hiện từ P4.
5. **Mỗi lúc chỉ một run nặng:** S3, S4 dùng VCS; không chạy song song với run nào khác.

## 5. Kiểm chứng end-to-end

- `lock.py --check`: file "copy" bằng AST với nguồn, file "adapted" khớp diff đã ghi, positive control bị bắt.
- Selftest của `make_root`, `flow_spec`, `flow_import`, `csr_gen`: mọi lỗi cài sẵn bị bắt.
- `L1-flow-kit`: unit đồ chơi đi trọn từ root qua Phase 5, import, `--check` tới `--update`.
- Probe CSR: bảng so với §5.3 và chương 6 của HAS, kèm danh sách finding.
- `regress.py run --tier smoke` PASS, cộng 4 test mới ở tier full; quét token, dash, `name_scan` 0.

## 6. Finding đã thấy, chuyển cho P4 Phase 0

1. HAS thiếu bảng link hoặc bảng port `cfg_*`/`sts_*` giữa wrapper và Block No. 8 (sự kiện #6).
2. APB3 trong HAS so với APB4 của generator: wait state, `pslverr`, địa chỉ không có thanh ghi (sự kiện #5). Probe
   ở S3 đã đo, xem bảng dưới.
3. Reset của `CFG_LANE` so với câu "lane ≥ `PARA_NUM_LANES` đọc 0" (sự kiện #8).

**Kết quả probe S3 (2026-11-28)** ✅ đo bằng VCS: `verification/flow/probe/csr_probe.py`, register file sinh bởi
generator 3.4 từ `digital/config/ftel_dphy_rx_regmap.yaml`, bus buộc theo APB3 (`pstrb` 4'hF, `pprot` 0,
`i_protect_en` 0, `i_slverr_en` 0, một clock). Kết quả ở `verification/work/csr/probe/probe.md` (gitignored).
Probe không phải bằng chứng của gate nào.

Khớp HAS (9 mục): reset của 16 thanh ghi và của các output `cfg_*`; bit không liệt kê đọc 0; đọc địa chỉ không có
thanh ghi trả 0, ghi vào đó bị bỏ qua; `pslverr` Low; ở W1C, event trong chu kỳ clear thắng; lint VCS 0 message
(positive control bắt được lỗi cài sẵn).

Lệch HAS, finding cho Phase 0 của P4 (không sửa ở P3):

| # | Mục | HAS | Đo được |
|---|---|---|---|
| F1 | Số chu kỳ mỗi lần đọc/ghi | §5.3: 2 chu kỳ `pclk`, không wait state | 3 chu kỳ (1 wait state). Đọc lấy mẫu ở chu kỳ access đầu; ghi có hiệu lực ở edge 2, access kết thúc ở edge 3 |
| F2 | `paddr` bit 1:0 | Bảng 5-3: bỏ qua | Không bỏ qua: đọc 0x01 đến 0x03 trả 0, ghi 0x0A không tới `CFG_TINIT` |
| F3 | W1C theo từng cờ | §4.10, Bảng 6-2: mỗi bit lane là một cờ | Ưu tiên phần cứng theo cả field 4 bit: clear lane 1 bị mất khi lane 0 có event cùng chu kỳ (đọc 0b0011, HAS cần 0b0001) |
| F4 | Clear counter cùng cờ | §4.10: ghi 1 vào cờ thì clear counter | File sinh ra không có output nào báo lần ghi của bus; counter (input RO) không thấy lần clear |
| F5 | Lane field ≥ `PARA_NUM_LANES` | Chương 6: đọc 0 | File sinh ra không có tham số lane: field RW đọc lại giá trị đã ghi ở mọi số lane; reset 0xE4 có lane 2, 3 |
| F6 | Port ngoài Bảng 5-3 | Chỉ tín hiệu APB3 | Thêm `i_clk_reg`, `i_rst_n_reg`, `i_apb_pstrb`, `i_apb_pprot`, `i_protect_en`, `i_slverr_en`; Block No. 8 phải buộc chúng |
| F7 | Độ dài tên | NAM-07: tối đa 30 ký tự | 19 tên dài hơn, ví dụ `w_cfg_hs_rx_timeout_hs_rx_timeout_cyc_nxt` (41) |
| F8 | Field của `CNT_*` | Bảng 6-2 | Bảng 6-2 không có dòng nào cho bảy thanh ghi `CNT_*`; register map lấy theo mô tả của Bảng 6-1 |
| F9 | `deskew_bypass` | §4.10: field cấu hình khi `PARA_DESKEW_EN` = 1 | Chương 6 không có thanh ghi hay field nào cho nó |

Thông tin thêm: nếu `i_slverr_en` = 1 thì đọc lệch địa chỉ trả `pslverr` 1 (2 chu kỳ), và `pslverr` giữ giá trị cũ
sau khi `i_slverr_en` về 0. Không ảnh hưởng khi buộc 0.

Mỗi finding cần bạn quyết ở Phase 0 của P4: sửa HAS, thêm logic quanh register file ở Block No. 8, hay đổi cách
dùng generator. Nếu phía APB chạm sang SoC hoặc team khác, sẽ có phương án và tác động lên từng team để bạn quyết.

## 7. Độ tin cậy

- **HIGH:** kiểm kê kit, cách chứng minh bản port (AST, diff đã ghi), lý do không chép bốn tool.
- **MED:** công làm `flow_spec` và `make_root` cho hai HAS; tổng 3 ngày.
- **LOW:** kết quả probe CSR; chưa biết lệch HAS bao nhiêu.
