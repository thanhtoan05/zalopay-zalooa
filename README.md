# Split-Pay

Web bán hàng mô phỏng có chia hoa hồng cho cộng tác viên. Bài tập nhóm môn FIN122A. Tài khoản, tiền và đơn hàng đều là mô phỏng, không kết nối Zalo hay ZaloPay.

- **Khách:** mua hàng qua trang shop hoặc link của cộng tác viên, xin hoàn tiền.
- **Cộng tác viên:** nhận link và mã QR, theo dõi hoa hồng và chi trả.
- **Chủ shop:** quản lý sản phẩm, đơn hàng, cộng tác viên, mức hoa hồng, chi trả và báo cáo lợi nhuận.

## Chạy thử (Windows, Python 3.11)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python nap_du_lieu.py
.venv\Scripts\python app.py
```

Mở http://127.0.0.1:5000.

## Tài khoản dùng thử

Mật khẩu trùng với tên đăng nhập.

| Tên đăng nhập | Mật khẩu | Vai |
|---|---|---|
| `lananh` | `lananh` | Chủ Shop mỹ phẩm Lan Anh |
| `mint` | `mint` | Chủ Shop thời trang Mint |
| `nhatminh` | `nhatminh` | Chủ Shop gia dụng Nhật Minh |
| `ctv01` | `ctv01` | CTV của Shop mỹ phẩm Lan Anh |
| `ctv02` | `ctv02` | CTV của Shop gia dụng Nhật Minh |
| `ctv03` | `ctv03` | CTV của Shop mỹ phẩm Lan Anh |
| `ctv04` | `ctv04` | CTV của Shop thời trang Mint |
| `ctv05` | `ctv05` | CTV của Shop thời trang Mint |
| `ctv06` | `ctv06` | CTV của Shop gia dụng Nhật Minh |
| `ctv07` | `ctv07` | CTV của Shop mỹ phẩm Lan Anh |
| `ctv08` | `ctv08` | CTV của Shop mỹ phẩm Lan Anh |
| `ctv09` | `ctv09` | CTV của Shop thời trang Mint |
| `ctv10` | `ctv10` | CTV của Shop thời trang Mint |
| `ctv11` | `ctv11` | CTV của Shop gia dụng Nhật Minh |
| `ctv12` | `ctv12` | CTV của Shop gia dụng Nhật Minh |
| `khach01` | `khach01` | Khách mua hàng |

Có thể bấm **Đăng ký** để tạo tài khoản mới. Nếu ai đó đổi mật khẩu tài khoản mẫu, chạy `nap_du_lieu.py --dat-lai-mat-khau`.

Cách đưa web lên mạng và kịch bản trình bày: [HUONG_DAN.md](HUONG_DAN.md).
