# BÁO CÁO RÀ SOÁT TOÀN DIỆN DEMO ACO–WSN (BÀI TẬP LỚN)

**Ngày kiểm tra:** 27/11/2026  
**Đầu vào:** `ACO_WSN_BAI_TAP_LON_GIU_NGUYEN_UI_SUA_LOI.zip` (923 tệp)  
**Nguyên tắc:** Giữ nguyên HTML/CSS, bố cục, màu sắc, sidebar, báo cáo và dữ liệu đã khóa; chỉ sửa những lỗi có thể tái hiện.

## 1. Phạm vi rà soát

Quét tất cả 923 tệp gốc theo định dạng, bao gồm 153 Python, 525 JSON, 76 CSV, 88 PNG, 13 HTML, 7 SVG, 6 JavaScript, 5 CSS, 3 Word, 3 PDF, 2 PowerPoint, 14 BAT và các tệp khác. Kiểm tra ZIP/CRC, cú pháp Python/JavaScript, tính đọc được của file, liên kết HTML, API HTTP, mô phỏng và tính hợp lệ dữ liệu. Các tệp mã/kiểm thử trọng yếu được rà thêm về logic. Việc quét tự động không tương đương chứng minh đúng đắn toán học mọi chương trình.

## 2. Các lỗi đã xác nhận và sửa

| Vấn đề | Bằng chứng | Cách sửa (không đổi giao diện) |
|---|---|---|
| Test cũ báo sai trang chủ hỏng | `tests/test_unified.py` đòi chuỗi `V113` dù nhãn Version đã được gỡ khỏi UI theo yêu cầu | Đổi sang kiểm tra menu Intel Lab/Báo cáo, vùng benchmark và mô phỏng thực có trong HTML |
| PDR bị cắt vẫn có thể được đánh dấu đầy đủ | `intel_lab.parse_connectivity()` cũ chỉ yêu cầu ≥2.000 dòng và ≥45 tuyến Sink; tệp thiếu 1 cạnh vẫn vượt điều kiện | Kiểm tra đúng toàn bộ **2.916 cặp nguồn–đích có hướng** (54 × 54, bỏ self-links), báo rõ số cạnh thiếu. Bổ sung test file thiếu một liên kết |
| Lỗi chạy Intel Lab lần hai làm ẩn kết quả cũ | `intel_lab.js` đặt `intel-output.hidden=true` trước khi gọi API | Giữ bảng/biểu đồ của lượt chạy thành công trước đó nếu lượt mới lỗi, kèm thông báo rõ; kiểm chứng bằng Chromium offline ở 1440 và 390 px |
| Hướng dẫn có thông tin cũ | README ghi cố định 144 module và chỉ 3 trang, trong khi phiên bản có 7 trang | Sửa hướng dẫn, không đổi cách chạy |
| Dòng chữ console dùng tên NCKH | `START_FOR_ALL.bat` vẫn hiện `NCKH REPORTS` | Đổi thành `BAI TAP LON`; không đổi lệnh khởi chạy |

**Không sửa** ba biến thể ACO, Dijkstra, Greedy, PDR Intel Lab tích hợp, CSV thí nghiệm hoặc checkpoint/validation lịch sử. Siết kiểm tra file nhập chỉ tác động lên trường hợp dữ liệu thiếu/hỏng.

## 3. Kết quả kiểm tra

| Hạng mục | Kết quả |
|---|---|
| ZIP gốc | CRC tốt, giải nén thành công |
| Quét định dạng toàn bộ tệp | 923/923 tệp gốc có thể đọc/kiểm tra theo loại tệp; không phát hiện tệp hỏng |
| Python | 153 tệp kiểm tra cú pháp thành công |
| JavaScript | 6/6 tệp `node --check` thành công |
| HTML | 7 trang mẫu chính không có ID trùng và anchor nội bộ sai |
| JSON/CSV/PDF/Word/PowerPoint/hình | Đọc, giải mã/kiểm tra cấu trúc thành công |
| Pytest mở rộng (chạy tại CORE/ENGINE) | 57/57 kiểm thử đạt, 5 subtests đạt |
| Bộ unittest và kiểm tra bàn giao | Chạy sau khi cập nhật SHA-256 trong gói bàn giao |
| HTTP từ Python | 39 liên kết nội bộ duy nhất trả HTTP 200 |
| API biên | 10 endpoint chính chạy thành công, 9 trường hợp đầu vào sai/traversal bị chặn bằng HTTP 400/404 |
| Giao diện offline | 7 trang × 2 viewport (1440/390 px), không thấy lỗi JS hoặc tràn ngang |
| Chạy thử Intel Lab | 48/54 sensor; các hình và số liệu trả đúng schema |
| Giữ kết quả khi API lỗi | Đã thử theo chuỗi thành công → thất bại ở 1440/390 px, kết quả cũ vẫn hiển thị |
| Validation tổng hợp đã khóa | Vẫn 15/15; không thay policy/threshold |

### Đối chiếu độc lập dữ liệu khoa học

- **Intel Lab:** 54 tọa độ mote và 2.916 xác suất liên kết có hướng; dữ liệu PDR offline là dữ liệu đo đã lượng tử hóa 16 bit.
- **Đối chứng năm thuật toán:** 2.880 dòng, đủ 576 nhóm ghép cặp (mỗi nhóm 5 thuật toán). Không phát hiện tỷ lệ nằm ngoài [0,1], coverage kết nối vượt sensing coverage, gói nhận vượt gói gửi hoặc sai công thức tính các tỷ lệ/đơn vị kiểm tra.
- **Tuổi thọ mô hình:** 960 dòng trên 192 nhóm ghép cặp; không phát hiện bất biến âm, sống quá số mote hoặc tiêu thụ pin vượt ngân sách được khai báo.
- **Lưu ý:** 16/32/48 seed là các lần lặp Monte Carlo trên một triển khai Intel Lab, **không phải 96 triển khai thực địa độc lập**. Bộ 15/15 thuộc validation mô phỏng tổng hợp riêng, không dùng để chứng nhận năm thuật toán Intel Lab.

## 4. Giới hạn chưa thể loại trừ hoàn toàn

1. Chromium trong môi trường kiểm thử chặn truy cập `http://127.0.0.1` trực tiếp. Đã thay bằng kiểm thử HTTP thực từ Python **kết hợp** chạy HTML/CSS/JS thật trong Chromium với dữ liệu API được nạp offline. Đây không phải kiểm thử tích hợp trình duyệt–server trên chính Windows của bạn.
2. Chưa xác minh tạo *directory junction* qua `mklink /J` trên máy Windows của bạn; hãy thử `START_FOR_ALL.bat` trong thư mục đã giải nén trên ổ NTFS.
3. Kết quả năng lượng, coverage và tuổi thọ vẫn là **mô hình** dựa trên PDR đo thực, không có phép đo pin phần cứng. Không thể khẳng định ACO tối ưu toàn cục hay hoạt động đúng trong mọi cấu hình chưa thử.
4. Ba báo cáo PDF có thể xem, nhưng cần điền thông tin môn học, giảng viên, nhóm sinh viên và mẫu bìa nếu trường yêu cầu. Tên tệp kỹ thuật `NCKH_REPORT` được giữ nguyên để không hỏng liên kết/đường dẫn chương trình.
5. Nếu người dùng dùng nút **tải lại PDR gốc**, tệp dữ liệu đã niêm phong thay đổi hợp lệ theo ý định sử dụng; khi đó cần phân biệt bản mới tải với bản PDR 16-bit đi kèm. Muốn tái lập chính xác báo cáo gốc, dùng bản dữ liệu trong ZIP.

## 5. Kết luận

**Có thể dùng bản đã kiểm tra để trình bày bài tập lớn mô phỏng ACO–WSN.** Đã xử lý các lỗi cụ thể phát hiện được mà không đổi giao diện hay công thức nghiên cứu. Không có cơ sở để khẳng định "đã hết mọi lỗi" theo nghĩa tuyệt đối; nếu gặp lỗi riêng trên Windows, nên gửi thông báo/screenshot và log để tái hiện và sửa tiếp.

**Khởi chạy:** Giải nén → `START_FOR_ALL.bat`.  
**Tự kiểm tra:** `py CORE\bootstrap.py --check`.  
**Báo cáo và kết quả:** thư mục `OUTPUT/02_BAO_CAO_VA_BIEU_DO`.
