# Báo cáo S5: so vi sai Block No. 8, unit của flow với bản viết tay

> - **Bước:** S5 của `verification/PLAN_CFG_STATUS.md` (§9, quy tắc Q1 tới Q9). Ngày 2026-12-01.
> - **Hai phía so:**
>   - side A: unit `cfg_status` (`digital/logical/`, HAS v0.21);
>   - side B: bản viết tay ngày 2026-11-26 (HAS v0.19), chỉ đổi tên cơ học.
> - **Danh sách đăng ký trước:** `expected_diff.json` bản r1, duyệt ở Gate S5-A. sha256
>   `cb07226268c75671d9ab2e2f412f64cfab4f854d152a31482a7c98bf03282511` (`expected_diff.sha256`).
> - **Chạy:**
>   - VCS X-2025.06;
>   - cấu hình (PARA_NUM_LANES, PARA_CNT_WIDTH) (4,8), (2,3), (1,1);
>   - seed 1 tới 10, mỗi lần chạy 5000 thao tác, cùng một bộ seed cho đối chứng và cho bản tay.
> - **Manifest:** `verification/work/hand_compare/manifest.json` (sha256 của 28 input, các bước, phiên bản).
> - **Ký hiệu:** ✅ đã kiểm bằng lệnh · ⚠️ giả định.

## 1. Kết luận

1. ✅ **Không có lệch nào nằm ngoài danh sách đăng ký trước.** 30 lần chạy, 9374 lệch, tất cả được một mục C hoặc
   U giải thích.
2. ✅ **Hai observable C không xuất hiện** (REQ-413, `CFG_LANE` bit 1 và bit 3 ở (2,3)), dù kích thích đã chạm tới.
   - Phân xử theo HAS v0.21: cả hai bản cùng đúng.
   - Dự đoán sai vì bản tay đã giữ log2(N) bit ở 2 lane, đi trước văn bản v0.19 (mục 4.1).
3. ✅ **Mọi lệch được giải thích đều ở (1,1), bit 0 của `lane_map`:** đọc lại `CFG_LANE` (301 lần) và cổng
   `cfg_lane_map` (9073 lần).
   - HAS v0.21 đứng về phía unit: "none at 1 lane".
   - Bản tay sai so với v0.21 ở đây; theo Q8 chỉ ghi lại.
4. ✅ **Ở (4,8) và (2,3), hai bản khớp từng bit** trên mọi observable ở mức thao tác.
5. **Không có finding "unit sai"** nên S5 không dừng theo Q8. Unit và Gate 5 của nó giữ nguyên.

Độ tin cậy:
- **HIGH** cho kết luận 1 tới 4: đối chứng âm và dương đạt, đủ mọi bin coverage, lần chạy lại cho các dòng lệch
  giống hệt.
- **MED** cho phần không kiểm (mục 5): các REQ loại X và T dựa vào Gate 5 của unit, không dựa vào phép so này.

## 2. Đối chứng (Q5), chạy trước khi tính kết quả

| Đối chứng | Kết quả |
|---|---|
| Âm: unit so với chính nó, 3 cấu hình × 10 seed | ✅ 30 lần chạy, 0 lệch, đủ mọi bin coverage (104, 93, 87) |
| Dương: unit so với 30 mutant mà Gate 5 đã giết, ở (4,8) | ✅ 30/30 bị bắt, mỗi mutant ngay ở seed đầu. Mutant yếu nhất có 55 lệch, tất cả nằm ngoài danh sách, nên danh sách không che mutant nào |
| Selftest của bộ phân loại (`compare.py`) | ✅ 46/46. Gồm một lệch cài sẵn trên observable loại S phải ra finding. Bốn lỗi cài vào chính bộ phân loại đều bị selftest bắt |
| Selftest của bộ dựng (`prep.py`) | ✅ 12/12 |
| Đổi tên bản tay (Q6) | ✅ 15 dòng đổi, chỉ khác ở tên; đổi ngược lại cho ra đúng nguyên bản từng byte |
| Adapter chỉ nối dây (Q6) | ✅ compile sạch ở 3 cấu hình. Một port cài lệch 1 bit sinh `Lint-[PCWM-L]`, nên lệch độ rộng không lọt qua |
| Repo không đổi (Q6) | ✅ `L0-import` PASS trước và sau; `git status` không thấy thay đổi trong `digital/logical` hay `verification/cfg_status` |

## 3. Kết quả trên bản viết tay

| Cấu hình | Lần chạy | Lệch | Không giải thích | C không xuất hiện | Coverage |
|---|---|---|---|---|---|
| (4,8) | 10 | 0 | 0 | 0 | 104/104 |
| (2,3) | 10 | 0 | 0 | 2 (REQ-413 bit 1, bit 3) | 93/93 |
| (1,1) | 10 | 9374 | 0 | 0 | 87/87 |

Lệch được giải thích, theo observable:

| Mục | Cấu hình | Observable | Lệch | Unit đọc | Bản tay đọc |
|---|---|---|---|---|---|
| REQ-413 (C) | (1,1) | `REG:CFG_LANE` bit 0, context written | 301 | 0 | 1 (sau khi ghi 1) |
| REQ-419, REQ-428 (U) | (1,1) | `PORT:cfg_lane_map` bit 0 | 9073 | 0 | bit 0 đã ghi vào `CFG_LANE` |

U không có lệch nào:
- REQ-441 ở cả 3 cấu hình. Có 1572 lần nhả `presetn` khi một toggle đang ở 1 và `phy_core_rst` ở Low.
- REQ-419/428 bit 1 ở (2,3).

Vậy ngoài bit 0 của `lane_map` ở 1 lane, các mục U không che lệch nào trên thực tế.

## 4. Phân xử (Q1: theo văn bản HAS v0.21)

### 4.1 REQ-413 ở (2,3): dự đoán C không xuất hiện

- **Quan sát ✅:**
  - Kích thích có ghi 1 vào bit 1 và bit 3 của `CFG_LANE` rồi đọc lại: 344 và 359 lần (bin
    `cfg_lane_b1_set_read`, `cfg_lane_b3_set_read`).
  - Cả hai bên luôn đọc 0 ở hai bit đó (bin `cfg_lane_b1_read_one_a/_b`, `cfg_lane_b3_read_one_a/_b` đều không
    trúng). Bit 0 và bit 2 đọc lại đúng giá trị đã ghi ở cả hai bên.
- **HAS v0.21, Table 6-2:** "Each field keeps its low log2(`PARA_NUM_LANES`) bits (2 at 4 lanes, 1 at 2 lanes,
  none at 1 lane); the other bits read 0."
  - Ở 2 lane, bit 1 và bit 3 phải đọc 0. Cả hai bản đúng.
- **HAS v0.19, Table 6-2:** "Bits 2x+1 to 2x: physical lane of logical lane x".
  - Không có quy tắc thu hẹp trường khi số lane nhỏ hơn 4.
  - Bộ phân loại mù đọc đúng văn bản này (2 bit RW ở mọi số lane).
  - Bản tay không theo nghĩa đen đó: nó giữ max(1, log2(N)) bit mỗi trường. Đây là điều tôi đọc thấy trong RTL
    của bản tay, nằm ngoài Q1, chỉ để giải thích.
- **Kết luận:** dự đoán sai do bản cài v0.19 đi trước spec của nó, không phải lỗi của unit hay của bản tay so
  với v0.21. Không có việc gì phải làm.

### 4.2 REQ-413 ở (1,1): lệch đúng như dự đoán, bản tay sai so với v0.21

- **Quan sát ✅:** sau khi ghi 1 vào bit 0 của `CFG_LANE`, unit đọc 0 còn bản tay đọc 1 (301 lần). Bit 1: cả
  hai đọc 0.
- **HAS v0.21:** "none at 1 lane". Unit đúng.
- Bản tay giữ 1 bit ở 1 lane. Lệch nằm trong mục C nên không phải finding. Bản tay bị thay thế, nên chỉ ghi lại
  (Q8).

### 4.3 Cổng `cfg_lane_map` ở (1,1): U, ghi nhận

- **Quan sát ✅:**
  - Unit luôn đưa 0.
  - Bản tay đưa bit 0 đã ghi vào `CFG_LANE`, tức logical lane 0 trỏ tới physical lane 1, một lane không tồn tại
    ở cấu hình 1 lane.
- **HAS v0.21:**
  - Table 5-4: cổng rộng `PARA_NUM_LANES` × `PARA_LANE_SEL_W`, mang trường `lane_map`;
  - Table 6-2: trường không giữ bit nào ở 1 lane.

  Unit đúng. v0.19 không định nghĩa độ rộng cổng (loại U), nên chỉ ghi nhận.

## 5. Những gì phép so này không kiểm

| Phần | REQ | Vì sao không kiểm ở đây | Nơi đã kiểm |
|---|---|---|---|
| X | REQ-029, 395 | Cấu trúc clock, tên module, chỗ đặt và nối với wrapper | Gate 5 của unit: SVA-001 (và SVA-012 cho REQ-029), 13 TC |
| X | REQ-055, 059, 216 | Độ trễ của bộ đồng bộ, đọc cùng chu kỳ với lúc trạng thái đổi | Gate 5: SVA-008, SVA-010 |
| X | REQ-057, 061 | Ràng buộc với khối dùng cấu hình và với nguồn event, Block No. 8 không tự kiểm | Gate 5: SVA-003, SVA-013 |
| X | REQ-421 | Event của lane khác rơi đúng hoặc sát chu kỳ xoá | Gate 5: SVA-010, SVA-011, TC-009 |
| T | REQ-399, 401, 404, 405, 422, 423 | Thời điểm theo chu kỳ của APB (unit 3 chu kỳ, bản tay 2 chu kỳ) và chu kỳ có hiệu lực của ghi và xoá; `pslverr` vẫn được so và khớp | Gate 5: SVA-001, 002, 003, 005, 006, 009, 010, 011 (REQ-404 và REQ-405 đã bỏ ở v0.21) |

Giới hạn khác:
- **Kích thích:**
  - toggle cách nhau 12 chu kỳ;
  - toggle Block No. 4 của lane bị tắt được xoá 6 chu kỳ sau khi enable xuống, khi đường xoá phía đích đã giữ;
  - race cùng chu kỳ không được tạo (loại X).
- **Đối chứng dương chỉ chạy ở (4,8),** là cấu hình Gate 5 chạy mutation. Sáu mutant sống sót ở Gate 5 không
  dùng.
- **Context của REQ-441 vẫn ở mức ảnh chụp** chứ không theo từng toggle. Trong ảnh chụp sau một lần nhả
  `presetn` có toggle ở 1, lệch ở các bit đã liệt kê được giải thích sẵn. Thực tế không có lệch nào ở đó.

## 6. Diễn biến (để minh bạch)

1. **Gate S5-A, trước mọi lần chạy trên bản tay:** danh sách r0 của bộ phân loại mù (S 41, C 1, U 3, T 6, X 8)
   được sửa thành r1.
   - REQ-413: context từ "any" thành "written".
   - REQ-441: context từ "after_presetn" thành "presetn_toggle_high".
   - Lý do: chính lý do của từng mục giới hạn lệch hẹp hơn mức từ vựng r0 diễn đạt được.
   - REQ-439/440 giữ S.
2. **Đối chứng dương lần đầu bỏ sót mutant 21 và 25.** Đó là đường xoá phía đích khi lane bị tắt: TB chưa bao giờ
   tắt lane khi toggle Block No. 4 đang ở 1. Đã thêm kích thích theo §4.10; sau đó 30/30 bị bắt. Việc này xảy ra
   trước lần chạy trên bản tay.
3. **Sau lần chạy thứ nhất trên bản tay**, TB thêm các bin chỉ quan sát cho `CFG_LANE` (không rút số ngẫu nhiên),
   để chứng minh kích thích đã chạm tới ở mục 4.1. Lần chạy thứ hai cho các dòng `HC MISMATCH` giống hệt lần
   thứ nhất ở 30/30 log.
4. **`EXPECTED_DIFF.md` của r0 có một đường dẫn tuyệt đối** (do prompt cho phép), được `L0-tokens` bắt. Đã thay
   bằng tên file; file JSON không đổi.
5. **Số dòng trong record mutant là dòng của file trong flow;** bản import thêm 7 dòng header. Câu lệnh nhiều dòng
   được so sau khi gộp khoảng trắng. `prep.py` ánh xạ dòng qua khối giống hệt, và chứng minh mỗi mutant chỉ khác
   unit ở đúng câu lệnh đó.

## 7. Chạy lại

Từ `verification/`:

```
hand_compare/run.sh all             # chuẩn bị, selftest, đối chứng âm, đối chứng dương, kiểm sau
hand_compare/run.sh hand check-after
```

Bước chuẩn bị cần các file viết tay ở `$FTEL_RTL_WORK/_handwritten/`. Nếu chúng đã được chuyển vào lưu trữ (S5.5),
giải nén lại vào đó trước (mục S5.5 của plan).
