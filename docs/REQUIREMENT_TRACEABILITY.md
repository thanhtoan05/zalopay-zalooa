# Truy vết yêu cầu

Nguồn: [Đặc tả tính năng.docx](<Đặc tả tính năng.docx>). Mã `US-01.2.4` là bảng tiêu chí của US-01, dòng 2, ý 4. Dòng 1 (điều kiện thực hiện) gộp thành một mã.

"Đạt" nghĩa là có kiểm thử tự động cho tiêu chí đó và kiểm thử đã chạy đạt trên SQLite và PostgreSQL. Trừ khi ghi khác, kiểm thử nằm trong `kiem_thu/test_dac_ta.py`, tìm theo mã.

## User story

| Mã | Nội dung | Màn hình | Tiêu chí đạt |
|---|---|---|---|
| US-01 | Thiết lập chương trình và chính sách hoa hồng | Hoa hồng, Tạo chương trình (chủ shop) | 17/17 |
| US-02 | Theo dõi doanh thu, hoa hồng, lợi nhuận đóng góp | Tổng quan (chủ shop) | 13/13 |
| US-03 | Điều chỉnh hoa hồng khi hoàn tiền | Đơn hàng, Cộng tác viên (chủ shop); Hoa hồng (CTV) | 13/13 |
| US-04 | Tham gia chương trình và nhận link/QR | Cộng tác, Link bán hàng (CTV) | 16/16 |
| US-05 | CTV theo dõi doanh số, bậc, trạng thái | Hoa hồng, Chi trả (CTV) | 12/12 |
| US-06 | Người mua thanh toán qua link/QR | Khung chat, Mini App, Thanh toán, Đơn hàng (khách) | 12/12 |
| US-07 | Kiểm duyệt và gỡ link vi phạm | Bộ phận tuân thủ | 16/16 |

## Chức năng

Đặc tả nêu mã F theo từng nhóm trong bảng tiêu chí, không đặt tên riêng cho từng mã. Cách tách tên dưới đây là cách hiểu của nhóm phát triển.

| Mã | Chức năng | Mã nguồn | Trạng thái |
|---|---|---|---|
| F-01 | Tạo chương trình CTV | `trang/shop.py` `chuong_trinh_moi` | Hoàn thành |
| F-02 | Biểu hoa hồng, chính sách theo kỳ | `trang/shop.py` `hoa_hong`; `nghiep_vu.py` `ChinhSach` | Hoàn thành |
| F-03 | Báo cáo doanh thu, hoa hồng, lợi nhuận | `trang/shop.py` `tong_quan`, `bao_cao` | Hoàn thành |
| F-04 | Cảnh báo biên lợi nhuận | `tai_chinh.py` `contribution_margin` | Hoàn thành |
| F-05 | Hoàn tiền, điều chỉnh, cấn trừ | `tai_chinh.py` `apply_refund`, `settle_payout`; bảng `DieuChinh` | Hoàn thành, hoàn tiền mô phỏng |
| F-06 | Xác thực danh tính CTV | `trang/tai_khoan.py`, `trang/ctv.py` `tham_gia` | Mô phỏng |
| F-07 | Cấp mã, link, QR | `trang/ctv.py` `link`, `qr`; `trang/mua_hang.py` `link_ctv` | Hoàn thành |
| F-08 | Danh sách đơn của CTV | `trang/ctv.py` `tong_quan` | Hoàn thành |
| F-09 | Doanh số, bậc, hoa hồng của kỳ | `trang/ctv.py` `tong_quan` | Hoàn thành |
| F-10 | Trạng thái hoa hồng, dự kiến chi | `trang/ctv.py` `tong_quan`, `chi_tra` | Hoàn thành, chi tiền mô phỏng |
| F-11 | Ghi nhận mã CTV từ link/QR | `trang/mua_hang.py` `link_ctv`, `nguoi_gioi_thieu` | Hoàn thành |
| F-12 | Thanh toán | `trang/mua_hang.py` `thanh_toan` | Mô phỏng |
| F-13 | Xác nhận, biên nhận, chặn trả trùng | `trang/mua_hang.py` `don`; `nghiep_vu.py` | Hoàn thành trên giao dịch mô phỏng |
| F-14 | Kiểm duyệt sản phẩm | `kiem_duyet.py`, `trang/tuan_thu.py` `san_pham`, `danh_muc` | Hoàn thành |
| F-15 | Gỡ sản phẩm, khóa chương trình | `trang/tuan_thu.py` `san_pham`, `mot_chuong_trinh` | Hoàn thành |

## Công thức

Xem [FINANCIAL_LOGIC.md](FINANCIAL_LOGIC.md).

## Tiêu chí chấp nhận

### US-01 Thiết lập chương trình và chính sách hoa hồng

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-01.1 | Chỉ tài khoản người bán đã định danh mới tạo được chương trình CTV. Mỗi chương trình gắn với đúng một shop. | Đạt | Định danh là mô phỏng |
| US-01.2.1 | Tên chương trình: bắt buộc, không trùng với chương trình đang hoạt động của cùng shop. | Đạt |  |
| US-01.2.2 | Thời gian giữ T_hold: số ngày nguyên, T_hold ≥ 0. | Đạt |  |
| US-01.2.3 | Kỳ chi trả: chọn từ danh mục cho sẵn. | Đạt |  |
| US-01.2.4 | Biểu hoa hồng: mốc đầu L_1 = 0, các mốc tăng dần nghiêm ngặt, tỷ lệ 0 ≤ r_j < 1. | Đạt |  |
| US-01.2.5 | Cơ sở tính hoa hồng: chọn trước phí MDR (δ = 0) hoặc sau phí MDR (δ = 1). | Đạt |  |
| US-01.2.6 | Ngưỡng cảnh báo: 0 ≤ θ_min < 1. | Đạt |  |
| US-01.2.7 | Bản xem trước hiển thị hoa hồng tại một số mức doanh số mẫu, tính theo CT 2.5. | Đạt |  |
| US-01.2.8 | Lưu thành công: chương trình có mã riêng và ở trạng thái Chờ duyệt; chuyển sang Đang hoạt động khi có ít nhất một sản phẩm đạt kiểm duyệt. | Đạt |  |
| US-01.3.1 | Mốc doanh số không tăng dần hoặc mốc đầu khác 0: hiển thị lỗi chỉ rõ mốc sai, không lưu. | Đạt |  |
| US-01.3.2 | Tỷ lệ hoa hồng nằm ngoài khoảng [0; 1): hiển thị lỗi tại bậc tương ứng, không lưu. | Đạt |  |
| US-01.3.3 | T_hold âm hoặc không phải số nguyên: hiển thị lỗi, không lưu. | Đạt |  |
| US-01.3.4 | Bỏ trống trường bắt buộc: hiển thị lỗi tại trường đó, không lưu. | Đạt |  |
| US-01.3.5 | Sản phẩm không đạt kiểm duyệt: loại khỏi chương trình, hiển thị lý do cho chủ shop. | Đạt |  |
| US-01.4.1 | Hoa hồng chỉ tính trên doanh số của chính CTV đó (một tầng), không có hoa hồng từ doanh số của người được giới thiệu. | Đạt |  |
| US-01.4.2 | Thay đổi biểu hoa hồng chỉ áp dụng từ kỳ sau, không áp dụng ngược cho kỳ đang tính. | Đạt |  |
| US-01.4.3 | Mọi thay đổi chính sách được lưu lịch sử: người sửa, thời điểm, giá trị cũ và mới. | Đạt |  |

### US-02 Theo dõi doanh thu, hoa hồng, lợi nhuận đóng góp

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-02.1 | Chỉ chủ shop sở hữu chương trình mới xem được báo cáo. Thiếu giá vốn thì báo cáo vẫn hiển thị doanh thu và hoa hồng, nhưng đánh dấu lợi nhuận đóng góp là chưa đủ dữ liệu. | Đạt |  |
| US-02.2.1 | Doanh thu: hiển thị giá trị đơn hàng, phí MDR và doanh thu thuần NR (CT 2.1–2.2). | Đạt |  |
| US-02.2.2 | Chi phí hoa hồng: hiển thị theo từng CTV và tổng chương trình (CT 2.5). | Đạt |  |
| US-02.2.3 | Lợi nhuận đóng góp: hiển thị giá vốn, CM và biên m = CM/NR (CT 2.9). | Đạt |  |
| US-02.2.4 | Cảnh báo: gắn cờ khi m < θ_min hoặc CM < 0, ở cả mức CTV và mức chương trình. | Đạt |  |
| US-02.2.5 | Biểu đồ: so sánh lợi nhuận đóng góp giữa các CTV trong kỳ. | Đạt |  |
| US-02.3.1 | Chỉ đơn thanh toán thành công, không bị hủy và thuộc kỳ báo cáo được tính. | Đạt |  |
| US-02.3.2 | NR ≤ 0: hiển thị biên lợi nhuận là “không xác định” thay vì chia cho 0. | Đạt |  |
| US-02.3.3 | Tổng hoa hồng phân bổ theo đơn phải bằng tổng hoa hồng theo CTV (CT 2.6). | Đạt |  |
| US-02.3.4 | Kỳ không có đơn: hiển thị các chỉ tiêu bằng 0 kèm thông báo chưa có dữ liệu. | Đạt |  |
| US-02.4.1 | Số liệu báo cáo phải khớp với kết quả đối chiếu độc lập (Excel) trên cùng bộ dữ liệu. | Đạt | `test_tinh_toan.py`: 1.056 giá trị so với notebook. Tổng ba kỳ của ba shop lệch nhiều nhất 2đ so với số trong báo cáo, là số nhóm đã đối chiếu với Excel ở Bảng 2.33 |
| US-02.4.2 | Báo cáo không hiển thị thông tin cá nhân của người mua. | Đạt |  |
| US-02.4.3 | Cảnh báo phải nêu rõ CTV và chỉ tiêu vi phạm ngưỡng để chủ shop điều chỉnh chính sách. | Đạt |  |

### US-03 Điều chỉnh hoa hồng khi hoàn tiền

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-03.1 | Chỉ đơn có mã CTV mới phát sinh điều chỉnh hoa hồng. Hoàn tiền có thể là toàn phần hoặc một phần giá trị đơn. | Đạt |  |
| US-03.2.1 | Hoàn trước h_k: tính lại và phân bổ lại hoa hồng đang Chờ xác nhận (CT 2.7); không ghi khoản Cấn trừ. | Đạt |  |
| US-03.2.2 | Hoàn từ h_k trở đi: ghi khoản Cấn trừ bằng ΔC_i (CT 2.7). | Đạt |  |
| US-03.2.3 | Khoản Cấn trừ được trừ vào hoa hồng kỳ sau theo CT 2.8; hệ thống không chi số âm. | Đạt |  |
| US-03.2.4 | Doanh số bị hoàn được trừ khỏi bậc cao nhất trước, theo cách tính lũy tiến từng phần (CT 2.5). | Đạt |  |
| US-03.2.5 | Lịch sử điều chỉnh hiển thị mã đơn, số tiền hoàn, ΔC_i và thời điểm điều chỉnh. | Đạt |  |
| US-03.3.1 | Số tiền hoàn âm hoặc lớn hơn giá trị đơn: từ chối, hiển thị lỗi. | Đạt |  |
| US-03.3.2 | Thời điểm hoàn sớm hơn thời điểm thanh toán: từ chối, hiển thị lỗi. | Đạt |  |
| US-03.3.3 | Hoàn nhiều lần cho cùng một đơn: tổng số tiền hoàn không vượt quá giá trị đơn. | Đạt |  |
| US-03.3.4 | Số dư Cấn trừ lớn hơn hoa hồng kỳ sau: phần còn lại tiếp tục chuyển sang các kỳ tiếp theo. | Đạt |  |
| US-03.4.1 | Mọi thay đổi hoa hồng đã ghi nhận chỉ được thực hiện qua chức năng F-05. | Đạt |  |
| US-03.4.2 | Không xóa hay sửa bản ghi cũ; mỗi điều chỉnh được ghi thành một bản ghi mới để giữ dấu vết kiểm toán. | Đạt |  |
| US-03.4.3 | CTV và chủ shop đều nhận được thông báo khi hoa hồng bị điều chỉnh. | Đạt |  |

### US-04 Tham gia chương trình và nhận link/QR

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-04.1 | Chỉ người đã được xác thực điện tử danh tính mới được cấp link và mã QR. Chỉ chương trình đang hoạt động mới nhận CTV mới. | Đạt | Định danh là mô phỏng |
| US-04.2.1 | Thông tin chương trình: hiển thị đầy đủ biểu hoa hồng, T_hold và kỳ chi trả trước khi CTV đồng ý. | Đạt |  |
| US-04.2.2 | Ô đồng ý điều khoản và ô đồng ý chia sẻ dữ liệu: tách riêng không được đánh dấu sẵn; nút “Tham gia” chỉ bật khi CTV tự tích chọn. | Đạt |  |
| US-04.2.3 | Xác thực danh tính: theo pháp luật về định danh và xác thực điện tử, hoàn tất trước khi cấp link; lưu kết quả và thời điểm xác thực; không chuyển giấy tờ của CTV cho chủ shop. | Đạt | Mô phỏng: chỉ lưu kết quả và thời điểm, không nhận giấy tờ |
| US-04.2.4 | Mã CTV: duy nhất trong phạm vi một chương trình. | Đạt |  |
| US-04.2.5 | Link và mã QR: chứa mã chương trình và mã CTV, có ký số tham số để chống sửa đổi; chỉ mở được sản phẩm đã được kiểm duyệt. | Đạt |  |
| US-04.2.6 | CTV sao chép được link và tải được mã QR để chia sẻ lên Zalo hoặc mạng xã hội khác. | Đạt |  |
| US-04.3.1 | Danh tính chưa được xác thực điện tử: từ chối đăng ký, không cấp link, hiển thị hướng dẫn xác thực. | Đạt | Định danh là mô phỏng |
| US-04.3.2 | CTV đã tham gia chương trình: trả lại mã CTV, link và QR đã cấp, không tạo mã trùng. | Đạt |  |
| US-04.3.3 | Chương trình đã ngừng: hiển thị thông báo chương trình không còn nhận CTV. | Đạt |  |
| US-04.3.4 | CTV ở nước ngoài: chưa hỗ trợ trong giai đoạn đầu (Bảng 3.2). | Đạt |  |
| US-04.4.1 | Mọi đơn phát sinh qua link hoặc QR của CTV phải được ghi đúng mã CTV. | Đạt |  |
| US-04.4.2 | Không có chức năng CTV tuyển thêm CTV cấp dưới; hoa hồng chỉ có một tầng. | Đạt |  |
| US-04.4.3 | Việc đồng ý điều khoản được lưu lại cùng thời điểm đồng ý. | Đạt |  |
| US-04.4.4 | Điều khoản nêu rõ CTV phải gỡ link đã chia sẻ khi hàng hóa vi phạm hoặc theo yêu cầu của cơ quan nhà nước (Điều 26 Luật Thương mại điện tử). | Đạt |  |
| US-04.4.5 | Điều khoản nêu rõ trách nhiệm hoàn trả số dư Cấn trừ còn lại khi CTV rời chương trình. | Đạt |  |

### US-05 CTV theo dõi doanh số, bậc, trạng thái

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-05.1 | CTV chỉ xem được số liệu của chính mình. CTV tham gia nhiều chương trình thì xem riêng từng chương trình. | Đạt |  |
| US-05.2.1 | Danh sách đơn: hiển thị mã đơn, giá trị, thời điểm và trạng thái đơn; không hiển thị thông tin cá nhân của người mua. | Đạt |  |
| US-05.2.2 | Doanh số: hiển thị doanh số thuần hợp lệ S_i (CT 2.4), bậc hiện tại và khoảng cách đến mốc kế tiếp. | Đạt |  |
| US-05.2.3 | Hoa hồng: hiển thị tổng hoa hồng kỳ C_i (CT 2.5). | Đạt |  |
| US-05.2.4 | Trạng thái: hiển thị số tiền Chờ xác nhận, Khả dụng, Cấn trừ và ngày dự kiến chuyển Khả dụng h_k (Quy tắc 2.1). | Đạt |  |
| US-05.2.5 | Số dự kiến thực nhận: sau khi bù trừ số dư Cấn trừ và khấu trừ thuế theo tham số (CT 2.8, CT 2.10). | Đạt |  |
| US-05.3.1 | Tổng ba trạng thái phải bằng tổng hoa hồng đã ghi nhận cộng các khoản điều chỉnh. | Đạt |  |
| US-05.3.2 | Đơn thất bại hoặc đã hủy không được tính vào doanh số. | Đạt |  |
| US-05.3.3 | Kỳ không có đơn: hiển thị doanh số và hoa hồng bằng 0 kèm thông báo chưa có dữ liệu. | Đạt |  |
| US-05.4.1 | Hoa hồng hiển thị theo tổng kỳ, không hiển thị giá trị phân bổ theo từng đơn, để tránh hiểu nhầm khi một đơn khác bị hoàn. | Đạt |  |
| US-05.4.2 | Số liệu được cập nhật sau mỗi giao dịch thành công hoặc mỗi lần hoàn tiền. | Đạt |  |
| US-05.4.3 | Số liệu CTV xem phải khớp với số liệu chủ shop xem cho cùng CTV và cùng kỳ. | Đạt |  |

### US-06 Người mua thanh toán qua link/QR

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-06.1 | Luồng thanh toán sử dụng chức năng hiện có của ZaloPay, không tạo luồng thanh toán riêng. Người mua không cần biết hoặc nhập mã CTV. | Đạt | Màn thanh toán mô phỏng, không gọi ZaloPay |
| US-06.2.1 | Đơn hàng: tự động gắn mã CTV lấy từ link hoặc QR khi người mua mở trang đơn. | Đạt |  |
| US-06.2.2 | Màn hình thanh toán: giống luồng thanh toán ZaloPay hiện có, không thêm bước. | Đạt | Màn thanh toán mô phỏng |
| US-06.2.3 | Số tiền thanh toán: bằng giá trị đơn hàng, không phụ thuộc việc đơn có qua CTV hay không. | Đạt |  |
| US-06.2.4 | Giao dịch thành công: người mua nhận biên nhận; hệ thống chuyển giao dịch sang bước tính doanh thu và hoa hồng. | Đạt | Biên nhận mô phỏng |
| US-06.2.5 | Giao dịch thất bại: hiển thị thông báo thất bại; không tạo doanh số và hoa hồng. | Đạt |  |
| US-06.3.1 | Link hoặc QR hết hiệu lực, hoặc sản phẩm đã bị gỡ (F-15): hiển thị thông báo và không tạo đơn. | Đạt |  |
| US-06.3.2 | Mã CTV không hợp lệ hoặc CTV đã rời chương trình: đơn vẫn thanh toán được nhưng được ghi nhận là đơn không qua CTV, không tính hoa hồng. | Đạt |  |
| US-06.3.3 | Người mua thanh toán lại đơn đã thành công: hệ thống chặn thanh toán trùng. | Đạt |  |
| US-06.4.1 | Không chia sẻ họ tên, số điện thoại hay thông tin cá nhân khác của người mua cho CTV. | Đạt |  |
| US-06.4.2 | Chỉ giao dịch thành công mới được tính vào doanh số của CTV. | Đạt |  |
| US-06.4.3 | Mỗi giao dịch lưu mã đơn, mã CTV, số tiền, phương thức thanh toán và thời điểm để đối soát. | Đạt |  |

### US-07 Kiểm duyệt và gỡ link vi phạm

| Mã | Tiêu chí trong đặc tả | Kết quả | Ghi chú |
|---|---|---|---|
| US-07.1 | Mọi sản phẩm phải được kiểm duyệt trước khi mở được qua link hoặc QR. Chỉ bộ phận tuân thủ được duyệt, từ chối hoặc gỡ các trường hợp cần người xem xét. | Đạt |  |
| US-07.2.1 | Từ chối bốn nhóm theo điểm b khoản 1 Điều 25: hàng cấm đầu tư kinh doanh; hàng kinh doanh đa cấp không có giấy chứng nhận đăng ký; hàng bị cơ quan nhà nước yêu cầu từ chối; hàng đã bị công khai thông báo vi phạm trên Hệ thống quản lý hoạt động thương mại điện tử. | Đạt | Từ khóa và nhóm hàng chỉ gợi ý; người duyệt quyết định |
| US-07.2.2 | Giai đoạn đầu từ chối thêm ngành hàng rủi ro cao hoặc cần điều kiện đặc biệt (Bảng 3.2). | Đạt | Danh mục từ khóa do nhóm đặt, chưa phải danh mục pháp lý |
| US-07.2.3 | Mỗi kết quả lưu người duyệt, thời điểm và lý do. | Đạt |  |
| US-07.2.4 | Chỉ sản phẩm Đạt mới được gắn vào link. | Đạt |  |
| US-07.3.1 | Sản phẩm bị gỡ không mở được qua link, QR của bất kỳ CTV nào và không tạo được đơn mới (US-06). | Đạt |  |
| US-07.3.2 | Sản phẩm khác trong chương trình không bị ảnh hưởng. | Đạt |  |
| US-07.3.3 | Vi phạm nghiêm trọng hoặc tái phạm: khóa chương trình, không cấp link mới. | Đạt |  |
| US-07.3.4 | Đơn đã thanh toán trước khi gỡ vẫn được ghi nhận theo CT 2.3–2.6; nếu đơn được hoàn tiền thì hoa hồng điều chỉnh qua F-05. | Đạt |  |
| US-07.4.1 | Thiếu thông tin sản phẩm: giữ trạng thái Chờ duyệt, yêu cầu bổ sung, chưa cấp link. | Đạt |  |
| US-07.4.2 | Chủ shop sửa thông tin sản phẩm đã duyệt: phải duyệt lại. | Đạt |  |
| US-07.4.3 | Danh mục phải từ chối thay đổi: rà soát lại các sản phẩm đã duyệt. | Đạt |  |
| US-07.4.4 | Chủ shop khiếu nại: xem xét lại; link chỉ mở lại khi kết quả là Đạt. | Đạt |  |
| US-07.5.1 | Nhật ký kiểm duyệt và gỡ link không được sửa hoặc xóa. | Đạt |  |
| US-07.5.2 | Trích xuất được thông tin về hoạt động tiếp thị liên kết khi cơ quan quản lý yêu cầu (điểm b khoản 2 Điều 25). | Đạt |  |
| US-07.5.3 | F-14 và F-15 không trực tiếp thay đổi hoa hồng đã ghi nhận; mọi điều chỉnh chỉ thực hiện qua F-05. | Đạt |  |

## Phần bổ sung theo báo cáo tổng hợp

Kiểm thử nằm trong `kiem_thu/test_bo_sung.py`.

| Mục báo cáo | Nội dung | Màn hình |
|---|---|---|
| 1.4.5 | Hoa hồng là số tiền cố định mỗi đơn, bên cạnh cách tính phần trăm | Hoa hồng, Tạo chương trình |
| Bảng 3.7 | CTV chỉ xem mã đơn, giá trị đơn từ link của mình, không có thông tin người mua | Hoa hồng (CTV) |
| 3.1.3 | Thông báo dữ liệu nào được giữ sau khi CTV rời chương trình | Tham gia, Chính sách (CTV) |
| 3.2.3 | CTV rút lại đồng ý chia sẻ dữ liệu | Chính sách (CTV) |
| Bảng 3.3 | Cảnh báo khi tỷ lệ cấn trừ vượt 8% | Tổng quan |
| 3.2.1 | Thuế điền sẵn 10% khi một lần chi từ 5.000.000đ, mặc định tắt | Hoa hồng, chính sách |

## Phần chưa kiểm

- Điện thoại thật, kể cả quét QR bằng camera. Giao diện mới kiểm trên Edge với khung 320 đến 430 px.
- Bản chạy trên Render và Neon. PostgreSQL mới kiểm trên máy.
- Nối với ZaloPay, Zalo OA hoặc dịch vụ định danh thật: không có trong bản này.
