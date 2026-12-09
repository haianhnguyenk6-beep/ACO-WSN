**CHÚ Ý: Đây là hướng dẫn lịch sử. Mở demo hiện hành ở thư mục gốc bằng `START_FOR_ALL.bat`.**

# DEMO VÀ HỒ SƠ THỰC NGHIỆM NCKH - ACO/WSN (INTEL BERKELEY LAB)

## Mở ngay trên Windows
- Giải nén toàn bộ ZIP.
- Nháy đúp `MO_DEMO_VA_BAO_CAO.bat`: mở báo cáo thực nghiệm đã tạo và dashboard ACO.
- Hoặc chỉ mở `NCKH_REPORT/INDEX.html` để xem kết quả và biểu đồ offline.
- Tài liệu sẵn dùng: `NCKH_REPORT/BAO_CAO_NCKH_ACO_WSN_INTEL_LAB.docx`, `.pdf` và `NCKH_REPORT/SLIDE_BAO_CAO_NCKH_ACO_WSN.pptx` (8 slide).
- **Không cần NumPy/Flask ở chế độ Intel Lab**, chỉ cần Python 3.11–3.14 nếu muốn chạy lại demo hoặc benchmark.

## Chạy lại bài thực nghiệm NCKH từ đầu
- Nháy đúp `CHAY_LAI_TOAN_BO_NCKH.bat`.
- Hoặc Terminal: `python paper_research.py --mode full`.
- Kiểm thử ngắn bằng `python paper_research.py --mode smoke --out NCKH_SMOKE` (không đè kết quả chính).
- Xem `NCKH_REPORT/INDEX.html`, số liệu nguyên thủy `NCKH_REPORT/RAW_RESULTS.csv`, thống kê và CI `NCKH_REPORT/SUMMARY.json`, biểu đồ trong `NCKH_REPORT/FIGURES`.

## Tên thuật toán & đối chứng
- Reactive ACO
- Causal Reserve Joint ACO
- Causal Efficiency ACO
- Dijkstra All-On (**baseline không dùng ACO**)
- Greedy Coverage + Dijkstra (**baseline không dùng ACO**)

## Phạm vi kết luận NCKH
1. 54 tọa độ mote + directed PDR đo trong Intel Lab năm 2004 (lượng tử hóa 16-bit để chạy offline).
2. Kết quả coverage (đĩa cảm nhận), kết quả gói nhận (Monte Carlo) và năng lượng mJ là **MÔ HÌNH**, không phải thực đo.
3. Độ phủ connected và sensing có thể bằng nhau bởi vì thuật toán chỉ bật nguồn mote có đường đến Sink.
4. Các seed là lặp lại ngẫu nhiên trên **cùng một topology thực**, không chứng minh hiệu quả trên nhiều triển khai ngoài hiện trường.
5. Tệp đo điện áp `data.txt.gz` đã kèm ZIP; đây là điện áp thực, không phải năng lượng mJ đo thật: không suy ra tuổi thọ mạng/pin trong thực tế.
6. Kết quả NCKH trên Intel Lab không làm thay đổi benchmark/validation lịch sử V113 trên mạng tổng hợp.

## Thiết kế thực nghiệm đóng băng trước khi chạy
- Xem `PROTOCOL_LOCK.json`: 48/54 motes, 3 kịch bản, 16 seed calibration, 32 seed validation, 48 seed holdout.
- 24 vòng/lượt, 5 phương pháp; cùng các tham số vật lý mô hình và PDR thực đo.
- CI hiệu số hai phương pháp dùng bootstrap 2.500 lần theo **cặp seed**.
- Không điều chỉnh tham số/tiêu chí sau khi xem holdout.

## Nguồn khoa học
- Intel Berkeley Research Lab Data, original: https://db.lcs.mit.edu/labdata/labdata.html
- Intel PDR mirror & exact blob hash in `data/intel_lab/PDR_PROVENANCE.json`
- Lin et al., Ant colony optimization and WSN lifetime, IEEE TSMC, 2012, https://eprints.gla.ac.uk/51335/
- Optimizing Coverage in WSNs: Binary Ant Colony Algorithm with Hill Climbing, Applied Sciences, 2024, https://www.mdpi.com/2076-3417/14/3/960

## Kiểm thử
`python -m unittest discover -s tests -v`

## Các giới hạn bắt buộc nhắc khi bảo vệ
- Chưa có kiểm chứng hiện trường độc lập, chưa đo năng lượng thật.
- Mô hình PDR tĩnh, không phản ánh fading/nhiễu theo thời gian.
- Baseline tự triển khai, cần so sánh thêm các mô hình Q1/Q2 triển khai chuẩn hóa nếu muốn gửi bài báo.
- Mô phỏng theo seed **không phải** thu thập thêm dữ liệu thực.

## BỔ SUNG: Nghiên cứu tuổi thọ pin từng sensor (mô phỏng phản thực tế)

- Mở nhanh báo cáo và demo: `MO_DEMO_NCKH_MO_RONG.bat`.
- Xem kết quả offline: `LIFETIME_REPORT/INDEX.html` (không cần Python).
- Tái lập: `CHAY_LAI_MO_PHONG_TUOI_THO.bat` hoặc `python lifetime_study.py --mode full --out LIFETIME_REPORT`.
- Dữ liệu: `LIFETIME_REPORT/LIFETIME_RAW.csv` (960 dòng), `LIFETIME_SUMMARY.csv`, `PAIRED_CI.json` và biểu đồ trong `FIGURES/`.
- Protocol trước khi chạy: `LIFETIME_PROTOCOL_LOCK.json`; 48/54 sensor, 3 kịch bản, 2 ngân sách pin, seed 4 phát triển + 12 holdout, 5 thuật toán, 120 vòng.
- Thử nghiệm hiện trường **CHƯA THỰC HIỆN**. Quy trình và CSV trống: `FIELD_PROTOCOL/THI_NGHIEM_THUC_DIA.md` và `POWER_TRACE_TEMPLATE.csv`.
- Khi có CSV dòng/áp đo thật: `python calibrate_power.py --trace <ten-file-csv> --output MEASURED_POWER_SUMMARY.json`.
- **Quan trọng:** FND và tuổi thọ dịch vụ là số vòng mô hình, **không** tương đương giờ/ngày vận hành; các ngưỡng pin 6/12 mJ không được hiệu chuẩn phần cứng.
