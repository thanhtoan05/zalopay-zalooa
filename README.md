# Split-Pay

Web bán hàng mô phỏng có chia hoa hồng cho cộng tác viên. Bài tập nhóm môn FIN122A. Tài khoản, tiền và đơn hàng đều là mô phỏng, không kết nối Zalo hay ZaloPay.

- **Khách:** đăng nhập, tìm tên shop, mở khung chat Official Account của shop, bấm **Xem hàng** để vào Mini App mua hàng; nhận tin về đơn hàng ngay trong khung chat.
- **Cộng tác viên:** nhận link và mã QR, xem tin về đơn từ link của mình, theo dõi hoa hồng và chi trả.
- **Chủ shop:** dùng tài khoản riêng; quản lý sản phẩm, đơn hàng, chương trình cộng tác viên, mức hoa hồng, chi trả và lợi nhuận.
- **Bộ phận tuân thủ:** duyệt sản phẩm trước khi có link, gỡ sản phẩm vi phạm, khóa chương trình.

## Chạy thử (Windows, Python 3.11)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python nap_du_lieu.py
.venv\Scripts\python app.py
```

## Tài khoản dùng thử

Mật khẩu trùng với tên đăng nhập.

| Tên đăng nhập | Mật khẩu | Vai |
|---|---|---|
| `lananh` | `lananh` | Chủ Shop mỹ phẩm Lan Anh |
| `mint` | `mint` | Chủ Shop thời trang Mint |
| `nhatminh` | `nhatminh` | Chủ Shop gia dụng Nhật Minh |
| `haan` | `haan` | Chủ Nhà Sách Hạ An, shop dùng để trình bày |
| `demo01` … `demo05` | trùng tên đăng nhập | CTV của Nhà Sách Hạ An |
| `tuanthu` | `tuanthu` | Bộ phận tuân thủ |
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
| `khach01` | `khach01` | Khách đã mua ở cả ba shop |
| `khach02` … `khach20` | trùng tên đăng nhập | Khách đã mua ở một hoặc hai shop |

Có thể bấm **Đăng ký** để tạo tài khoản mới. Nếu ai đó đổi mật khẩu tài khoản mẫu, chạy `nap_du_lieu.py --dat-lai-mat-khau`.

## Tài liệu

- [Notebook trên Google Colab](https://colab.research.google.com/drive/1AgoMT0Gq8YPr86vM9a8avExiAgEveC-j?usp=sharing), luôn là bản mới nhất của nhóm
- [Kịch bản trình bày](docs/DEMO_GUIDE.md)
- [Đưa web lên mạng](HUONG_DAN.md)
- [Logic tài chính](docs/FINANCIAL_LOGIC.md)
- [Truy vết yêu cầu](docs/REQUIREMENT_TRACEABILITY.md)
- [Kết quả kiểm thử](docs/TEST_RESULTS.md)
- [Tóm tắt phần đã làm](docs/IMPLEMENTATION_SUMMARY.md)
