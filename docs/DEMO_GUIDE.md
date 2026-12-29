# Kịch bản trình bày

Mọi người, đơn hàng và tiền đều là mô phỏng.

## Chuẩn bị

```powershell
.venv\Scripts\python nap_du_lieu.py --dat-lai-demo
.venv\Scripts\python app.py
```

Lệnh đầu đưa bốn shop mẫu về trạng thái ban đầu và hỏi lại trước khi làm (gõ `DAT LAI`). Shop và tài khoản tự tạo được giữ nguyên.

Mở http://127.0.0.1:5000. Mỗi vai cần một phiên đăng nhập riêng, nên dùng nhiều hồ sơ trình duyệt hoặc cửa sổ ẩn danh. Mật khẩu trùng tên đăng nhập.

| Tài khoản | Vai trong kịch bản |
|---|---|
| `haan` | Chủ Nhà Sách Hạ An |
| `tuanthu` | Bộ phận tuân thủ |
| `khach13` | Người đăng ký làm cộng tác viên |
| `khach14` | Người mua |
| `demo02` | Cộng tác viên đang có doanh số 35 triệu |

Ngày của shop bắt đầu từ 30/11/2026 và chỉ tiến. Muốn làm lại, bấm **Về ngày đầu**: shop đang mở trở về dữ liệu ban đầu. Làm các bước theo đúng thứ tự.

## Luồng chính, khoảng 10 phút

**1. Tính hoa hồng (`haan`).** Mở **Hoa hồng**. Doanh thu 35.000.000 cho hoa hồng 2.600.000đ. Sửa thành 29.000.000, kết quả đổi ngay thành 2.020.000đ. Đổi **Cách tính** sang *Số tiền cố định mỗi đơn* để xem cách còn lại. Chưa bấm Lưu.

**2. Tạo chương trình (`haan`).** Bấm **Tạo chương trình**, đặt tên "Combo đầu năm học", chọn *Bàn học gấp gọn* và *Vở ô ly 10 quyển*, bấm **Lưu chương trình**. Bàn học đã đạt kiểm duyệt nên chương trình hoạt động ngay; vở vẫn chờ duyệt. Chép mã chương trình.

**3. Kiểm duyệt (`tuanthu`).** Mở *Vở ô ly 10 quyển*, xem thông tin rồi bấm **Duyệt**.

**4. Tham gia (`khach13`).** Vào **Cộng tác**, nhập mã chương trình. Web yêu cầu xác thực danh tính; đây là bước mô phỏng, không nhập giấy tờ. Tích riêng hai ô đồng ý, bấm **Tham gia**. Chép link bán hàng.

**5. Mua hàng (`khach14`).** Mở link, bấm **Xem hàng**, chọn *Bàn học gấp gọn*, **Mua ngay**, trả bằng Ví ZaloPay. Người mua không thấy bước nào về cộng tác viên.

**6. Xem hoa hồng (`khach13`).** Đơn đã có. Hoa hồng 59.520đ ở trạng thái Chờ xác nhận. Không có tên người mua.

**7. Hoàn trong thời gian giữ (`haan`).** Mở đơn vừa rồi, xác nhận đã giao, **Nhập số tiền hoàn**, chọn **Toàn bộ**, xem thay đổi rồi xác nhận. Hoa hồng về 0đ và không có khoản cấn trừ.

**8. Hoàn sau thời gian giữ (`haan`, `demo02`).** Trước khi hoàn, `demo02` có doanh số 35.000.000đ và hoa hồng 2.600.000đ. `haan` vào **Đơn hàng**, mở đơn `HA0021` giá 6.000.000đ và hoàn toàn bộ. `demo02` tải lại trang: doanh số 29.000.000đ, cấn trừ −580.000đ, còn 2.020.000đ.

**9. Chi trả tự động (`haan`).** Vào **Chi trả**, bấm **Tới ngày chi**, bật **Tự động chi khi đến ngày**. Web ghi nhận chi 4.020.000đ cho hai người: HAAN02 2.020.000đ và HAAN03 2.000.000đ. HAAN05 còn âm 500.000đ nên không được chi, số này chuyển sang kỳ sau.

**10. Lợi nhuận (`haan`).** Mở **Tổng quan**, chọn kỳ 11/2026. HAAN03 có biên 3,55%, dưới ngưỡng 10%. HAAN04 có biên "Không xác định" vì đơn đã hoàn hết.

## Tình huống có sẵn

| Muốn cho xem | Vào đâu |
|---|---|
| Sản phẩm thiếu thông tin, bị từ chối, bị gỡ | `haan`, Sản phẩm: *Bút máy luyện chữ*, *Sổ tay đầu tư tiền ảo*, *Bộ thẻ học chữ* |
| Chương trình đã ngừng, đang chờ duyệt | `haan`, Hoa hồng: *Đồ trang trí bàn học*, *Đèn và vở học sinh* |
| Chưa khai giá vốn | `haan`, Tổng quan, chọn *Đồ trang trí bàn học* |
| Đơn thanh toán lỗi, đơn hủy | `haan`, Đơn hàng |
| Thanh toán thất bại | Người mua bật *Giả lập thanh toán thất bại* ở màn thanh toán |
| Cộng tác viên đã rời còn số dư âm | `haan`, Cộng tác viên, `HAAN05` |
| Nhật ký và xuất CSV | `tuanthu`, Nhật ký |

## Khi bị hỏi

- **Có nối ZaloPay thật không?** Không. Thanh toán, hoàn tiền, chi hoa hồng và xác thực danh tính đều là mô phỏng.
- **Kiểm duyệt có tự động không?** Web chỉ gợi ý theo từ khóa và nhóm hàng. Người duyệt quyết định.
- **Mức phí lấy từ đâu?** Là số giả định, sửa được trong mục Hoa hồng.
- **Vì sao không hiện hoa hồng từng đơn cho CTV?** Vì hoa hồng lũy tiến theo cả kỳ, một đơn bị hoàn làm phần chia của đơn khác thay đổi.
