# Vì sao thuật toán chưa đạt kiểm chứng và cần sửa thế nào?

## Phạm vi dữ liệu

Phân tích dựa vào `selection.json`, `validation.json` và `protocol.json` **đã khóa** của ba giai đoạn thử nghiệm synthetic WSN, gồm 24 topology validation/lần thử, 15 điều kiện đánh giá. Reactive ACO là mốc đối chứng ở cả ba giai đoạn. V110 là bản phát triển trung gian trong hồ sơ synthetic. Bộ Intel Lab dùng 16 seed calibration, 32 seed validation và 48 seed holdout trên **cùng một deployment PDR**, chưa có giao thức 15 ngưỡng tương đương để tuyên bố "đạt" hay "không đạt".

## Kết quả đã xác nhận từ dữ liệu

| Giai đoạn và chính sách | Đạt | Điều kiện không đạt | Bằng chứng |
|---|---:|---|---|
| Causal Reserve Joint ACO (mốc nội bộ V105) | 13/15 | Đổi tuyến thực; gói nhận trung bình | 0 lần đổi tuyến so với tối thiểu 3; gói nhận sau lỗi 135,1667 so với 135,2222 gói của đối chứng |
| Bản thử trung gian V110 (tên trong hồ sơ gốc là Audited Joint ACO) | 13/15 | Đổi tuyến thực; tổng năng lượng | 0 lần đổi tuyến (bộ tìm kiếm đã đánh giá 964 candidate); 33,2139 mJ so với 33,1853 mJ của đối chứng |
| Causal Efficiency ACO (mốc nội bộ V113) | 15/15 | Không có | 6 lần đổi tuyến thực trên 24 topology; toàn bộ 15 checks đều `true` |

Các con số trên là trung bình theo topology có lỗi trên **từng tập seed độc lập**. Không nên so trực tiếp số tuyệt đối giữa các lần thử khác seed như bằng chứng nhân quả. V113 đạt theo bộ kiểm chứng synthetic đã khóa; không có nghĩa vượt đối chứng trên mọi chỉ số holdout hoặc chứng minh tuổi thọ pin phần cứng.

## Hướng sửa từng điều kiện

### 1. Không có thay đổi tuyến thực (`real_joint_route_updates`)
- **Dữ liệu:** mốc V105 và V110 đều 0, yêu cầu ít nhất 3 lần thực sự thay đổi parent-route được nhận.
- **Giả thuyết kỹ thuật:** điều kiện năng lượng/stress/coverage và dự trữ relay trong `v105_joint_aco.py`, `v108_stress_guard.py` chặn các ứng viên; V110 có tìm kiếm cục bộ nhưng không nhận được tuyến qua bộ lọc.
- **Hướng sửa:** ghi log lý do từ chối; sinh thêm ứng viên parent thông qua pheromone; kiểm tra cây về Sink và tính nhân quả; cho phép tìm kiếm nối lại mạng khi cấu trúc thay đổi, nhưng **không nới ngưỡng validation sau khi đã xem kết quả**.
- **Kiểm tra sau sửa:** chạy trên seed validation mới, báo cáo số ứng viên/tuyến được chấp nhận và kiểm lại coverage/QoS/năng lượng.

### 2. Gói nhận trung bình thấp (`mean_delivered`)
- **Dữ liệu:** 135,1667 so với 135,2222 gói/mạng trong subset có lỗi của lần thử V105 (chênh -0,0556, yêu cầu ≥0).
- **Giả thuyết kỹ thuật:** standby/giữ nhu cầu gói hoặc QoS phục hồi muộn có thể làm giảm delivered; bảng tổng hợp không chứng minh nguyên nhân duy nhất.
- **Hướng sửa:** cơ chế đánh thức theo phản hồi QoS, bảo vệ sensor có tuyến về Sink, đo delivery trên **nhu cầu tiềm ẩn** chứ không chỉ gói được chào; đối chiếu cùng seed/tải/lỗi.
- **Kiểm tra sau sửa:** trung bình gói nhận không thấp hơn baseline, xét đồng thời connected coverage và suppression.

### 3. Tổng năng lượng cao (`total_energy`)
- **Dữ liệu:** 33,2139 mJ so với 33,1853 mJ (tỷ lệ khoảng 1,00086) của lần thử V110; điều kiện không vượt baseline.
- **Giả thuyết kỹ thuật:** đánh thức sensor/chi phí TX-RX tăng có thể vượt lợi ích tối ưu tuyến; cần log phân rã để khẳng định.
- **Hướng sửa:** tối ưu nhiều chỉ tiêu cùng lúc, kiểm tra chi phí TX/RX/sensing và Sink; bảo vệ service và connected coverage, không chỉ giảm số sensor.
- **Kiểm tra sau sửa:** tổng mJ và mJ/gói có mẫu số nhất quán, đối chứng ghép cặp và holdout độc lập.

## Phạm vi đối chứng trên dữ liệu Intel Lab

Demo Intel Lab so sánh **Reactive ACO, Causal Reserve Joint ACO và Causal Efficiency ACO** trên cùng dữ liệu liên kết và cùng seed. Các chỉ số thấp hơn baseline thể hiện đánh đổi, không tự động là vi phạm một ngưỡng được khóa. Muốn đánh giá chính thức cần định trước ngưỡng coverage, packet delivery, ngân sách năng lượng, số seed, khoảng tin cậy và đối chứng ghép cặp. Không dùng holdout để chỉnh ngưỡng.

## Bằng chứng và tệp đối chiếu

- `OUTPUT/01_BENCHMARK_CU/outputs_v105/{selection,validation,protocol}.json`
- `OUTPUT/01_BENCHMARK_CU/outputs_v110/{selection,validation,protocol}.json`
- `OUTPUT/01_BENCHMARK_CU/outputs_v113/{selection,validation,protocol}.json`
- `CORE/ENGINE/v105_joint_aco.py` và `v110_policy.py` (lọc ứng viên)
- `CORE/ENGINE/v113_policy.py` (chính sách cải tiến)
- `OUTPUT/02_BAO_CAO_VA_BIEU_DO/NCKH_REPORT/RAW_3_ACO.csv` (số liệu đối chứng của ba biến thể ACO trên Intel Lab)

**Giới hạn:** đây là giải thích từ dữ liệu và mã nguồn, chưa phải kết quả xác minh nguyên nhân bằng thí nghiệm loại bỏ thành phần (ablation). Cần thực hiện ablation và kiểm chứng trên seed độc lập trước khi kết luận sửa đổi nào gây ra cải thiện.
