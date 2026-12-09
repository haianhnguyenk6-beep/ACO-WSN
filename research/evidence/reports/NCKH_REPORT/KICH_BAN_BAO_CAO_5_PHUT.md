# KỊCH BẢN TRÌNH BÀY NCKH - 5 PHÚT

## 0:00–0:45 — Vấn đề
Đề tài phân tích mâu thuẫn giữa độ phủ, khả năng kết nối và năng lượng trong mạng cảm biến không dây (WSN). Dùng ít sensor giúp tiết kiệm điện, nhưng có thể làm giảm số gói về Sink và vùng quan sát.

## 0:45–1:30 — Dữ liệu
Dữ liệu Intel Berkeley Lab năm 2004 gồm 54 vị trí sensor và ma trận xác suất nhận gói có hướng. Dữ liệu PDR đo thật, nhưng coverage và năng lượng trình bày là kết quả mô phỏng có giả định. Mạng 48 sensor là tập con từ mạng 54 sensor, không ép tọa độ vào một lưới 7×7.

## 1:30–2:20 — Thuật toán
Ba biến thể ACO: Reactive ACO (nhiều sensor hoạt động), Causal Reserve Joint ACO (cân bằng vùng phủ/tiết kiệm), Causal Efficiency ACO (ưu tiên giảm sensor). Hai baseline không ACO là Dijkstra All-On và Greedy Coverage + Dijkstra. Các tên thuật toán này là các hiện thực trong demo, không phải mã gốc bài báo.

## 2:20–3:10 — Thiết kế thử nghiệm
Chạy 48/54 sensor; 3 kịch bản; calibration 16 seed, validation 32 seed, holdout 48 seed, mỗi lượt 24 vòng. Tổng cộng 576 lượt theo cấu hình và 2.880 hàng dữ liệu thuật toán. Tất cả dùng cùng ma trận PDR đo thực.

## 3:10–4:20 — Phát hiện
Ở holdout cơ sở 48 sensor, Reactive ACO đạt 78,05% connected coverage, 58,15% gói nhận trên nhu cầu và 204,49 mJ năng lượng mô hình. Causal Efficiency ACO giảm năng lượng xuống 104,54 mJ nhưng coverage còn 68,47% và tỷ lệ gói nhận còn 30,90%. Dijkstra All-On đạt kết quả cạnh tranh, vì vậy nghiên cứu không khẳng định ACO luôn tốt hơn.

## 4:20–5:00 — Kết luận
Kết quả làm rõ đánh đổi coverage–connectivity–energy trên dữ liệu liên kết đo thực. Hạn chế: chưa có log truyền gói theo thời gian, chưa đo năng lượng/battery lifetime thực tế, các seed không phải mạng thực độc lập. Hướng phát triển: kiểm chứng trên testbed thứ hai, năng lượng được hiệu chuẩn, packet retransmissions và tối ưu Pareto đa mục tiêu.

## Câu hỏi dễ gặp
**1. Tại sao gọi là thực nghiệm trên dữ liệu thực?** Vì vị trí và PDR lấy từ triển khai Intel thật; kết quả performance là mô phỏng dựa trên những số đo đó.

**2. V113 validation 15/15 có chứng minh Intel Lab tốt hơn?** Không. Validation đó thuộc benchmark mô phỏng cũ, không được dùng làm bằng chứng cho thực nghiệm Intel Lab.

**3. Nếu năng lượng giảm gần 49%, có chắc kéo dài tuổi thọ mạng 49%?** Không. Chưa có mô hình pin theo từng nút và đo độ suy hao; không được suy ra tuổi thọ từ tổng năng lượng đơn thuần.

**4. Các seed holdout có độc lập không?** Chỉ độc lập về ngẫu nhiên mô phỏng; chúng dùng cùng topology thực đo. Chưa độc lập theo địa điểm hay thời kỳ thu thập.

**5. Tại sao Dijkstra rất mạnh?** Đây là baseline đường đi ngắn theo chi phí biến đổi từ PDR, có lợi thế khi mục tiêu hướng tới đưa nhiều gói về Sink. Vì vậy nghiên cứu đưa ra kết luận cân bằng thay vì chỉ nói ACO thắng.
