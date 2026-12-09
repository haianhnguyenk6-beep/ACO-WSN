# V113 — INTEGRITY / REPRODUCIBILITY

- Frozen V110 source seal được kiểm tra mỗi lần thực thi, cùng mã nguồn chính sách V111–V113, simulator và study driver.
- V113 dùng đúng 15 gate V105/V110, không nới lỏng ngưỡng, không thay đổi vật lý của V69, không đổi mô hình sensing cost, không bỏ gói latent bị giữ.
- Phân chia development 45000…, calibration 45400…, validation 46000…, holdout 47000…, khác biệt rõ và không giao nhau với các seed V110 source.
- Mã nguồn và protocol được khóa SHA-256 trước khi bắt đầu calibration; validation và selection bị niêm phong trước holdout. Các phần việc UI/tài liệu được tạo sau khi seal, không ảnh hưởng đến policy hash.
- Study driver giữ namespace metric `v110_*` của bộ đối chứng legacy cho **ứng viên V113**; công khai mapping thay vì mập mờ. Không dùng holdout để tune sau khi xem kết quả.
- Kiểm chứng: `python -m v113_study verify`, `python -m pytest -q tests/test_v113.py`, so sánh cặp gói/lịch lỗi qua `v113_study.evaluate`.
- Hạn chế: đây là synthetic simulation, không kiểm nghiệm thiết bị thật, hiện không có test HTTP tự động nếu Flask chưa cài. CI bootstrap trên mạng có lỗi và không đảm bảo tổng quát hóa ngoài simulator.
