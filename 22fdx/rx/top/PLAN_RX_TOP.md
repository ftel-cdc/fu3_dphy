# Plan: RX top, macro DPHY-RX có IO cho PD (2026-11-26)

> - Repo `fu3_dphy`, branch `dev`, HEAD `5d3a691`, sạch.
> - Ký hiệu: ✅ đã kiểm · ⚠️ ước lượng hoặc giả định · 🔍 kiểm khi làm.
> - Bạn duyệt ngày 2026-11-26; bước P0 chép plan vào đây.
> - **0.2 (2026-11-27):** S2 tới S8 được thay bằng `22fdx/rx/verification/PLAN_VERIF_FLOW.md`: RTL sinh bằng flow nội bộ, có Gate 5, và một quy trình test chung. S1 (spec) và S1b (bảng chân) giữ nguyên. Bản RTL viết tay của S2 đã rút khỏi repo.

## 0. Context

- Team PD làm PnR cho MIPI-TOP, gồm hai macro DPHY-TX và DPHY-RX "có dùng IO", rồi đặt các IO còn lại ở
  top. PD cần netlist + sdc của macro RX có IO. Netlist hiện tại là `m_ftel_dphy_rx_wrap`: 325 bit port, 0 pad ✅.
- **Bạn quyết ngày 26/11:**
  - **A:** pad HS (AFE) nằm trong macro RX. Căn cứ:
    - HAS §4.3: sampler đặt tay cạnh AFE, cửa sổ ±95 ps ở 1792 Mb/s;
    - PHY thương mại cùng node giao pad cùng phần analog và cắt ranh giới ở mức byte;
    - flow của PD.
  - TX là khối riêng, do người khác làm. Sẽ có chân clock.
  - Đợt này làm đủ: có SPI và thanh ghi.
  - Mockup HS: mỗi lane 2 pad analog có sẵn + lõi AFE là hộp đen.
- **Đã kiểm:**
  - Thư viện GPIO của SoC chạy tối đa 100 MHz, kể cả pad chỉ-input (datasheet NDA của thư viện IO, Table 50,
    §3.2.7) ✅. Vì vậy `core_clk` 200 MHz (HAS Table 3-1 #3, "Fixed") không vào được qua loại pad này.
  - CSR của controller CSI không có field timer nào cho D-PHY ✅.
  - Đã có sẵn ✅: `fpga/exp1/dphy_line_gen.sv`, `afe_model.sv` (pad ở mức logic → tín hiệu HAS Table 5-2) và
    `cfg_for_rate.py`. fu3/fu2 không có SPI slave để dùng lại ✅.
  - fu3 gọi thẳng cell IO của PDK. Repo mình là public, nên tên cell phải để ngoài repo.

## 1. Kiến trúc macro RX (đề xuất, chốt ở bước S1)

```
m_ftel_dphy_rx_top_wrap                      (22fdx/rx/top, <ip_name> = dphy_rx_top, DPHY_RX_TOP_PATH)
 ├─ 5 × m_ftel_dphy_rx_top_afe_pair          clock lane, D0..D3: 10 chân HS
 │    `ifdef FTEL_SIGNOFF: 2 cell pad analog (tên lấy từ .env) ; else: dây thẳng
 │    + m_ftel_dphy_rx_top_afe_core          hộp đen (PD làm placeholder); model mô phỏng ở verification/top
 ├─ m_ftel_dphy_rx_wrap                      IP, KHÔNG ĐỔI
 ├─ m_ftel_dphy_rx_cfg_status                Block No. 8, APB subordinate (đặt ở digital/logical)
 ├─ m_ftel_dphy_rx_top_spi                   SPI slave → APB master, lấy mẫu bằng core_clk
 ├─ m_ftel_dphy_rx_top_regs                  APB: enable PPI, forcerxmode, reset PHY mềm, cờ clock lane,
 │                                          init_done, gpio_out_en, ID/version
 └─ m_ftel_dphy_rx_top_gpio_out              mỗi lane: code 3 bit, mux 8 chân, stopstate; ra chân theo rxbyteclkhs
```

**Chân của macro (mục tiêu):**

| Nhóm | Chân | Số |
|---|---|---|
| Pad HS (bond pad nằm trong macro) | clock lane P/N, D0..D3 P/N | 10 |
| Pad nguồn AFE | 🔍 hỏi team AFE | ? |
| Sang pad GPIO ở MIPI-TOP | mỗi lane 8 data + 3 code + 1 stopstate (48), `rxbyteclkhs` ra, `rst_n` vào, SPI SCK/CS_N/MOSI vào và MISO ra | 54 |
| Clock | `core_clk` 200 MHz vào, nguồn do MIPI-TOP lo | 1 |
| Điều khiển pad | output enable của MISO (CS_N cao thì thả nổi) 🔍 | 1 |

**Nguyên tắc:**
- **Lõi IP không đổi.** `m_ftel_dphy_rx_wrap` giữ port cfg/sts, nên mọi bench TN1/TN2 vẫn chạy y nguyên.
  - Block No. 8 nằm ngoài wrap, nên lõi không phụ thuộc bus. Nếu K3 sau này đổi hướng (thanh ghi về CSR của
    CSI), chỉ phải sửa Block No. 8.
- **Một clock cho thanh ghi.** Mọi thanh ghi và APB chạy trên `core_clk`. SPI được lấy mẫu bằng `core_clk`
  (SCK ≤ core_clk/8 = 25 MHz ⚠️), nên không có domain SCK.
- **Reset.**
  - Chân `rst_n` reset toàn bộ.
  - Bit reset PHY mềm (giống `dphy_rst_req` của CSI) chỉ reset lõi: OR với chân, rộng ≥ 40 chu kỳ `core_clk`.
- **Chân GPIO.**
  - Các thanh ghi ra chân chạy theo `rxbyteclkhs`, và `rxbyteclkhs` được đưa ra một chân.
  - Chân chỉ đúng tới 400 Mb/s (byte clock ≤ 50 MHz). Bit `gpio_out_en` đóng băng chân khi chạy rate cao hơn ⚠️.
  - Cờ LP và `stopstate` đi qua bộ đồng bộ 2 flop vào byte clock.
- **Mã và mux theo phương án 4** (`doc/sync/figures/gen_dphy_rx_top.py`, `CODES4`):
  - code[2] = 1 (`rxvalidhs`): chân data mang byte;
  - code khác: chân data mang 8 cờ LP. Hình gốc để "-" cho các code này; plan chọn cờ LP để chân luôn có giá
    trị xác định ⚠️.
- **Tên cell pad không vào repo.** `.env` (đã gitignore) chứa `FTEL_PAD_ANA_CELL` và các chân của nó, rồi
  `filelist.f` truyền xuống bằng `+define+...=$VAR` 🔍 (kiểm ở S7). Nếu không được thì dùng file include
  gitignore.

## 2. Quyết định nằm trong lần duyệt này

- **ADR-008 mới (HAS digital): chia vùng vật lý theo A.** Ghi ma trận và căn cứ đã nêu, không có tên vendor.
- **ADR-005 chốt B:** Block No. 8 là APB subordinate riêng, đặt cạnh wrap. Căn cứ:
  - chip không có CSI (hướng sếp đưa ngày 20/10);
  - CSR của CSI không có field timer.

  Team CSI không phải thêm gì. Trong `questions_csi_team.md`, K3 ghi "RTL của team đã trả lời, nhờ xác nhận".
- **Không quyết ở đây, đưa lên group (bạn gửi):**
  - nguồn `core_clk` 200 MHz, vì GPIO chỉ tới 100 MHz;
  - cell, chân và view của cặp pad AFE, số pad nguồn;
  - macro RX phải nằm ở mép chip.

## 3. Bước, cổng, ước lượng ⚠️

> Từ 0.2, chỉ S1 và S1b theo bảng này. Các bước còn lại nằm trong `22fdx/rx/verification/PLAN_VERIF_FLOW.md` §4: S2 thành P4, S3 và S4 thành P6, S5 thành bench L3 của P6, S6 thành P1, S7 và S8 thành P8.

| Bước | Việc | Cổng: sai thì dừng và báo | Ước lượng |
|---|---|---|---|
| P0 | Chép plan vào `22fdx/rx/top/PLAN_RX_TOP.md` | - | 0,02 ngày |
| S1 | **Spec RX top** `22fdx/rx/top/doc/spec.md`, viết bằng skill ftel-spec. Gồm: tổng quan, bảng chân, sơ đồ khối (ftel-block-diagram), cặp AFE (mockup và bản cuối), GPIO out với bảng code và waveform (ftel-waveform), giao thức và timing SPI, register map (Block No. 8 + thanh ghi top), clock/reset, ngân sách sdc, yêu cầu kiểm thử, REQ-ID, việc mở. HAS digital lên **v0.19**: §4.10, §5.3, ch.6, ADR-005, ADR-008. Thêm `rtl_notes` D-31 | `check_spec.py` pass. **Bạn review spec trước khi viết RTL** | 2 ngày |
| S1b | Bảng chân ra sớm cho PD: soạn tin không dùng mã nội bộ, bạn gửi | - | 0,1 ngày |
| S2 | RTL digital: `logical/m_ftel_dphy_rx_cfg_status.sv` (sticky + counter cho 7 sự kiện, trạng thái FSM, field cfg), thêm vào `filelist_rtl.f` | `check_rtl_rules` 0; VCS lint 0 | 0,5 ngày |
| S3 | RTL top: 6 module ở §1, dùng lại `m_ftel_dphy_rx_sync` và `m_ftel_dphy_rx_rst_sync`. Kèm: `logical/filelist_rtl.f`, `filelist.f` (PD: `-f $DPHY_RX_PATH/...`, `-y $LIB_PATH/gate`, define pad), `filelist_sim.f`; `sdc/m_ftel_dphy_rx_top_wrap.sdc` + link `constraint.sdc` (clock của lõi, `rxbyteclkhs` ra chân, output delay GPIO, SPI là false path vì lấy mẫu); `set_env.sh` (gọi `set_env.sh` của digital); `ip_config.yaml`; `.env.example`; `.gitignore` | `check_rtl_rules` trên thư mục top 🔍; VCS lint; SpyGlass `lint_rtl` 0/0/0 | 1,5 ngày |
| S4 | Mô phỏng từng khối (VCS): cfg_status (đọc/ghi APB mọi thanh ghi, giá trị reset, counter bão hoà, toggle sync); spi + regs (frame, frame sát nhau, CS_N cắt giữa frame, SCK tối đa); gpio_out (thử hết 2^6 tổ hợp cờ so với bảng `CODES4`, mux, đồng bộ) | 0 fail; phủ 8/8 code | 1 ngày |
| S5 | **Mô phỏng RX top từ pad tới chân:** `dphy_line_gen` → model lõi AFE (`22fdx/rx/verification/top`, tách từng lane từ `afe_model.sv`) → RX top → chân GPIO. Bộ giải mã trong TB dựng lại byte và cờ từ chân, so với truth. SPI BFM nạp cfg từ `cfg_for_rate.py`. Chạy 80/200/400 Mb/s × 1/2/4 lane, chèn lỗi SoT sync rồi đọc counter qua SPI | Byte khớp truth 100 %, counter đúng | 1,5 ngày |
| S6 | Chạy lại TN1/TN2 ở nền (507 run), vì `logical/` thêm một file và phép kiểm `sources` của evidence băm thư mục này | `compare_runs.py --drop-lines '^sources '` 0 khác; evidence 9/9, 10/10, 12/12 | 4 giờ máy |
| S7 | **Flow PD** (runner trong scratchpad, như lần 04/11 và 06/11): DC với `DPHY_RX_TOP_PATH` + `LIB_PATH` + `FTEL_SIGNOFF` + define pad, rồi LEC | Netlist có 10 cell pad và 5 hộp đen AFE, 0 cell chưa map ngoài số đó, LEC đạt. Nếu hộp đen hay define không qua được thì dừng và báo kèm phương án | 0,5 ngày |
| S8 | Tài liệu: `22fdx/rx/top/README.md`; `RX_MACRO_DESCRIPTION.md` cho PD (bảng chân, file, cách chạy, ràng buộc gồm sampler đặt tay và dont-touch, việc mở); `questions_afe_team.md` A13 (cell, chân, LEF của cặp pad, pad nguồn); `questions_csi_team.md` K3; cập nhật memory | Quét: 0 mã nội bộ trong tài liệu cho PD, 0 tên PDK/vendor trong repo | 0,5 ngày |

- **Tổng:** khoảng 8 ngày công + 4 giờ máy ⚠️. S6 chạy trong lúc làm S7 và S8.
- **Commit, chỉ khi bạn bảo:**
  1. `docs:` spec RX top, HAS v0.19, ADR;
  2. `feat:` RTL digital + top, sdc, filelist, bench;
  3. `docs:` tài liệu bàn giao.

## 4. Rủi ro

1. **DC/LEC với hộp đen AFE và define lấy từ biến môi trường (S7).** Nếu DC xoá logic hoặc không đọc được
   define thì dừng, báo các phương án (placeholder .lib do PD làm, file include gitignore). Không tự chọn.
2. **Số chân lệch khỏi con số 54 đã báo** (output enable của MISO, pad nguồn AFE). Báo ở S1b.
3. **`dphy_line_gen` / `afe_model` có cấu trúc chỉ chạy được trên XSIM** 🔍. Khi đó S5 chạy bằng XSIM như TN1.
4. **Chạy lại có khác (S6):** không được xảy ra, vì lõi không đổi. Nếu có khác thì dừng và phân tích.
5. **Repo public:** không đưa vào tên cell hay thư viện PDK, tên vendor, code của fu3. Runner PD nằm trong
   scratchpad.
6. **Giá trị reset của `gpio_out_en` và các enable:** chốt khi review spec ở S1 ⚠️.

## 5. Độ tin cậy

- **HIGH:** cách chia vùng, và việc giữ nguyên lõi để bench không đổi.
- **MED:** ước lượng; flow PD xử lý hộp đen và define.
- **LOW:** chân và view cuối cùng của cặp pad AFE (team AFE còn đang vẽ schematic).
