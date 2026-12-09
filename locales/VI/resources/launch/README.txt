ACO–WSN — BẢN NỘP CUỐI KỲ · 57 SLIDE
1. Giải nén ZIP, chạy START_FOR_ALL.bat. Mặc định không hỏi chứng chỉ/Catalog: mở backend HTTP và PowerPoint. Python 3.11–3.14 + NumPy cần cho Synthetic; thiếu Python sẽ mở slide và kết quả lưu.
2. Nếu muốn Embedded, chạy Bai_Lam/SETUP_EMBEDDED_ONCE.bat; xác nhận cài phụ thuộc và tin chứng chỉ localhost nếu đồng ý. Lần sau START_FOR_ALL tự dùng TLS nếu đã tin cậy.
3. Lần đầu: chia sẻ RIÊNG thư mục Bai_Lam\Office_Addin\Catalog cho tài khoản mình (Properties > Sharing > Share). Gõ đường dẫn UNC thực tế khi launcher hỏi, xác nhận đăng ký, hoặc vào PowerPoint > File > Options > Trust Center > Trusted Add-in Catalogs > Add catalog, Show in Menu. Không tắt chính sách an toàn Office. Nếu bị chặn, dùng trình duyệt.
4. Đóng/mở PowerPoint; chọn slide 41 > Home/Insert > Add-ins > Advanced/My Add-ins > Shared Folder > ACO WSN Live VI. Chèn vào vùng 0.66,1.89,12.01,4.38 inch; lưu Ctrl+S. Cần chèn một lần trên máy Windows, không có sẵn đối tượng Add-in trong PPTX. F5/Shift+F5; nếu Office chỉ hiển thị ảnh hoặc chặn localhost, bấm Demo thật/trình duyệt.
5. Slide 37/42/56: tài liệu theo từng phần; 39: animation, 40: video, 41: live demo. Giữ cửa sổ server mở. Ctrl+C dừng server. Không cần chạy BAT khác. Chứng chỉ có hạn 90 ngày; nếu hết hạn, gỡ đúng chứng chỉ cũ trong Current User Trusted Root, xóa Local_TLS rồi chạy lại. Không bỏ qua lỗi TLS. Có thể gỡ Catalog trong Trust Center.
6. Kết quả khóa Synthetic/Intel ngắn hạn giữ nguyên. Lifetime đã hiệu chỉnh. 15/15 là validation khóa chính sách gốc, không phải kiểm chứng mọi cấu hình. Bản này chưa được chạy thử PowerPoint Windows.

KIỂM TRA TÁI LẬP — 08/12/2026
V105/V113: 120/120 topology validation+holdout khớp; giữ nguyên seal. Intel: cấu hình lịch sử không nạp điện áp khớp 2400/2400 dòng (480 lượt x 5 phương pháp). Cấu hình live có điện áp: 521/2400 dòng khác vì đầu vào khác. Đối chiếu Lifetime trước hiệu chỉnh: 720/720 dòng (lịch sử); Intel factorial 96/96 dòng. Không chạy lại calibration hoặc các version trung gian.
Chỉ kiểm tra trên Linux, chưa chạy PowerPoint Windows. Slide 40 có video MP4 nhúng; nút minh họa cần START_FOR_ALL. Slide 41 mở live qua localhost và nhảy nội bộ đến bảng lưu slide 48. Đặt PPTX ở đâu cũng được; backend cần ZIP giải nén đầy đủ. Embedded cần chèn Add-in một lần. Không thay đổi bảo mật Office.


HIỆU CHỈNH LIFETIME — 960 lượt: 240 development, 720 holdout; 555 lượt đổi số vòng dịch vụ. Không đổi seed, protocol, FND, số gói nhận, năng lượng. Slide 53: 80,75 / 88,00 / 71,67 vòng. Báo cáo Word/PDF/slide cũ là lịch sử trước hiệu chỉnh; sử dụng slide 57 và CSV/HTML đã sửa. Reproduction/Lifetime_Historical giữ số liệu cũ.
Benchmark Replay ở slide 41 /add-in: chọn Intel 48/54 hoặc Synthetic 5×5/7×7, chọn Benchmark Replay, bật/tắt Greedy/HC và bấm chạy. Intel lấy trung bình 4 seed 44053–44056; Synthetic dùng seed 44053/61000. Kết quả API mới khớp 48/48 hàng mỗi ngôn ngữ trong sai số làm tròn.
Windows Office chưa được kiểm thử; chèn Add-in một lần vẫn bắt buộc.
