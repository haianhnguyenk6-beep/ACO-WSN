# Kiểm tra sửa lỗi biểu đồ benchmark

## Lỗi gốc

Ở bản trước, hai ảnh PNG `v113_validation_comparison.png` và `v113_holdout_comparison.png` được viết cố định trong HTML. Hàm nút Run chỉ thay bảng `#trial` sau khi nhận `simulate_once()`, không vẽ bất kỳ đồ thị nào theo trace kết quả. Các biểu đồ không hỏng, nhưng không có kết nối với lượt chạy mới.

## Thay đổi

- `templates/v113.html`: phân biệt trực quan biểu đồ benchmark đã khóa và biểu đồ theo lần chạy mới.
- `assets/benchmark_ui.js`: không cần CDN; vẽ SVG biểu đồ cột từ `validation.json` / `holdout.json`, biểu đồ đường từng vòng từ `runs.v69/v105/v113.trace`, dấu sự kiện lỗi relay, chọn metric/vòng, replay và CSV.
- `app.py`: thêm endpoint cố định `/assets/benchmark_ui.js`; vẫn kiểm tra seal nguyên trạng ở `/api/v113/results` và `/api/v113/simulate`.

## Cách kiểm chứng

1. Khởi động bằng `MO_DEMO_WINDOWS.bat`.
2. Ở **Biểu đồ benchmark – dữ liệu đã khóa**, chọn Holdout → Tổng năng lượng sau lỗi: V69 khoảng 37.620 mJ, V105 37.718 mJ, V113 37.505 mJ. Các số là trung bình trên 24 topology có lỗi.
3. Chọn side 4×4, seed 44053, stationary, single_relay → Chạy đối chứng 3 chính sách. Khi hoàn tất, cuộn xuống biểu đồ 44 vòng.
4. Thử đổi từ gói nhận sang năng lượng/coverage, kéo thanh chọn vòng, phát lại rồi xuất CSV. Biểu đồ và bảng chi tiết cùng một nguồn `trace`.

## Giới hạn

- `validation.json` và `holdout.json` là benchmark **đã khóa**, không thay đổi khi chạy thử. Không được thay thế kết quả đã niêm phong bằng lượt thử tùy chọn.
- Lượt chạy thử là dữ liệu **mô phỏng**, không phải phần cứng WSN.
- Các đường chỉ xuất hiện **sau khi** thuật toán tính xong. Nút Phát lại là mô phỏng hiển thị dữ liệu đã tính, không phải tiến độ thực thi thuật toán.
- Các giá trị gần bằng nhau có thể làm 3 đường chồng nhau; bảng theo vòng và CSV giúp phân biệt.
