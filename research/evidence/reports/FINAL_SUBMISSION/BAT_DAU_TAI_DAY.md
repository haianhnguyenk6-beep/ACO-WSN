# Bắt đầu tại đây — Demo bài tập lớn ACO–WSN

## Mở demo đúng cách

1. Giải nén ZIP đầy đủ trên Windows (không chạy file nằm trong ZIP).
2. Từ thư mục gốc `ACO_WSN_BAI_TAP_LON_ONE_START`, nháy đúp **`START_FOR_ALL.bat`**. Không cần mở riêng các launcher cũ nằm trong `CORE/ENGINE/`.
3. Lần đầu hệ thống tạo `.venv` tại máy bạn, nối dữ liệu lịch sử trong `OUTPUT`, kiểm tra niêm phong và mở dashboard trên trình duyệt.
4. Trình chiếu dùng phím `P`/`Esc`, Page Up/Page Down và `F11` khi cần.
5. Trong sidebar chọn Tổng quan, Intel Lab (có `data.txt.gz` điện áp thật), Mô hình toán, ACO từng bước, Phân tích 5 thuật toán và Báo cáo.

## Tài liệu và dữ liệu

- Kết quả, báo cáo Word/PDF/PowerPoint, CSV nằm trong `OUTPUT/02_BAO_CAO_VA_BIEU_DO/`.
- Các thư mục `NCKH_REPORT`, `LIFETIME_REPORT`, `FINAL_SUBMISSION` là tên kỹ thuật **lịch sử**, không phải yêu cầu trình bày dự án như nghiên cứu NCKH.
- Dữ liệu Intel Lab có 54 tọa độ sensor, PDR đo thực đã lượng tử hóa và `CORE/ENGINE/data/intel_lab/data.txt.gz` (điện áp đo thật theo 36 ngày).
- Điện áp thực không đồng nghĩa năng lượng mJ/tuổi thọ đo thật; các KPI coverage, delivery và năng lượng mJ vẫn theo mô hình.

## Tái lập và kiểm tra

Sau khi mở demo tạo `.venv`, có thể chạy `.venv\Scripts\python.exe CORE\bootstrap.py --check` tại thư mục gốc để kiểm thử.
Không sửa trực tiếp dữ liệu benchmark đã khóa; chạy lại bằng tùy chọn `--full-study` chỉ khi thực sự cần thiết.

**Để nộp bài tập lớn:** dùng báo cáo có tiêu đề Bài tập lớn, điền thông tin học phần, giảng viên và sinh viên. Tệp kết quả NCKH đời cũ chỉ phục vụ đối chiếu lịch sử.
