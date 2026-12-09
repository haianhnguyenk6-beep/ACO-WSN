# Phụ lục: Thực nghiệm đối chứng 3 ACO × 4 chế độ

Nhánh Intel Lab: ACO tìm cây định tuyến bằng đúng cơ chế trước đây. Với từng họ và seed, cây giống nhau giữa bốn chế độ. Greedy OFF dùng tất cả nguồn có tuyến về Sink; Greedy ON chọn tập nguồn theo độ phủ khả đạt (Reactive/Reserve 96%, Efficiency 87%). Với Reactive dùng hàm giá như Reserve. HC OFF không tối ưu cục bộ; HC ON thử bỏ/hoán đổi nguồn, giữ độ phủ ban đầu và mục tiêu, giữ ≥95% giao gói kỳ vọng ban đầu, chỉ nhận bước giảm năng lượng kỳ vọng, tối đa 20 bước. HC áp dụng cho cả ba ACO. Khi bật cả hai, HC chạy sau Greedy. Những tham số này là thiết kế thực nghiệm, chưa chứng minh tối ưu.

Chế độ chính sách gốc vẫn có thể chạy riêng; Reserve Joint và Efficiency trước đây đã có Greedy nội tại. Do đó không đổi nhãn dữ liệu cũ thành ACO thuần. Reactive ACO thuần làm đối chứng cho ba biến thể Reactive; các họ còn lại đối chứng với cấu hình thuần của chính họ. Các giá trị PDR, tọa độ và điện áp là đầu vào đo thực; năng lượng, coverage và giao gói là mô phỏng. Kiểm chứng synthetic 15/15 không áp dụng cho 12 cấu hình mới. Nghiên cứu lifetime và synthetic đã khóa giữ giao thức cũ. Synthetic tương tác 4×4–7×7 có ma trận 2×2 riêng: giữ chính sách gốc, bổ sung Greedy chọn nguồn và HC đổi parent cho cả ba họ.

Dữ liệu `ACO_FACTORIAL_2X2.csv`: 48/54 mote × 4 seed (44053–44056) × 3 ACO × 4 chế độ = 96 bản ghi, 24 vòng, PDR tối thiểu 0,12, bán kính 4 m. Các seed được ghép cặp. Để tái chạy: mở Intel Lab, đặt cấu hình và bấm So sánh cả 12 cấu hình.

Báo cáo Word đã tích hợp mục 4.12–4.14; phụ lục này là bảng chi tiết bổ sung. Dữ liệu HC OFF/ON trước đây giữ nguyên.

## 48 mote — trung bình 4 seed

| Thuật toán | Chế độ | mJ | Connected coverage | Giao gói / nhu cầu | Nguồn |
|---|---|---:|---:|---:|---:|
| Reactive ACO | ACO | 204.98 | 78.05% | 58.83% | 47.00 |
| Reactive ACO | ACO + Greedy | 139.41 | 75.25% | 40.49% | 32.50 |
| Reactive ACO | ACO + Hill Climbing | 200.91 | 78.05% | 57.18% | 46.00 |
| Reactive ACO | ACO + Greedy + Hill Climbing | 134.58 | 75.32% | 40.10% | 32.25 |
| Causal Reserve Joint ACO | ACO | 205.36 | 78.05% | 58.90% | 47.00 |
| Causal Reserve Joint ACO | ACO + Greedy | 142.29 | 75.34% | 40.99% | 33.00 |
| Causal Reserve Joint ACO | ACO + Hill Climbing | 201.29 | 78.05% | 57.25% | 46.00 |
| Causal Reserve Joint ACO | ACO + Greedy + Hill Climbing | 136.79 | 75.34% | 40.89% | 32.50 |
| Causal Efficiency ACO | ACO | 205.94 | 78.05% | 58.96% | 47.00 |
| Causal Efficiency ACO | ACO + Greedy | 106.16 | 68.65% | 31.77% | 25.00 |
| Causal Efficiency ACO | ACO + Hill Climbing | 201.87 | 78.05% | 57.31% | 46.00 |
| Causal Efficiency ACO | ACO + Greedy + Hill Climbing | 102.95 | 68.65% | 31.10% | 25.00 |

## 54 mote — trung bình 4 seed

| Thuật toán | Chế độ | mJ | Connected coverage | Giao gói / nhu cầu | Nguồn |
|---|---|---:|---:|---:|---:|
| Reactive ACO | ACO | 229.55 | 85.90% | 57.43% | 53.00 |
| Reactive ACO | ACO + Greedy | 162.94 | 82.77% | 39.54% | 37.50 |
| Reactive ACO | ACO + Hill Climbing | 221.65 | 85.90% | 54.90% | 51.00 |
| Reactive ACO | ACO + Greedy + Hill Climbing | 153.17 | 82.85% | 39.20% | 36.75 |
| Causal Reserve Joint ACO | ACO | 233.45 | 85.90% | 57.73% | 53.00 |
| Causal Reserve Joint ACO | ACO + Greedy | 161.49 | 82.62% | 39.76% | 37.00 |
| Causal Reserve Joint ACO | ACO + Hill Climbing | 225.55 | 85.90% | 55.21% | 51.00 |
| Causal Reserve Joint ACO | ACO + Greedy + Hill Climbing | 152.78 | 82.68% | 40.12% | 36.75 |
| Causal Efficiency ACO | ACO | 232.39 | 85.90% | 57.58% | 53.00 |
| Causal Efficiency ACO | ACO + Greedy | 117.57 | 75.32% | 31.27% | 28.00 |
| Causal Efficiency ACO | ACO + Hill Climbing | 224.49 | 85.90% | 55.05% | 51.00 |
| Causal Efficiency ACO | ACO + Greedy + Hill Climbing | 114.27 | 75.34% | 30.52% | 28.00 |

Kết luận: Greedy giảm nguồn và năng lượng nhưng làm giảm tỷ lệ giao gói trên nhu cầu tiềm ẩn. Hill Climbing riêng duy trì coverage trong các ca này, giảm nhẹ năng lượng và có thể giảm giao gói. Không khẳng định mọi chỉ tiêu hoặc tuổi thọ đều cải thiện.
