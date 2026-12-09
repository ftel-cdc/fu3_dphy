# Giao diện số và analog của DPHY-RX (đề xuất để thống nhất với team AFE)

| Phiên bản | Ngày | Nội dung |
|---|---|---|
| 0.1 | 2026-12-09 | Bản đầu, để hai bên làm song song: phía số dùng một khối giữ chỗ có đúng giao diện này cho tới khi có cell AFE |

## 1. Phạm vi

- Macro DPHY-RX gồm 1 clock lane và 4 data lane. Mỗi lane có một cặp pad (P, N) và một khối AFE.
- **Phần của AFE:** pad và ESD, LP-RX của từng dây, HS-RX, điện trở terminal đóng cắt được, level shifter về mức
  nguồn lõi số.
- **Phần của digital:** lấy mẫu bit HS trên cả hai cạnh của clock DDR, chia 1:8, tạo byte clock, toàn bộ logic D-PHY.
- Cell AFE và phần số nằm chung một database PnR. Flop lấy mẫu của mỗi lane được đặt tay sát khối AFE của lane đó.
- **Trong lúc chờ cell AFE:** phía số dùng 2 pad analog có sẵn của thư viện IO cộng một khối giữ chỗ không có logic
  cho mỗi lane. Cell AFE thay vào sau, không đổi chân của macro ngoài các pad nguồn của AFE.

## 2. Chân của một khối AFE (một lane)

| Chân | Hướng (nhìn từ AFE) | Mức | Ý nghĩa |
|---|---|---|---|
| `pad_p`, `pad_n` | Inout | Analog, mức D-PHY | Hai bond pad của lane |
| `o_lp_dp`, `o_lp_dn` | Out | CMOS, nguồn lõi số | Ngõ ra LP-RX của dây P và dây N, không đồng bộ |
| `o_hs` | Out | CMOS, nguồn lõi số | **Clock lane:** clock DDR (bằng nửa line rate), mức Low khi HS-RX tắt. **Data lane:** dòng bit HS nhận được, chưa lấy mẫu |
| `i_hs_en` | In | CMOS, nguồn lõi số | Bật HS-RX |
| `i_term_en` | In | CMOS, nguồn lõi số | Bật điện trở terminal HS. Nếu AFE chỉ có một chân bật cho cả HS-RX và terminal thì dùng chân này |
| `i_dly_tap` | In | CMOS | Dự phòng cho delay line; AFE hiện không có, phía số nối 0 |
| Nguồn, đất | - | - | Số pad và tên do team AFE chốt |

Cùng một cell cho clock lane và data lane là được. Chỉ cần ghi rõ ở clock lane `o_hs` là clock DDR.

## 3. Yêu cầu thời gian cho AFE (theo D-PHY 1.1, line rate tới 1 792 Mb/s)

| Thông số | Yêu cầu | Lý do |
|---|---|---|
| Chênh lệch trễ từ pad tới `o_hs` giữa clock lane và mỗi data lane, cộng méo duty | Nằm trong cửa sổ khoảng ±95 ps ở 1 792 Mb/s, corner chậm, tính chung với dây nối tới flop lấy mẫu | Bit được lấy mẫu trực tiếp bằng clock DDR từ AFE |
| Từ `i_term_en` lên tới khi terminal có tác dụng | Tối đa khoảng 5 tới 10 ns + 4 UI | Phần dành cho AFE trong TD-TERM-EN = 35 ns + 4 UI; phía số bật terminal 25 tới 30 ns sau khi thấy LP-00 |
| Clock DDR khi HS-RX khởi động hoặc tắt | Xung lỗi được phép, phía số bỏ qua trong thời gian settle | |
| Độ rộng xung nhiễu LP mà LP-RX để lọt | Cần số (phía số lọc thêm 2 chu kỳ 200 MHz) | Bộ lọc LP của phía số |
| Chênh lệch trễ giữa LP-RX và HS-RX | Cần số | Ảnh hưởng điểm cắt EoT của phía số |
| Trễ từ `i_hs_en` tới khi `o_hs` hợp lệ | Cần số | Phía số chờ hết THS-SETTLE trước khi tìm byte |

## 4. Vật lý

- Mỗi khối AFE đặt sát nhóm flop lấy mẫu của lane đó. Chân `o_hs` của clock lane và của các data lane nên nằm cùng một
  phía, hướng vào phần số.
- **Phía số cần sớm** để PnR làm song song:
  - kích thước khối (hoặc ước lượng);
  - vị trí chân;
  - file abstract (LEF) và timing (LIB), bản tạm cũng được;
  - số pad nguồn và đất.
- Macro DPHY-RX đặt ở mép die. Thứ tự 10 pad HS do PD và team AFE chốt cùng nhau.

## 5. Câu hỏi cho team AFE

1. Tên chân, và cell dùng chung cho clock lane và data lane hay hai cell riêng?
2. Kích thước khối, số pad nguồn và đất, LEF/LIB tạm và ngày có bản thật?
3. Các số còn thiếu ở mục 3: xung nhiễu LP, chênh lệch trễ LP-RX/HS-RX, trễ bật HS-RX, chênh lệch trễ `o_hs` giữa các lane.
4. Mức nguồn của các chân số (level shifter nằm trong AFE?).
