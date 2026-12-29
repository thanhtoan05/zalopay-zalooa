# Kết quả kiểm thử

Chạy ngày 29/12/2026 trên Windows 11, Python 3.11.9, bằng dữ liệu tạm. Kiểm thử không dùng `split_pay.db`.

## Kiểm thử tự động

| Bộ | Nội dung | SQLite | PostgreSQL |
|---|---|---|---|
| `test_tai_chinh.py` | CT 2.1–2.10, trường hợp biên | 1.642 đạt, 0 hỏng | Không dùng cơ sở dữ liệu |
| `test_tinh_toan.py` | So với notebook | 1.100 đạt, 0 hỏng | Không chạy |
| `test_dac_ta.py` | Tiêu chí US-01 đến US-07 | 159 đạt, 0 hỏng | 159 đạt, 0 hỏng |
| `test_nghiep_vu.py` | Đơn, hoàn tiền, chi trả, thao tác đồng thời | 121 đạt, 0 hỏng | 121 đạt, 0 hỏng |
| `test_quyen.py` | Quyền truy cập, 356 lượt thử địa chỉ | 709 đạt, 0 hỏng | 709 đạt, 0 hỏng |
| `test_di_tru.py` | Chuyển dữ liệu bản cũ, chạy hai lần | 22 đạt, 0 hỏng | 20 đạt, 0 hỏng |
| `test_lich_su_chat.py` | Tin nhắn khớp đơn hàng | 2.570 đạt, 0 hỏng | 2.570 đạt, 0 hỏng |
| `test_bo_sung.py` | Hoa hồng cố định, kỳ đã chi, rút đồng ý, tin nhắn của CTV, cảnh báo 8% | 294 đạt, 0 hỏng | 294 đạt, 0 hỏng |
| `test_ve_ngay_dau.py` | Nút Về ngày đầu chỉ đặt lại shop đang mở | 101 đạt, 0 hỏng | 101 đạt, 0 hỏng |

Các số là số phép kiểm, không phải số chức năng.

## Mười phép thử tài chính

| Mã | Nội dung | Kết quả | |
|---|---|---|---|
| TEST 01 | Doanh số 0đ | Hoa hồng 0đ | Đạt |
| TEST 02 | Doanh số 10.000.000đ | 500.000đ | Đạt |
| TEST 03 | Doanh số 30.000.000đ | 2.100.000đ | Đạt |
| TEST 04 | Doanh số 35.000.000đ | 2.600.000đ | Đạt |
| TEST 05 | Từ 35 triệu còn 29 triệu | 2.020.000đ, ΔC = −580.000đ | Đạt |
| TEST 06 | Đơn 500.000đ | CM 105.000đ, biên 21,21%, không cảnh báo | Đạt |
| TEST 07 | Hoàn toàn bộ | NR = −phí, biên không xác định, cảnh báo CM âm | Đạt |
| TEST 08 | Hoàn trước h_k | Tính lại còn 2.020.000đ, không cấn trừ | Đạt |
| TEST 09 | Hoàn đúng lúc h_k | Giữ 2.600.000đ, thêm khoản cấn trừ | Đạt |
| TEST 10 | Cấn trừ lớn hơn số khả dụng | Chi 0đ, phần âm chuyển kỳ sau | Đạt |

## Giao diện, trên Microsoft Edge

| Nội dung | Kết quả |
|---|---|
| Luồng tạo chương trình, duyệt, tham gia, mua, giao, hoàn, chi trả | 82 đạt, 0 hỏng |
| Số tiền hiển thị và tràn ngang ở 320, 360, 375, 390, 414, 430 px | 539 đạt, 0 hỏng |
| Màn hình bổ sung: hoa hồng cố định, rút đồng ý, dự kiến nhận | 22 đạt, 0 hỏng |

Ảnh chụp ở khung điện thoại và máy tính đã được xem lại. Các lỗi canh lề thấy được đã sửa.

## Lỗi kiểm thử đã tìm ra và đã sửa

- Trên PostgreSQL, giá trị mặc định của vài cột số sinh sai kiểu, bản cũ sẽ không khởi động được sau khi cập nhật.
- Ô thời gian giữ nhận "2,5" thành 25 ngày.
- Chính sách mới có thể áp dụng ngay trong kỳ đang tính; nay áp dụng từ kỳ sau khi đã có người tham gia.
- Dòng "Dự kiến nhận" của cộng tác viên cao hơn số thực chi khi khách hoàn tiền sau lúc kỳ đó đã được chi. Nay hai số bằng nhau.
- Biểu đồ vẽ lợi nhuận âm cùng phía với lợi nhuận dương.

## Chưa kiểm

- Điện thoại thật, trình duyệt Safari và Chrome trên Android.
- Bản trên Render và Neon.
- Tải nhiều người dùng cùng lúc.
- File `kiem_thu_doi_chieu.xlsx` nêu trong báo cáo chưa được mở để so trực tiếp. Web được so với các số tổng trong báo cáo, lệch nhiều nhất 2đ.

## Chạy lại

Cài thư viện cho kiểm thử trước: `.venv\Scripts\pip install -r kiem_thu\requirements.txt`.

```powershell
foreach ($t in 'tai_chinh','tinh_toan','dac_ta','nghiep_vu','quyen','di_tru','lich_su_chat','bo_sung','ve_ngay_dau') { .venv\Scripts\python -X utf8 "kiem_thu\test_$t.py" }
```

Muốn chạy trên PostgreSQL, đặt `KIEM_THU_DB` là địa chỉ của một cơ sở dữ liệu **trống, riêng cho kiểm thử**. Không dùng địa chỉ Neon đang chạy vì kiểm thử xóa dữ liệu ở đó.

Kiểm thử giao diện dùng kịch bản riêng ngoài kho mã, nên không chạy lại được từ thư mục này.
