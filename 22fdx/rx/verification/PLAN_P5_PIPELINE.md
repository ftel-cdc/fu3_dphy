# Plan: P5 còn lại theo flow giản lược (chỉ ký Gate 5), chạy pipeline, giữ RTL lõi (2026-12-08)

Bạn duyệt ngày 2026-12-08 (plan mode). Plan gốc của P5 là `PLAN_P5_CORE.md`; plan này thay cách chạy các bước P5.5 tới P5.9 của nó, còn phương pháp B (§2 của plan gốc) giữ nguyên.

## 0. Context

- **Yêu cầu của bạn (2026-12-08):**
  - áp cách giản lược của flow ở IP tham chiếu (IP mà bộ kit được chép từ đó) vào DPHY: bạn chỉ ký Gate 5;
  - làm song song hoặc pipeline khi có thể, để nhanh hơn;
  - ở DPHY, hạn chế thay đổi RTL nhất có thể.
- **Flow của IP tham chiếu đã làm gì** ✅ (đọc runbook §3 và §6 và plan flow §10, §12 của IP đó):
  - Gate 1, 2, 3a, 3b, 4: agent lấy phương án khuyến nghị (ma trận cộng một critic agent), ghi vào "Nhật ký quyết định" để bạn hậu kiểm;
  - record ghi `"Approved by delegation of the HW owner (...): recommended options taken, post-review pending."`;
  - **chỗ spec hở hoặc mơ hồ vẫn hỏi bạn**; không bao giờ sửa riêng bench hoặc RTL cho khớp nhau;
  - Gate 5: chỉ bạn ký;
  - song song: mỗi unit một root và một agent; mỗi máy chỉ một lần chạy nặng.
- **DPHY hiện tại** ✅:
  - bạn duyệt Gate 1, 2, 3a, 3b của từng unit rồi mới ký Gate 5; các unit làm nối tiếp nhau.
  - `cl_ctrl` mất khoảng 3 ngày, gấp đôi ước lượng 1,5 ngày. Phần lớn là chờ ở gate: 3a có 2 vòng phản biện với 4 agent, cộng bước F.
  - Còn 5 unit: `timing_init`, `dl_ctrl`, `ppi_out`, `hs_datapath`, `afe_adapter`.
- **Bản này đã qua một vòng phản biện** (agent đọc plan, kit và flow của IP tham chiếu): 12 điểm, tôi kiểm lại trong code và sửa theo tất cả. Các thay đổi chính so với bản nháp:
  - bỏ quy tắc "HAS theo RTL" do agent tự quyết;
  - phiên chính không chọn phương án cho oracle;
  - nhật ký quyết định tách khỏi evidence;
  - audit agent theo danh sách cho phép thay vì danh sách cấm;
  - HAS sửa một lần trước mọi Gate 5;
  - ước lượng tăng lên.

## 1. Sự kiện đã kiểm ✅

| # | Sự kiện | Nguồn |
|---|---|---|
| 1 | Kit chỉ kiểm `gate_status` và `approval.status` là `approved`, không kiểm ai duyệt | `flow_import.py:320` |
| 2 | `build_report.py:133` ký mọi REQ eligible không nằm trong `excluded`. Nó không đọc `requirements` của file chữ ký, và không có selftest | `build_report.py` |
| 3 | File chữ ký không ghi sha nào. Import thay đường dẫn root bằng `$FTEL_RTL_ROOT` (`portable()`), nên sha phải tính trên text đã chuẩn hóa | `flow_import.py:166-179` |
| 4 | Import chép `work/gate5_evidence.md` và `work/explore/*.sh`, `*.log`. Một file mới phải được thêm vào `FLOW_SRC` | `flow_import.py:89-91` |
| 5 | Evidence của `cl_ctrl` có tên nội của RTL (`w_abort`, `reg_state`), nên agent không đọc RTL thì không được đọc evidence | `cl_ctrl/work/gate5_evidence.md` |
| 6 | `unit_regress.py` fail khi danh sách worktree của checkout flow đổi trong lúc chạy, nên `make_root` không được chạy song song với `L1-*-full` | `unit_regress.py:161-174` |
| 7 | `L0-import` chỉ kiểm `cfg_status`; `cl_ctrl` đã import ngày 12-07 nhưng chưa có trong đó | `testlist.yaml:260-272` |
| 8 | Câu `report.delegation` trong `unit.json` của `cl_ctrl` ghi "the user, who answers the gates", và đi vào note của rtm | `build_report.py:153` |
| 9 | Prompt của X (3a), critic và Y (3b, 4) chỉ nằm trong transcript; audit ranh giới làm bằng tay. Subagent chạy nền và báo khi xong | transcript của phiên; thử ngày 12-08 |
| 10 | Máy dùng chung: RAM còn khoảng 11 GB; `/home` còn 87 GB. Tính toán của Phase 5 chỉ mất vài phút mỗi unit, nên nút thắt là agent và các quyết định, không phải VCS | `free`, `df`, regress 12-07 |
| 11 | Cổng của `ppi_out` toàn là PPI, phía team CSI; câu hỏi cho team CSI chưa gửi | memory, HAS |

## 2. Quy tắc mới (RD-21)

### 2.1 Ai quyết gì

| Việc | Ai làm | Ai duyệt |
|---|---|---|
| Phase 1, 2: chọn REQ, config | Phiên chính, theo luật của `cl_ctrl` | Critic không đọc RTL soát cùng lô với 3a. Có bất đồng thì gắn ⚠️ lên Gate 5 |
| 3a: contract, điểm mở, cách đọc chỗ HAS mơ hồ | X (không đọc RTL), mỗi điểm có ma trận | Critic (không đọc RTL) đọc cùng nguồn, một vòng cho cả lô. Đồng ý thì lấy. Bất đồng thì giữ phương án của X và gắn ⚠️ lên Gate 5, phiên chính không phân xử |
| 3b, 4: checker, bench | Y (không đọc RTL) | Kiểm hình thức (compile, self-check, lỗi cài sẵn) và audit |
| Phase 5: adapter, chạy, evidence | Phiên chính | Theo §2.2 |
| Gate 5 | **Bạn** | |

- Record ghi `approved`, với `decision_note`: "Approved by delegation of the HW owner (2026-12-08, RD-21): option of the RTL-blind author confirmed by an RTL-blind critic; decisions in work/decisions.md; post-review at Gate 5".
- `report.delegation` của `unit.json` viết câu mới theo RD-21 (sự kiện 8).
- **Nhật ký quyết định** là `work/decisions.md` của root, tách khỏi evidence (sự kiện 5).
  - Không chứa tên nội của RTL; leak scan ở Q0 kiểm việc này.
  - X, critic và Y đọc được file này.
  - Mỗi dòng gồm: id, gate, điểm mở, phương án, điểm ma trận, kết luận của critic, chỗ ghi, cờ ⚠️.
  - Import chép file, và chữ ký Gate 5 gắn với sha của nó.
- **Báo không chặn:** sau 3a và sau Phase 5 của mỗi unit, tôi gửi tóm tắt khoảng 5 dòng trong chat. Bạn có thể phản đối bất cứ lúc nào, công việc không chờ.

### 2.2 Giữ RTL lõi: khi bench và RTL lệch nhau

| # | Loại (VER-10) | Ai quyết | Xử lý |
|---|---|---|---|
| a | **Bench sai:** bench trái một câu HAS, có trích dẫn | Ủy quyền | Y sửa. Y chỉ nhận check bị fail và câu HAS, không nhận RTL. Ghi vào `decisions.md` |
| b | **Spec và RTL lệch:** HAS rõ mà RTL làm trái; hoặc chỗ mơ hồ chỉ lộ ra ở Phase 5; hoặc RTL làm theo cách đọc khác với cách X đã chọn | **Bạn** | Chỉ phần việc dính finding dừng lại; unit khác chạy tiếp. Ma trận 3 phương án: (1) sửa RTL qua luồng sửa nhỏ §2.7; (2) HAS theo RTL; (3) loại REQ và mở bug. **Khuyến nghị nghiêng về phương án không đổi RTL** khi chức năng không hỏng và không chạm mục c. **Khuyến nghị phải qua critic các finding** (đọc RTL, HAS và tài liệu team bị chạm; `AGENT_PROMPTS.md` §4) trước khi đưa bạn; câu hỏi ghi khuyến nghị đầu, ý critic và khuyến nghị sau critic (thêm 2026-12-09, bạn duyệt) |
| c | **Chạm team khác:** chân PPI và AFE, field status hoặc counter mà phần mềm hoặc driver đọc (Table 6-1, 6-2), timing của Tx | **Bạn**, rồi hỏi team đó | Không bao giờ ủy quyền |

- Không có cách nào để agent tự quyết "HAS theo RTL": finding D6 của `cl_ctrl` chính là một câu mơ hồ mà RTL đọc theo một cách, và đó là bug thật.
- Sửa RTL (nếu bạn chọn): L2 full, PD, merge sang `dev` và báo team FPGA gộp một lần ở P5.10, như §2.7.
- **Luồng sửa kit (ủy quyền, mới).** `cl_ctrl` cần 3 lần sửa kit, mỗi lần một plan riêng; luồng này bỏ bước plan đó. Áp dụng khi đủ 4 điều kiện:
  - chỉ sửa `verification/flow/`, không chạm RTL hay oracle;
  - có ca selftest fail trước khi sửa và pass sau khi sửa;
  - LOCK ghi riêng entry;
  - `L0-flow-selftest` và `L1-*-full` của mọi unit đã import PASS, rtm và report giống từng byte.

  Mỗi lần sửa ghi vào `decisions.md` của unit liên quan. Không đủ điều kiện thì làm plan riêng.

### 2.3 Không ủy quyền

- Chữ ký Gate 5, mọi thay đổi RTL, §2.2 b và c, commit, push, merge sang `dev`.
- **REQ không được kiểm ở unit nào:**
  - REQ ở `NOT_PICKED`, `OUT_OF_UNIT`, hay mục `not_verified` "checked with that block" phải có chủ trong ledger: một unit khác (kèm phần nó kiểm) hoặc L2.
  - REQ không có chủ được liệt kê riêng khi xin ký Gate 5, như một exclusion bạn quyết.

### 2.4 Song song và pipeline

| Tài nguyên | Luật |
|---|---|
| Agent | Tối đa **3 agent chạy cùng lúc** (vì quota). Mỗi agent chỉ ghi vào root của unit mình. Prompt lấy từ `flow/AGENT_PROMPTS.md`, có danh sách đường dẫn được đọc |
| Ranh giới | X, critic và Y chỉ đọc: spec của unit, record Phase 1 tới 3a, `decisions.md`, `P5_ERRATA.md`, `P5_LEDGER.md`, HAS. Mỗi agent xong thì chạy `audit_agent.py` (Q0) |
| Checkout của flow | Một khóa (`flock`) cho mọi thao tác trên `$FTEL_RTL_FLOW`: `make_root` và `unit_regress` (sự kiện 6) |
| Slot nặng | Một lần chạy VCS nặng mỗi lúc. Trước khi chạy: RAM trống ít nhất 8 GB, đĩa trống ít nhất 20 GB; `JOBS=4`; nén log mutation lớn sau mỗi run |
| Ghi vào repo | Chỉ phiên chính ghi, mỗi lần một việc: import, testlist, `import.json`, LOCK |
| HAS | Đóng băng ở v0.23 tới Q4:<br>• erratum vào `verification/P5_ERRATA.md`, chỉ chữ của HAS;<br>• contract ghi sha của file errata nó đã đọc;<br>• HAS v0.24 làm **một lần**, sau Phase 5 của cả 5 unit và **trước mọi Gate 5**, để mỗi unit chỉ ký một lần |
| Ledger | `verification/P5_LEDGER.md` (không có tên RTL), hai bảng:<br>• link giữa các unit theo bảng link của HAS §5.4: giả định của bên nhận và property của bên phát, ví dụ `timing_init` sang `cl_ctrl` và `dl_ctrl`, `afe_adapter` sang `hs_datapath`;<br>• REQ chia hoặc chuyển giữa các unit.<br>X ghi dòng của unit mình; critic kiểm chéo. Dòng chưa khớp thì gắn ⚠️ lên Gate 5, kể cả các dòng của `cl_ctrl` đã ký |
| Trạng thái | Bảng pipeline ở `PLAN_P5_CORE.md` §10 (unit, stage, agent đang chạy, việc kế), cập nhật sau mỗi bước, để làm tiếp được sau `/clear` |

## 3. Các bước

| Bước | Việc | Cổng: sai thì dừng | Ước lượng ⚠️ |
|---|---|---|---|
| Q0 | **Quy tắc:**<br>• `RULE_DELTA.md` 0.9: RD-21;<br>• `RUNBOOK.md` §2, §7;<br>• `PLAN_P5_CORE.md` §2.7 tới §2.9, §4, §9, §10;<br>• `AGENT_PROMPTS.md` (khái quát từ các prompt của `cl_ctrl`, sạch token);<br>• `P5_ERRATA.md`, `P5_LEDGER.md` (header và các dòng của `cl_ctrl`).<br>**Kit:**<br>• K1 `build_report.py`: chữ ký format 2 gồm `requirements` và `sha256` của evidence, decisions, structured_spec, contract và DUT, tính trên text đã chuẩn hóa như import. Chỉ ký REQ trong danh sách và khi mọi sha khớp; lệch thì báo "chữ ký cũ" và không ký REQ nào. Không có format: chỉ chấp nhận cho `cfg_status` và `cl_ctrl`, giữ cách cũ;<br>• K2 `flow_import.py`: thêm `work/decisions.md` vào `FLOW_SRC`;<br>• K3 `audit_agent.py` mới:<br>  - danh sách cho phép, gồm tên tool và tiền tố đường dẫn; FAIL khi gặp tool lạ, đường dẫn ngoài danh sách, `grep`, `rg` hay `find` không có đường dẫn cho phép, `git show`, `git log -p`, MCP, web, agent lồng nhau, 0 call đọc được, hoặc thiếu transcript;<br>  - đọc cả code REPL;<br>  - leak scan: tên nội của RTL không có trong HAS mà xuất hiện ở output của agent;<br>• K4 `flock` trong `make_root.py` và `unit_regress.py`;<br>• K5 `L0-import` thêm `cl_ctrl` (sự kiện 7) | • Selftest của K1 tới K4, mỗi đường vòng có một lỗi cài sẵn bị bắt;<br>• `rtm.json` và report của `cfg_status`, `cl_ctrl` giống từng byte trước và sau;<br>• `L1-cfg_status-full`, `L1-cl_ctrl-full`, `L1-flow-kit`, `L0-flow-selftest` (thêm `build_report`, `audit_agent`), scan L0 và smoke PASS;<br>• LOCK ghi riêng từng entry | 1 tới 1,5 ngày |
| Q1 | **Phase 1, 2 cho cả 5 unit:**<br>• `make_root.py <unit>`;<br>• `build_*.py` theo mẫu `cl_ctrl`;<br>• `unit.json` với câu RD-21;<br>• **phân chia REQ:** mỗi REQ trong phạm vi RTL của Block No. 1 tới 8 có chủ (một hay nhiều unit, mỗi unit ghi phần mình kiểm) hoặc thuộc L2, hoặc vào danh sách exclusion ở §2.3 | Schema hợp lệ; dựng lại giống từng byte; mọi REQ đều có chỗ | 1 ngày |
| Q2 | **Agent, chia 2 đợt:**<br>• đợt 1: `timing_init`, `dl_ctrl`, `ppi_out`. `ppi_out` vào sớm để các điểm PPI (§2.2 c) lộ ra sớm, gom thành câu hỏi cho team CSI;<br>• đợt 2: `hs_datapath`, `afe_adapter`.<br>Mỗi unit: X (3a, dòng ledger, chỗ mơ hồ), rồi critic (Phase 1, 2, 3a, ledger), rồi Y (3b, 4). Audit sau mỗi agent | Audit sạch; self-check trên model hành vi pass; lỗi cài sẵn bị bắt | Song song với Q3 |
| Q3 | **Phase 5** từng unit khi sẵn sàng, trong slot nặng:<br>• adapter, `rtl.mk`, `cm_hier.cfg`;<br>• `make dut-compile regression mutation JOBS=4 coverage inspection report dashboard`;<br>• sha RTL trước và sau;<br>• evidence; finding theo §2.2 | Eligible n/n; mutation ≥ 0,85; sha RTL bằng nhau, trừ bản sửa bạn đã cho | Song song với Q2 |
| Q4 | **HAS v0.24, một lần:**<br>• answer key trước;<br>• erratum lấy từ `P5_ERRATA.md` và từ các finding bạn đã quyết;<br>• req flow resync;<br>• refresh record của 5 unit mới, `cl_ctrl` và `cfg_status`;<br>• REQ đổi nghĩa thì làm delta theo §2.1 rồi chạy lại Phase 5 của unit đó | P1, P2, P3a 0 conflict; `L1-*-full` của các unit đã import PASS | 1 ngày |
| Q5 | **Gate 5:**<br>• mỗi unit một file chữ ký format 2;<br>• khi xin ký, tôi liệt kê các mục ⚠️, các dòng ledger chưa khớp và các exclusion;<br>• bạn có thể ký nhiều unit trong một lời, miễn lời đó nêu tên từng unit.<br>Sau đó **import từng unit**: `--check`, `--rules`, testlist `L1-<unit>` và `L1-<unit>-full`, `L0-import`; rồi `L1-*-full` và smoke. `cl_ctrl` chỉ ký lại khi Q4 đổi tập REQ hoặc nghĩa của REQ (RUNBOOK §6) | Report ký đúng danh sách; import PASS; smoke PASS | 0,5 ngày |
| Q6 | **P5.10:**<br>• full tier, khoảng 5 giờ máy;<br>• `git diff origin/dev` trên Block No. 1 tới 7 chỉ còn bản sửa có evidence;<br>• đóng P5 | Full PASS | 0,5 ngày + 5 giờ máy |

**Thời gian** ⚠️ (độ tin cậy LOW):
- Pipeline: **khoảng 8 tới 11 ngày**, chưa tính thời gian bạn trả lời các finding mục b và c.
- Nối tiếp như cũ: plan cũ ước 10 ngày, nhưng `cl_ctrl` thực tế mất gấp đôi ước lượng, nên có thể tới khoảng 15 ngày trở lên.
- Phần lợi đến từ hai chỗ: gate không còn chờ bạn, và 3 agent chạy song song.
- **Token** ⚠️: khoảng 60 tới 75 triệu cho 5 unit (§4 của plan cũ ước 70 tới 90 triệu cho 6 unit). Tiêu nhanh hơn vì chạy song song. Quota cạn thì hạ số agent chạy cùng lúc; quy tắc không đổi.
- **Commit (chỉ khi bạn bảo):**
  - `docs:` và `feat:` cho Q0;
  - `docs:` cho Q4;
  - `feat:` cho mỗi unit ở Q5;
  - một commit cho Q6.

## 4. Ma trận chọn cách chạy

Trọng số: tốc độ 4, công của bạn 2, nhất quán giữa các unit 2, tranh chấp máy 2, token 1, khả năng hậu kiểm 1. Điểm từ 1 tới 5.

| Phương án | Tốc độ | Công của bạn | Nhất quán | Tranh chấp | Token | Hậu kiểm | Tổng |
|---|---|---|---|---|---|---|---|
| A. Nối tiếp, chỉ ủy quyền gate | 2 | 5 | 5 | 5 | 4 | 5 | 47 |
| **B. Pipeline: một phiên chính điều phối, tối đa 3 agent, một slot nặng, HAS sửa một lần** | 4 | 5 | 4 | 4 | 3 | 4 | **49** |
| C. Mỗi unit một phiên riêng từ đầu tới cuối (như prompt chọn việc của IP tham chiếu) | 5 | 2 | 2 | 2 | 2 | 3 | 37 |

- **C thua** vì 3 lý do:
  - nhiều phiên chạy VCS trên một máy dùng chung;
  - import đụng nhau;
  - mỗi phiên tự đọc HAS theo cách riêng.

  IP tham chiếu có hai người và một issue queue.
- **B hơn A** nhờ tốc độ: trong lúc agent của unit này viết contract, unit khác chạy Phase 5.

## 5. Rủi ro

1. **Bạn bác một quyết định ủy quyền lúc ký**, nên phải làm lại một phần. Giảm bằng:
   - báo không chặn sau 3a và sau Phase 5;
   - cờ ⚠️ cho mọi bất đồng của critic;
   - làm delta chỉ phần bị ảnh hưởng.
2. **Nhiều finding mục b và c cần bạn trả lời**, ví dụ `ppi_out` toàn là PPI. Unit đó chờ nhưng các unit khác chạy tiếp. Câu hỏi cho team CSI gom lại một lần.
3. **Agent đọc nhầm RTL:** danh sách cho phép, audit sau mỗi agent, và leak scan trên output.
4. **Link giữa các unit chỉ được kiểm ở L2:** ledger kiểm giả định của bên nhận với property của bên phát; chỗ chưa khớp gắn ⚠️.
5. **`afe_adapter` nhiều clock** (DDR, byte, core) có thể không vừa bench của flow. Nếu X hoặc Y thấy không khả thi thì dừng riêng unit này và báo bạn.
6. **Máy dùng chung:** kiểm RAM và đĩa trước mỗi run nặng, không chạy chồng.
7. **Kit còn lỗ chưa thấy:** đi luồng sửa kit §2.2; không đủ điều kiện thì làm plan riêng.

## 6. File chính

- **Sửa:**
  - `22fdx/rx/verification/flow/`: `RUNBOOK.md`, `RULE_DELTA.md`, `build_report.py`, `flow_import.py`, `make_root.py`, `unit_regress.py`, `LOCK.json`, `selftest/`;
  - `verification/`: `PLAN_P5_CORE.md`, `testlist.yaml`.
- **Mới:**
  - `flow/AGENT_PROMPTS.md`, `flow/audit_agent.py`;
  - `verification/P5_ERRATA.md`, `verification/P5_LEDGER.md`;
  - `verification/<unit>/` khi import;
  - root `$FTEL_RTL_WORK/<unit>` ngoài repo.
- **Dùng lại:**
  - `gate5_dashboard.py`, `regress.py`, `lock.py`, `verif.mk`;
  - `portable()` của `flow_import.py` để chuẩn hóa text trước khi tính sha;
  - mẫu `work/build_*.py` và `unit.json` của `cl_ctrl`.
- **Không đổi:** `digital/logical/` (trừ bản sửa bạn cho theo §2.2 b), HAS cho tới Q4.

## 7. Kiểm chứng end-to-end

- **Q0:**
  - selftest của K1 tới K4, với lỗi cài sẵn cho từng đường vòng;
  - rtm và report của 2 unit đã ký giống từng byte;
  - `L1-*-full`, `L1-flow-kit`, scan L0 và smoke PASS.
- **Mỗi unit:**
  - audit và leak scan sạch cho mọi agent;
  - report chỉ ký đúng danh sách REQ trong chữ ký format 2;
  - `flow_import --check`, `L0-import`, `L1-<unit>`, `L1-<unit>-full` và smoke PASS;
  - sha RTL bằng `logical/`.
- **Cuối:**
  - phân chia REQ đủ, ledger không còn dòng nào chưa xử lý mà không gắn ⚠️;
  - `git diff origin/dev` trên Block No. 1 tới 7 chỉ còn bản sửa có evidence;
  - full tier PASS; scan `L0-dash`, `L0-tokens`, `L0-names` 0.

## 8. Độ tin cậy

- **HIGH:**
  - cách IP tham chiếu làm, kể cả việc chỗ spec hở vẫn hỏi người chủ;
  - các lỗ của kit ở sự kiện 2, 3, 6, 7, 8 (đọc code);
  - subagent chạy nền được.
- **MED:**
  - K3 bắt được mọi cách agent đọc RTL. Trong code REPL, đường dẫn có thể được ghép lúc chạy, nên leak scan trên output là lớp chặn thứ hai;
  - giới hạn 3 agent là vừa.
- **LOW:** 8 tới 11 ngày, số token, và số finding mục b và c.
