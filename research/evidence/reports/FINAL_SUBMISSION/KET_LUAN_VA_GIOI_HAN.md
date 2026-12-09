# Kết luận kiểm chứng cuối cùng — ACO–WSN

**Trạng thái:** Hoàn thành bộ hồ sơ nghiên cứu MÔ PHỎNG đủ cơ sở trình bày trước hội đồng cấp trường; chưa có thí nghiệm phần cứng, chưa thể xác nhận sẵn sàng xuất bản tạp chí quốc tế.

## Những gì đã có bằng chứng
- Một triển khai đo thực: 54 tọa độ sensor và 2.916 PDR liên kết có hướng không phải self-link của Intel Berkeley Lab (2004).
- Thực nghiệm chính: 576 cấu hình seed×scenario×mạng; 2.880 kết quả của 5 thuật toán; 16/32/48 seed calibration/validation/holdout.
- Thực nghiệm tuổi thọ **MÔ HÌNH**: 192 cấu hình; 960 kết quả; 4/12 seed development/holdout.
- 20/20 unit tests đạt, chạy lại tất cả kết quả chính khớp từng byte, kiểm tra SHA nguồn dữ liệu và protocol.
- Bổ sung 72 phép so sánh ghép cặp sau hiệu chỉnh Holm, bảng Pareto của các trung bình holdout và bootstrap CI cho tuổi thọ.
- Phát hiện sự khác biệt về *phạm vi năng lượng*: nhánh đối chứng chính tính cả Rx tại Sink, nhánh tuổi thọ loại Sink. Đã xuất bảng corrected sensitivity, KHÔNG thay đổi số liệu niêm phong gốc.

## Không được tuyên bố
- 48 seed ≠ 48 mạng thực đo; không có thử nghiệm ở 48 địa điểm khác nhau.
- Năng lượng mJ, coverage theo đĩa và tuổi thọ vòng đều là kết quả mô hình chưa đo pin/sensor thật.
- Không chứng minh tăng tuổi thọ mạng ngoài thực địa, không công nhận đã đạt chuẩn đăng Q1/Q2 hoặc đã qua phản biện.

## Để có thể gửi bài quốc tế
1. Thu log V/I/số gói nhận trên một testbed/phần cứng với nhiều bố trí mạng độc lập.
2. Hiệu chuẩn TX/RX/idle/sense/sleep theo thiết bị và tách phần tiêu thụ Sink.
3. Chuẩn hóa ACO/baseline với cấu hình và source từ tài liệu tham khảo độc lập.
4. Thử nghiệm thời gian thực, va chạm, retransmission, chi phí cập nhật pheromone và độ biến động PDR theo thời gian.
5. Viết bản thảo theo yêu cầu hội đồng/tạp chí, phản biện và báo cáo đầy đủ dữ liệu quyền sử dụng.
