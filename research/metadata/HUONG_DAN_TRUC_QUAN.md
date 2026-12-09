# Mở và trình diễn bộ demo trực quan

1. Giải nén file ZIP mới vào một thư mục riêng.
2. Nếu máy chưa cài NumPy, chạy `CAI_NUMPY_WINDOWS_1_CLICK.bat` (cần Internet lần đầu).
3. Chạy `MO_DEMO_WINDOWS.bat` hoặc `python launch.py`.
4. Trong **Biểu đồ benchmark**, chọn Validation hoặc Holdout, sau đó chọn chỉ số (gói nhận, năng lượng, coverage, service).
5. Trong **Chạy thử topology**, chọn lưới 4×4/5×5/6×6/7×7, seed, traffic và lỗi relay, rồi bấm **Chạy đối chứng 3 thuật toán**.
6. Xem ba bản đồ mạng vật lý và biểu đồ riêng của Reactive ACO, Causal Reserve Joint ACO, Causal Efficiency ACO.
7. Kéo **Vòng xem lại** hoặc bấm **Phát lại** để xem dữ liệu theo vòng. Có thể tải CSV của lần chạy.

**Giới hạn khoa học:** Liên kết trên bản đồ là khả năng truyền radio, không phải tuyến cha được chọn. Các đường năng lượng và delivery phản ánh số liệu thực tế trong trace, nhưng bản đồ không tô giả trạng thái pin của từng nút. 15/15 validation vẫn được giữ nguyên từ dữ liệu đã khóa.

## Mới: biểu đồ bao phủ theo seed

- Xem kết quả lưu sẵn: mục **Độ bao phủ theo từng seed · benchmark đã khóa**, chọn Validation/Holdout, Sensing/Connected và lọc kích thước.
- Chạy kết quả 7×7 mới: chọn **7×7 (48 sensor + Sink)**, đặt Seed (ví dụ `44053`), bấm **Chạy 3 seed liên tiếp**. Mỗi seed đều chạy đủ ba thuật toán và 44 vòng.
- Đồ thị **coverage theo seed · chạy thử mới** xuất hiện sau seed đầu tiên. Nhấn **Tải CSV coverage theo seed** để dùng trong báo cáo.
- Đây là thử nghiệm thăm dò; validation 15/15 và holdout đã khóa vẫn áp dụng cho lưới 4×4–6×6 như trước.
