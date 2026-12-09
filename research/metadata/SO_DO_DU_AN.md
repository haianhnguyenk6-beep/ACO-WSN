# Sơ đồ sản phẩm ACO–WSN Unified V1–V113

## Từ 113 mốc phát triển đến một dashboard

| Dòng phát triển | Vai trò trong bản gộp |
|---|---|
| V1–V37 | Các mốc demo ban đầu; không đưa lại từng ứng dụng độc lập vì nguồn V113 không chứa đầy đủ mã của các bản này |
| V38–V68 | Các mốc nghiên cứu tối ưu coverage, connectivity và năng lượng; nguồn mới còn giữ lõi `v68_core.py` |
| V69 | Đối chứng định tuyến thực tế, có khả năng reroute sau lỗi quan sát được |
| V70–V105 | Các lớp nhận diện biến động, recovery, balancing, QoS, coverage, năng lượng; chỉ giữ mô-đun còn được V113 sử dụng |
| V106–V110 | Kiểm định ứng viên ACO, kiểm tra nhiều stress, standby và cơ chế phản hồi |
| V111–V113 | Cơ chế ACO thận trọng, niêm phong validation, holdout độc lập; V113 15/15 validation |

**Không thay đổi thuật toán và tệp dữ liệu khoa học được niêm phong.** Chỉ hợp nhất entrypoint, trang HTML, hướng dẫn và lược bỏ launcher, template, log trùng lặp.

## Cấu trúc trong ZIP

```text
ACO_WSN_UNIFIED_V1-V113/
├── MO_DEMO_WINDOWS.bat        # BẤM ĐỂ XEM DASHBOARD
├── CAI_MO_PHONG_WINDOWS.bat   # Cài NumPy khi cần chạy mô phỏng mới
├── MO_DEMO_LINUX_MAC.sh
├── launch.py                  # Mở dashboard trên trình duyệt
├── app.py                     # HTTP local bằng standard library, không cần Flask
├── templates/v113.html       # Giao diện chính duy nhất
├── requirements.txt          # NumPy cho mô phỏng mới
├── v68_core.py ...            # 127 mô-đun khoa học thiết yếu (giữ hash)
├── v113_study.py              # Xác minh các checkpoint và 15 gates
├── outputs_v69/...           # Baseline
├── outputs_v100...v113/      # Chỉ checkpoint dữ liệu cần thiết và output cuối
├── tests/test_unified.py     # Smoke/regression test
├── RESULTS_V113.md
├── PAPER_TO_CODE_V113.md
├── INTEGRITY_NOTES_V113.md
├── HUONG_DAN_V113.md
└── README.md
```

### Cần giữ nguyên khi nộp

Giữ toàn bộ `v*_*.py`, `outputs_v*/`, `templates/`, `app.py`, `launch.py` và các file chạy. Không xóa bớt file vì nhiều module dùng mã cũ qua kế thừa và checker đối chứng dùng SHA-256.

### Kết quả đã khóa

- Validation 24 topology, V113 đạt **15/15** tiêu chí.
- Holdout 36 topology chưa dùng chọn chính sách.
- Không khẳng định V113 luôn vượt V69 trên mọi chỉ số.
- Thực nghiệm synthetic, chưa kiểm thử trên WSN vật lý.
