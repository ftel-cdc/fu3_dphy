# Khác biệt dự đoán trước: Block No. 8, HAS v0.19 so với v0.21

## Mục đích

Tài liệu này đăng ký trước (pre-registered) những khác biệt quan sát được giữa hai bản hiện thực độc lập của
Block No. 8 (Configuration and Status): một bản viết theo HAS v0.19, một bản theo HAS v0.21. Danh sách được
viết chỉ từ văn bản đặc tả, không đọc RTL, testbench hay lịch sử git, và được đóng băng trước khi chạy so
sánh. Khi chạy, mọi khác biệt không được một mục C hoặc U giải thích sẽ thành một phát hiện (finding) đối với
một trong hai bản hiện thực.

Bản máy đọc cùng nội dung: `expected_diff.json` (cùng thư mục)

## Đầu vào

| Tệp | sha256 |
|---|---|
| has_v0.19.md | `9f7ba0cedd7facf465e81558c32345f4cb4f216843518cfd623e6e0df16df033` |
| has_v0.21.md | `d2ddb641e02c9a0a0419145afedfed266b1062b8ddf96351b0f0b2e249cca14c` |
| reqs_v019_v021.json | `3a115894d9930d01d566225dcc9a9159a6fbe2d81e834bcde121f12735620536` |

Cấu hình (PARA_NUM_LANES, PARA_CNT_WIDTH): "4,8", "2,3", "1,1". Ngữ cảnh của một quan sát: "any",
"reset_value" (thanh ghi hoặc cổng chưa bị APB ghi kể từ lần nhả presetn gần nhất), "after_presetn" (ảnh
chụp ngay sau khi nhả presetn, trước lần ghi xóa STS_STICKY). Từ r1 thêm "written" (ngược với reset_value:
đã bị APB ghi) và "presetn_toggle_high" (ảnh chụp after_presetn khi lúc nhả presetn phy_core_rst ở Low và có
ít nhất một source toggle ở 1).

## Sửa đổi

| Bản | Ngày | Duyệt | Thay đổi | Lý do |
|---|---|---|---|---|
| r0 | 2026-12-01 | | Bản của bộ phân loại mù | |
| r1 | 2026-12-01 | Gate S5-A, trước mọi lần chạy trên bản viết tay | REQ-413: context của 3 observable từ "any" thành "written". REQ-441: context của 39 observable từ "after_presetn" thành "presetn_toggle_high". Loại, bit, cấu hình và câu trích không đổi. REQ-439 và REQ-440 giữ S | Lý do của chính từng mục giới hạn khác biệt hẹp hơn mức từ vựng r0 diễn đạt được: REQ-413 chỉ sau khi ghi 1 vào các bit đó; REQ-441 chỉ khi toggle input ở 1 lúc nhả presetn. Context hẹp hơn giải thích ít khác biệt hơn và không che thêm gì |

## Các loại

| Loại | Ý nghĩa |
|---|---|
| S | Hai phiên bản định nghĩa cùng một kết quả quan sát được; hai bản hiện thực phải khớp tuyệt đối. |
| C | Cả hai phiên bản định nghĩa observable đó nhưng với kết quả khác nhau; khác biệt được chờ đợi đúng tại các observable đã liệt kê. |
| U | v0.19 không định nghĩa kết quả mà v0.21 định nghĩa (im lặng hoặc để mở); khác biệt tại đó được chấp nhận và ghi nhận. |
| T | Hai phiên bản chỉ khác nhau về timing theo chu kỳ, mà phép so sánh theo operation đã loại bỏ; không chờ đợi khác biệt nào. |
| X | Testbench này không quan sát được (lý do ghi trong từng mục). |

Quy ước bit: bit của giá trị đọc qua APB (Table 6-1, Table 6-2) hoặc bit của cổng theo Table 5-4 của v0.21.

## Tổng hợp

| Loại | Số REQ | Các REQ |
|---|---|---|
| S | 41 | REQ-030, 054, 060, 210, 212, 214, 215, 393, 394, 396, 397, 398, 400, 402, 403, 406, 407, 408, 409, 410, 411, 412, 414, 415, 420, 424, 425, 426, 427, 429, 430, 431, 432, 433, 434, 435, 436, 437, 438, 439, 440 |
| C | 1 | REQ-413 |
| U | 3 | REQ-419, REQ-428, REQ-441 |
| T | 6 | REQ-399, 401, 404, 405, 422, 423 |
| X | 8 | REQ-029, 055, 057, 059, 061, 216, 395, 421 |
| Tổng | 59 | |

## Bảng theo từng requirement

| REQ | Loại | Observable (tóm tắt) | Lý do |
|---|---|---|---|
| REQ-029 | X | không có | Cùng văn bản. pclk chính là core_clk do testbench cấp; không giá trị so sánh nào phụ thuộc vào câu này. |
| REQ-030 | S | không có | Cùng văn bản. Số lane quyết định những lane field tồn tại (lane 0 to PARA_NUM_LANES - 1), như nhau ở hai bản. |
| REQ-054 | S | không có | Cùng văn bản. Mỗi lần đổi mức của một toggle input cho đúng một event (set flag, counter cộng 1). |
| REQ-055 | X | không có | Có hay không synchronizer trên state input chỉ đổi latency vài chu kỳ, bị settle time loại bỏ; giá trị đọc được so ở REQ-414. |
| REQ-057 | X | không có | Quy tắc CDC cho các block nhận và quy tắc cho software, Block No. 8 không cưỡng chế; giá trị các cổng cfg_* được so ở REQ-424 to REQ-429. |
| REQ-059 | X | không có | Độ sâu của level synchronizer chỉ là latency vài chu kỳ. |
| REQ-060 | S | không có | Cùng văn bản. Quan sát được là một event cho mỗi lần đổi mức của toggle, theo cả hai chiều (0 sang 1 và 1 sang 0); cấu trúc cell không được so. |
| REQ-061 | X | không có | Ràng buộc lên nguồn event; testbench luôn cách các toggle rất nhiều chu kỳ nên ràng buộc luôn đúng. |
| REQ-210 | S | không có | Cùng văn bản. Các thanh ghi RW 0x00 to 0x18 như nhau (độ rộng lane_map khi dưới 4 lane thuộc REQ-413). |
| REQ-212 | S | không có | Cùng văn bản. STS_STATE, STS_STICKY và bảy counter như nhau. |
| REQ-214 | S | không có | Cùng văn bản. Thanh ghi cấu hình giữ giá trị đã ghi và lái các cổng cfg_*. |
| REQ-215 | S | không có | Cùng văn bản. Mỗi toggle set flag và cộng 1, bão hòa tại 2^PARA_CNT_WIDTH - 1 (255, 7 và 1 ở ba cấu hình). |
| REQ-216 | X | không có | Cần một lần đọc đúng chu kỳ state đổi; testbench chỉ đổi state giữa các operation và settle trước khi đọc. |
| REQ-393 | S | không có | Chỉ thêm miền hợp lệ "1 to 8 (a counter field of chapter 6 has 8 bits)". Độ rộng ngoài miền không bao giờ được build (elaboration, không quan sát được); 8, 3 và 1 nằm trong miền, độ rộng và bão hòa như nhau. |
| REQ-394 | S | không có | Cùng văn bản. Hiệu ứng của core_rst và lane disabled lên việc đếm như nhau (REQ-396, REQ-397); latency synchronizer không được so. |
| REQ-395 | X | không có | Chỉ đổi tên module (m_fpt_ thành m_ftel_). Tên module, vị trí ngoài wrapper và kết nối one to one là sự kiện đặt tên và tích hợp. |
| REQ-396 | S | không có | Cùng văn bản. Toggle của errsoths, errsotsynchs, erreotsync không được đếm khi phy_core_rst High hoặc lane disabled; sau khi nhả, destination half bắt đầu từ trạng thái đã xóa nên toggle input còn ở 1 được đếm lúc đó, như nhau ở hai bản. |
| REQ-397 | S | không có | Cùng văn bản. cl_abort, erresc, hs_rx_timeout, esc_timeout chỉ bị giữ bởi phy_core_rst, không bởi lane disabled. |
| REQ-398 | S | không có | Cùng văn bản. Xung core_rst hay lane disabled không đổi STS_STICKY và các counter. |
| REQ-399 | T | không có | Cả hai xóa flag được ghi 1 cùng counter của nó; v0.21 chỉ thêm chu kỳ clear có hiệu lực. Quy tắc event cùng chu kỳ với clear cần kích thích cùng chu kỳ, testbench không tạo. |
| REQ-400 | S | không có | Cùng văn bản. Cấu hình, flag và counter sống qua core_rst và set_enable; presetn trả về giá trị reset. Việc đếm toggle lúc nhả presetn là REQ-441. |
| REQ-401 | T | không có | "without wait states" (v0.19) so với một wait state (v0.21) chỉ là timing, manager đúng giao thức hấp thụ; không gian địa chỉ 128 byte như nhau. |
| REQ-402 | S | không có | Cùng văn bản. Xung presetn trả mọi thanh ghi về giá trị reset (ảnh chụp after_presetn). |
| REQ-403 | S | không có | Cùng văn bản. Truy cập có paddr[1:0] khác 0 cư xử như truy cập căn word. |
| REQ-404 | T | không có | pready theo chu kỳ và độ dài truy cập (2 so với 3 chu kỳ) là timing. pslverr là Low ở Table 5-3 của cả hai bản, nên APB:pslverr phải khớp. |
| REQ-405 | T | không có | Chỉ đổi chu kỳ ghi có hiệu lực và chu kỳ lấy mẫu khi đọc; với kích thích đã settle, giá trị như nhau. |
| REQ-406 | S | không có | Cùng văn bản. Offset 0x40 to 0x7C đọc 0 và ghi vào đó không đổi gì. |
| REQ-407 | S | không có | v0.21 thêm "Table 5-4 lists them; bit x, or field x, of a lane signal belongs to lane x". v0.19 đã đánh số "Bit x" cho lane x (Table 6-2) và nối "one to one", nên thứ tự lane là ngầm định; tên do adapter xử lý. Ngoại lệ là độ rộng cổng lane map (REQ-428). |
| REQ-408 | S | không có | v0.19 "read 0" không có điều kiện, nên đúng cả sau reset lẫn sau khi ghi; v0.21 thêm "and ignore writes, after reset too". Lane field của lane vắng không lái bit cổng nào của Table 5-4. CFG_LANE đọc 0x04 (2 lane) và 0x00 (1 lane) sau reset ở cả hai. |
| REQ-409 | S | không có | Các dòng Table 6-1 của bảy thanh ghi RW như nhau; giá trị reset đọc được của CFG_LANE ở 2 lane và 1 lane như nhau (REQ-408). |
| REQ-410 | S | không có | Các dòng STS_STICKY ở Table 6-1 và Table 6-2 như nhau. |
| REQ-411 | S | không có | Các dòng của bảy thanh ghi counter ở Table 6-1 như nhau. |
| REQ-412 | S | không có | Vị trí sáu trường timer như nhau; bit phía trên mỗi trường đọc 0. |
| REQ-413 | C | REG:CFG_LANE bit 1 và bit 3 (2,3); bit 1:0 (1,1); context written (r1, trước đó any) | v0.19: mỗi trường lane_map của lane có mặt có 2 bit RW ở mọi số lane. v0.21: chỉ giữ log2(PARA_NUM_LANES) bit thấp, các bit khác đọc 0. Sau reset cả hai đọc 0 ở các bit này. |
| REQ-414 | S | không có | cl_state tại 3:0, dl_state_x tại 5x+12 to 5x+8, các bit khác 0, như nhau. |
| REQ-415 | S | không có | Table 6-3 như nhau; không bản nào giải mã state input, nên STS_STATE cho thấy mã được lái, kể cả mã không có trạng thái. |
| REQ-419 | U | PORT:cfg_lane_map bit 1 (2,3); bit 0 (1,1); context any | Tham số mới của v0.21. Bản thân giá trị tham số không được quan sát; hiệu ứng quan sát được là bố cục cổng cfg_lane_map, cùng observable với REQ-428. |
| REQ-420 | S | không có | v0.19 đã ghi field chỉ có ở R2 ("present only when `PARA_DESKEW_EN` = 1") và Table 6-2 của v0.19 không có bit nào cho nó, nên bit đó đọc 0 theo "A bit not listed reads 0"; v0.21 ghi rõ "R1 has no register field for it". |
| REQ-421 | X | không có | Quy tắc chỉ có ý nghĩa khi event của lane khác rơi cùng chu kỳ hoặc chu kỳ kề với clear; testbench không bao giờ toggle trong lúc ghi APB. |
| REQ-422 | T | không có | 3 so với 2 chu kỳ mỗi truy cập và pready theo chu kỳ là timing; pslverr Low ở cả hai nên APB:pslverr phải khớp. |
| REQ-423 | T | không có | Như REQ-405. |
| REQ-424 | S | không có | v0.19 đã có "the `cfg_*` outputs" mang các trường cấu hình; hs_settle_cyc và clk_settle_cyc 8 bit trong Table 6-2 của cả hai. v0.21 chỉ thêm bảng cổng. |
| REQ-425 | S | không có | Như REQ-424; tinit_cyc 16 bit. |
| REQ-426 | S | không có | Như REQ-424; hai trường timeout 20 bit. |
| REQ-427 | S | không có | Như REQ-424; eot_skip_bytes 6 bit. |
| REQ-428 | U | PORT:cfg_lane_map bit 1 (2,3); bit 0 (1,1); context any | v0.19 không định nghĩa độ rộng hay cách xếp của cổng này; trường lane map duy nhất của v0.19 là trường thanh ghi 2 bit mỗi lane. v0.21 định nghĩa PARA_LANE_SEL_W bit mỗi lane. |
| REQ-429 | S | không có | lane_pol "Bit x: P/N polarity of physical lane x inverted", lane vắng đọc 0; các bit 0 to PARA_NUM_LANES - 1 của cổng như nhau. |
| REQ-430 | S | không có | State của clock lane vào STS_STATE 3:0 (4 bit) như nhau với mọi giá trị được lái. |
| REQ-431 | S | không có | dl_state_x 5 bit mỗi lane như nhau; thứ tự lane theo REQ-407. |
| REQ-432 | S | không có | Mỗi event và lane có một toggle qua "the `sts_*` inputs"; hiệu ứng lên STS_STICKY và counter như nhau. |
| REQ-433 | S | không có | Như REQ-432: STS_STICKY bit 15:12 và CNT_HS_RX_TIMEOUT. |
| REQ-434 | S | không có | Như REQ-432: STS_STICKY bit 19:16, 23:20, CNT_ERRESC và CNT_ESC_TIMEOUT. |
| REQ-435 | S | không có | Như REQ-432: STS_STICKY bit 24 và CNT_CL_ABORT. |
| REQ-436 | S | không có | v0.19 nhận cùng phy_core_rst và tác động "while `phy_core_rst` is High"; active High, bất đồng bộ như Table 4-3 của cả hai. |
| REQ-437 | S | không có | Cùng input cl_enable với cùng công dụng. |
| REQ-438 | S | không có | Cùng các input dl_enable_x, mỗi lane một bit; tên vector do adapter xử lý, thứ tự lane theo REQ-407. |
| REQ-439 | S | không có | v0.19 "PARA_CNT_WIDTH bits per lane at bits 8x+7 to 8x" cùng "A bit not listed reads 0" ngầm định trường 8 bit đọc số đếm không dấu: bit thấp đếm, bit cao đọc 0; v0.21 ghi rõ. Đây là phán đoán (xem mục cuối). |
| REQ-440 | S | không có | Như REQ-439 cho CNT_CL_ABORT ("counter, bits 7:0"). |
| REQ-441 | U | STS_STICKY các bit event của lane có mặt và bit 24; bit thấp của mỗi trường counter; CNT_CL_ABORT bit 0; context presetn_toggle_high (r1, trước đó after_presetn) | v0.19 không nói presetn có reset các destination half hay không; v0.21 nói có, nên toggle input ở 1 lúc nhả presetn được đếm một lần. |

## Chi tiết các mục C và U

### REQ-413 (C): độ rộng trường lane_map của CFG_LANE

Section v0.19: 6. Section v0.21: 6.

Trích v0.19:

```text
| `CFG_LANE` | 7:0 | `lane_map` | Bits 2x+1 to 2x: physical lane of logical lane x; reset: each logical lane on the physical lane of the same number |
```

Trích v0.21:

```text
| `CFG_LANE` | 7:0 | `lane_map` | Bits 2x+1 to 2x: physical lane of logical lane x. Each field keeps its low log2(`PARA_NUM_LANES`) bits (2 at 4 lanes, 1 at 2 lanes, none at 1 lane); the other bits read 0. Reset: each logical lane on the physical lane of the same number (0xE4 at 4 lanes, 0x04 at 2, 0x00 at 1) |
```

Bản v0.19 cho thấy: mỗi trường lane_map của lane logic có mặt có 2 bit RW ở mọi số lane. Ở 2 lane, CFG_LANE
bit 3:0 đọc lại giá trị đã ghi (bit 7:4 đọc 0); ở 1 lane, bit 1:0 đọc lại giá trị đã ghi (bit 7:2 đọc 0).
Sau reset đọc 0x04 và 0x00.

Bản v0.21 cho thấy: mỗi trường chỉ giữ log2(PARA_NUM_LANES) bit. Ở 2 lane chỉ bit 0 và bit 2 là RW, bit 1 và
bit 3 luôn đọc 0; ở 1 lane bit 1:0 luôn đọc 0. Giá trị reset giống v0.19.

| Target | Bits | Context | Configs |
|---|---|---|---|
| REG:CFG_LANE | 1 | any | 2,3 |
| REG:CFG_LANE | 3 | any | 2,3 |
| REG:CFG_LANE | 1:0 | any | 1,1 |

Ghi chú: ở "4,8" không có gì đổi; bit 2 ở "2,3" và toàn bộ lane_pol như nhau nên không được liệt kê. Vì sau
reset cả hai đều đọc 0 ở các bit trên, khác biệt chỉ được chờ đợi sau một lần ghi 1 vào chúng, không bao giờ
trong ngữ cảnh reset_value hay after_presetn. Hiệu ứng lên PORT:cfg_lane_map thuộc REQ-428.

### REQ-428 (U): độ rộng và cách xếp của cổng cfg_lane_map

Section v0.19: 5.3. Section v0.21: 5.3.

Trích v0.19:

```text
- Besides the APB, Block No. 8 has the `cfg_*` outputs and the `sts_*` inputs, connected one to one to
  the ports of the wrapper of the same names, and the inputs `phy_core_rst`, `cl_enable` and
  `dl_enable_x`, the same signals as the PPI inputs of the receiver core (§4.10).
```

Trích v0.21:

```text
| `cfg_lane_map` | Out | `PARA_NUM_LANES` × `PARA_LANE_SEL_W` | `lane_map`: field x, physical lane of logical lane x |
```

Bản v0.19 cho thấy: không có độ rộng hay cách xếp nào được định nghĩa cho cfg_lane_map. Trường lane map duy
nhất của v0.19 là trường thanh ghi 2 bit cho mỗi lane logic có mặt (REQ-413), nên một cổng mang nó có 2 bit
mỗi lane: ở 2 lane, bit 1 của cổng là bit 1 của trường 0 (CFG_LANE[1], bằng 0 sau reset); ở 1 lane, bit 0
của cổng là CFG_LANE[0], ghi được.

Bản v0.21 cho thấy: PARA_LANE_SEL_W bit mỗi lane. Ở 2 lane, bit 0 của cổng là CFG_LANE[0] và bit 1 là
CFG_LANE[2] (bằng 1 sau reset); ở 1 lane cổng 1 bit luôn bằng 0.

| Target | Bits | Context | Configs |
|---|---|---|---|
| PORT:cfg_lane_map | 1 | any | 2,3 |
| PORT:cfg_lane_map | 0 | any | 1,1 |

Ghi chú: bit 0 ở "2,3" là bit thấp của trường 0 với mọi cách xếp theo thứ tự lane (REQ-407), nên không được
liệt kê; ở "4,8" cả hai đều cho 2 bit mỗi lane tại bit 2x+1 to 2x. Ở "2,3" khác biệt có thể xuất hiện ngay
trong ngữ cảnh reset_value (0 so với 1); ở "1,1" chỉ sau khi ghi CFG_LANE[0]. Nếu cổng của bản v0.19 rộng hơn
Table 5-4, các bit thừa không có bit tương ứng trong Table 5-4.

### REQ-419 (U): tham số dẫn xuất PARA_LANE_SEL_W

Section v0.19: 6. Section v0.21: 3.

Trích v0.19:

```text
| `CFG_LANE` | 7:0 | `lane_map` | Bits 2x+1 to 2x: physical lane of logical lane x; reset: each logical lane on the physical lane of the same number |
```

Trích v0.21:

```text
| 13 | `PARA_LANE_SEL_W` | 1 when `PARA_NUM_LANES` ≤ 2, else 2 | Derived | Width of one lane-map field at the configuration ports `cfg_lane_map` (Table 5-4): the wrapper derives it from `PARA_NUM_LANES`, the integration passes the same value to Block No. 8 |
```

Bản v0.19 cho thấy: không có tham số này và không có độ rộng cổng cho cfg_lane_map; trường lane map duy nhất là
trường thanh ghi 2 bit, ở mọi số lane.

Bản v0.21 cho thấy: cfg_lane_map có PARA_NUM_LANES trường, mỗi trường PARA_LANE_SEL_W bit: 2 bit mỗi lane ở
4 lane (8 bit), 1 bit mỗi lane ở 2 lane (2 bit), 1 bit ở 1 lane.

| Target | Bits | Context | Configs |
|---|---|---|---|
| PORT:cfg_lane_map | 1 | any | 2,3 |
| PORT:cfg_lane_map | 0 | any | 1,1 |

Ghi chú: bản thân giá trị tham số không được quan sát; observable của nó trùng với REQ-428.

### REQ-441 (U): đếm toggle lúc nhả presetn

Section v0.19: 4.10. Section v0.21: 4.10.

Trích v0.19:

```text
- Block No. 8 is reset by the APB reset `presetn`, not by `phy_core_rst`: the configuration, the flags
  and the counters survive a reset of the receiver and a disabled lane
```

Trích v0.21:

```text
`presetn` resets the
  destination halves as well. A source toggle that is 1 when `presetn` is released with `phy_core_rst`
  Low is therefore counted once
```

Bản v0.19 cho thấy: v0.19 nói Block No. 8 được reset bởi presetn và giải thích bằng cấu hình, flag và counter;
các destination half có cơ chế xóa riêng bởi phy_core_rst và các enable, còn presetn có xóa chúng hay không
thì không được nói. Sau một xung presetn với một toggle input đang ở 1, flag và counter của event đó có thể đọc
0 (destination half không bị reset, không có event mới) hoặc 1 (destination half bị reset, một event).

Bản v0.21 cho thấy: presetn reset các destination half; một toggle input ở 1 lúc nhả presetn (phy_core_rst
Low) được đếm một lần, nên trong ảnh chụp after_presetn bit STS_STICKY của nó đọc 1 và counter đọc 1. Ba event
của Block No. 4 thuộc một lane disabled vẫn bị giữ và không được đếm lúc nhả.

Observable, tất cả với context presetn_toggle_high (r1; r0: after_presetn):

| Target | 4,8 | 2,3 | 1,1 |
|---|---|---|---|
| REG:STS_STICKY | 24:0 | 1:0, 5:4, 9:8, 13:12, 17:16, 21:20, 24 | 0, 4, 8, 12, 16, 20, 24 |
| REG:CNT_ERRSOTHS | 0, 8, 16, 24 | 0, 8 | 0 |
| REG:CNT_ERRSOTSYNCHS | 0, 8, 16, 24 | 0, 8 | 0 |
| REG:CNT_ERREOTSYNC | 0, 8, 16, 24 | 0, 8 | 0 |
| REG:CNT_HS_RX_TIMEOUT | 0, 8, 16, 24 | 0, 8 | 0 |
| REG:CNT_ERRESC | 0, 8, 16, 24 | 0, 8 | 0 |
| REG:CNT_ESC_TIMEOUT | 0, 8, 16, 24 | 0, 8 | 0 |
| REG:CNT_CL_ABORT | 0 | 0 | 0 |

Ghi chú: khác biệt bị giới hạn trong ảnh chụp after_presetn, vì ngay sau đó testbench ghi 0xFFFFFFFF vào
STS_STICKY, và các toggle về sau được đếm như nhau ở hai bản. Một counter chỉ khác nhau kiểu 0 so với 1 nên chỉ
bit thấp nhất của mỗi trường counter được liệt kê. Khác biệt chỉ được chờ đợi ở event có toggle input bằng 1
lúc nhả presetn và có destination half không bị một lane disabled giữ; trong testbench này phy_core_rst không
bao giờ High lúc nhả presetn.

## Các phán đoán cần reviewer xem lại

1. REQ-439 và REQ-440 (chọn S, phương án khác là U): ở PARA_CNT_WIDTH 3 và 1, v0.19 không nói rõ counter nằm ở
   bit thấp của trường 8 bit. Chọn S vì "PARA_CNT_WIDTH bits per lane at bits 8x+7 to 8x" cùng "A bit not
   listed reads 0" chỉ có một cách đọc hợp lý (số đếm không dấu, bit cao bằng 0). Nếu chọn U, các bit 8x+7 to
   8x+PARA_CNT_WIDTH sẽ được chấp nhận khác biệt ở "2,3" và "1,1".
2. REQ-441 (chọn U, phương án khác là S): có thể lập luận câu "Block No. 8 is reset by the APB reset
   `presetn`" của v0.19 đã bao gồm các destination half; nhưng cùng câu đó nói "not by `phy_core_rst`" trong
   khi các destination half lại bị phy_core_rst giữ, và v0.21 dùng chữ "as well", nên chọn U.
3. REQ-428 và REQ-419 (chọn U, phương án khác là C): nếu coi cổng của v0.19 bắt buộc mang trường thanh ghi 2 bit
   thì đây là C. Danh sách bit tối thiểu dựa trên giả định thứ tự lane bắt đầu từ bit 0 (REQ-407).
4. REQ-407 (chọn S): thứ tự lane trong các cổng vector không được v0.19 viết ra; S dựa trên cách đánh số
   "Bit x" của Table 6-2, kết nối one to one, và việc adapter của testbench chỉ đổi tên.
5. REQ-408 (chọn S): Table 6-1 của v0.19 ghi reset 0x0000_00E4 cho CFG_LANE ở mọi số lane, nhưng quy tắc
   "Lane fields of lanes at or above `PARA_NUM_LANES` read 0" không điều kiện, nên đọc được 0x04 và 0x00.
6. REQ-421 (chọn X, phương án khác là S): ở mức operation cả hai đều xóa từng flag được ghi; phần mới của v0.21
   chỉ có nghĩa khi có event đồng thời.
7. Context "any" của REQ-413: định dạng chỉ cho một context mỗi dòng; khác biệt ở đó không được chờ đợi trong
   reset_value hay after_presetn, như đã ghi ở phần chi tiết. Đã xử lý ở r1: context "written".
