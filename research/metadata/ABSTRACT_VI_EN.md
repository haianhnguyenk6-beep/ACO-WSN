# Tóm tắt dùng cho báo cáo NCKH (cần điều chỉnh theo quy chế từng cuộc thi)

## Tiếng Việt

**Tên đề tài:** Đánh giá thuật toán tối ưu đàn kiến trong mạng cảm biến không dây: Đánh đổi giữa độ bao phủ, tính liên thông, năng lượng và tuổi thọ dịch vụ trên dữ liệu Intel Berkeley Lab.

Nghiên cứu xây dựng môi trường mô phỏng có thể tái lập để đánh giá ba biến thể thuật toán tối ưu đàn kiến (ACO) và hai phương pháp đối chứng không sử dụng ACO. Đầu vào là bố trí 54 cảm biến và ma trận xác suất nhận gói có hướng được tổng hợp từ bộ dữ liệu Intel Berkeley Research Lab. Độ bao phủ cảm nhận, xác suất chuyển gói và năng lượng tiêu thụ được đánh giá qua mô hình, không phải kết quả đo hiện trường. Nghiên cứu gồm 2.880 kết quả thuật toán của thí nghiệm đối chứng cơ sở và 960 kết quả của thí nghiệm mở rộng về suy giảm pin theo từng nút. Kết quả cho thấy các chính sách giảm năng lượng có thể đánh đổi lượng gói nhận và số vòng duy trì đồng thời yêu cầu độ phủ/kết nối. Trong kịch bản holdout 48 cảm biến với ngân sách pin giả định 6 mJ/nút, Causal Efficiency ACO đạt trung bình 36,67 vòng thỏa ngưỡng dịch vụ, so với 44,00 vòng của Reactive ACO, dù tổng năng lượng mô hình thấp hơn. Do nguồn PDR chỉ phản ánh một triển khai và năng lượng chưa được hiệu chuẩn theo phần cứng, nghiên cứu không khẳng định nâng cao tuổi thọ mạng thực tế. Kết quả cung cấp công cụ phân tích đa mục tiêu và định hướng cho kiểm thử hiện trường trong tương lai.

**Từ khóa:** WSN, ACO, Coverage, Connectivity, PDR, Energy, Network lifetime, Intel Berkeley Lab.

## English

**Title:** Evaluating Ant Colony Optimization in Wireless Sensor Networks: Coverage, Connectivity, Energy, and Service-Lifetime Trade-offs Using Intel Berkeley Lab Link Data.

This study develops a reproducible simulation framework comparing three ant-colony-optimization (ACO) adaptations with two non-ACO baselines. The framework uses 54 sensor locations and aggregated directed packet reception probabilities derived from the Intel Berkeley Research Lab dataset. Sensing coverage, packet delivery, and energy expenditure are modeled rather than directly measured. The primary comparison generates 2,880 algorithm-level observations, while an additional per-node battery-depletion sensitivity study generates 960 observations under specified battery and link scenarios. Results demonstrate that energy reduction can come at the expense of packet delivery and joint coverage-connectivity service duration. For instance, under an assumed 6 mJ battery budget per sensor in the 48-mote holdout scenario, Causal Efficiency ACO maintains the joint service criteria for 36.67 rounds on average, compared with 44.00 rounds for Reactive ACO, while consuming less modeled energy. Since the directed PDR data represent a single field deployment and the energy parameters have not been calibrated with device-level measurements, the study does not establish real-world battery-lifetime improvements. The findings provide a transparent multi-objective evaluation and a foundation for future hardware-calibrated studies.

**Keywords:** Wireless sensor networks; ant colony optimization; coverage; connectivity; packet reception; energy; service lifetime.
