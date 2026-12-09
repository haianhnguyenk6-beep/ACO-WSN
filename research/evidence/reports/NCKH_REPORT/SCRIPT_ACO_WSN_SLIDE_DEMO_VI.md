Ba thuật toán được trình bày là Reactive ACO, Causal Reserve Joint ACO và Causal Efficiency ACO. Các lượt chạy trực tiếp mặc định tắt cả Greedy và Hill Climbing; Intel có lựa chọn Chính sách gốc riêng.

# KỊCH BẢN THUYẾT TRÌNH VÀ DEMO — TIẾNG VIỆT

**Nhóm 12 | Artificial Intelligence | ACO for Sensor Deployment Ensuring Coverage and Connectivity**

Bám sát file `SLIDE_ACO_WSN_DONG_BO_VI.pptx` (63 slide) và `ACO_WSN_DONG_BO_VI.zip`. Lời đọc theo từng slide; không cần đọc toàn bộ chữ trên màn hình. Sau slide 53 chuyển sang phần B để chạy demo, rồi quay lại slide 54. Slide 58–62 là phụ lục và tài liệu tham khảo, có thể lướt nhanh hoặc dùng khi được hỏi. Số liệu ghi trong lời đọc là số liệu của slide đã lưu, không phải kết quả chắc chắn của mọi lần chạy.

Trong ZIP demo, file PowerPoint tương ứng có tên `SLIDE_3_ACO.pptx` và lời đọc Word có tên `SCRIPT_PRESENTATION.docx`, mở tại trang Báo cáo.

# Phần A. Lời đọc 63 slide

**Hướng dẫn animation:** Mỗi slide có 1–3 lượt bấm để hiện nội dung. Tiêu đề và điều hướng vẫn hiển thị; bấm khi bắt đầu giải thích nhóm tương ứng. Với bảng số liệu, hiện cả bảng cùng lúc. Nhấn F5 để trình chiếu; PDF không phát hiệu ứng. Chuyển sang demo sau slide 53, sau đó trở lại slide 54 như trước.

## Slide 01 — Trang bìa

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Em xin chào thầy và các bạn. Nhóm 12 xin trình bày đề tài ứng dụng thuật toán tối ưu đàn kiến vào bài toán triển khai cảm biến đảm bảo đồng thời độ phủ và kết nối trong mạng cảm biến không dây. Nhóm so sánh ba chiến lược ACO, đồng thời đánh giá Greedy và Hill Climbing độc lập và khi kết hợp trên dữ liệu tổng hợp và dữ liệu đo Intel Lab.

## Slide 02 — Mục lục thuyết trình

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bài trình bày gồm sáu phần: giới thiệu, cơ sở lý thuyết, phát biểu bài toán, phương pháp, thực nghiệm và kết luận. Nhóm sẽ tập trung vào thuật toán thực sự triển khai, số liệu từ demo và sự đánh đổi giữa chất lượng dịch vụ với năng lượng. Phụ lục dành cho phần phản biện. Để mở thẳng kết quả kiểm chứng, bấm liên kết đến slide 49 phía trên bảng.

## Slide 03 — Vì sao cần đồng thời độ phủ và kết nối?

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Mạng cảm biến chỉ thực sự hữu ích khi dữ liệu đo có thể truyền về Sink. Nếu chỉ tối ưu độ phủ, một số cảm biến có thể bị cô lập; nếu chỉ tối ưu kết nối, vùng giám sát có thể còn khoảng trống. Bật tất cả cảm biến cũng làm tăng năng lượng, vì vậy cần xem xét đồng thời ba mục tiêu.

## Slide 04 — Cơ sở nghiên cứu: WSN và triển khai cảm biến

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bài tổng quan của Akyildiz và cộng sự trình bày kiến trúc và giới hạn năng lượng của WSN. Nghiên cứu năm 2012 của Liu trực tiếp đề cập việc triển khai cảm biến bằng ACO với yêu cầu độ phủ và kết nối. Đây là cơ sở hình thành đề tài, nhưng nhóm xây dựng mô hình riêng chứ không tái lập kết quả của các tác giả.

## Slide 05 — Câu hỏi và phạm vi nghiên cứu

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nhóm đặt ra bốn câu hỏi: có thể giảm số nguồn hoạt động hay không, tiết kiệm bao nhiêu năng lượng mô hình, cảm biến chết muộn có làm dịch vụ kéo dài hơn không, và khả năng sửa tuyến dựa trên thông tin đã quan sát sau lỗi ra sao? Phạm vi là các vị trí ứng viên cố định, một Sink và mô phỏng tập trung. Nhóm không khẳng định tối ưu toàn cục hay đã triển khai phần cứng.

## Slide 06 — Vì sao dùng ACO thay cho học có giám sát?

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Với N nguồn ứng viên, có thể có tới 2 mũ N tập kích hoạt, chưa tính các phương án định tuyến. ACO là phương pháp tìm kiếm metaheuristic phù hợp với không gian tổ hợp này. Pheromone lưu kinh nghiệm dưới dạng số, còn heuristic định hướng tìm kiếm; nhóm không huấn luyện mô hình dự đoán có giám sát.

## Slide 07 — Thành phần và vai trò trong WSN

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Có ba vai trò quan trọng: nguồn cảm nhận, nút chuyển tiếp và Sink. Một relay có thể vẫn thức để chuyển tiếp gói tin dù chức năng cảm nhận của chính nó đã tắt. Vì vậy số nguồn sensing không nhất thiết bằng số nút đang thức.

## Slide 08 — Nghiên cứu liên quan: đóng góp của từng bài báo

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bảng này tổng hợp tài liệu theo đóng góp thay vì so sánh số liệu giữa các bài báo. Dorigo trình bày ACO, Liu đề cập độ phủ kết nối, Dietrich và Dressler làm rõ tuổi thọ, Kurian nghiên cứu Binary ACO kết hợp tìm kiếm cục bộ, còn Tawfeek và Priyadarshi đề cập năng lượng và triển khai đa mục tiêu. Kết quả của họ không phải kết quả benchmark của nhóm.

## Slide 09 — Nghiên cứu liên quan: ACO và chọn cảm biến

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Dorigo, Birattari và Stützle cung cấp nền tảng tìm kiếm dựa trên pheromone. Kurian, Onuorah và Ammari nghiên cứu Binary ACO kết hợp Hill Climbing để tối ưu độ phủ. Cách triển khai Intel của nhóm khác: ACO tạo cây định tuyến, Greedy chọn nguồn, rồi Hill Climbing tùy chọn tinh chỉnh tập nguồn đó.

## Slide 10 — Một con kiến nhân tạo đại diện cho điều gì?

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trong nhánh Intel, một con kiến nhân tạo tương ứng với một cây parent ứng viên hướng về Sink 0. Pheromone biểu thị mức ưu tiên của liên kết có hướng; chi phí cạnh sử dụng PDR, hệ số điện áp và biến thiên theo seed. Lời giải cuối gồm cây tuyến, tập nguồn cảm nhận và các relay cần thức.

## Slide 11 — Mô hình đồ thị và lời giải khả thi

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nhóm biểu diễn mạng dưới dạng đồ thị G gồm tập đỉnh và cạnh có hướng. Trong Intel Lab, cạnh được sử dụng khi PDR đo được đạt ngưỡng đã chọn. Lời giải gồm cây parent T, tập nguồn sensing S và tập nút thức A chứa cả relay. Có đường về Sink không có nghĩa là mọi gói tin chắc chắn đến nơi.

## Slide 12 — Độ phủ và độ phủ kết nối

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Miền giám sát Intel có 1.312 ô, tương ứng kích thước 41 nhân 32 mét. Độ phủ được tính bằng hợp các ô mà nguồn được chọn cảm nhận, chia tổng số ô. Độ phủ kết nối chỉ tính những nguồn có đường về Sink. Mục tiêu phủ tương đối được tính trên vùng phủ khả đạt chứ không phải toàn miền.

## Slide 13 — Ví dụ tính tay: không cộng đơn thuần độ phủ

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Giả sử trong 100 ô, nguồn A phủ 45 ô và B phủ 40 ô. Hai nguồn trùng nhau 15 ô nên hợp chỉ gồm 70 ô, không phải 85. Nếu chỉ A kết nối được về Sink, độ phủ kết nối còn 45%. Đây là ví dụ tính tay minh họa, không phải kết quả thực nghiệm.

## Slide 14 — ACO cổ điển: xác suất và gia cố pheromone

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trong ACO cổ điển, xác suất chọn láng giềng hợp lệ tỷ lệ với pheromone mũ alpha nhân heuristic mũ beta. Bay hơi làm giảm ưu tiên cũ và gia cố tăng ưu tiên cho lời giải tốt. Tuy nhiên mã Intel của nhóm sử dụng tìm kiếm cây có trọng số ngẫu nhiên, không lấy mẫu nút tiếp theo đúng theo công thức cổ điển này.

## Slide 15 — Tìm kiếm ACO: chi phí cạnh ứng viên

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Chi phí cạnh thực tế bắt đầu từ 0,1 trừ logarit tự nhiên của PDR đã được chặn dưới. Sau đó nhân hệ số điện áp nút nhận, hệ số jitter theo seed và chia pheromone mũ 0,36. PDR cao hoặc pheromone lớn thường làm cạnh rẻ hơn; điện áp thấp có thể làm chi phí tăng.

## Slide 16 — Ví dụ tính tay: pheromone và chọn cạnh

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Cạnh A có PDR 0,8 và pheromone bằng 1 nên chi phí khoảng 0,323. Cạnh B có PDR thấp hơn là 0,7 nhưng pheromone bằng 4, khiến chi phí có trọng số khoảng 0,277. Ví dụ cho thấy kinh nghiệm tích lũy có thể ảnh hưởng tìm kiếm, nhưng thuật toán vẫn đánh giá toàn cây trước khi chọn.

## Slide 17 — Đánh giá cây và gia cố pheromone

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Mỗi lần tìm kiếm đánh giá 9 cây trong mỗi lượt, tổng cộng 6 lượt hay 54 cây ứng viên. Hàm điểm tính chi phí chặng và phạt các mote không tới Sink hoặc tuyến kém tin cậy. Sau mỗi lượt, pheromone nhân 0,83 với cận dưới 0,15, sau đó cộng 1,3 cho cạnh thuộc cây tốt nhất lượt. Ví dụ 2 giảm còn 1,66 rồi tăng lên 2,96 nếu được gia cố.

## Slide 18 — Chọn nguồn: ba chính sách, chung quy trình tìm kiếm

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trong chính sách Intel gốc, Reactive ACO chọn tất cả nguồn có đường về Sink. Causal Reserve Joint ACO đặt mục tiêu 96% vùng phủ khả đạt và Causal Efficiency ACO đặt mục tiêu 87%. Hai chính sách chọn lọc sử dụng mức phạt số chặng và điện áp khác nhau. Đây là ngưỡng tương đối, không phải cam kết phủ tuyệt đối 96% hay 87% toàn miền. Trong đối chứng 2×2, cả ba họ dùng toàn bộ nguồn có tuyến khi tắt Greedy; khi bật Greedy, Reactive và Reserve Joint dùng mục tiêu 96%, Efficiency dùng 87%.

## Slide 19 — Ví dụ tính tay: độ phủ tăng thêm trên chi phí

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Với Causal Reserve Joint ACO, A phủ thêm 25 ô với chi phí 1,12, đạt tỷ số 22,32. B phủ thêm 30 ô với chi phí 1,33, đạt 22,56. Trong ví dụ đơn giản này, B được ưu tiên hơn một chút. Mã thực tế còn sử dụng chuẩn hóa và jitter theo seed.

## Slide 20 — Intel: ACO + Greedy + Hill Climbing

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Đây là phần mở rộng kết hợp tùy chọn của nhóm. Sau khi ACO tìm cây, tập nguồn ban đầu là toàn bộ nguồn có tuyến nếu tắt Greedy, hoặc tập nguồn được chọn nếu bật Greedy. Hill Climbing thử xóa một nguồn hoặc hoán đổi với nguồn chưa hoạt động nhưng có đường về Sink. Chỉ chấp nhận khi giữ độ phủ ban đầu và mục tiêu, giữ ít nhất 95% lượng gói nhận kỳ vọng ban đầu và giảm năng lượng kỳ vọng, tối đa 20 bước cải thiện. Trong thực nghiệm Intel 2×2 mới, Reactive ACO cũng có thể được tinh chỉnh bằng HC.

## Slide 21 — Hill Climbing synthetic: đổi nút cha cục bộ

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Ở nhánh synthetic, Hill Climbing tối ưu cây định tuyến thay vì tập nguồn sensing. Thuật toán thử đổi parent của một nút, loại trường hợp tạo chu trình hoặc không tới Sink, và chỉ nhận khi giảm năng lượng dự báo mà không tăng tỷ lệ tiêu hao pin đỉnh hay tạo vi phạm ngân sách mới. Lịch sensing giữ nguyên và thuật toán chỉ dùng thông tin đã quan sát. Nếu bật Greedy, bước này chọn lại tập nguồn trước HC, giữ vùng phủ kết nối và ít nhất 95% nhu cầu dự kiến của nguồn có tuyến. HC giữ nguyên tập nguồn sau lựa chọn và tối đa 20 bước mỗi vòng.

## Slide 22 — Ví dụ tìm kiếm cục bộ từ demo

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Đây là kết quả thật của Causal Reserve Joint ACO với 48 mote và seed 44053. Số ô phủ giữ nguyên 989, số nguồn giữ nguyên 33, nhưng số mote thức giảm từ 34 xuống 33. Sau 9 bước được chấp nhận, năng lượng kỳ vọng mỗi vòng giảm từ 5,7579 xuống 5,7121 mJ. Lượng gói kỳ vọng cũng giảm nhẹ trong giới hạn cho phép, không phải bảo đảm giao gói tuyệt đối.

## Slide 23 — Mô hình năng lượng và giao gói

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Mô hình Intel ngắn hạn tính 0,11 mJ cho mỗi lần thử truyền, 0,045 mJ cho mỗi lần nhận thành công, 0,018 mJ cho mỗi nguồn sensing và 0,006 mJ cho mỗi nút thức mỗi vòng. Phép tính ngắn hạn này có tính lượt nhận thành công tại Sink. Nhóm phân biệt tỷ lệ nhận trên lượng gói thực sự phát sinh với tỷ lệ nhận trên nhu cầu tiềm ẩn, để không che việc nguồn đang ngủ.

## Slide 24 — Ví dụ tính tay: chi phí một vòng

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Với 18 lần thử truyền, chi phí là 1,98 mJ. 15 lượt nhận thành công tốn 0,675 mJ, 10 nguồn cảm nhận tốn 0,18 và 12 nút thức tốn 0,072. Tổng là 2,907 mJ. Đây là số sự kiện minh họa sử dụng hệ số trong mã nguồn, không phải kết quả đo pin.

## Slide 25 — Quy trình đầy đủ và khả năng tái lập

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Quy trình Intel gồm đọc tọa độ, PDR và điện áp, xây đồ thị, tìm kiếm với 9 kiến và 6 lượt, chọn nguồn, giữ relay cần thiết thức rồi mô phỏng giao gói và năng lượng. Greedy và Hill Climbing là tùy chọn độc lập của cả ba họ ACO trong nhánh Intel 2×2. Nhánh ngắn hạn tìm kiếm một lần cho mỗi chính sách; nhánh tuổi thọ có quy trình lập kế hoạch lại riêng.

## Slide 26 — Định vị nghiên cứu: định tuyến và triển khai

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Tawfeek và cộng sự nghiên cứu ACO cải tiến nhằm tăng hiệu quả năng lượng và độ tin cậy định tuyến. Priyadarshi nghiên cứu triển khai đa mục tiêu bằng tối ưu bầy hạt PSO. Hai bài giúp định hướng đánh giá nhưng PSO không phải thuật toán đối chứng đã chạy, và công thức của nhóm không sao chép nguyên hai nghiên cứu.

## Slide 27 — Kiến trúc demo offline

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Phần mềm chạy cục bộ bằng máy chủ HTTP Python và dashboard trên trình duyệt. Hệ thống gồm bộ mô phỏng synthetic, xử lý dữ liệu Intel, mô phỏng tuổi thọ và kết quả kiểm chứng đã lưu. Báo cáo và CSV nằm trong dự án. Trên Windows, nhóm khởi động bằng START_FOR_ALL.bat.

## Slide 28 — Hai nhánh đánh giá độc lập

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nhánh synthetic dùng lưới sinh tổng hợp và kịch bản lỗi có kiểm soát, trong đó có lưới 7×7. Intel sử dụng tọa độ quan sát và PDR có hướng đo thực, với 48 hoặc 54 mote. Kết quả synthetic là mô phỏng; kết quả Intel cũng là mô phỏng dù đầu vào lấy từ mạng triển khai thật.

## Slide 29 — Demo synthetic: 7×7, 44 vòng

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Hình này là một lần chạy 44 vòng với 48 cảm biến và Sink, seed 44053, tắt Hill Climbing. Các đường độ phủ kết nối trùng nhau ở mức 100% trong lần chạy này. Nhóm giữ nguyên việc các đường trùng nhau vì một seed thuận lợi không đủ để kết luận tổng quát. Cả hai công tắc Greedy và Hill Climbing đều tắt.

## Slide 30 — Bộ dữ liệu Intel Berkeley Research Lab

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bộ dữ liệu Intel cung cấp tọa độ 54 mote và 2.916 mục PDR có hướng không tính liên kết với chính nó, bao gồm liên kết tới Sink. Nhóm cũng thử tập con ID từ 1 đến 48. Vị trí vật lý của Sink không được công bố nên vị trí hiển thị chỉ mang tính minh họa. Liên kết dựa trên PDR đo thực, không dựa vào bán kính truyền hình học.

## Slide 31 — Điện áp quan sát không phải dung lượng pin

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nhóm sử dụng 2.210.080 bản ghi điện áp hợp lệ trong 36 ngày. Điện áp ngày đầu góp phần chọn tuyến và nguồn ban đầu; biểu đồ theo ngày cung cấp bối cảnh đo thực tế. Điện áp không được quy đổi trực tiếp thành dung lượng pin hoặc mJ, và mô phỏng ngắn hạn không thích nghi theo điện áp đo ở từng vòng.

## Slide 32 — Ba chính sách ACO synthetic

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Các chính sách synthetic khác quy tắc chọn nguồn Intel. Reactive ACO là đối chứng cố định, sửa tuyến sau khi quan sát lỗi. Causal Reserve Joint ACO dùng phản hồi QoS, cơ chế dự phòng và kiểm soát năng lượng. Causal Efficiency ACO giữ nguồn còn kết nối thức, tạm dừng sensing theo chu kỳ đối với nguồn còn sống nhưng mất đường, và kiểm soát việc đổi tuyến.

## Slide 33 — Synthetic: đầy đủ 12 cấu hình

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bảng trình bày đầy đủ 12 cấu hình synthetic trên lưới 5×5 (seed 44053) và 7×7 (seed 61000), mỗi lượt 44 vòng. Ví dụ, Reactive ACO trên 7×7 tiêu thụ 75,78 mJ khi tắt hai công tắc và 68,58 mJ khi bật cả hai; gói nhận giảm từ 482 xuống 449, độ phủ kết nối vẫn 100%. Trên lưới 5×5, Hill Climbing có thể làm năng lượng mô phỏng tăng nhẹ. Hai ca thăm dò chưa chứng minh hiệu quả tổng quát.

## Slide 34 — Thiết kế benchmark và tham số kiểm soát

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Benchmark Intel gốc có 1.728 dòng: 2 quy mô mote, 3 kịch bản, 3 chính sách và 96 seed mỗi ô. Mỗi ô có 48 seed holdout, số còn lại dùng hiệu chỉnh và validation. Kịch bản cơ sở dùng PDR 0,12 và bán kính 4 m; stress liên kết dùng 0,22, còn bán kính nhỏ là 3 m. Kết quả đã lưu này có trước Hill Climbing và trước tích hợp điện áp vào demo trực tiếp.

## Slide 35 — Kết quả cơ sở: độ phủ và nhu cầu được phục vụ

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Với 48 mote, 48 seed holdout và 24 vòng, độ phủ kết nối của Reactive ACO là 78,05%, Causal Reserve Joint ACO 75,32% và Causal Efficiency ACO 68,47%. Tỷ lệ giao trên nhu cầu tiềm ẩn lần lượt là 58,15%, 40,30% và 30,90%. Hai chính sách chọn lọc đánh đổi một phần vùng phủ và nhu cầu được phục vụ để giảm hoạt động.

## Slide 36 — Kết quả cơ sở: năng lượng và số nguồn

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Benchmark gốc ghi năng lượng 204,49; 141,08 và 104,54 mJ tương ứng Reactive ACO, Causal Reserve Joint ACO và Causal Efficiency ACO. Số nguồn sensing trung bình lần lượt là 47; 32,90 và 24,83. So với Reactive ACO, Causal Reserve Joint ACO giảm khoảng 31% năng lượng, Causal Efficiency ACO giảm khoảng 48,88%. Cần đọc các mức tiết kiệm này cùng với kết quả giao gói ở slide trước.

## Slide 37 — Độ phủ trên toàn bộ 48 seed holdout

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Biểu đồ thể hiện độ phủ kết nối của 48 seed holdout ở kịch bản cơ sở 48 mote. Reactive ACO gần như cố định vì tập nguồn có thể kết nối không đổi ở cấu hình này; tập nguồn chọn lọc thay đổi nhẹ theo seed. Trục tung được phóng từ 65 đến 80%, vì vậy biến thiên nhỏ nhìn rõ hơn so với trục 0–100%.

## Slide 38 — Mẫu số giao gói và hiệu suất

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Tỷ lệ giao trên số gói thực sự phát sinh khá gần nhau, khoảng 59%, nhưng tỷ lệ trên nhu cầu tiềm ẩn khác đáng kể. Nguồn ngủ làm giảm tải phát sinh. Năng lượng trên mỗi gói nhận lần lượt là 0,3054; 0,3042 và 0,2939 mJ. Do đó không thể đánh giá hiệu quả định tuyến hay dịch vụ chỉ bằng tổng năng lượng.

## Slide 39 — Kiểm tra stress: holdout 48 mote

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Ở thực nghiệm 48 mote, tăng ngưỡng PDR lên 0,22 chỉ làm các giá trị trung bình thay đổi ít. Giảm bán kính cảm nhận từ 4 xuống 3 m làm giảm độ phủ và tăng năng lượng của hai chính sách chọn lọc. Ví dụ Causal Reserve Joint ACO tăng từ 141,08 lên 186,22 mJ do cần nhiều hoạt động nguồn hơn trong cấu hình này.

## Slide 40 — Kiểm tra stress: holdout 54 mote

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Sử dụng đủ 54 mote làm độ phủ kết nối cơ sở tăng lên 85,90%; 82,73% và 75,48% cho ba chính sách. Năng lượng cơ sở cũng cao hơn trường hợp 48 mote. Kịch bản bán kính nhỏ tiếp tục làm tăng năng lượng hai chính sách chọn lọc. Đây là hai tập từ cùng một mạng quan sát, không phải hai mạng vật lý độc lập.

## Slide 41 — Bằng chứng thống kê ghép cặp

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nhóm tính hiệu ghép cặp so với Reactive ACO trên cùng seed holdout và 2.500 lần bootstrap. Causal Reserve Joint ACO giảm 2,73 điểm phần trăm độ phủ nhưng tiết kiệm trung bình 63,41 mJ. Causal Efficiency ACO giảm 9,58 điểm và tiết kiệm 99,95 mJ. Khoảng tin cậy năng lượng mỗi gói của Causal Reserve Joint ACO chứa 0, nên chưa khẳng định được cải thiện ở riêng chỉ tiêu đó.

## Slide 42 — Hill Climbing: đối chứng thăm dò ghép cặp

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Thực nghiệm Intel mới dùng 4 seed, 2 quy mô và 2 ngưỡng PDR, với 24 vòng mỗi lần chạy. Trong 32 trường hợp của hai chính sách chọn lọc, tất cả đều tìm được cải thiện cục bộ. Mức giảm năng lượng kỳ vọng trung bình theo nhóm nằm từ 2,58 đến 5,71%. Đây là thí nghiệm riêng so với benchmark holdout gốc, và điều kiện giao gói áp dụng cho giá trị kỳ vọng. Đây là đối chứng HC-only trên chính sách Intel gốc: Reactive giữ nguyên trong thí nghiệm này, khác với ma trận 2×2 ở slide 52.

## Slide 43 — Giao gói và năng lượng: phân tích đánh đổi

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Kết quả mô phỏng ngẫu nhiên không phải lúc nào cũng giống kỳ vọng. Với 48 mote, Causal Reserve Joint ACO giảm năng lượng từ 142,29 xuống 136,79 mJ, còn số gói nhận trung bình giảm từ 472,25 xuống 471. Với 54 mote, Causal Reserve Joint ACO nhận nhiều hơn một chút trong khi Causal Efficiency ACO nhận ít hơn. Thí nghiệm ngắn hạn này chưa chứng minh cải thiện tuổi thọ; nhóm trình bày nghiên cứu tuổi thọ riêng sau đó.

## Slide 44 — Ví dụ thực tế: ACO Intel từng bước

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Ảnh này lấy từ phần mềm nhóm xây dựng. Ta có thể xem cây tuyến, nguồn sensing được chọn và relay chuyển tiếp. Khi demo trực tiếp, nhóm dùng trang Thực nghiệm Intel Lab để bật/tắt Hill Climbing, còn trang ACO từng bước để quan sát 6 lượt tối ưu ACO. Nhờ đó có thể giải thích hành vi thuật toán rõ ràng hơn.

## Slide 45 — Giao thức tuổi thọ: nghiên cứu thăm dò riêng

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nghiên cứu tuổi thọ gốc sử dụng ngân sách pin giả định 6 hoặc 12 mJ mỗi mote, không phải dung lượng pin đo thực. Mô phỏng tối đa 120 vòng và lập kế hoạch lại sau mỗi 20 vòng. Dịch vụ đồng thời yêu cầu độ phủ ít nhất 0,60 và tỷ lệ giao trên nhu cầu tiềm ẩn ít nhất 0,25; ba vòng thất bại liên tiếp xác định mất dịch vụ. Sự kiện chưa xảy ra đến giới hạn mô phỏng được đánh dấu kiểm duyệt.

## Slide 46 — Định vị nghiên cứu: tuổi thọ mạng

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Dietrich và Dressler giải thích tuổi thọ mạng phụ thuộc yêu cầu ứng dụng, không chỉ thời điểm nút đầu tiên chết. Nghiên cứu triển khai của Priyadarshi bổ sung góc nhìn đa mục tiêu. Nhóm áp dụng sự phân biệt này bằng cách báo cáo FND riêng với số vòng duy trì dịch vụ hữu ích.

## Slide 47 — Nút đầu tiên hết pin muộn chưa chắc duy trì dịch vụ lâu

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trong nghiên cứu tuổi thọ gốc ở kịch bản nominal 48 mote, Causal Efficiency ACO có FND cao nhất, 53,67 vòng, so với Reactive ACO 32,25. Tuy nhiên dịch vụ hữu ích trung bình của Causal Efficiency ACO là 77,08 vòng, thấp hơn Reactive ACO 89 vòng. Causal Reserve Joint ACO đạt FND 40,83 và dịch vụ 88 vòng. Vì vậy nút đầu tiên chết muộn không đồng nghĩa dịch vụ kéo dài hơn.

## Slide 48 — Tuổi thọ Intel: HC tiết kiệm năng lượng, không luôn tăng dịch vụ

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Nhóm tiếp tục nghiên cứu tuổi thọ HC riêng với 24 cặp, tương ứng 48 lượt chạy, pin 12 mJ/nút và giới hạn 120 vòng. Năng lượng giảm trong cả bốn nhóm chọn lọc nhưng số vòng dịch vụ giảm ở ba nhóm. Chỉ Causal Efficiency ACO 54 mote tăng nhẹ từ 70,50 lên 71,25 vòng. FND thay đổi không đồng nhất, HND của Causal Efficiency ACO bị kiểm duyệt; chưa thể kết luận HC luôn kéo dài tuổi thọ. Đây là nghiên cứu tuổi thọ HC-only trên chính sách gốc, chưa phải nghiên cứu tuổi thọ đủ 12 cấu hình.

## Slide 49 — Kiểm chứng synthetic đã khóa

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Giao thức synthetic gốc gồm 24 topology validation, 36 topology holdout và 44 vòng mỗi topology. Chính sách Causal Efficiency ACO đã chọn đạt cả 15 điều kiện kiểm chứng khóa so với Reactive ACO cố định. Bằng chứng này thuộc chính sách gốc khi tắt Hill Climbing. Phần mở rộng mới có đối chứng thăm dò riêng, không được coi là đã đạt 15 gate đó. Causal Reserve Joint ACO đạt 13/15 trên tập seed kiểm chứng riêng (HC OFF). Các con số 24 topology validation và 36 topology holdout thuộc giao thức Efficiency đã khóa; Reserve Joint có tập kiểm chứng riêng. Cả hai công tắc mở rộng đều tắt.

## Slide 50 — Causal Efficiency ACO sau lỗi relay

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Sau lỗi relay, trung bình holdout cho thấy số gói giao giảm nhẹ từ 153,08 xuống 152,92 và độ phủ kết nối từ 47,15% xuống 47,08%. Năng lượng cũng giảm nhẹ từ 37,620 xuống 37,505 mJ nhưng khoảng tin cậy chứa 0. Dịch vụ đồng thời giữ nguyên 11,63 vòng. Đạt kiểm chứng không có nghĩa thắng mọi chỉ tiêu.

## Slide 51 — Điều khiển demo: ba ACO × bốn chế độ

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Ảnh chụp cho thấy công tắc thực tế ở cả hai nhánh. Mỗi họ ACO có bốn cấu hình: tắt cả hai, chỉ Greedy, chỉ Hill Climbing, bật cả hai. Synthetic tắt cả hai giữ chính sách gốc; Greedy tối ưu nguồn sensing, HC tinh chỉnh tuyến. Intel dùng toàn bộ nguồn tới được Sink làm mốc 2×2, giữ chính sách gốc riêng; HC tinh chỉnh tập nguồn. Có thể chạy từng chế độ hoặc bấm so sánh cả 12 cấu hình.

## Slide 52 — Intel Lab: đầy đủ 12 cấu hình

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bảng trình bày đầy đủ 12 cấu hình ở cả 48 và 54 mote, trung bình bốn seed ghép cặp cho mỗi quy mô, PDR 0,12, bán kính 4 m và 24 vòng. Ở 48 mote, Reactive ACO dùng 204,98 mJ; Greedy 139,41; HC 200,91; kết hợp 134,58 mJ. Các dòng Reserve Joint và Efficiency đối chứng tương tự với mốc riêng. Năng lượng thấp phải xét đồng thời độ phủ kết nối và tỷ lệ phục vụ nhu cầu. Đây là kết quả mô phỏng thăm dò, không phải năng lượng pin đo trực tiếp.

## Slide 53 — Trình tự demo khi bảo vệ

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Mở kiểm chứng gốc: Reactive ACO không chấm, Reserve Joint đạt 13/15 và Efficiency đạt 15/15. Chọn ba tab, sau đó so sánh cả 12 cấu hình ở synthetic và Intel Lab, rồi xuất CSV. Trong Báo cáo, mở mục Slide và kiểm chứng để xem tổng hợp tái lập, CSV nguồn Q1/Q2 và ZIP bằng chứng. Quay lại slide 54.

## Slide 54 — Trả lời các câu hỏi nghiên cứu

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Kết quả trả lời bốn câu hỏi với những giới hạn cụ thể. Giảm nguồn hoạt động có thể tiết kiệm năng lượng nhưng làm giảm độ phủ kết nối và nhu cầu được phục vụ. Benchmark cơ sở cho thấy mức tiết kiệm đáng kể, nhưng FND muộn không luôn kéo dài dịch vụ. Causal Efficiency ACO đạt các gate gốc, song đánh đổi trên holdout vẫn tồn tại.

## Slide 55 — Kết luận được hỗ trợ và giới hạn

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bằng chứng rõ nhất là sự đánh đổi đo được giữa dịch vụ và năng lượng; trong benchmark cơ sở, Causal Reserve Joint ACO giảm độ phủ ít hơn Causal Efficiency ACO. Nhóm chưa chứng minh tối ưu toàn cục, tuổi thọ pin thật hay ưu thế tuyệt đối. Hướng tiếp theo là hiệu chỉnh mô hình năng lượng, xét PDR biến đổi theo thời gian và tầng MAC, đồng thời thử các mạng triển khai độc lập.

## Slide 56 — Nghiên cứu gần đây: mở rộng đề tài

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Bài báo năm 2026 của Quan La Van và cộng sự kết hợp ACO, tìm kiếm cục bộ, điểm Steiner và tìm kiếm nhị phân cho k-coverage và k-connectivity. Kandasamy và Karuppusamy nghiên cứu định tuyến ACO có xét tuổi thọ. Đây là hướng mở rộng; demo chưa triển khai điểm Steiner, k-connectivity hay toàn bộ phương pháp của hai bài báo.

## Slide 57 — Khả năng tái lập và bài học nghiên cứu

*[Thao tác — bấm 3 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Lượt chạy lại trên Linux khớp 1.728 dòng benchmark Intel, 576 dòng lifetime, cùng 96 dòng Intel và 24 dòng synthetic 2×2. Thống kê holdout, CI ghép cặp và kiểm chứng gốc 13/15, 15/15 cũng khớp. Nhóm đã kiểm tra chín bài báo, gồm bảy Q1 và hai Q2 theo SJR. Kết quả hỗ trợ khả năng tái lập, không chứng minh ưu thế phổ quát. GUI và PowerPoint native trên Windows vẫn cần xác nhận.

## Slide 58 — Giả mã: định tuyến và chọn nguồn Intel

*[Thao tác — bấm 2 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Phụ lục này tóm tắt mã Intel thực tế. Nhóm khởi tạo pheromone, sinh 9 cây ở mỗi lượt trong 6 lượt, đánh giá điểm, bay hơi và gia cố cây tốt nhất lượt. Sau đó giữ quy tắc chính sách gốc nếu chọn chế độ đó; ở ma trận 2×2, tắt Greedy dùng tất cả nguồn tới được Sink, bật Greedy dùng tập chọn lọc. Tinh chỉnh tập nguồn bằng HC nếu bật, giữ các relay cần thiết rồi mô phỏng giao gói. Đây không phải thuật toán định tuyến đa đường tổng quát.

## Slide 59 — Kiểm chứng đã khóa: đủ 15 tiêu chí

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Phụ lục tái hiện đủ 15 tiêu chí của dashboard. Reactive ACO là đối chứng, không chấm. Causal Reserve Joint ACO trượt hai điều kiện: thay đổi tuyến thực và gói nhận trung bình. Causal Efficiency ACO đạt 15/15 trên tập kiểm chứng khóa tương ứng. Kết quả chỉ áp dụng cho chính sách synthetic gốc, không gán cho các tổ hợp Greedy và HC mới.

## Slide 60 — Tài liệu tham khảo Q1/Q2 (1/3)

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trang tài liệu đầu gồm các nghiên cứu nền tảng về ACO, triển khai có kết nối và tuổi thọ WSN. Ngày 02/12/2026 đã kiểm tra lại chín DOI và SJR. Q1, Q2 là quartile tạp chí theo lĩnh vực và năm SJR được ghi, không phải điểm chất lượng từng bài. CSV nguồn tài liệu có trong Báo cáo.

## Slide 61 — Tài liệu tham khảo Q1/Q2 (2/3)

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trang tài liệu thứ hai gồm nghiên cứu Binary ACO và Hill Climbing của Kurian, nghiên cứu định tuyến có xét năng lượng của Tawfeek và triển khai đa mục tiêu của Priyadarshi. Các phương pháp này tạo cơ sở cho từng thành phần của đề tài. Kết quả thực nghiệm của nhóm được lưu riêng trong CSV.

## Slide 62 — Tài liệu tham khảo Q1/Q2 (3/3)

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Trang tài liệu cuối gồm bài tổng quan WSN và hai nghiên cứu năm 2026. Các bài mới sử dụng xếp hạng SJR 2025 như ghi trên slide. Intel Berkeley Lab được liệt kê riêng là nguồn dữ liệu đo, không phải bài báo thuộc quartile tạp chí.

## Slide 63 — Xin cảm ơn và hỏi đáp

*[Thao tác — bấm 1 lần để hiện nội dung theo nhóm, sau đó bấm thêm 1 lần để chuyển slide. Không đọc phần này.]*

Tóm lại, nhóm đã xây dựng hệ thống so sánh ba chiến lược ACO với hai tùy chọn Greedy và Hill Climbing độc lập, đánh giá qua mô phỏng có kiểm soát và đầu vào mạng đo thực. Kết luận chính là phải xem xét đồng thời độ phủ, kết nối, năng lượng và dịch vụ. Nhóm xin cảm ơn thầy và các bạn đã lắng nghe, xin tiếp nhận câu hỏi và góp ý.

---

# Phần B. Kịch bản demo trực tiếp (sau slide 53)

Các thao tác trong **ngoặc vuông** là việc cần làm, không đọc thành lời. Thời lượng gợi ý 5–8 phút tùy thời gian chạy. Giữ nguyên cấu hình khi so sánh; nếu chạy lâu, chuyển sang trình bày CSV đã lưu và nói rõ đó là kết quả đã chạy trước.

## Chuẩn bị trước giờ bảo vệ

- Giải nén toàn bộ `ACO_WSN_DONG_BO_VI.zip`, chạy `START_FOR_ALL.bat` và mở dashboard. Không khởi tạo môi trường lần đầu ngay lúc thuyết trình. Theo hướng dẫn đi kèm, synthetic cần Python 3.11–3.14 và NumPy.
- Sau khi môi trường được tạo, đóng demo và chạy `KIEM_TRA_WINDOWS.bat`, kiểm tra log rồi mở lại demo. Kiểm tra F5 trong PowerPoint. Đây là bước cần làm trên máy Windows thực tế; không tuyên bố đã kiểm thử Windows nếu chưa chạy.
- Chuẩn bị slide 33, 49, 52, 53 và CSV `ACO_FACTORIAL_2X2.csv`, `INTEL_2X2_SUMMARY.csv`, `SYNTHETIC_FACTORIAL_2X2.csv`, `SYNTHETIC_2X2_COMPARISON.csv`, `VALIDATION_15_GATES.csv`, `HC_PAIRED.csv`, `HC_SYNTHETIC_PAIRED.csv`, `HC_LIFETIME_PAIRED.csv`, báo cáo PDF và ảnh kết quả. Giữ sẵn hai tab hoặc ghi kết quả HC OFF trước khi chạy HC ON.

## D1. Tổng quan và kiểm chứng gốc

**[Mở Phân tích kiểm chứng, bấm lần lượt ba tab và xem cột tương ứng được tô nổi. Reactive không chấm, Reserve Joint 13/15, Efficiency 15/15.]**

**[Mở Tổng quan → Điều kiện kiểm chứng → Đối chứng validation/holdout; bật Chế độ trình chiếu nếu cần.]**

“Đây là giao diện mô phỏng do nhóm xây dựng. Hệ thống so sánh đúng ba thuật toán: Reactive ACO, Causal Reserve Joint ACO và Causal Efficiency ACO. Bảng kiểm chứng đang hiển thị là kết quả đã khóa của chính sách gốc khi tắt cả hai mở rộng. Reactive ACO là đối chứng không chấm, Reserve Joint đạt 13/15, Causal Efficiency ACO đạt 15/15; đây không phải kiểm chứng mới cho Greedy hay HC, cũng không chứng minh thắng mọi chỉ tiêu.”

**[Trong Độ bao phủ theo từng seed, chọn Holdout, Sink-connected coverage, tùy chọn chồng 3 đường.]**

“Biểu đồ cho phép quan sát độ phủ theo từng seed của benchmark synthetic đã lưu. Nhóm tách kết quả đã lưu khỏi lần chạy trực tiếp để tránh nhầm giữa dữ liệu kiểm chứng và kết quả một seed mới.”

## D2. Synthetic 7×7 — Greedy OFF / HC OFF

**[Đến Chạy thử một topology mới. Chọn Seed 61000; Quy mô 7×7 · 48 sensor + Sink; Phân bổ tải Aggregate matched; Lưu lượng Tăng đột biến (Surge); Kịch bản Một relay bị lỗi; hai mục Greedy và Hill Climbing: Tắt · chính sách gốc. Bấm Chạy đối chứng 3 thuật toán.]**

“Ở đây nhóm sử dụng lưới 7 nhân 7 gồm 48 cảm biến và một Sink, chạy 44 vòng với lưu lượng tăng đột biến và một relay lỗi. Seed 61000 giúp tái lập cấu hình. Đầu tiên nhóm tắt cả Greedy và Hill Climbing để có kết quả đối chứng chính sách gốc. Mỗi chính sách sử dụng thông tin quan sát được để đưa ra quyết định.”

**[Sau khi có kết quả: ghi tổng năng lượng, gói giao và connected coverage cho cả ba; chọn chỉ số coverage, kéo Vòng xem lại hoặc bấm Phát lại 44 vòng; nếu cần bấm Tải CSV dữ liệu lần chạy.]**

“Thanh điều khiển cho phép xem lại từng vòng và quan sát mạng khi có lỗi. Độ phủ kết nối đo phần vùng giám sát có đường về Sink; số gói giao là kết quả truyền trong mô hình. Nhóm lưu lại số liệu trước khi bật tối ưu cục bộ.”

## D3. Synthetic 7×7 — đối chứng Greedy / HC độc lập

**[Chỉ đổi Hill Climbing (thăm dò) sang Bật · tối ưu cây định tuyến; giữ nguyên seed, tải và lỗi; chạy lại.]**

“Bây giờ nhóm chỉ bật Hill Climbing. Thuật toán thử đổi parent cục bộ, giữ nguyên lịch sensing, tránh chu trình, không tăng áp lực pin đỉnh và chỉ chấp nhận bước giảm năng lượng dự báo hợp lệ. Cả ba ACO, kể cả Reactive, được tối ưu khi bật HC; cấu hình tắt cả hai là đối chứng. Nhóm sẽ so sánh trực tiếp năng lượng, số gói giao và độ phủ của hai lượt.”

**[Đọc số đang hiển thị, không đọc số trung bình slide như kết quả seed 61000. Nếu có mục số bước cải thiện, chỉ rõ đây là số đổi parent, không phải số cảm biến giảm. Nếu không có cải thiện hoặc chỉ tiêu giảm, nêu đúng kết quả.]**

“Trong đối chứng HC trước đây (chỉ hai ACO tối ưu) của hai seed và hai kịch bản, mức tiết kiệm năng lượng synthetic còn nhỏ, khoảng 0,18–0,27%, và không quan sát thấy giảm giao gói trong các ca đó. Kết quả của seed trực tiếp có thể khác giá trị trung bình.”

**[Tại synthetic, tắt HC và bật Greedy; sau đó bật cả hai, hoặc bấm So sánh cả 12 cấu hình. So sánh mỗi họ với chính sách gốc của chính nó.]** Greedy chọn lại tập nguồn sensing, giữ vùng phủ kết nối và ít nhất 95% nhu cầu dự kiến của nguồn có tuyến. Mức giao gói thực tế có thể giảm.

## D4. Intel Lab — chính sách gốc và ACO thuần

**[Mở Intel Lab. Chọn 48 mote, seed 44053, 4 seed, PDR 0,12 và bán kính 4 m. Nếu muốn chạy chính sách cũ, tích Chính sách gốc rồi chạy. Sau đó bỏ tích, tắt cả Greedy và Hill Climbing, bấm Chạy ACO trên dữ liệu Intel Lab.]**

“Chính sách gốc vẫn được giữ. Trong thực nghiệm độc lập mới, khi hai công tắc đều tắt, cả ba họ ACO dùng toàn bộ nguồn có tuyến về Sink. Reactive ACO thuần làm đối chứng cho ba biến thể mở rộng của chính nó.”

## D5. Intel Lab — đối chứng thành phần

**[Chỉ bật Greedy rồi chạy. Chỉ bật Hill Climbing rồi chạy. Bật cả hai rồi chạy. Hoặc bấm So sánh cả 12 cấu hình và xuất CSV.]**

“Greedy chọn tập nguồn theo mục tiêu vùng phủ; Hill Climbing tinh chỉnh tập nguồn toàn bộ hoặc tập Greedy. Chỉ chấp nhận lời giải giữ độ phủ, ít nhất 95% giao gói kỳ vọng và giảm năng lượng kỳ vọng, tối đa 20 bước. Cần so sánh cả năng lượng, vùng phủ, số nguồn và tỷ lệ giao gói trên nhu cầu. Tiết kiệm năng lượng không đồng nghĩa dịch vụ luôn tốt hơn.”

## D6. ACO từng bước

**[Mở ACO từng bước, chọn Causal Reserve Joint ACO và 48 sensor + Sink; sử dụng seed 44053 nếu ô seed có sẵn; bấm Chạy và ghi lại 6 bước ACO; kéo Lượt cập nhật từ 1 đến 6.]**

“Trang này giúp quan sát quá trình tìm kiếm cây tuyến. Mỗi lượt ACO đánh giá 9 cây ứng viên, tổng cộng 6 lượt. Pheromone bay hơi theo hệ số 0,83 và cạnh trong cây tốt nhất lượt được cộng 1,3. Ta có thể xem cây tốt nhất đến bước đang xem và tiến triển điểm mục tiêu. Đây là phần trực quan ACO; việc kiểm tra Hill Climbing thực hiện ở trang Intel Lab riêng.”

## D7. Báo cáo và nghiên cứu tuổi thọ

**[Mở Báo cáo → tải CSV 12 cấu hình Intel, synthetic, bảng tổng hợp và bảng 15 điều kiện; mở CSV tuổi thọ HC và slide 48.]**

“Các kết quả được lưu dưới dạng CSV để có thể kiểm tra lại. Nghiên cứu tuổi thọ HC là thí nghiệm riêng với 48 lượt chạy, ngân sách pin giả định 12 mJ/nút, tối đa 120 vòng. Năng lượng giảm trong bốn nhóm chọn lọc, nhưng số vòng dịch vụ giảm ở ba nhóm. Do đó nhóm chưa khẳng định Hill Climbing luôn kéo dài tuổi thọ.”

**[Quay lại PowerPoint, tiếp tục slide 54.]**

“Phần demo đến đây kết thúc. Qua cả hai nhánh, nhóm đã chứng minh khả năng chạy và đối chứng phương pháp trên mô hình, đồng thời nhận diện được sự đánh đổi. Sau đây là kết luận và hướng phát triển.”

# Phần C. Câu hỏi phản biện nhanh

**1. Hill Climbing có thực sự được triển khai không?** Có. Trong Intel, HC tinh chỉnh tập nguồn đầy đủ hoặc tập nguồn Greedy; trong synthetic, HC tối ưu parent cục bộ. Cả ba họ, kể cả Reactive ACO, có thể bật HC trong ma trận 2×2 mới. Reactive chỉ giữ nguyên trong giao thức HC OFF/ON trước đây.

**2. Đây có phải Binary ACO + Hill Climbing của Kurian không?** Không. Bài báo là cơ sở tham khảo. Nhóm dùng cây tuyến ACO, Greedy và local search riêng; không tái lập kết quả bài báo.

**3. Vì sao ngưỡng 96%/87% mà độ phủ thực tế thấp hơn?** Đó là tỷ lệ trên hợp vùng phủ khả đạt, không phải toàn bộ miền 1.312 ô.

**4. Vì sao dùng 95% và 20 bước?** Là lựa chọn thiết kế để giới hạn đánh đổi giao gói kỳ vọng và thời gian tìm kiếm; chưa chứng minh là tối ưu, chưa phân tích độ nhạy đầy đủ.

**5. HC có bảo đảm không giảm gói giao không?** Không. Intel giữ ít nhất 95% lượng nhận kỳ vọng ban đầu; kết quả lấy mẫu thực tế vẫn có thể giảm. Các cặp synthetic HC-only trước đây không ghi nhận giảm gói; thực nghiệm 2×2 mới cho thấy gói nhận có thể giảm.

**6. Tại sao không chọn Causal Efficiency ACO cho mọi trường hợp?** Nó giảm tổng năng lượng nhưng có thể giảm độ phủ, lượng nhu cầu phục vụ và số vòng dịch vụ. Causal Reserve Joint ACO có mức đánh đổi khác; chọn theo yêu cầu ứng dụng.

**7. FND và tuổi thọ dịch vụ khác nhau thế nào?** FND là thời điểm nút đầu tiên hết pin. Tuổi thọ dịch vụ phụ thuộc cả độ phủ và giao gói. Nhiều nút còn pin không bảo đảm dịch vụ.

**8. Intel là dữ liệu thật hay mô phỏng?** Tọa độ, PDR và điện áp là đầu vào đo. Năng lượng, gói giao trong lượt mô phỏng và tuổi thọ là đầu ra mô hình, không phải số đo phần cứng.

**9. Kiểm chứng 15/15 có bao gồm HC mới không?** Không. Đây là giao thức khóa synthetic HC OFF. Thực nghiệm HC là đối chứng thăm dò riêng.

**10. Vì sao số liệu trên demo khác slide?** Slide benchmark gốc là trung bình nhiều seed và có trước tích hợp điện áp/HC. Demo một seed hiện tại dùng cấu hình riêng; so sánh OFF/ON phải giữ đầu vào giống nhau.

**11. Có chứng minh tối ưu toàn cục không?** Không. ACO và Hill Climbing là heuristic/metaheuristic; HC có thể dừng ở cực trị cục bộ hoặc do giới hạn bước.

**12. Hệ thống chạy Windows chưa?** Có file BAT và quy trình tự kiểm tra; kết quả đã kiểm thử trên Linux. Chỉ xác nhận Windows sau khi chạy kiểm tra thực tế trên máy bảo vệ.
