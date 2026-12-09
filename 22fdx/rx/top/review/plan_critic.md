# Critic một vòng: PLAN_PUSH_PD.md v0.1 (2026-12-09)

> Chỉ đọc, không compile, không sim, không synth. Ký hiệu: ✅ đã đọc trong file · ⚠️ giả định hoặc suy luận · 🔍 cần kiểm.
> Đã đọc: `22fdx/rx/top/PLAN_PUSH_PD.md`, `top/doc/spec.md` (ch. 1, 4, 5, 6, 8, 9, App. A, B), `top/RX_MACRO_PINS.md`,
> `top/PLAN_RX_TOP.md`, `verification/PLAN_VERIF_FLOW.md` (§1, §3, §4), `PLAN_P5_CORE.md` (§2, §10), `PLAN_P5_PIPELINE.md` (§1, §2),
> `P5_ERRATA.md`, `digital/sdc/m_ftel_dphy_rx_wrap.sdc`, `digital/syn/dc_syn.tcl`, `m_ftel_dphy_rx_hs_deser.sv`, `verification/pd/run_pd.sh`,
> `verification/flow/csr_gen.py`, script DC/LEC của flow PD SoC (chỉ đọc), `DPHY_TX_v2/README_SYNTHESIS.txt`.
> Báo cáo này không chép tên thư viện, cell hay vendor nào.

## 1. Tóm tắt

| # | Quyết định của plan | Verdict | Thay đổi |
|---|---|---|---|
| 1 | Thứ tự D1, D2, D3 | AGREE WITH CHANGES | D1 gửi như "gói floorplan" ghi rõ *không phải macro*, kèm manifest sha256 (RTL lõi đang có sửa HS-3 chưa commit); dựng khung D3 (chỉ port) song song, không chờ D2 final |
| 2 | Agent RTL riêng (không phải phiên viết spec) | AGREE WITH CHANGES | RTL top đặt **ngoài repo** (`$FTEL_RTL_WORK/rx_top/`) vì luật 5 của PLAN_VERIF_FLOW; đưa sẵn cho agent: cell dùng lại, ICG thứ hai cho clock ra chân, tên `u_dont_touch_*`; time-box 0,5 ngày |
| 3 | Thanh ghi top bằng `csr_gen` "nếu map vừa" | AGREE WITH CHANGES (thực chất: viết tay cho D2) | `csr_gen` không có RWSC và bị gắn với Block No. 8 + HAS digital: viết tay 6 thanh ghi cho D2, `csr_gen` để P6 |
| 4 | Bench không đọc RTL, viết song song | AGREE WITH CHANGES | Thứ tự ưu tiên V3, V1, V2, V7, V4 (400 Mb/s × 4 lane), V6, V5, rồi phần còn lại của V4; kiểm ngay giờ đầu `dphy_line_gen`/`afe_model` chạy được trên VCS; audit ranh giới bằng `audit_agent.py` |
| 5 | Giao D2 trước Gate 5 của P6 | AGREE WITH CHANGES | Ghi là ngoại lệ có chủ đích của luật 4, 5; nhãn "pre-Gate-5"; **P6 làm in-place (RD-20) trên đúng RTL của D2**, không sinh lại RTL, để tên instance PD đã dùng không đổi |
| 6 | AFE placeholder: (a) module rỗng `u_dont_touch_*`, không được thì (b) Liberty stub ngoài repo | AGREE WITH CHANGES | Không làm tuần tự sau R1: chạy **thử nghiệm DC/LEC nhỏ ngay hôm nay** cho (a), (a') black box không định nghĩa, (b) stub; chọn theo phép kiểm số flop/area của lõi bằng D1 (LEC không bắt được việc DC cắt logic); hỏi PD dạng abstract (LIB/LEF), làm theo cách SoC đang làm cho khối analog |
| 7 | Giao D2 "pre" kèm lỗi đã biết nếu V1..V7 chưa PASS | AGREE WITH CHANGES | Biến "pre" thành mốc chính 11/12 với ngưỡng rõ: V9 (kèm phép kiểm của mục 6), V8, phép kiểm sdc, port đúng RX_MACRO_PINS 0.2, V3, V1, V2, một điểm V4; final 15/12 |
| 8 | D3 có chỗ trống và bảng giả định | AGREE WITH CHANGES | TX là hard macro (lab làm PnR): D3 gọi TX dạng black box theo port của entity, **không synth lõi TX** trong D3; nguồn TX không vào repo (có tên cell nhớ của foundry) |
| 9 | P5 chạy song song, quyết định theo critic, Gate 5 vẫn của bạn | AGREE WITH CHANGES | Đóng băng sha lõi cho D2; chạy regression Phase 5 của `hs_datapath` (vài phút) trước D2-pre; điểm chạm team khác (§2.2 c) không ủy quyền; P5 tối đa 1 agent, không lấy giờ của phiên chính tới D2-pre |

Thiếu lớn nhất (mục 3): **sdc của macro không chép được từ sdc lõi** (clock và input delay của lõi đặt trên port nay thành chân nội), **hai mode timing** (byte clock 224 MHz bên trong, chân GPIO chỉ đúng tới 50 MHz), **danh sách sampler đặt tay** (sampler là flop thường, không mang tên `u_dont_touch`).

## 2. Từng quyết định

### 2.1 Thứ tự D1 → D2 → D3: AGREE WITH CHANGES

- PD xin "Netlist+sdc của DPHY-RX (bản Syn đầy đủ)". D1 là lõi `m_ftel_dphy_rx_wrap`: 325 bit port, 0 pad ✅ (PLAN_RX_TOP.md:11). PD floorplan trên D1 thì làm lại khi có D2. Gửi D1 như **gói floorplan**: netlist + sdc lõi, area, danh sách sampler (mục 3.3), bảng chân 0.2, ước lượng area macro (lõi 5 883,8 + Block No. 3 + logic top nhỏ + 10 pad + 5 placeholder chưa có kích thước, T2). Ghi rõ "lõi, không phải macro".
- D1 lấy từ working tree có bản sửa HS-3 chưa commit ✅ (`git status`: `m_ftel_dphy_rx_eot.sv` M; P5_CORE §10:210 "RTL eot ca5c53cf…"). Netlist phải truy được: manifest sha256 từng file + HEAD + diff; commit là việc của bạn (đưa sẵn lệnh).
- Cổng "khi full tier PASS" khớp luồng sửa nhỏ ✅ (PLAN_P5_CORE.md:94).
- D3 sau D2 thì được, nhưng PD cần area TOP sớm: khung D3 (port của RX + TX, chỗ trống) dựng được ngay, không phụ thuộc RTL top của RX.

### 2.2 Agent RTL riêng: AGREE WITH CHANGES

- Khớp PLAN_VERIF_FLOW §3 ✅ (PLAN_VERIF_FLOW.md:100-105: nhánh RTL là subagent riêng).
- **Chỗ đặt RTL.** Luật 5: "Khối mới chỉ vào repo qua import của flow, khi Gate 5 đã ký" ✅ (PLAN_VERIF_FLOW.md:69). Bản Block No. 8 viết tay từng bị rút khỏi repo ✅ (PLAN_RX_TOP.md:6; PLAN_VERIF_FLOW.md:112). Plan dòng 29 "Repo chỉ nhận RTL…" đi ngược luật đó. Đặt RTL, filelist, sdc của top ở `$FTEL_RTL_WORK/rx_top/` theo đúng bố cục `logical/filelist.f` + `sdc/constraint.sdc` mà flow PD đọc (rtl_rule.md:20); `run_pd.sh` trỏ `DPHY_RX_TOP_PATH` tới đó. Như vậy không phá luật nào, và P6 có bản so sánh.
- **Đưa sẵn cho agent** (spec có, dễ bị đọc sai):
  - clock ra chân qua ICG (spec.md:282-287): cần một instance thứ hai của cell `m_ftel_dphy_rx_cg` ở Block No. 6, tên `u_dont_touch_*`. K12 chỉ ràng lõi (rtl_rule.md:178); RULE_DELTA cho khối mới dùng lại cell của IP (PLAN_VERIF_FLOW.md:97). Không nói thì agent dễ gate bằng cổng AND, có glitch.
  - port của wrap lõi, các cell `sync`, `rst_sync`, `tsync`, `cg`; Table 4-2 (spec.md:152-161); Appendix B.
- Time-box 0,5 ngày cho 6 module.

### 2.3 Thanh ghi top bằng csr_gen: AGREE WITH CHANGES (viết tay cho D2)

- `csr_gen` chỉ biết RW, RO, W1C ✅ (csr_gen.py:60) và so access với Table 6-1 ✅ (csr_gen.py:129-138, 205-207). Table 6-1 có `PHY_RST` = RWSC ✅ (spec.md:404) → hoặc check fail, hoặc phải sửa kit (luồng sửa kit cần selftest, LOCK, `L1-*-full` của mọi unit đã import: PLAN_P5_PIPELINE.md:76-82).
- `csr_gen` gắn với Block No. 8 và đọc `digital/doc/spec.md` ✅ (docstring csr_gen.py:12-16), không đọc HAS top.
- 6 thanh ghi, logic quanh nó (xung PHY reset, đồng bộ status) vẫn phải viết tay. Viết tay nhanh hơn; giữ register map dạng yaml để P6 sinh lại nếu muốn. Ghi độ lệch so với PLAN_VERIF_FLOW.md:99 vào tài liệu bàn giao.

### 2.4 Bench không đọc RTL song song: AGREE WITH CHANGES

- Thứ tự theo giá trị/chi phí: V3 (64 tổ hợp, rẻ, bắt lỗi mã hóa chân), V1, V2, V7, V4 một điểm (400 Mb/s × 4 lane), V6, V5, rồi ma trận V4.
- Model `m_ftel_dphy_rx_top_afe_core` từng lane do bench viết từ Table 5-2 (spec.md:188-190, 358-368). Rủi ro cũ "dphy_line_gen/afe_model chỉ chạy trên XSIM" 🔍 (PLAN_RX_TOP.md:115): kiểm trong giờ đầu; không được thì bench macro chạy XSIM.
- Ranh giới: `audit_agent.py` đã có ✅ (PLAN_P5_CORE diff, Q0 K3), dùng cho agent bench như P5.

### 2.5 Giao D2 trước Gate 5 của P6: AGREE WITH CHANGES

- Lệch luật 4 ("full trước khi push hoặc bàn giao") và 5 ✅ (PLAN_VERIF_FLOW.md:68-69) và P6 ✅ (:118). Chấp nhận được vì PnR cần chân, area, timing trước khi cần Gate 5; phải ghi là ngoại lệ có chủ đích và liệt kê cái đã chạy, cái chưa chạy.
- **Chốt câu mở của plan (dòng 50-51): P6 làm in-place (RD-20) trên đúng RTL của D2.** Nếu P6 sinh lại RTL qua agent, tên instance và cấu trúc đổi, ràng buộc đặt tay và database PnR của PD mất giá trị. In-place: RTL chỉ đổi khi có bug, qua luồng sửa nhỏ, thành drop netlist có changelog.

### 2.6 AFE placeholder (a) rồi (b): AGREE WITH CHANGES

- **(a) module rỗng: rủi ro ở DC.** Output của module rỗng không có driver. ⚠️ DC có thể coi net không driver là hằng và cắt logic phía sau (LP filter, sampler, byte clock). **LEC không bắt được:** Formality coi tín hiệu không driver là X/don't-care ở cả hai phía, nên V9 "LEC SUCCEEDED" vẫn có thể đạt khi logic đã bị cắt ⚠️. Cần phép kiểm bất biến: số flop và area của cây `m_ftel_dphy_rx_wrap` trong netlist D2 bằng D1 (5 883,8), 8 sampler còn đủ.
- **(a) ở PnR:** module mềm rỗng không có area, không có chân; spec bảo PD cho nó area bằng cell AFE (spec.md:186-187), việc đó cần abstract hard macro (LIB + LEF). (a) chỉ qua được DC, không giải được PnR.
- **Clock:** DDR clock sinh ở chân output của placeholder (Table 5-2, spec.md:364). `create_clock` trên chân của leaf cell (b, hoặc black box không định nghĩa) sạch ở mọi tool; trên chân phân cấp của module rỗng thì tùy tool và mất khi flatten ⚠️.
- **Tiền lệ của SoC:** LEC của flow PD xử lý khối analog `u_dont_touch_soc_ldo_*` bằng `set_dont_verify_points` ✅ (fm/scripts/run_lec_preDFT_w_postDFT.tcl:38-39); `check_invalid_cells.tcl` có danh sách `REQUIRED_HARD_MACROS` cho khối analog ✅. Hỏi Toàn/PD LDO đang ở dạng nào (stub LIB, black box) rồi làm giống: 1 câu hỏi, rẻ, không quyết thay ai.
- Dạng abstract và kích thước là việc của PD và team AFE (T2, spec.md:621) → phương án + câu hỏi. Mình đưa được: bảng chân placeholder (hướng, chân nào là clock), stub LIB sinh ngoài repo nếu PD muốn.
- Pad: `link_library` của flow DC SoC gồm thư viện IO ✅ (dc/scripts/setup_lib.tcl:28, 37) nên pad link được ở mức IP; pad analog có nằm trong các thư viện đó không 🔍. `+define+` lấy từ biến môi trường qua `analyze -vcs` chưa thử 🔍 (PLAN_RX_TOP.md:70-72). Cả hai vào cùng thử nghiệm nhỏ.

### 2.7 D2 "pre" kèm lỗi đã biết: AGREE WITH CHANGES

- Làm "pre" thành mốc chính 11/12. Ngưỡng bắt buộc: V9 + bất biến của 2.6; V8 (sha lõi); phép kiểm sdc (mục 3.1, 3.2); port bằng RX_MACRO_PINS 0.2 từng tên; V3, V1, V2 PASS; V4 ít nhất một điểm. V5, V6, V7 và phần còn lại của V4 được treo, ghi trong danh sách lỗi đã biết.
- Cam kết với PD: chân và tên instance của sampler, placeholder, pad đóng băng từ pre. "ECO logic" sau khi PnR bắt đầu là netlist mới hay ECO thật là lựa chọn của PD → câu hỏi, không tự quyết.

### 2.8 D3 có chỗ trống: AGREE WITH CHANGES

- PD nói lab làm PnR cho DPHY-TX → ở MIPI-TOP, TX là hard macro. D3 gọi TX dạng black box theo port của entity lõi (mipi_csi2_tx.vhd:16-17), **không synth lõi TX vào D3**. Synth TX (VHDL + 2 macro SRAM cần Liberty của memory compiler, README_SYNTHESIS.txt) là việc của lab hoặc Toàn: ai làm là câu hỏi.
- Repo public: README và wrapper SRAM của TX có tên cell nhớ của foundry ✅ → nguồn TX không bao giờ vào repo; trỏ bằng biến môi trường như nguồn riêng của L4 (PLAN_VERIF_FLOW.md:45). Stub Verilog của port TX viết tay từ entity, không chép tên SRAM.
- Khung D3 dựng được ngay (port RX theo bảng chân 0.2 + port TX + chỗ trống pad GPIO, nguồn `core_clk` T1).

### 2.9 P5 song song, quyết định theo critic, Gate 5 của bạn: AGREE WITH CHANGES

- **Đóng băng sha lõi cho D2** = bản HS-3 sau khi full tier PASS. Bản sửa lõi sau đó gom vào drop kế, không thay nóng.
- **Trước D2-pre chạy regression Phase 5 của `hs_datapath`** (vài phút: PLAN_P5_PIPELINE.md:42): đây là unit duy nhất còn regression chưa sạch (§10, PLAN_P5_CORE.md:210 "regression 32/36"), nên là nguồn bug lõi còn lại. Mutation và coverage để sau D2.
- **Ranh giới ủy quyền:** chế độ mới thay "bạn quyết" ở §2.2 b bằng khuyến nghị sau critic. §2.2 c (chân PPI/AFE, field status hoặc counter phần mềm đọc, timing của Tx) vẫn **không bao giờ ủy quyền** ✅ (PLAN_P5_PIPELINE.md:72) → câu hỏi + giả định mặc định. Chữ ký Gate 5, commit, push, merge sang `dev` vẫn của bạn ✅ (:86). Plan §3 cần ghi rõ.
- **Tài nguyên:** agent RTL + agent bench + 1 agent P5 (X/Y của `timing_init`) = 3; vòng critic cần một slot trống → chạy critic khi agent RTL xong. P5 không lấy giờ của phiên chính tới D2-pre, trừ regression `hs_datapath`.
- TI-3 = E đã ghi nhất quán ở PLAN_P5_CORE.md:207 và P5_ERRATA.md:14 ✅ (đọc lại sau khi file đổi lúc 14:5x).

## 3. Thiếu: làm PnR không khởi động được hoặc trễ

1. **sdc của macro không chép được từ sdc lõi.** sdc lõi đặt mọi thứ trên port ✅: `create_clock ddr_clk` trên port `i_dphy_rx_afe_cl_hs_clk` (sdc:54), `byte_clk` lấy nguồn từ port đó (:58-59), `set_input_delay` trên `i_dphy_rx_afe_hs_bit*` (:68-72), false path trên port LP của AFE (:86-88), output delay trên port PPI (:92-101). Trong macro các port đó thành chân nội giữa placeholder và lõi. Cần: clock trên chân output của placeholder, arrival trên chân data của placeholder, bỏ ràng buộc PPI, thêm `core_clk` (port), clock ra chân là generated clock qua ICG thứ hai, skew ≤ 1 ns giữa `rxbyteclkhs` và chân lane (Table B-1, spec.md:655), SPI và `rst_n` vào synchronizer, MISO/OE. Cổng: `check_timing` không có endpoint không ràng buộc ngoài danh sách khai, `report_clocks` đủ 4 clock, report sampler như `b1_samplers.rpt` (dc_syn.tcl:88), report skew GPIO.
2. **Hai mode timing.** Byte clock tới 224 MHz ở 1792 Mb/s (spec.md:147), chân GPIO chỉ đúng tới 50 MHz, trên đó `gpio_out_en` = 0 (spec.md:76-79). Một sdc ở 1792 sẽ đòi chân GPIO trong 4,46 ns. Giao sdc có tham số (`DPHY_RX_LINE_RATE_MBPS` đã có, sdc:40): 1792 cho timing bên trong (đường ra GPIO false path hoặc `set_case_analysis` `gpio_out_en` = 0), 400 cho timing I/O GPIO. Cách chạy MCMM là của PD: chỉ mô tả hai mode.
3. **Danh sách sampler đặt tay.** Sampler là flop thường, không mang tên `u_dont_touch` ✅ (hs_deser.sv:51-52, 61-62, 65, 77); dont-touch của flow chỉ áp lên `u_dont_touch_*` ✅ (dc_syn.tcl:68); spec ghi "samplers (OPEN T4)" (spec.md:638). Không đổi RTL: giao đường dẫn instance trong netlist của 8 sampler (2 mỗi data lane), clock inverter, ICG, nhóm theo lane cùng placeholder của lane, và file tcl `set_dont_touch`/size-only cho PD. Kèm ngân sách ±95 ps ở 1792 Mb/s (spec.md:193-196) và việc `DPHY_RX_HS_SKEW_NS` mặc định 0 tới khi team AFE trả lời (sdc:37-42).
4. **Abstract của placeholder:** bảng chân (Table 5-2) với hướng và chân clock; kích thước chờ T2 → hỏi PD: LIB/LEF do PD làm hay mình giao stub.
5. **Pad nằm trong macro ở mép die:** pad nguồn/ground IO, nối liền pad ring, vị trí và thứ tự 10 pad (T3, spec.md:622) → câu hỏi cho PD và team AFE.
6. **DFT:** netlist là pre-DFT (`-no_dft`, run_pd.sh:103; T4 không có scan, spec.md:623). Flow của Toàn mà chèn scan vào sampler hay clock ra chân thì hỏng cửa sổ → câu hỏi cho PD.
7. **Đầu vào cho Toàn synth:** `run_pd.sh` gắn cứng `DPHY_RX_PATH` (run_pd.sh:74, 80, 103, 106, 128, 134) → thêm tham số biến IP và top. Toàn cần: gói nguồn, filelist dùng `$DPHY_RX_TOP_PATH` và `$DPHY_RX_PATH`, biến môi trường tên cell pad (tên không vào repo, spec.md:191-192), dòng bảng IP cho flow SoC. Bạn gửi.
8. **Manifest:** sha256 từng file, HEAD + diff, commit của flow SoC (run_pd.sh:64 đã ghi ✅), phiên bản tool, biến sdc, corner, area theo phân cấp, report sampler.
9. **CDC/RDC của top** (crossing mới, spec.md:154-161): không chặn pre, chặn final.
10. **6 REQ "not_applicable: STA/PD" của `afe_adapter`** (PLAN_P5_CORE.md:211) → ghi trong tài liệu bàn giao là phép kiểm của PD/STA.
11. **Luật pass của `run_pd.sh` cho top:** "0 cell chưa map" phải cho đúng 5 placeholder theo tên, đếm 10 pad (V9); LEC với placeholder: `set_dont_verify_points` như tiền lệ SoC.

## 4. Lịch

- Hôm nay (14:4x) slot nặng đang bận: `dc_shell` của mình và `xsim` TN2b của full tier HS-3 đang chạy; RAM trống khoảng 18 GB, DC của người khác khoảng 12 GB ✅ (`free`, `ps`). DC của top chỉ chạy được sau full tier; thử nghiệm placeholder nhỏ là run nhẹ.
- DC của lõi mất 1 405 s (23 phút) ✅ (work/pd/latest/dc.out), không phải 15 phút: DC + LEC của top khoảng 30 tới 40 phút mỗi lần ⚠️.
- Ước lượng cũ (PLAN_RX_TOP.md:97-102): RTL 1,5 + sim khối 1 + sim macro 1,5 + PD 0,5 + tài liệu 0,5 = 5 ngày công. Với 2 agent song song và phạm vi "pre": khoảng 2,5 ngày.
  - D2-pre 11/12: **MED**, với điều kiện thử nghiệm placeholder qua trước trưa 10/12 và sdc macro xong trong ngày 10/12.
  - D2 đủ V1..V7 vào 11/12: **LOW**. D2 final 15/12: **MED**.
  - D3 17/12 với TX là black box: **MED**; nếu phải synth TX: LOW.
- Lời nhắn cho PD (bạn gửi): hôm nay gói floorplan D1; 11/12 D2-pre (netlist + sdc, chân đóng băng); 15/12 D2 final; 14/12 khung D3, 17/12 D3.

## 5. Plan đã sửa (làm được ngay)

**09/12 (hôm nay)**
1. Full tier HS-3 PASS → gói D1 "floorplan" ngoài repo (`$FTEL_RTL_WORK/handover/20261209/`): netlist + sdc lõi, area, danh sách sampler/ICG/inverter, bảng chân 0.2, ước lượng area macro, manifest. Ghi "lõi, không phải macro".
2. Chạy agent RTL: RTL top ở `$FTEL_RTL_WORK/rx_top/` (ngoài repo), thanh ghi viết tay, ICG thứ hai `u_dont_touch_*` cho clock ra chân, placeholder tên `u_dont_touch_*`, sdc macro theo checklist mục 3.1-3.2.
3. Chạy agent bench (không đọc RTL), ưu tiên V3, V1, V2, V7, V4 (400 × 4), V6, V5; giờ đầu kiểm `dphy_line_gen`/`afe_model` trên VCS.
4. Phiên chính, khi RAM trống ≥ 8 GB: thử nghiệm DC + LEC nhỏ (1 cặp AFE + 2 pad + flop phía sau) với (a), (a'), (b). Kiểm: flop phía sau còn, `create_clock` trên chân placeholder được nhận, `+define+` từ biến môi trường chạy, LEC với dont-verify. Chọn bằng ma trận, ghi vào `explore/`.
5. Soạn câu hỏi cho Toàn/PD (không mã nội bộ, bạn gửi): dạng của khối analog (như LDO), abstract của placeholder, DFT, hai mode timing, pad ring cho pad trong macro, ECO hay netlist mới.

**10/12**
6. Review sdc macro theo mục 3.1-3.2; `run_pd.sh` thêm tham số biến IP và top, luật pass V9 (5 placeholder theo tên, 10 pad).
7. Regression Phase 5 của `hs_datapath` (vài phút) để lộ bug lõi còn lại trước D2-pre.
8. Chạy bench trên RTL (R3), phân loại chỗ lệch; quyết định qua critic.

**11/12**
9. DC + LEC top (slot nặng), V8, V9 + bất biến flop/area lõi; gói D2-pre ngoài repo kèm danh sách lỗi đã biết, mục 3.3-3.11; bạn gửi PD.

**14-15/12**
10. V1..V7 đủ, CDC/RDC, D2 final (chân không đổi). Rồi P6 in-place (RD-20).

**14-17/12**
11. D3: MIPI-TOP gọi RX và TX dạng black box theo port; pad GPIO và nguồn `core_clk` là chỗ trống + giả định; câu hỏi cho lab và PD.

**Suốt thời gian**
- P5 chạy tiếp với tối đa 1 agent.
- sha lõi đóng băng cho D2; các bản sửa gom vào drop kế.
- §2.2 c không ủy quyền.
- Commit, push, gửi gói: bạn làm, có lệnh soạn sẵn.

## 6. Độ tin cậy

- **HIGH:** khoảng trống sdc (mục 3.1-3.3), `csr_gen` không có RWSC, xung đột luật 5, TX là hard macro theo lời PD. Đều đọc trực tiếp trong file.
- **MED:** rủi ro DC cắt logic sau module rỗng và việc LEC không bắt được (theo hiểu biết về tool, chưa chạy); lịch 11/12 cho bản pre.
- **LOW:** 11/12 cho đủ V1..V7.
