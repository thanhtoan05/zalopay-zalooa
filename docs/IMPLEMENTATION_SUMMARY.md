# Tóm tắt phần đã làm

## Phần chủ shop

- Bỏ Tin nhắn, Báo cáo và Cài đặt. Báo cáo, tên shop, link và QR chuyển vào Tổng quan.
- Ô hoa hồng tính ngay khi nhập, theo đúng hàm dùng để tính tiền.
- Chi trả có công tắc tự động, mặc định tắt. Mỗi cộng tác viên chỉ được chi một lần cho mỗi khoản đến hạn.
- Hoa hồng tính theo phần trăm lũy tiến hoặc số tiền cố định mỗi đơn.
- Tổng quan cảnh báo khi tỷ lệ cấn trừ vượt 8%.
- Một shop có nhiều chương trình, mỗi chương trình có sản phẩm, biểu, thời gian giữ, ngày chi, ngưỡng cảnh báo và thuế riêng.

Chủ shop không còn trả lời tin nhắn nên khung chat của khách bỏ ô nhập chữ. Tin cũ vẫn còn. Nút Quan tâm và tin quảng cáo của shop cũng đã bỏ. Cộng tác viên không xem tin nhắn giữa shop và khách, chỉ theo dõi đơn trong mục Hoa hồng.

## Phần cộng tác viên, người mua, tuân thủ

- Cộng tác viên tham gia bằng lời mời hoặc mã, xác thực danh tính (mô phỏng), đồng ý riêng hai nội dung, nhận link có chữ ký và QR tải được.
- Cộng tác viên rút lại được đồng ý chia sẻ dữ liệu; khi đó họ rời chương trình, hoa hồng đã có vẫn được chi.
- Người mua mở link chỉ thấy hàng đã duyệt của chương trình. Hàng bị gỡ hoặc chương trình đã dừng thì không tạo được đơn. Mã cộng tác viên sai hoặc link bị sửa thì vẫn mua được, đơn không tính hoa hồng cho ai.
- Bộ phận tuân thủ duyệt, từ chối, yêu cầu bổ sung, gỡ sản phẩm, khóa chương trình, xem khiếu nại, xuất CSV.

## Mã nguồn

| File | Thay đổi |
|---|---|
| `tai_chinh.py` | Mới: công thức CT 2.1–2.10 |
| `di_tru.py` | Mới: thêm bảng và cột cho dữ liệu cũ |
| `kiem_duyet.py`, `trang/tuan_thu.py`, `templates/tuan_thu/` | Mới: kiểm duyệt |
| `du_lieu_demo.py`, `anh_mau/` | Mới: Nhà Sách Hạ An và ảnh vẽ cho sản phẩm |
| `mo_hinh.py`, `nghiep_vu.py`, `nap_du_lieu.py`, `app.py`, `trang/` | Sửa |
| `templates/`, `static/` | Sửa giao diện |
| `kiem_thu/` | Thêm `test_tai_chinh.py`, `test_dac_ta.py`, `test_di_tru.py`, `test_bo_sung.py` |

## Dữ liệu

- Lần chạy đầu sau khi cập nhật, web tự thêm bảng và cột còn thiếu. Với SQLite, web chép một bản `*.truoc_di_tru_*.db` trước khi sửa. Với PostgreSQL thì không tự sao lưu.
- Dữ liệu cũ của mỗi shop được gắn vào một chương trình. Sản phẩm cũ được coi là đã duyệt.
- Bản ghi hoàn tiền, điều chỉnh, kiểm duyệt, đồng ý và nhật ký không sửa, không xóa được từ web. Ngoại lệ là lệnh đặt lại dữ liệu mẫu và nút Về ngày đầu, chỉ tác động shop mẫu.

## Mô phỏng

Thanh toán, hoàn tiền, chuyển hoa hồng, xác thực danh tính và khung chat Zalo OA. Web không gọi dịch vụ của Zalo hay ZaloPay.

## Giới hạn

- Render miễn phí không có bộ hẹn giờ. Khoản chi tự động được ghi nhận ở lần mở web đầu tiên sau ngày chi.
- Danh mục từ khóa kiểm duyệt do nhóm đặt, không thay cho danh mục pháp lý. Web không khẳng định là đã tuân thủ pháp luật.
- Các số cần nhóm xác nhận nằm trong [FINANCIAL_LOGIC.md](FINANCIAL_LOGIC.md).
