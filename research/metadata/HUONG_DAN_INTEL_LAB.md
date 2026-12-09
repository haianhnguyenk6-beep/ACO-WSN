# HƯỚNG DẪN DEMO INTEL LAB ĐÃ TÍCH HỢP DỮ LIỆU

## Mở demo (không cần Internet hay NumPy)
1. Giải nén ZIP, yêu cầu Python 3.11–3.14.
2. Chạy `MO_DEMO_WINDOWS.bat` hoặc `python launch.py` trong PyCharm.
3. Kéo xuống phần **Thực nghiệm mới: Intel Berkeley Lab Dataset**. Chương trình hiển thị **54 tọa độ mote** và **2916 liên kết có hướng tới mote khác/Sink** (từ 2970 bản ghi, 54 self-link=0 được bỏ qua khi định tuyến).
4. Chọn **48 mote + Sink** hoặc **54 mote + Sink**, seed (ví dụ 44053), số seed (3), ngưỡng PDR (0.12), bán kính cảm nhận (4 m).
5. Nhấn **Chạy ACO trên dữ liệu Intel Lab**. Kết quả có 3 topology parent-route, coverage theo seed, delivered packets và modeled energy theo vòng; có thể xuất CSV.

## Phân loại thực nghiệm
- Tọa độ mote: đo thật trong Intel Berkeley Lab, 2004.
- PDR có hướng: xuất phát từ đo thật; để chạy offline, bản đóng gói lượng tử hóa thành số 16-bit q/65534, sai số tuyệt đối tối đa 0.00000763. **Không phải file MIT byte-for-byte**.
- Sink 0: dữ liệu PDR về Sink là đo thật; tọa độ Sink không có trong file mote_locs nên vị trí hiển thị chỉ mang tính minh họa.
- Coverage: tính trên ô lưới 41×32 m và đĩa cảm nhận bán kính cấu hình, chưa có mô hình vật cản.
- Packet delivery: lấy mẫu Monte-Carlo theo PDR trung bình dài hạn, **không phải log truyền gói năm 2004**.
- Năng lượng (mJ) tính theo các giả định TX 0.11, RX 0.045, sensing 0.018, relay idle 0.006 mJ; **không phải năng lượng đo trực tiếp**.
- 48 mote + sink = 49 nút logic (tương đương số lượng mạng 7×7), nhưng tọa độ nằm theo layout thực, không phải lưới.
- Mỗi seed là seed mô phỏng Monte-Carlo, không phải mẫu dữ liệu gốc khác nhau.

## Thay PDR lượng tử hóa bằng file gốc chính xác cao (tùy chọn)
Nếu cần so sánh chính xác số học hoặc tái lập tới mọi chữ số thập phân, nhấn **Tải lại PDR gốc độ chính xác đầy đủ** (Internet) hoặc tải `connectivity.txt` từ https://db.csail.mit.edu/labdata/connectivity.txt, ghi đè vào `data/intel_lab/`. Chương trình xử lý dòng đặc biệt `0 31` và các self-link bằng 0 trong tệp gốc. Giá trị băm của file đang dùng được hiển thị trong kết quả và CSV.

## Tệp điện áp tùy chọn
`data.txt.gz` (34,42 MB) **đã nằm trong ZIP hiện hành**, hiển thị điện áp thực theo 36 ngày ngay khi mở trang Intel Lab, không cần tải mạng. Các chỉ số năng lượng (mJ), coverage và tuổi thọ vẫn là đầu ra mô hình. Nút nhập/tải chỉ là dự phòng khi thiếu file.

## Nguồn và toàn vẹn
- Nguồn MIT CSAIL: https://db.csail.mit.edu/labdata/labdata.html
- Mirror đã kiểm tra: https://github.com/AadishJ/IOT/blob/73706d86ec2abaed141f6773191bcef917f04922/data/real/connectivity.txt
- Metadata: `data/intel_lab/PDR_PROVENANCE.json`.
- Kiểm tra: `python -m unittest discover -s tests -v`.
- Validation/holdout mô phỏng cũ vẫn giữ nguyên; **không dùng dữ liệu Intel Lab để tái tính hoặc sửa validation cũ**.
