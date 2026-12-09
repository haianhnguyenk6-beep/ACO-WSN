# Đánh giá trung thực về mức sẵn sàng báo cáo / công bố NCKH

## Đã hoàn thành (có thể chạy lại)

1. Benchmark trên Intel Lab: 54 vị trí mote và 2.916 PDR định hướng (không tính self-link); dữ liệu PDR được lượng tử hóa 16-bit có chỉ dẫn nguồn.
2. Mô phỏng 5 phương pháp gồm 3 biến thể ACO tự triển khai + Dijkstra All-On + Greedy Coverage + Dijkstra.
3. Thực nghiệm định lượng gốc: 576 cấu hình seed–scenario–mạng và 2.880 dòng kết quả thuật toán; báo cáo Word/PDF và slide.
4. Thực nghiệm tuổi thọ mô hình mở rộng: 192 cấu hình seed–scenario–battery–mạng và 960 dòng thuật toán, có đối chứng seed ghép cặp, 12 seed holdout tách khỏi 4 seed phát triển, 3 nhóm stress và 2 ngân sách pin.
5. Có mô hình nút cạn pin, lịch tái định tuyến 20 vòng, kết quả FND/HND và tổng số vòng đạt đồng thời coverage/QoS, CI bootstrap theo seed và đồ thị.
6. Có công cụ tích phân log dòng/điện áp **thực** khi được thu thập. Hiện chỉ có mẫu CSV tiêu đề trống, KHÔNG có trace thực.
7. Unit tests theo tiêu chuẩn thư viện Python; giải nén, chạy demo và xem báo cáo HTML offline.

## CHƯA có bằng chứng / chưa được phép tuyên bố

- Không có cảm biến thật chạy 5 thuật toán trong môi trường hiện trường mới, không có firmware, chưa đo current/power và dung lượng pin.
- Không có kiểm chứng theo nhiều bố trí/địa điểm và các điều kiện radio vật lý độc lập; seed Monte Carlo trên cùng topology **không thay thế** điều này.
- Các mô hình năng lượng, bán kính sensing, mục tiêu tuổi thọ 6/12mJ, ngưỡng joint service là giả định chưa hiệu chuẩn.
- Do không có benchmark thực địa và phản biện độc lập, chưa thể nói đề tài đã đủ điều kiện xuất bản tại một tạp chí Q1/Q2 hay đã "chứng minh tăng tuổi thọ WSN thực".
- Ba thuật toán mang tên mô tả chức năng là các biến thể mô phỏng tự triển khai, không tự động tương đương mã nguồn chuẩn của các công trình được xuất bản.

## Đóng góp có thể trình bày cho nghiệm thu NCKH cấp trường

- Quy trình đánh giá có thể tái lập dùng PDR liên kết thực đo và mô phỏng ACO đa mục tiêu.
- So sánh trên cùng dữ liệu và tải, có các thuật toán không ACO làm baseline và biểu đồ theo seed.
- Kết quả định lượng cho thấy **đánh đổi**, không có biến thể ACO luôn tốt nhất. Đánh giá pin theo từng mote tách rõ FND và số vòng dịch vụ đồng thời.
- Báo cáo minh bạch về nguồn dữ liệu, phép mô hình hóa, bootstrap, tiêu chí dừng, lỗi cảm biến và giới hạn thực địa.

## Thứ tự việc bắt buộc trước khi gửi bài quốc tế

- Thu mẫu công suất bằng phần cứng thực hoặc testbed (ví dụ FIT IoT-LAB); có metadata thời gian, thiết bị, phiên bản firmware và nguồn pin.
- Hiệu chuẩn năng lượng TX/RX/idle/sense; đánh giá đường cong pin và thực hiện thử nghiệm tuổi thọ có đo thật.
- Thử nghiệm tại nhiều bố trí địa lý / ngày và kiểm định ngoài mẫu theo **đơn vị triển khai**, không chỉ theo seed.
- So khớp cấu hình mô phỏng với thiết bị/công suất gốc, phân tích ảnh hưởng va chạm, retry, fading và overhead ACO.
- Công bố mã, dữ liệu đo thật có giấy phép và checksum, chuẩn hóa baseline theo bài báo nguồn, lập kế hoạch so sánh thống kê trước thu thập.
- Rà lại chuẩn trích dẫn, quyền sử dụng dữ liệu, yêu cầu ban tổ chức / hội đồng / tạp chí và quy định đạo đức nếu có.

## Cấu trúc chạy

- `MO_DEMO_NCKH_MO_RONG.bat` mở dashboard, báo cáo gốc và biểu đồ thời gian duy trì dịch vụ.
- `CHAY_TOAN_BO_NCKH_MO_RONG.bat` chạy lại benchmark chính + nhánh tuổi thọ bằng Python.
- `NCKH_REPORT/BAO_CAO_NCKH_ACO_WSN_MO_RONG_TUOI_THO.docx/.pdf` là báo cáo kỹ thuật 11 trang.
- `NCKH_REPORT/SLIDE_BAO_CAO_NCKH_MO_RONG.pptx` có 10 slide.
- `FIELD_PROTOCOL/THI_NGHIEM_THUC_DIA.md` và `calibrate_power.py` phục vụ nghiên cứu thực địa khi có thiết bị / quyền truy cập.
