# Hướng dẫn sử dụng giao diện bài tập lớn (bản tối ưu UI/UX)

## Khởi động

**Windows:** Giải nén ZIP vào thư mục riêng, nháy đúp `START_FOR_ALL.bat` ở thư mục gốc (launcher trong CORE/ENGINE chỉ để lưu lịch sử). **PyCharm:** mở thư mục dự án và chạy `launch.py`.

Dashboard tự mở trên `127.0.0.1` với cổng động. Không cần Flask hay Internet để đọc dữ liệu Intel Lab offline, biểu đồ và báo cáo đã khóa. Để chạy mô phỏng lưới mới cần NumPy (có file cài tự động đi kèm).

## Quy trình trình diễn gợi ý

1. **Tổng quan:** đọc thẻ kiểm chứng và ghi chú giới hạn nghiên cứu.
2. **Kiểm chứng/Benchmark:** so sánh ba thuật toán ACO từ bộ validation/holdout đã niêm phong. Có thể đổi chỉ số và tập dữ liệu.
3. **Coverage theo seed:** lọc quy mô 4×4–6×6; biểu đồ này chỉ dùng dữ liệu đã khóa.
4. **Mô phỏng ACO:** chọn nhanh mạng 7×7 (48 sensor và Sink), bấm chạy; xem bản đồ từng thuật toán, chuyển vòng và xuất CSV. Không sửa dữ liệu validation cũ.
5. **Intel Berkeley Lab:** chọn 48 hoặc 54 sensor, seed, PDR và bán kính; chạy thuật toán trên PDR đo thực đã tích hợp. Chỉ số coverage, delivery, energy là mô hình.
6. **Báo cáo:** mở báo cáo cuối, đối chứng Intel Lab, báo cáo tuổi thọ và PDF bằng các thẻ nội bộ; không cần tìm qua thư mục.

## Tính năng giao diện

- Menu bên trái tự làm nổi bật khu vực đang xem; trên màn hình nhỏ có menu mở/đóng.
- Nút **Chế độ trình chiếu** ẩn sidebar để tập trung vào biểu đồ, nhấn `Esc` hoặc nút góc phải để thoát.
- Nút **Lên đầu** xuất hiện khi cuộn dài, hỗ trợ dùng bàn phím.
- Bảng dài và biểu đồ rộng có vùng cuộn riêng; hỗ trợ `prefers-reduced-motion`, focus hiển thị rõ và liên kết bỏ qua menu.
- Báo cáo và biểu đồ PDF/PNG được phục vụ từ máy chủ cục bộ bằng danh sách thư mục được phép, không mở trực tiếp mã nguồn hoặc dữ liệu checkpoint từ URL tự do.

## Bảo toàn nghiên cứu

Chỉ giao diện `templates/v113.html`, `assets/ux*`, bộ hiển thị báo cáo, lối khởi chạy và đường dẫn phục vụ file mới được sửa. **Không chỉnh sửa thuật toán, seed, protocol đã khóa, policy, CSV hay kết quả validation/holdout.** Bản đổi mới không phải một vòng benchmark khoa học mới.

Dữ liệu thực: tọa độ sensor và PDR của Intel Lab. Dữ liệu mô hình: coverage, QoS, gói nhận, năng lượng và tuổi thọ.

## Khắc phục sự cố

- Màn hình không cập nhật: giải nén bản mới vào thư mục riêng, bấm `Ctrl+F5`.
- Thiếu NumPy: chạy `CAI_NUMPY_WINDOWS_1_CLICK.bat`.
- Trình duyệt không tự mở: sao chép địa chỉ `http://127.0.0.1:<port>` trong Terminal.
- Dữ liệu kiểm chứng lỗi: không sửa thư mục outputs hoặc file policy đã niêm phong; giải nén lại bản ZIP sạch.

Trong môi trường đóng gói, kiểm thử Chromium tương tác bị chặn truy cập localhost theo chính sách trình duyệt, nên chỉ xác nhận kiểm thử Python/API, cú pháp JS, kiểm tra cấu trúc HTML và dữ liệu.

## Bố cục điều hướng 3 trang

- `/`: Tổng quan, kiểm chứng, benchmark, coverage theo seed và mô phỏng 4×4–7×7.
- `/intel-lab`: trang Thực nghiệm Intel Berkeley Lab, hiển thị 54 mote, PDR, điều chỉnh seed và CSV.
- `/bao-cao`: trang Báo cáo, bấm từng thẻ để mở chức năng PDF, Word, biểu đồ và dữ liệu CSV.
- Chỉ có **một** file khởi động `START_FOR_ALL.bat` ngoài cùng. Dữ liệu và kết quả ở `OUTPUT/`; lõi ở `CORE/`.

Điều hướng không sửa thuật toán hoặc kết quả khoa học đã khóa.
