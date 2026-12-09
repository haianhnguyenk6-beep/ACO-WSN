# Quy trình thí nghiệm hiện trường để hoàn thiện hồ sơ công bố NCKH

**Trạng thái: CHƯA TRIỂN KHAI.** Đây là quy trình đề xuất, không phải dữ liệu hay kết quả thực đo. Không đưa phần này vào bảng "đã hoàn thành".

## 1. Vì sao phải thử thực địa?

Intel Berkeley Lab (2004) cung cấp 54 tọa độ và PDR định hướng tổng hợp. Không có thời gian thực của từng gói, cảm biến/nguồn hiện tại, pin khả dụng, điện năng TX/RX, chiều dài gói, hoặc ảnh hưởng nhiễu môi trường theo thời gian. Các thí nghiệm hiện tại **là mô phỏng dựa trên dữ liệu đo**, không phải thử nghiệm triển khai ACO trên cảm biến thật.

## 2. Thiết bị và tiền điều kiện

- Tối thiểu 10–20 sensor thật có vô tuyến tương đương, 1 Sink, phần mềm nạp firmware và bộ thu log; cần mở rộng nếu muốn khẳng định 48/54 nút.
- Nguồn cấp và **máy đo dòng/điện áp theo thời gian** có độ phân giải đủ thấy TX/RX/sleep; đồng bộ thời gian giữa bộ đo và gói tin. Không suy từ điện áp pin thành mJ nếu chưa có đường cong dung lượng.
- Nếu có quyền truy cập FIT IoT-LAB, M3 được hỗ trợ giám sát tiêu thụ trên thiết bị; cần đăng ký testbed và có thực nghiệm được cấp phát thực sự.
- Chọn thiết bị, firmware, kích thước gói, khoảng phát, kênh, công suất, lịch đánh thức trước khi đo; ghi bản hiệu chỉnh cảm biến và độ lệch clock.

## 3. Thiết kế đối chứng đã đăng ký trước

- Trên **cùng một bố trí và cùng tải**, lần lượt triển khai: Reactive ACO, Causal Reserve Joint ACO, Causal Efficiency ACO, Dijkstra All-On và Greedy Coverage + Dijkstra. Giữ nguyên nghĩa và các giả thiết của biến thể ACO; hiện mã Python là mô phỏng, chưa phải firmware nhúng.
- Ghi lại từng gói `tx_time, source_id, seq, receiver_id, ack, rssi, lqi`, điện áp/dòng/công suất (nếu đo được), cùng phần diện tích đã đo kiểm coverage; đổi ngẫu nhiên thứ tự thuật toán giữa ngày thử để tránh drift.
- Làm tối thiểu 3 địa điểm hoặc bố trí vật lý khác nhau nếu có thể, mỗi bố trí lặp nhiều buổi; phân chia theo **địa điểm/ngày**, không chỉ theo seed Monte Carlo. Dùng số lần lặp theo power analysis phù hợp độ biến thiên đo được.
- Chú ý mất gói log, sai lệch thời gian, pin mới/cũ, việc hiệu chỉnh và giới hạn nguồn đo; xuất metadata cấu hình.

## 4. Tệp kết quả cần có

- `POWER_TRACE_TEMPLATE.csv` chỉ có tiêu đề, chưa có dữ liệu giả. Điền dữ liệu *đo thật*: `time_s,node_id,voltage_v,current_ma,state` với state thuộc `tx,rx,idle,sense,sleep,other`.
- Chạy `python calibrate_power.py --trace FIELD_PROTOCOL/power_trace_real.csv --output FIELD_PROTOCOL/MEASURED_POWER_SUMMARY.json`.
- Tích phân năng lượng trong `calibrate_power.py` dùng công thức **E_mJ = V × I_mA × dt_s**, bỏ các khoảng thiếu quá dài. Đây là **năng lượng theo trace**, không tự suy ra mJ/gói hoặc thời gian hết pin.
- Gộp với số gói từ firmware và cấu hình pin/công suất thực rồi mới hiệu chuẩn các hệ số `tx_mj`, `rx_mj`, `sense_mj`, `awake_mj` của mô phỏng.

## 5. Tiêu chí chấp nhận số liệu để công bố

- Có file log và checksums, ngày giờ và ID thiết bị, độ phân giải/hiệu chuẩn đo năng lượng, phiên bản firmware, mức pin ban đầu, đường cong phóng điện/định nghĩa "chết".
- Có số đo về gói nhận (PDR), connected coverage thực nghiệm (đúng định nghĩa và có khảo sát vùng) và năng lượng đo với khoảng tin cậy theo **địa điểm/thử nghiệm thật**.
- Kiểm tra việc tái lập trên bố trí **không dùng để phát triển thuật toán**.
- Chỉ sau khi đạt mới được nói "đã kiểm chứng thực nghiệm hiện trường" hoặc "cải thiện tuổi thọ mạng đo thực". Hiện tại cả hai trạng thái này là **CHƯA CÓ BẰNG CHỨNG**.

## Tài liệu / phương tiện đo được kiểm tra

- Intel Lab official dataset: https://db.lcs.mit.edu/labdata/labdata.html
- FIT IoT-LAB M3 energy monitoring tutorial: https://iot-lab.github.io/wordpress-static/tutorials/monitoring-consumption-m3/index.html
- FIT IoT-LAB testbed: https://iot-lab.github.io/
- Texas Instruments CC2420 datasheet (các giá trị dòng chỉ tham khảo phần cứng CC2420, không thay phép đo thực): https://www.ti.com/product/CC2420
