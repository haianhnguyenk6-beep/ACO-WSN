# V113 – VALIDATION REPORT (Frozen V69 comparator)

## Phạm vi và quyết định

**15/15 điều kiện validation đã đạt trên 24 topology**, chọn `v113_connected_spare_aco` trước khi mở holdout. Đây là **mô phỏng tổng hợp**, không phải thí nghiệm cảm biến vật lý, không chứng minh ưu thế thống kê cho mọi đại lượng và không bảo đảm độ bền ngoài phân phối thí nghiệm.

- Tập phát triển V111–V113: 24 topology, seed 45000–45223; các vòng V111 (10/15), V112 (11/15), V113 (15/15) được dùng để phát triển **trước** validation.
- Calibration (chỉ audit, không fit lại tham số): 18 topology, seed 45400… theo sơ đồ 4×4 / 5×5 / 6×6 và hai tải.
- Validation độc lập: 24 topology, 18 mạng có lỗi, 44 vòng/topology.
- Holdout độc lập sau khi khóa lựa chọn: 36 topology, 24 mạng có lỗi, 44 vòng/topology. Kết quả này không được dùng để chỉnh tham số.
- Tất cả arm có cùng seed, lịch phát gói, lịch lỗi relay và hạch toán pin/sensing. Chính sách chỉ thấy prefix traffic đã hoàn tất, pin và lỗi quan sát được. Nhu cầu tiềm ẩn của sensor tạm ngủ vẫn bị tính là không phục vụ.
- Các điều kiện và tiêu chuẩn so sánh giữ nguyên từ V105/V110, theo `outputs_v113/protocol.json`, `selection.json` và `validation_gates.csv`.

## Bảng trên các mạng có lỗi (trung bình)

| Chỉ số | Validation V69 | Validation V113 | Holdout V69 | Holdout V113 |
|---|---:|---:|---:|---:|
| Gói nhận sau lỗi | 146.444444 | 146.444444 | 153.083333 | 152.916667 |
| Năng lượng/gói (mJ) | 0.2618881 | 0.2617597 | 0.2701169 | 0.2696416 |
| Tổng năng lượng sau lỗi (mJ) | 35.1993815 | 35.1872557 | 37.6204542 | 37.5045286 |
| Vòng service ≥75% | 12.833333 | 12.833333 | 12.541667 | 12.583333 |
| Connected coverage | 0.4864774 | 0.4868079 | 0.4714513 | 0.4707548 |
| Joint service+coverage rounds | 11.888889 | 11.888889 | 11.625000 | 11.625000 |
| **Sensing coverage (không chỉ connected)** | **0.7791295** | **0.7741964** | **0.7670509** | **0.7620191** |

**Validation:** 6 lần đổi parent-route thật, 104 sensor-round ở chế độ source/sensing-off, 165 wake interventions, 77 early wake rounds. Các cặp không suy giảm: delivery 18/18, connected coverage 18/18, joint 18/18. Tổng withheld offered trên mạng lỗi chiếm 0.7497% (ngưỡng 1.2%).

**Holdout:** 12 lần đổi parent-route thật, 151 sensor-round sensing-off, 187 wake interventions, 82 early wake rounds. Các cặp không suy giảm: delivery 22/24, connected coverage 22/24, joint 24/24. Tổng withheld offered 0.57683%.

## Bootstrap 95% CI cho hiệu V113 – V69 (trên các topology lỗi)

| Hiệu | Validation | Holdout |
|---|---|---|
| Gói nhận sau lỗi | [0, 0] | [-0.4583333, 0] |
| Năng lượng/gói (mJ) | [-0.0002787, 0.0000560] | [-0.0034281, 0.0018595] |
| Tổng năng lượng (mJ) | [-0.0206667, -0.0009478] | [-0.3982149, 0.0703012] |
| Connected coverage | [0, 0.0009915] | [-0.0029248, 0.0007320] |

Bootstrap là trên mạng có lỗi; không nên diễn giải là bằng chứng thống kê cho hệ thống thực tế. Các CI năng lượng/gói trên cả hai split đều chứa 0.

## Điều quan trọng về trade-off

- **Gate thành công không đồng nghĩa tất cả đại lượng đều tốt hơn.** V113 chỉ cho phép một lần đổi parent-route gần đồng chi phí năng lượng trên các mạng nhỏ, ưu tiên bảo toàn các đường khả dụng; nhiều trường hợp routing giống V69.
- Nguồn đã **mất đường về Sink** có thể được tắt chức năng sensing theo chu kỳ 3 vòng để tiết kiệm chi phí sensing; radio/relay vẫn có thể hoạt động, và các gói mà sensor chưa gửi vẫn được tính đầy đủ trong mẫu số. Tuy nhiên **sensing coverage tổng thể giảm** ~0.005 (khoảng 0.5 điểm phần trăm), trong khi connected coverage vẫn đáp ứng gate. Đây là **hạn chế thực tế**, không nên che giấu trong báo cáo.
- Holdout có trung bình gói nhận và connected coverage hơi thấp hơn V69. Việc giảm năng lượng trung bình ở holdout không đủ để khẳng định thắng về thống kê, vì CI hiệu năng lượng chứa 0.
- Kết quả 15/15 là một **mốc validation đúng các điều kiện đã định**, không phải chứng nhận Q1/Q2, tối ưu Pareto toàn cục, hay tăng tuổi thọ mạng ngoài thực địa.

## Tính toàn vẹn / tái lập

- `outputs_v113/protocol.json`: split, tham số V113, gate 15 mục, SHA-256 mã nguồn và checkpoint V110.
- `outputs_v113/validation_seal.json`: niêm phong các tệp calibration, protocol, validation và selection **trước** holdout.
- `outputs_v113/validation.json`, `holdout.json`, `*_pairs.csv`, `validation_gates.csv`: dữ liệu bằng chứng và các cặp đối chứng.
- `python -m v113_study verify`: xác minh source seal, code hash, split, validation seal và lựa chọn.
- `python -m pytest -q tests/test_v113.py`: kiểm tra cấu trúc, accounting, tính lặp và causality. Kiểm tra Flask HTTP chỉ chạy khi cài Flask.

**Lưu ý namespace:** Thư viện đánh giá kế thừa dùng nhãn khóa `v110_*` bên trong các CSV/JSON để đảm bảo so sánh nguyên vẹn 15 điều kiện cũ. Trong `outputs_v113`, các khóa `v110_*` đại diện **chính sách V113 đã mô phỏng qua `v113_simulator.py`**, không phải bản V110 cũ. Dashboard đổi nhãn rõ thành V113. Bản V110 thật vẫn có thể xem độc lập tại `outputs_v110`.
