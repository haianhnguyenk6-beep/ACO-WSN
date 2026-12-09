> BẢN ĐANG DÙNG: chạy `START_FOR_ALL.bat` từ thư mục gốc; lệnh cũ trong mã lưu để tái lập lịch sử.

# ACO–WSN UNIFIED V1–V113 — một bản chạy duy nhất

## MỞ NGAY TRÊN WINDOWS (KHÔNG CẦN CÀI FLASK)

1. Giải nén **toàn bộ ZIP** vào một thư mục, ví dụ `D:\ACO_WSN_UNIFIED`.
2. Máy cần **Python 3.11–3.14**. Nháy đúp **`START_FOR_ALL.bat` ở thư mục gốc**.
3. Dashboard tự mở trong trình duyệt. Nếu chưa mở, sao chép đường dẫn `http://127.0.0.1:...` trong cửa sổ Terminal (cổng được chọn tự động).
4. Giữ Terminal mở khi xem. Đóng để dừng chương trình.

**Không cần Internet / thư viện ngoài để xem validation, holdout, đồ thị và tải CSV.** Chức năng **Chạy thử một topology mới** cần **NumPy**. Nếu chưa có NumPy, bấm `CAI_MO_PHONG_WINDOWS.bat` khi máy có Internet (hoặc `python -m pip install -r requirements.txt`), sau đó mở demo lại.

## CHẠY TRONG PYCHARM

Mở **cả thư mục** `ACO_WSN_UNIFIED_V1-V113` trong PyCharm, chọn Python Interpreter và Run `launch.py`. Hoặc Terminal:

```bash
python launch.py
```

Linux/macOS: `bash MO_DEMO_LINUX_MAC.sh`.

## CHỨC NĂNG TÍCH HỢP

- Dashboard chung V113, không còn hàng chục trang `app_v*.py` và file `START_V*.bat`.
- So sánh chung V69 (baseline) – V105 – V113 theo cùng seed/lịch tải/lỗi relay.
- Mô phỏng diện tích phủ, kết nối về Sink, parent routing, QoS/gói nhận, tiêu thụ năng lượng, cảm biến standby.
- Chọn seed, số nút theo lưới 4×4, 5×5, 6×6, chế độ tải, traffic và lỗi relay để chạy mới (khi cài NumPy).
- Dữ liệu validation, holdout, ảnh biểu đồ, CSV và niêm phong SHA-256 được giữ trong các thư mục `outputs_v*/`.

## SỐ LIỆU V113

Validation **15/15 tiêu chí trên 24 topology**; holdout 36 topology độc lập. Số liệu là **mô phỏng**, không phải triển khai phần cứng. V113 giảm trung bình năng lượng ở holdout nhưng **không vượt V69 trên mọi chỉ số**; sensing coverage giảm nhẹ do standby.

Kiểm tra nhẹ trước khi mở demo: `launch.py` xác thực SHA-256 của file validation và code/nguồn chính, không cần NumPy. Kiểm chứng toàn chuỗi seal khi có NumPy: `python -m v113_study verify`.

## PHẠM VI GỘP

Đây là **một sản phẩm cuối dựa trên V113**, không phải 113 phần mềm cũ lưu song song. Nguồn V113 có các mô-đun kế thừa từ V68 trở đi; không có đủ mã từng V1–V67 để phục dựng độc lập. Các mô-đun cũ mà V113 vẫn phụ thuộc được giữ nguyên để không phá kết quả nghiên cứu; các chương trình demo và tài liệu dư được loại. Kết quả và khoa học V113 không bị thay đổi.

## KHI KHÔNG CHẠY ĐƯỢC

- Windows báo không có Python: cài Python 3.11–3.14 và chọn Add Python to PATH.
- ZIP chưa giải nén: chọn Extract All; không chạy `.bat` trực tiếp trong trình xem ZIP.
- Không mở được web: xem đúng URL và port hiển thị tại Terminal.
- Báo lỗi seal: giải nén lại ZIP sạch, không chỉnh sửa file `outputs_v*/` hoặc các mô-đun `v*_*.py` đã hash.
- Bấm chạy thử mà báo thiếu NumPy: mở `CAI_MO_PHONG_WINDOWS.bat`, cần Internet lần đầu.

Tài liệu: `RESULTS_V113.md`, `PAPER_TO_CODE_V113.md`, `INTEGRITY_NOTES_V113.md`.
