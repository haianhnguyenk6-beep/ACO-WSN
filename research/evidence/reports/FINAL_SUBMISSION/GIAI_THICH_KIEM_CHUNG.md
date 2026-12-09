# Vì sao thuật toán chưa đạt kiểm chứng và cần sửa thế nào?

## Phạm vi dữ liệu

Phân tích dựa vào `selection.json`, `validation.json` và `protocol.json` **đã khóa** của hai ứng viên trong thử nghiệm synthetic WSN, gồm 24 topology validation/lần thử, 15 điều kiện đánh giá. Reactive ACO là mốc đối chứng trên từng tập seed độc lập. Bộ Intel Lab dùng 16 seed calibration, 32 seed validation và 48 seed holdout trên **cùng một deployment PDR**, chưa có giao thức 15 ngưỡng tương đương để tuyên bố "đạt" hay "không đạt".

## Kết quả đã xác nhận từ dữ liệu

| Giai đoạn và chính sách | Đạt | Điều kiện không đạt | Bằng chứng |
|---|---:|---|---|
| Causal Reserve Joint ACO | 13/15 | Đổi tuyến thực; gói nhận trung bình | 0 lần đổi tuyến so với tối thiểu 3; gói nhận sau lỗi 135,1667 so với 135,2222 gói của đối chứng |
| Causal Efficiency ACO | 15/15 | Không có | 6 lần đổi tuyến thực trên 24 topology; toàn bộ 15 checks đều `true` |

Các con số trên là trung bình theo topology có lỗi trên **từng tập seed độc lập**. Không nên so trực tiếp số tuyệt đối giữa các lần thử khác seed như bằng chứng nhân quả. Causal Efficiency ACO đạt theo bộ kiểm chứng synthetic đã khóa; không có nghĩa vượt đối chứng trên mọi chỉ số holdout hoặc chứng minh tuổi thọ pin phần cứng.

## Hướng sửa từng điều kiện

### 1. Không có thay đổi tuyến thực (`real_joint_route_updates`)
- **Dữ liệu:** Causal Reserve Joint ACO có 0 lần đổi tuyến thực, yêu cầu ít nhất 3 lần thực sự thay đổi parent-route được nhận.
- **Giả thuyết kỹ thuật:** điều kiện năng lượng/stress/coverage và dự trữ relay trong mô-đun dự trữ và kiểm soát stress chặn các ứng viên.
- **Hướng sửa:** ghi log lý do từ chối; sinh thêm ứng viên parent thông qua pheromone; kiểm tra cây về Sink và tính nhân quả; cho phép tìm kiếm nối lại mạng khi cấu trúc thay đổi, nhưng **không nới ngưỡng validation sau khi đã xem kết quả**.
- **Kiểm tra sau sửa:** chạy trên seed validation mới, báo cáo số ứng viên/tuyến được chấp nhận và kiểm lại coverage/QoS/năng lượng.

### 2. Gói nhận trung bình thấp (`mean_delivered`)
- **Dữ liệu:** 135,1667 so với 135,2222 gói/mạng trong subset có lỗi của Causal Reserve Joint ACO (chênh -0,0556, yêu cầu ≥0).
- **Giả thuyết kỹ thuật:** standby/giữ nhu cầu gói hoặc QoS phục hồi muộn có thể làm giảm delivered; bảng tổng hợp không chứng minh nguyên nhân duy nhất.
- **Hướng sửa:** cơ chế đánh thức theo phản hồi QoS, bảo vệ sensor có tuyến về Sink, đo delivery trên **nhu cầu tiềm ẩn** chứ không chỉ gói được chào; đối chiếu cùng seed/tải/lỗi.
- **Kiểm tra sau sửa:** trung bình gói nhận không thấp hơn baseline, xét đồng thời connected coverage và suppression.

## Phạm vi đối chứng trên dữ liệu Intel Lab

Demo Intel Lab so sánh **Reactive ACO, Causal Reserve Joint ACO và Causal Efficiency ACO** trên cùng dữ liệu liên kết và cùng seed. Các chỉ số thấp hơn baseline thể hiện đánh đổi, không tự động là vi phạm một ngưỡng được khóa. Muốn đánh giá chính thức cần định trước ngưỡng coverage, packet delivery, ngân sách năng lượng, số seed, khoảng tin cậy và đối chứng ghép cặp. Không dùng holdout để chỉnh ngưỡng.

## Bằng chứng và tệp đối chiếu

- Hồ sơ niêm phong synthetic trong thư mục OUTPUT/01_BENCHMARK_CU (mã nội bộ giữ nguyên để tái lập).

- `OUTPUT/02_BAO_CAO_VA_BIEU_DO/NCKH_REPORT/RAW_3_ACO.csv` (số liệu đối chứng của ba biến thể ACO trên Intel Lab)

**Giới hạn:** đây là giải thích từ dữ liệu và mã nguồn, chưa phải kết quả xác minh nguyên nhân bằng thí nghiệm loại bỏ thành phần (ablation). Cần thực hiện ablation và kiểm chứng trên seed độc lập trước khi kết luận sửa đổi nào gây ra cải thiện.
