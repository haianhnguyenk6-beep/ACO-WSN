# V113 — TỪ VẤN ĐỀ THUẬT TOÁN ĐẾN MÃ NGUỒN

## Nhược điểm V110

V69 chọn `shortest_tree()` theo chi phí `edge_tx(d)+RX`; vì vậy các tuyến khác khó giảm tổng TX năng lượng kỳ vọng khi lưu lượng gói không đổi. Bộ shield V110 `v108_stress_guard.check_candidate()` buộc tổng năng lượng trung bình giảm trong cả bốn kịch bản stress, khiến không có local ACO route nào được chấp nhận trên validation V110 (13/15).

## V111–V112: kiểm tra trade-off

- `v111_policy.SafeSpareACO`: thêm lựa chọn thay đổi một parent cạnh hợp lệ, kiểm tra bottleneck relay reserve và giới hạn tăng tổng năng lượng.
- `v112_policy.ConservativeACO`: hạn chế tối đa một thay đổi parent/topology, các mức cost gần hòa. Vòng phát triển: V111 chỉ đạt 10/15, V112 11/15; các reroute liên tục có thể làm delivery và energy thay đổi theo hướng bất lợi.

## V113: chính sách đã khóa

- `v113_policy.CausalEfficiencyACO.guard_duty`: các sensor còn đường về Sink luôn tiếp tục thức để không bị giữ gói phát. Khi một node còn pin nhưng mất kết nối vật lý về Sink, một node được chuyển `sensing/source-off` tối đa mỗi ba vòng để tiết kiệm chi phí sensing. Node đang sensing-off vẫn dùng được như relay trong mô hình; trong thực tế phần tiêu thụ idle-radio chưa được mô phỏng chi tiết.
- `v113_policy.CausalEfficiencyACO.choose_guarded`: chỉ xem xét một lần đổi parent-route gần đồng chi phí trên topology 4×4 sau warmup 8 vòng. Tuyến mới vẫn phải thật (khác parent), sink-rooted, không làm hỏng khả năng phát gói hiện tại, có cải thiện dự báo áp lực relay và không giảm dự báo connected coverage ngắn hạn.
- `v113_simulator.py`: kế thừa engine v110, giữ lịch lỗi và traffic **chỉ trong simulator**, prefix quyết định chính sách, hạch toán gói bị giữ, pin/sensing, và connected coverage.
- `v113_study.py`: giữ nguyên hàm `v110_benchmark.select()` với 15 gate, khóa tham số/mã nguồn/checkpoint và seed trước khi chạy calibration → validation → holdout. Các tên metric `v110_*` ở file raw chỉ là nhãn tương thích cũ dùng cho V113.

## Giới hạn khoa học

V113 thành công theo gate validation đã định, nhưng chiến lược mới tập trung vào **tránh sensing vô ích của nguồn không kết nối** thay vì chứng minh ưu thế ACO-routing rộng rãi. Connected coverage được bảo vệ trong gate nhưng **sensing coverage tổng thể có thể giảm**. Khi nghiên cứu tiếp, cần thêm ngưỡng sensing coverage và lifetime theo thời gian, năng lượng radio idle và phần cứng/NS-3/Cooja.
