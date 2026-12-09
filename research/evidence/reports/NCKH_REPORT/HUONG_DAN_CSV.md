# Bộ CSV dùng khi bảo vệ — Nhóm 12

Chỉ dùng các tệp sau trong bộ nộp chính. Các CSV cũ giữ nguyên giá trị; các bảng tổng hợp mới được tính từ CSV đã lưu. Không trộn các giao thức.

| Tệp | Nội dung | Slide | Cách đọc |
|---|---|---|---|
| `RAW_3_ACO.csv` | Benchmark Intel chính sách gốc HC OFF | 34–40 | 1728 dòng; lọc holdout, base, motes=48 |
| `THONG_KE_HOLDOUT_3_ACO.csv` | Mean/SD/CI 95% | 35–41 | 108 dòng; coverage và delivery ở đơn vị % theo metric |
| `CI_GHEP_CAP_3_ACO.csv` | Hiệu ghép cặp và CI | 41 | 72 dòng; ứng viên trừ Reactive |
| `LIFETIME_RAW_3_ACO.csv` | Tuổi thọ gốc | 45–47 | 576 dòng; pin giả định |
| `LIFETIME_SUMMARY_3_ACO.csv` | Tổng hợp tuổi thọ gốc | 47 | 72 dòng |
| `HC_PAIRED.csv` | Intel HC OFF/ON cũ | 42–43 | 48 cặp; không phải factorial |
| `HC_SYNTHETIC_PAIRED.csv` | Synthetic HC OFF/ON cũ | 33 | 12 cặp |
| `HC_LIFETIME_PAIRED.csv` | Tuổi thọ Intel HC OFF/ON | 48 | 24 cặp; chưa đủ 12 cấu hình |
| `ACO_FACTORIAL_2X2.csv` | Intel 12 cấu hình | 51–52 | 96 dòng; 48/54 mote × 4 seed × 12 |
| `INTEL_2X2_SUMMARY.csv` | Tổng hợp Intel 12 cấu hình | 51–52 | 24 dòng; mean và hiệu so với ACO cùng họ |
| `SYNTHETIC_FACTORIAL_2X2.csv` | Synthetic 12 cấu hình | 21, 53 | 24 dòng; hai ca thử 5×5, 7×7 |
| `SYNTHETIC_2X2_COMPARISON.csv` | So sánh synthetic cùng họ | 21, 53 | 24 dòng; hiệu với chính sách gốc |
| `VALIDATION_15_GATES.csv` | Bảng 15 điều kiện đã khóa | 49, 59 | 15 dòng; Reactive không chấm |
| `LOCKED_RESERVE_VALIDATION_PAIRS.csv` | Ghép cặp synthetic đã khóa; RESERVE VALIDATION | 49–50, 59 | 24 dòng; trích xuất cột baseline và ứng viên; không đổi tệp niêm phong |
| `LOCKED_RESERVE_HOLDOUT_PAIRS.csv` | Ghép cặp synthetic đã khóa; RESERVE HOLDOUT | 49–50, 59 | 36 dòng; trích xuất cột baseline và ứng viên; không đổi tệp niêm phong |
| `LOCKED_EFFICIENCY_VALIDATION_PAIRS.csv` | Ghép cặp synthetic đã khóa; EFFICIENCY VALIDATION | 49–50, 59 | 24 dòng; trích xuất cột baseline và ứng viên; không đổi tệp niêm phong |
| `LOCKED_EFFICIENCY_HOLDOUT_PAIRS.csv` | Ghép cặp synthetic đã khóa; EFFICIENCY HOLDOUT | 49–50, 59 | 36 dòng; trích xuất cột baseline và ứng viên; không đổi tệp niêm phong |

Tỷ lệ trong CSV raw thường là 0–1; cột có hậu tố `_pct` là %. `_pp` là điểm phần trăm. Với Excel, chọn Data → From Text/CSV, UTF-8, delimiter comma, decimal point. Các khóa algorithm nội bộ giữ nguyên để tái lập; reactive_aco = Reactive ACO, reserve_joint_aco = Causal Reserve Joint ACO, efficiency_aco = Causal Efficiency ACO.

Các tệp LOCKED_* là bản trích xuất đọc được từ dữ liệu cặp đã khóa, không thay thế tệp gốc. Không coi 15/15 là kiểm chứng của 12 cấu hình.
