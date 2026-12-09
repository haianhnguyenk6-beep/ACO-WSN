# Intel Berkeley Research Lab — dữ liệu được tích hợp offline

- **Đã đóng gói:** 54 tọa độ sensor thật (`mote_locs.txt`); 2.970 cặp sender–receiver PDR có hướng được chuyển từ dữ liệu Intel Lab 2004 (`connectivity.txt`).
- Nguồn gốc: https://db.csail.mit.edu/labdata/labdata.html
- Mirror kiểm tra: https://github.com/AadishJ/IOT/blob/73706d86ec2abaed141f6773191bcef917f04922/data/real/connectivity.txt
- Tệp gốc có 1 dòng đặc biệt `0 31` không chứa PDR; bản đóng gói chỉ giữ 2.970 dòng có giá trị PDR, bao gồm các cặp self-link PDR=0, bộ đọc loại self-link khi định tuyến.
- **Lưu ý độ chính xác:** bản offline lượng tử hóa PDR thành q/65534 để phân phối gọn; sai số tuyệt đối tối đa ~7,63 × 10^-6 so với số thực gốc. Đây vẫn là PDR có nguồn từ phép đo nhưng **không phải tệp gốc byte-for-byte**. Có nút tải file chính thức nếu yêu cầu độ chính xác đầy đủ.
- `data.txt.gz` (~34 MB, thời gian, nhiệt độ, độ ẩm, ánh sáng, điện áp) **chưa được đóng gói**. Không cần tệp này cho benchmark ACO; chỉ cần để vẽ điện áp quan sát.
- Chỉ có tọa độ và PDR là dữ liệu thực. Sink 0 không có tọa độ đo, nên vị trí vẽ là minh họa. Coverage, packet delivery và mJ được tính bằng **mô hình**, không phải quan trắc trực tiếp.
- Kết quả benchmark mô phỏng cũ và validation đã khóa giữ nguyên, không dùng số liệu Intel để điều chỉnh.

Xem `PDR_PROVENANCE.json` để có hash, mirror và mô tả phép lượng tử hóa.
