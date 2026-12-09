# THỰC NGHIỆM INTEL BERKELEY LAB — ĐÃ CÓ SẴN DỮ LIỆU OFFLINE

Giải nén và chạy `START_FOR_ALL.bat` tại thư mục gốc (thư mục này chỉ lưu mã nguồn), kéo xuống **Thực nghiệm mới: Intel Berkeley Lab Dataset**, chọn 48 hoặc 54 sensor và nhấn **Chạy ACO trên dữ liệu Intel Lab**. Không cần tải PDR hay NumPy cho chế độ thực nghiệm này. Đã đóng gói 54 tọa độ và **2970 cặp PDR có hướng từ phép đo**, lưu ở độ chính xác 16-bit (sai số tuyệt đối tối đa 0,00000763). Tệp `data.txt.gz` khoảng 34 MB chỉ cần nếu muốn vẽ điện áp theo ngày; đã đóng gói trong ZIP hiện hành. Coverage, delivery và năng lượng là kết quả **mô hình** trên đầu vào đo thực; chưa có phép đo trực tiếp mJ/coverage. Xem `HUONG_DAN_INTEL_LAB.md` và `data/intel_lab/PDR_PROVENANCE.json`.

---

# ACO–WSN · Demo trực quan thuật toán

Mô phỏng mạng cảm biến không dây (WSN) dùng Ant Colony Optimization, đối chứng theo cùng topology, seed, traffic và lịch lỗi relay.

## Mở demo trên Windows

1. **Giải nén toàn bộ ZIP**. Không chạy file `.bat` bên trong trình xem ZIP.
2. Nếu chỉ xem benchmark đã khóa, cần **Python 3.11–3.14**, không cần NumPy.
3. Muốn chạy thử mô phỏng mới, nháy đúp `CAI_NUMPY_WINDOWS_1_CLICK.bat` một lần khi có Internet. Script tạo `.venv`, cài và kiểm tra NumPy.
4. Nháy đúp `MO_DEMO_WINDOWS.bat`. Trình duyệt sẽ tự mở trang demo; giữ cửa sổ Terminal trong khi sử dụng.

Mở trong PyCharm: mở cả thư mục, chọn `.venv/Scripts/python.exe` (nếu đã cài), sau đó chạy `launch.py`. Với macOS/Linux: `bash MO_DEMO_LINUX_MAC.sh` (mô phỏng mới cần NumPy).

## Ba thuật toán trong đối chứng

| Tên thuật toán hiển thị | Mô hình được triển khai |
|---|---|
| **Reactive ACO** | Đề xuất tuyến bằng kiến và chọn theo dự báo rủi ro pin; phản ứng với lỗi quan sát được |
| **Causal Reserve Joint ACO** | Kiểm tra đồng thời QoS, năng lượng và connected coverage trước khi chấp nhận chỉnh tuyến/đánh thức sensor |
| **Causal Efficiency ACO** | Cân bằng dự trữ relay có giới hạn năng lượng và standby cho sensor không thể gửi về Sink |

Đây là tên dựa trên các lớp triển khai thực tế (`decide`, `CausalReserveJointACO`, `CausalEfficiencyACO`), không phải tên tùy tiện đặt cho benchmark.

## Cách xem hình ảnh động theo thuật toán

- **Biểu đồ benchmark – dữ liệu đã khóa:** chọn Validation/Holdout và chỉ số để đối chiếu số liệu thực nghiệm đã lưu; không thay đổi khi chạy thử một seed mới.
- **Chạy đối chứng 3 thuật toán:** chọn seed, kích thước lưới, tải, traffic và lỗi relay; bấm nút chạy và chờ kết quả 44 vòng.
- **Trực quan từng thuật toán:** xem ba bản đồ sensor đặt cạnh nhau, các nút lỗi relay, tỷ lệ gói nhận, năng lượng, connected coverage, số sensor đang thức/còn sống, đồ thị gói nhận và năng lượng theo vòng.
- **Thanh vòng và Phát lại:** ba bản đồ và đồ thị nhỏ đồng bộ với bảng, đồ thị tổng hợp và vòng đang chọn. Tốc độ phát lại là tốc độ phát *kết quả đã tính*, không phải thuật toán được chạy lại thời gian thực.
- **CSV lần chạy:** tải dữ liệu từ lần mô phỏng vừa thực hiện. Tên cột CSV là tên thuật toán, không phải mã phiên bản.

## Lưới 7×7 và đồ thị độ bao phủ theo seed

- **Quy mô 7×7:** có 49 nút vật lý, gồm **48 sensor và một Sink**. Chọn `7×7 · 48 sensor + Sink` ở phần chạy thử; mô phỏng dùng cùng mô hình radio, pin và 44 vòng như các lưới cũ. Đây là mở rộng phục vụ **thử nghiệm mới**, chưa nằm trong validation/holdout đã niêm phong.
- **Đồ thị seed benchmark đã khóa:** chọn **Validation (24 seed)** hoặc **Holdout (36 seed)**, lọc theo lưới 4×4/5×5/6×6 và chọn **Sensing coverage** hoặc **Sink-connected coverage**. Mỗi điểm là giá trị *trung bình giai đoạn post-event* của một seed trong dữ liệu đã lưu. Không gọi nhầm dữ liệu này là kết quả của 7×7.
- **Đồ thị seed mới chạy:** chọn lưới 7×7 (hoặc lưới khác) và nhấn **Chạy 3 seed liên tiếp**. Ví dụ seed 44053 sẽ chạy 44053–44055 theo đúng cùng cấu hình traffic, tải và lỗi; biểu đồ độ bao phủ dưới phần chạy thử cập nhật dần sau mỗi seed. Có thể chạy từng seed bằng nút **Chạy đối chứng 3 thuật toán**, và các kết quả đã chạy ở cùng cấu hình cũng được gộp vào biểu đồ.
- Đổi cấu hình kích thước, tải, traffic hoặc lỗi sẽ bắt đầu một nhóm dữ liệu seed mới để tránh so sánh không công bằng. Có thể tải CSV của dữ liệu coverage mới, riêng với CSV trace 44 vòng.
- Khi chạy 7×7 cùng nhiều seed, tính toán nhiều hơn và có thể mất thời gian tùy máy. Nút chạy sẽ báo tiến độ theo seed. Cần NumPy.
- Kết quả 7×7 **không được tính vào 15/15 tiêu chí validation** và không làm thay đổi các checkpoint đã khóa.

## Cách hiểu hình ảnh, tránh nhầm số liệu

- Tọa độ sensor và các đường liên kết radio được tạo **đúng theo topology đầu vào của mô phỏng**. Các đường chỉ biểu thị **radio link khả dụng**, **không** thể hiện tuyến parent đã chọn; simulator không xuất parent tree theo từng vòng.
- Sensor **đỏ** là các nút bị lỗi theo lịch lỗi đã xảy ra đến vòng hiện tại. Màu còn lại không khẳng định pin/awake của *một nút cụ thể* vì simulator hiện chỉ xuất chỉ số tổng hợp theo vòng.
- Số liệu nhận gói, năng lượng, sensing/connected coverage, số nút đang thức và còn sống được đọc **trực tiếp từ trace** trả về bởi simulator, không phải dữ liệu dựng cho minh họa.
- Validation **15/15 tiêu chí**, holdout **36 topology** là **kết quả mô phỏng**. Không nên suy diễn rằng thuật toán tốt nhất trên mọi chỉ số hay đã được xác thực trên phần cứng.
- Ba thuật toán chạy cùng seed, chế độ traffic và lịch lỗi. Kết quả validation/holdout được giữ nguyên, không dùng lần chạy mới để thay đổi quyết định đã khóa.

## Ghi chú mã nguồn và tính tái lập

Các tên file và khóa JSON nội bộ vẫn giữ ký hiệu phiên bản theo nguồn lịch sử để tương thích hàm niêm phong SHA-256 và tái lập kết quả nghiên cứu. Chúng **không** xuất hiện dưới dạng nhãn thuật toán trên giao diện. Không sửa các tệp chính sách đã niêm phong hoặc `outputs_v*/`.

Mô phỏng này không phải kho đủ mọi chương trình lịch sử: đây là sản phẩm tích hợp từ mã nguồn mới nhất được cung cấp, không cam kết lưu toàn bộ mã của từng giai đoạn phát triển ban đầu.

## Khắc phục sự cố

- Thiếu Python: cài Python 3.11–3.14, đánh dấu Add Python to PATH.
- Thiếu NumPy khi chạy: chạy `CAI_NUMPY_WINDOWS_1_CLICK.bat` rồi mở demo lần nữa.
- Trình duyệt không tự mở: dùng địa chỉ `http://127.0.0.1:<port>` hiển thị trong Terminal.
- Đồ thị không cập nhật: bấm `Ctrl+F5`, dùng bản ZIP mới giải nén vào thư mục riêng, thử chạy đối chứng bằng một seed mới.
- Lỗi seal: giải nén ZIP sạch; không chỉnh sửa file `outputs_v*/` hoặc các tệp chính sách.
