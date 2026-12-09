# Phụ lục báo cáo: ACO + Greedy + Hill Climbing

## Phạm vi
Tích hợp tùy chọn trong thực nghiệm Intel Lab (48 hoặc 54 mote). Reactive ACO giữ nguyên; hai chính sách Causal Reserve Joint ACO và Causal Efficiency ACO có bước tối ưu cục bộ sau Greedy. Cây định tuyến do ACO xây dựng không bị thay đổi. Mô phỏng synthetic 7×7, các kết quả kiểm chứng 15/15 đã khóa, 1.728 bản ghi benchmark cũ và nghiên cứu tuổi thọ giữ nguyên; chúng không phải bằng chứng cho Hill Climbing.

## Phương pháp
Với tập nguồn S₀ do Greedy tạo ra, xét lân cận bằng cách xóa một nguồn hoặc thay một nguồn bằng một mote có đường về sink. Không xét thêm đơn lẻ vì với cây cố định và chi phí dương, thao tác này không giảm tổng năng lượng kỳ vọng. Mỗi bước lấy ứng viên giảm năng lượng nhiều nhất; dừng khi không còn cải thiện hoặc sau 20 bước. Thứ tự xét ID cố định giúp tái lập kết quả.

Gọi pₕ là PDR của chặng h, q₀=1 và qₕ=qₕ₋₁pₕ. Số gói nhận kỳ vọng của nguồn là tích PDR các chặng; tổng kỳ vọng D(S) là tổng các tích này. Năng lượng kỳ vọng mỗi vòng: E(S)=0,018|S|+0,006|awake(S)|+Σ nguồn Σ chặng (0,11qₕ₋₁+0,045qₕ), tính bằng mJ. Đây là kỳ vọng của mô hình Monte Carlo, không phải điện năng đo thực.

Điều kiện chấp nhận: số ô phủ kết nối ít nhất bằng ban đầu và ngưỡng phủ khả đạt của chính sách (96% hoặc 87%); D(S) ≥ 0,95D(S₀); E(S) giảm nghiêm ngặt. Ngưỡng 95% là quyết định thiết kế cho thử nghiệm mới, không phải ngưỡng trong bài báo tham khảo và không phải bảo đảm giao gói thực tế. Hàm tối ưu tổng mJ có thể ưu tiên liên kết kém tin cậy hơn trong giới hạn 5%; cần xem số gói nhận và mJ/gói cùng nhau.

## Thiết kế thực nghiệm
16 cặp cấu hình–seed: 48/54 mote × PDR 0,12/0,25 × seed 44053–44056; bán kính 4 m, 24 vòng; cùng tọa độ, dữ liệu điện áp và PDR; mỗi cặp chạy HC OFF và ON cho ba ACO. Tổng cộng 96 kết quả thuật toán (48 dòng ghép cặp). Đây là thí nghiệm khám phá, không phải holdout độc lập mới.

| Mote | PDR | Chính sách | mJ kỳ vọng/vòng trước → sau | Gói nhận mô phỏng trước → sau | mJ mô phỏng trước → sau |
|---:|---:|---|---:|---:|---:|
| 48 | 0.12 | Causal Reserve Joint ACO | 5.909 → 5.662 | 472.25 → 471.00 | 142.29 → 136.79 |
| 48 | 0.12 | Causal Efficiency ACO | 4.416 → 4.279 | 366.00 → 358.25 | 106.16 → 102.95 |
| 48 | 0.25 | Causal Reserve Joint ACO | 5.909 → 5.662 | 472.25 → 471.00 | 142.29 → 136.79 |
| 48 | 0.25 | Causal Efficiency ACO | 4.418 → 4.278 | 364.75 → 358.25 | 106.18 → 102.95 |
| 54 | 0.12 | Causal Reserve Joint ACO | 6.694 → 6.317 | 515.25 → 520.00 | 161.49 → 152.78 |
| 54 | 0.12 | Causal Efficiency ACO | 4.867 → 4.742 | 405.25 → 395.50 | 117.57 → 114.27 |
| 54 | 0.25 | Causal Reserve Joint ACO | 6.660 → 6.280 | 515.50 → 512.75 | 160.73 → 151.56 |
| 54 | 0.25 | Causal Efficiency ACO | 4.869 → 4.742 | 405.50 → 394.25 | 117.58 → 114.21 |

32/32 trường hợp của hai chính sách tìm được bước cải thiện; toàn bộ giữ số ô phủ và ngưỡng giao gói kỳ vọng. Reactive ACO có trace giống nhau ở 16/16 cặp. Năng lượng kỳ vọng giảm trung bình theo từng ô cấu hình khoảng 2,58–5,71%. Số nguồn không luôn giảm; số gói nhận mô phỏng có thể giảm, do vậy không kết luận ưu thế toàn diện hoặc tuổi thọ tăng.

## Nguồn nghiên cứu và liên hệ
Kurian, A. M., Onuorah, M. J., & Ammari, H. M. (2024). Optimizing Coverage in Wireless Sensor Networks: A Binary Ant Colony Algorithm with Hill Climbing. Applied Sciences. https://doi.org/10.3390/app14030960. Nguồn về ý tưởng tối ưu cục bộ tập cảm biến; phương pháp demo là ACO định tuyến + Greedy + local search trên cây cố định, không tái lập Binary ACO trong bài báo.

## Tái lập và trình chiếu
Chạy START_FOR_ALL.bat, vào Thực nghiệm Intel Lab; bật/tắt Hill Climbing, dùng cùng seed và cấu hình, xem bảng trước/sau (kỳ vọng) và xuất CSV. Tệp HC_PAIRED.csv lưu cả chỉ tiêu mô phỏng và kỳ vọng; HC_SUMMARY.json lưu trung bình. Muốn tái chạy toàn bộ phép so sánh khám phá: chạy hc_benchmark.py trong CORE/ENGINE. Slide 20–21 và 40–41 mô tả phần mở rộng.


## Cập nhật nghiên cứu mở rộng

Báo cáo Word chính đã tích hợp mục 4.9–4.11. Synthetic HC ON tối ưu parent, không thay đổi lịch sensing; tuổi thọ Intel HC ON được chạy lại độc lập với HC OFF. Xem HC_SYNTHETIC_PAIRED.csv, HC_LIFETIME_PAIRED.csv, HC_EXTENSION_SUMMARY.json. Kết quả gốc 15/15 và benchmark HC OFF không bị thay đổi.
