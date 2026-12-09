ACO–WSN | MÔI TRƯỜNG ẢO TỰ ĐỘNG KHÔNG TẢI INTERNET
================================================

CÁCH MỞ
1. Giải nén tất cả file vào thư mục trên Windows 10/11 (ổ NTFS).
2. Chỉ chạy START_FOR_ALL.bat.
3. Chương trình tự tạo .venv/ tại thư mục gốc trong lần mở đầu.
4. Từ lần thứ hai, sử dụng lại .venv/ (không thiết lập lại).

YÊU CẦU CÓ SẴN TRÊN MÁY
- Python CPython 3.11, 3.12, 3.13 hoặc 3.14 (Windows 64-bit).
- Không cần Flask, Node.js, Docker, pip install từ Internet để xem dashboard.
- START_FOR_ALL chọn bản Python có NumPy >=1.26,<3 đã cài trên máy
  (nếu có), và tạo venv với system-site-packages để dùng lại.
- Nếu máy hoàn toàn chưa có NumPy, các mục Dashboard, báo cáo,
  Intel Lab offline vẫn chạy; riêng mô phỏng lưới 4x4 đến 7x7
  cần có NumPy. File ZIP này KHÔNG chứa bánh xe NumPy Windows.
  Không thể bảo đảm cả các chức năng yêu cầu NumPy chạy offline
  trên một máy chưa có thư viện này.
- Đây là virtual environment tạo MỚI trên máy của bạn, không phải
  .venv chép từ hệ điều hành khác (venv không portable qua OS/path).
- START_FOR_ALL hỏi trước khi tải NumPy nếu máy chưa có. Chọn N để giữ chế độ offline. Chọn Y để cài vào .venv (cần Internet). Không cần nhập Terminal.

KIỂM TRA PYTHON
- Mở CMD: py -0p
- Nếu NumPy đã cài trong PyCharm nhưng không có ở Python hệ thống,
  hãy cài hoặc lựa chọn đúng phiên bản Python chứa NumPy trước.
  Chương trình ưu tiên các bản Python sẵn có NumPy.

CẤU TRÚC
 START_FOR_ALL.bat        -> chỉ 1 file để nháy đúp
 .venv/                   -> tự tạo trên máy Windows sau lần mở đầu
 CORE/prepare_env.py      -> trình tạo môi trường (offline)
 CORE/ENGINE/             -> mã nguồn và trang web nguyên bản
 OUTPUT/                  -> toàn bộ dữ liệu, biểu đồ, báo cáo

Mã nguồn mô phỏng và dữ liệu kiểm chứng giữ nguyên byte.
