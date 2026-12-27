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

| Tên đăng nhập | Vai |
|---|---|
| `lananh`, `mint`, `nhatminh` | Chủ shop |
| `ctv01` đến `ctv12` | Cộng tác viên |
| `khach01` | Khách mua hàng |

Mật khẩu được tạo ngẫu nhiên khi chạy `nap_du_lieu.py` và ghi vào file `tai_khoan_mau.txt` trên máy bạn. File này không có trên GitHub. Cũng có thể bấm **Đăng ký** để tạo tài khoản mới.

Cách đưa web lên mạng và kịch bản trình bày: [HUONG_DAN.md](HUONG_DAN.md).
