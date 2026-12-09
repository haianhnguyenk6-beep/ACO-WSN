ACO–WSN | BÀI TẬP LỚN · 1 NÚT KHỞI CHẠY
===============================================

1. Giải nén toàn bộ ZIP bằng Extract All (không mở trực tiếp trong file ZIP).
2. Nháy đúp START_FOR_ALL.bat.
3. Trình duyệt sẽ tự mở dashboard nội bộ (127.0.0.1, cổng tự chọn).
4. Trong dashboard chọn Benchmark, Mô phỏng 4×4 → 7×7, Intel Lab hoặc Báo cáo bài tập lớn.

CẤU TRÚC GỌN
- START_FOR_ALL.bat: file DUY NHẤT cần chạy trên Windows.
- .venv/: được tạo tự động lần đầu, không đóng gói từ máy khác.
- CORE/ENGINE: các mô-đun Python, dữ liệu Intel Lab, giao diện, kiểm thử và giao thức khóa.
- CORE/ENGINE còn lưu launcher và công cụ cũ để giữ checksum gốc; không dùng chúng để mở demo thường ngày.
- OUTPUT/: thư mục DUY NHẤT chứa kết quả có sẵn và kết quả nghiên cứu.
  01_BENCHMARK_CU: toàn bộ outputs_vNN của các thí nghiệm cũ.
  02_BAO_CAO_VA_BIEU_DO: tài liệu bài tập lớn, biểu đồ, CSV, PDF, slide, báo cáo tuổi thọ.

MÔI TRƯỜNG
- Python 3.11–3.14, Windows 10/11, trình duyệt Chrome/Edge/Firefox.
- Intel Lab offline, xem benchmark đã khóa và tài liệu: chỉ dùng Python chuẩn.
- Mô phỏng lưới 4×4 → 7×7 cần NumPy. Nếu máy đã cài sẵn, dùng lại
  không tải. Nếu chưa cài ở bất kỳ Python nào, không thể dùng NumPy
  offline khi chưa có wheel phù hợp; có thể cài một lần tùy chọn.
- START_FOR_ALL tự tạo .venv ngay trong dự án (KHÔNG tải Internet).
- Nếu máy đã cài NumPy >=1.26,<3 ở Python chính, .venv dùng lại thư viện đó
  thông qua system-site-packages, không cài lại NumPy.
- Nếu máy chưa có NumPy, START_FOR_ALL hỏi có cài qua Internet hay không; chọn N để giữ offline. Phần dashboard,
  Intel Lab, báo cáo hoạt động offline, còn mô phỏng 4x4-7x7 cần NumPy.
- Không thể đóng gói .venv tạo từ Linux để chạy nguyên trạng trên Windows.
  .venv sẽ được tạo một lần trên chính máy Windows của bạn.
- Lần chạy sau sẽ dùng lại .venv, không cần thiết lập từ đầu.

LƯU Ý KỸ THUẬT
- Lần chạy đầu, chương trình tự tạo các directory junction (Windows, NTFS)
  từ CORE/ENGINE sang OUTPUT/. Đây chỉ là đường dẫn; dữ liệu chỉ lưu một bản.
- Không xóa các đường dẫn được tạo trong CORE/ENGINE hay đổi tên OUTPUT/.
- Để kiểm tra toàn bộ mà không mở browser:
  py CORE\\bootstrap.py --check
- Lệnh 'full' lưu kết quả chạy mới ở OUTPUT/03_KET_QUA_CHAY_LAI (không ghi đè báo cáo khóa):
  py CORE\\bootstrap.py --full-study
- Bộ mã chính, các checksum gốc, seed và checkpoint đều giữ nguyên byte.
- Chưa kiểm thử tạo junction trên Windows thực tế; đã kiểm thử đường dẫn tương
  đương và chức năng trên Linux.

THAY DOI DIEU HUONG:
  Trang chu       : http://127.0.0.1:<port>/
  Thuc nghiem     : http://127.0.0.1:<port>/intel-lab
  Bao cao         : http://127.0.0.1:<port>/bao-cao
Bam vao 4 the trong trang Bao cao de mo cac chuc nang va tai lieu.

GIAO DIEN MOI - MODERN WHITE DASHBOARD (19/11/2026)
- Nen trang hien dai, sidebar co dinh, KPI card, bieu do va form dong bo.
- Bay trang: Tong quan (/), Thuc nghiem Intel Lab (/intel-lab), Bao cao (/bao-cao),
  Mo hinh toan (/mo-hinh), ACO tung buoc (/aco-tung-buoc),
  Phan tich 3 thuat toan ACO (/phan-tich), Phan tich kiem chung (/kiem-chung-thuat-toan).
- Bao cao: bam vao tung the de mo PDF, Word, PowerPoint, CSV, bieu do.
- Van chi can START_FOR_ALL.bat. Khong can npm, Node.js hay Internet de xem du lieu offline.
- Du lieu benchmark va ket qua khoa khong thay doi; chi cap nhat giao dien va ma phuc vu CSS.


TICH HOP DIEN AP INTEL LAB (28/11/2026)
- data.txt.gz DO THUC (34,42 MB) DA NAM SAN TRONG ZIP; mo Intel Lab la xem duoc
  36 ngay do, khong can Internet hoac tai them.
- Neu nguoi dung tu xoa file, ung dung co the thu tai lai tu MIT/ban sao
  sau khi ban chu dong mo trang Intel Lab (yeu cau POST noi bo).
- Neu tai that bai, ban co the nhap tep do goc truc tiep tai trang Intel Lab.
- Nguon, checksum va thong tin log luu tai data/intel_lab/VOLTAGE_SOURCE.json.
- Khong phat sinh so do dien ap gia de lap khoang trong.
- Cong suat/nang luong (mJ) trong demo van la ket qua mo hinh.

FILE DIEN AP INTEL LAB DA TICH HOP
- data.txt.gz (34,42 MB) duoc dong goi trong CORE/ENGINE/data/intel_lab/.
- Vao trang Thuc nghiem Intel Lab, bieu do dien ap do thuc hien ngay (offline, khong can chay ACO).
- Du lieu do theo 36 ngay, so mote quan sat thay doi; KHONG phai nang luong mJ hay tuoi tho pin do thuc.

BAO MAT MAY CHU NOI BO (30/11/2026)
- API tu tai dien ap chi duoc khoi phat bang POST, khong phai GET.
- May chu chi bind 127.0.0.1 va tu choi Host/Origin khong cung nguon.
- He thong 3.14 duoc phep chon, nhung ban nay chi duoc chay thu tren Python 3.13.


TRINH CHIEU - DIEU HUONG GIUA CAC TRANG
1. Bam P de bat trinh chieu. Thanh duoi cung co nut Truoc/Tiep va danh sach 11 muc.
2. Chon Tong quan, Kiem chung, Benchmark, Coverage theo seed, Mo phong, Intel Lab, Mo hinh toan, ACO tung buoc, Phan tich 3 ACO, Phan tich kiem chung, Bao cao.
3. Nhan mui ten Trai/Phai (hoac Page Up/Page Down) de chuyen muc/trang. Che do trinh chieu duoc giu khi chuyen trang.
4. Nhan Esc de thoat trinh chieu; F11 de toan man hinh trinh duyet.
5. Bieu do coverage hien nhan seed rut gon theo nhom luoi; re chuot len diem de xem day du seed/coverage.
