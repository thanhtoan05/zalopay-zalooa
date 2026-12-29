# Logic tài chính

Toàn bộ công thức nằm trong `tai_chinh.py`. `nghiep_vu.py` đọc dữ liệu rồi gọi các hàm này; chủ shop, cộng tác viên và ô tính hoa hồng dùng chung một kết quả. `tinh_toan.py` là bản chép từ notebook, chỉ dùng để đối chiếu.

## Quy ước

- Tiền là số nguyên, đơn vị đồng. Tỷ lệ là `Decimal`.
- Làm tròn nửa lên, chỉ tại các số tiền: phí, cơ sở hoa hồng từng đơn, hoa hồng cả kỳ, giá vốn còn lại, thuế.
- Kỳ là tháng của thời điểm thanh toán. Đơn thuộc kỳ nào thì tính theo chính sách của kỳ đó.
- Mỗi đơn lưu mức phí, quy tắc trả lại phí và quy tắc thu hồi giá vốn tại lúc thanh toán. Sửa cấu hình sau đó không làm đổi đơn cũ.

## Công thức

| Mã | Hàm | Cách tính |
|---|---|---|
| CT 2.1 | `net_revenue` | Fee = P × r_MDR |
| CT 2.2 | `net_revenue` | NR = P − Fee − Ref |
| CT 2.3 | `ctv_sales` | B = max(0; P − Ref) × (1 − δ × r_MDR) |
| CT 2.4 | `ctv_sales` | S = tổng B của các đơn thành công trong kỳ của CTV |
| CT 2.5 | `tiered_commission` | C = tổng (phần doanh số nằm trong bậc j × r_j) |
| CT 2.6 | `allocate_commission` | c_k = C × B_k / S; S = 0 thì c_k = 0 |
| Quy tắc 2.1 | `commission_status` | h_k = t_k + T_hold. Trước h_k là Chờ xác nhận, từ h_k là Khả dụng |
| CT 2.7 | `apply_refund` | ΔC = C sau hoàn − C trước hoàn |
| CT 2.8 | `settle_payout` | Pay = max(0; A + D trước), D = min(0; A + D trước) |
| CT 2.9 | `contribution_margin` | CM = NR − COGS* − c; m = CM / NR |
| CT 2.10 | `withhold_tax` | Tax = Pay × τ khi bật thuế và Pay ≥ H, còn lại bằng 0 |
| Bảng 2.9 | `validate_inputs` | Loại bản ghi sai và ghi lý do. Đơn có mã CTV sai hoặc đã rời thì giữ lại như đơn không qua CTV |

Khi chia hoa hồng về từng đơn, phần lẻ được chia theo phần dư lớn nhất, nên tổng các đơn luôn bằng đúng hoa hồng của kỳ.

## Hoa hồng cố định mỗi đơn

Phần này nằm ngoài CT 2.5; báo cáo chỉ nêu tên cách tính ở mục 1.4.5, chưa có công thức. Web dùng `fixed_commission`:

c_k = min(B_k; số tiền cố định × phần chưa hoàn của đơn)

Đơn hoàn một nửa thì hoa hồng còn một nửa, hoàn hết thì bằng 0. Hoa hồng không vượt quá cơ sở B_k của đơn. Nhóm cần xác nhận hai quy tắc này.

## Kỳ đã chi

Kỳ đã chi thì số đã chi không đổi. Nếu khách hoàn tiền sau đó, phần chi thừa được chuyển sang lần chi kế tiếp. Ví dụ: kỳ 09 đã chi 2.154.286đ, khách hoàn 6.000.000đ sau ngày chi nên thừa 134.286đ. Kỳ 10 có 200.000đ khả dụng, dự kiến nhận và thực chi đều là 65.714đ.

## Ví dụ kiểm tay

Biểu 5% từ 0đ, 8% trên 10 triệu, 10% trên 30 triệu, phần nào tính theo mức của phần đó:

| Doanh số | Cách tính | Hoa hồng |
|---|---|---|
| 10.000.000đ | 10tr × 5% | 500.000đ |
| 30.000.000đ | 500.000 + 20tr × 8% | 2.100.000đ |
| 35.000.000đ | 2.100.000 + 5tr × 10% | 2.600.000đ |
| 29.000.000đ | 500.000 + 19tr × 8% | 2.020.000đ |

Khách hoàn 6 triệu, doanh số từ 35 triệu còn 29 triệu: ΔC = 2.020.000 − 2.600.000 = **−580.000đ**.

- Hoàn trước h_k: hoa hồng tính lại thành 2.020.000đ, không có khoản cấn trừ.
- Hoàn từ h_k trở đi: giữ 2.600.000đ đã ghi nhận, thêm khoản cấn trừ −580.000đ. Khoản này trừ vào lần chi tới; chưa đủ thì chuyển sang kỳ sau. Không bao giờ chi số âm.

Lợi nhuận đóng góp của đơn 500.000đ: phí 1% là 5.000đ, NR = 495.000đ, giá vốn 350.000đ, hoa hồng 40.000đ, CM = 105.000đ, m = 21,21%.

## Trường hợp đặc biệt

| Trường hợp | Web hiển thị |
|---|---|
| NR ≤ 0 | Biên lợi nhuận "Không xác định", không chia cho 0 |
| Chưa khai giá vốn | Lợi nhuận đóng góp "Chưa đủ dữ liệu"; doanh thu và hoa hồng vẫn hiện |
| CTV tự mua qua link của mình | Đơn hợp lệ, không có hoa hồng (quy tắc nhóm thêm) |
| CTV đã rời | Đơn mới không có hoa hồng; số dư cấn trừ cũ vẫn giữ |
| Sản phẩm bị gỡ, chương trình bị khóa | Đơn và hoa hồng cũ giữ nguyên |

Trang một CTV có hai cột về cùng khoản hoàn. "Ghi nhận lúc hoàn" là ΔC tại thời điểm hoàn. "Tính theo cả kỳ" là số sau khi tính lại toàn kỳ. Hai số có thể khác nhau nếu sau đó có đơn mới làm đổi bậc. Tiền chi theo số của cả kỳ.

## Tham số và giả định

| Tham số | Ban đầu | Sửa ở đâu | Cần xác nhận |
|---|---|---|---|
| Phí Ví ZaloPay / QR / Thẻ | 0,8% / 1,1% / 1,5% | Hoa hồng, mục phí | Biểu phí thật của shop |
| Trả lại phí khi hoàn tiền | Không | Hoa hồng, mục phí | Có |
| Thu hồi giá vốn hàng hoàn | Có, theo tỷ lệ tiền hoàn | Hoa hồng, mục phí | Có |
| Cơ sở hoa hồng δ | 1 (sau phí); shop demo dùng 0 | Hoa hồng, chính sách | Có |
| Biểu hoa hồng | 5% / 8% / 10% ở shop demo | Hoa hồng | Có |
| T_hold | 7 ngày | Hoa hồng, chính sách | Có |
| Ngày chi | 5, chọn được 5, 10, 15 tháng sau | Hoa hồng, chính sách | Có |
| θ_min | 10% | Hoa hồng, chính sách | Có |
| Ngưỡng cảnh báo tỷ lệ cấn trừ | 8% | `nghiep_vu.py`, `NGUONG_CAN_TRU` | Có |
| Thuế τ, H | Tắt; điền sẵn 10% từ 5.000.000đ | Hoa hồng, chính sách | Căn cứ pháp lý, thuế suất, ngưỡng |
| Seed dữ liệu demo | 20261130 | `du_lieu_demo.py`, biến `HAT` | Có |

Khi chương trình đã có người tham gia, thay đổi biểu và chính sách áp dụng từ kỳ sau. Thuế tính theo từng lần chi.

## Chênh lệch với notebook

[Notebook](https://colab.research.google.com/drive/1AgoMT0Gq8YPr86vM9a8avExiAgEveC-j?usp=sharing) giữ số lẻ, web làm tròn từng đơn đến đồng. So 1.056 giá trị trên cùng dữ liệu, chênh nhiều nhất 1,57đ và có 8 giá trị chênh từ 1đ trở lên. Đây là chênh lệch làm tròn, không phải khác công thức.
