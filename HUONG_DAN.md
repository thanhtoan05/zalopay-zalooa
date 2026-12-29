# Hướng dẫn chạy và đưa web Split-Pay lên mạng

## 1. Chạy thử trên máy (Windows)

Cần Python 3.11. Mở PowerShell trong thư mục `web`:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python nap_du_lieu.py
.venv\Scripts\python app.py
```

Mở http://127.0.0.1:5000. Tài khoản mẫu có mật khẩu trùng với tên đăng nhập:

| Tài khoản | Vai |
|---|---|
| `lananh`, `mint`, `nhatminh` | Chủ 3 shop mẫu |
| `ctv01` đến `ctv12` | Cộng tác viên |
| `haan`, `demo01` đến `demo05` | Chủ shop và cộng tác viên của Nhà Sách Hạ An |
| `tuanthu` | Bộ phận tuân thủ |
| `khach01` đến `khach20` | Khách mua hàng |

Nhấn Ctrl+C để dừng. Dữ liệu nằm trong file `split_pay.db`.

## 2. Đưa lên mạng

Cần ba tài khoản miễn phí: GitHub, Neon (cơ sở dữ liệu), Render (chạy web). Gói miễn phí có thể thay đổi, hãy xem lại lúc đăng ký.

**Bước 1. GitHub.** Dùng GitHub Desktop: *File → Add local repository*, chọn thư mục `web`, bấm *create a repository*, commit rồi *Publish*, giữ chế độ **Private**.

> Đừng kéo thả file qua trang web GitHub. Cách đó bỏ qua `.gitignore` nên dễ đưa nhầm `.khoa_bi_mat` và cơ sở dữ liệu lên mạng.

**Bước 2. Neon.** Tạo project, chọn vùng Singapore. Bấm *Connect* rồi chép địa chỉ dạng `postgresql://...?sslmode=require`. Địa chỉ này chứa mật khẩu, không gửi vào nhóm chat và không ghi vào mã nguồn.

**Bước 3. Nạp dữ liệu mẫu.** Chạy trên máy mình:

```powershell
$env:DATABASE_URL = "dán địa chỉ Neon vào đây"
.venv\Scripts\python nap_du_lieu.py
Remove-Item Env:DATABASE_URL
```

Nếu tài khoản mẫu bị đổi mật khẩu, làm lại các lệnh trên nhưng thêm `--dat-lai-mat-khau` sau `nap_du_lieu.py`. Dữ liệu được giữ nguyên.

**Bước 4. Render.** *New → Blueprint*, chọn kho GitHub vừa tạo. Render đọc `render.yaml` và hỏi hai giá trị:

- `DATABASE_URL`: địa chỉ Neon ở bước 2.
- `MA_MOI`: mã mời tự đặt, người đăng ký phải nhập đúng mã này. Để trống thì ai cũng đăng ký được.

Chờ vài phút, Render cho địa chỉ dạng `https://split-pay-xxxx.onrender.com`.

**Bước 5. Kiểm tra sau khi lên mạng**

- [ ] Trang mở bằng `https://`, đăng nhập được bằng `lananh`
- [ ] Đăng ký tài khoản mới, sai mã mời thì bị từ chối
- [ ] Dùng điện thoại quét QR của `ctv03`, đăng nhập xong vào đúng khung chat của shop Lan Anh
- [ ] Mua một món qua link đó, `ctv03` thấy đơn mới
- [ ] Mở shop mới, thêm sản phẩm có ảnh; vào Render bấm *Restart service*, ảnh và đơn vẫn còn

Mỗi lần sửa mã, commit rồi push, Render tự cập nhật.

**Cập nhật bản đang chạy trên mạng.** Bản này thêm bảng và cột mới. Trước khi push, vào Neon tạo một *branch* để có bản dự phòng. Sau khi push, web tự thêm phần còn thiếu ở lần khởi động đầu. Để có thêm Nhà Sách Hạ An và tài khoản `tuanthu`, làm như bước 3 nhưng chạy:

```powershell
.venv\Scripts\python nap_du_lieu.py --them-demo
```

Lệnh này giữ nguyên dữ liệu đang có, chạy lại không bị trùng. Mật khẩu của `tuanthu` ai đọc README cũng biết, nên nếu web mở công khai thì đăng nhập và đổi mật khẩu ngay.

## 3. Khi trình bày

- Web miễn phí ngủ sau khoảng 15 phút không ai dùng, lần mở đầu chờ khoảng một phút. **Mở web trước giờ bảo vệ vài phút.**
- Shop mẫu có ngày riêng, bắt đầu từ 30/11/2026. Nút *+7 ngày*, *Tới ngày chi* cho thấy hoa hồng chuyển từ Chờ xác nhận sang Khả dụng rồi được chi. Ngày chỉ tiến. Nút *Về ngày đầu* đưa shop đang mở về 30/11/2026 và xóa mọi thứ đã thêm ở shop đó, kể cả nhật ký. Shop tự tạo dùng ngày thật, không có các nút này.
- Kịch bản từng bước: [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md).
- Đưa bốn shop mẫu về ban đầu, giữ shop và tài khoản tự tạo: `nap_du_lieu.py --dat-lai-demo`.
- Muốn làm lại từ đầu: đặt `DATABASE_URL` như bước 3 rồi chạy `nap_du_lieu.py --lam-lai`. Lệnh này **xóa hết** dữ liệu.
- Cơ sở dữ liệu nạp từ bản cũ chưa có lịch sử chat: đặt `DATABASE_URL` như bước 3 rồi chạy `nap_du_lieu.py --them-chat`. Dữ liệu đang có được giữ nguyên, chạy lại không bị trùng.
- Dự phòng khi mất mạng: chạy theo mục 1.

## 4. Mã nguồn gồm những gì

| File | Nội dung |
|---|---|
| `tai_chinh.py` | Công thức tài chính web đang dùng |
| `tinh_toan.py` | Công thức chép từ notebook, dùng để đối chiếu |
| `nghiep_vu.py` | Chính sách theo kỳ, đơn hàng, hoàn tiền, chi trả |
| `lich_su_chat.py` | Khách mẫu và lịch sử chat khớp với đơn mẫu |
| `mo_hinh.py`, `di_tru.py` | Các bảng dữ liệu; thêm bảng và cột cho dữ liệu cũ |
| `kiem_duyet.py` | Danh mục và từ khóa kiểm duyệt |
| `du_lieu_demo.py` | Dữ liệu Nhà Sách Hạ An |
| `trang/` | Xử lý từng trang: tài khoản, tin nhắn OA, mua hàng, cộng tác viên, shop, tuân thủ |
| `templates/`, `static/` | Giao diện; màu, cỡ chữ và khoảng cách khai báo ở đầu `static/kieu.css` |
| `static/phong/` | Font Be Vietnam Pro (màn số tiền) và Inter (các số khác), giấy phép OFL |
| `bieu_tuong.py` | Biểu tượng Lucide (giấy phép ISC) |
| `app.py` | Khởi tạo và bảo mật |
| `kiem_thu/` | Kiểm thử. Cài thêm `pip install -r kiem_thu/requirements.txt`, rồi chạy, ví dụ `python -X utf8 kiem_thu/test_tinh_toan.py` |

Các quy tắc nên nắm khi bị hỏi:

- Bộ dữ liệu gốc không có người mua. Web gán mỗi đơn cho một khách mô phỏng; tin thanh toán và hoàn tiền lấy đúng mã đơn, số tiền, thời điểm của đơn. Ngày giao và lời hỏi đáp là phần nhóm tạo thêm.
- Khung chat làm theo [tài liệu Zalo](https://developers.zalo.me/docs): Mini App mở từ menu trong khung chat OA; tin giao dịch gồm tiêu đề, nội dung, bảng thông tin và nút bấm. Chủ shop không nhắn tin từ web này; khách nhận tin giao dịch tự động.
- Danh sách Tin nhắn chỉ có shop mà khách đã mua, đã xin làm cộng tác viên, hoặc từng nhận tin. Khách tìm shop khác theo tên, hoặc mở link, mã QR của shop. Shop không mời làm cộng tác viên người chưa từng liên hệ; khi đó gửi mã chương trình để họ tự tham gia.
- Cộng tác viên đang làm cho shop chỉ xem được tin về đơn từ link của mình, tên khách được ẩn; không trả lời và không mở được đơn. Người đã ngừng thì không xem được nữa. Cuộc trò chuyện riêng của shop với cộng tác viên khác không hiện ở đây.
- Dấu tích cam chỉ có ở các shop mẫu, coi như đã xác thực. Shop tự mở trên web không có dấu tích, vì Zalo chỉ cấp sau khi duyệt giấy phép kinh doanh.
- Shop hoàn tiền ở trang đơn: nhập số tiền trên bàn phím số, xem thay đổi hoa hồng rồi mới xác nhận. Ghi chú được gửi cho khách trong khung chat.
- Tài khoản shop chỉ quản lý shop, không nhắn tin, mua hàng hay làm cộng tác viên ở shop khác. Tài khoản khách đã hoạt động thì không mở shop; cần đăng ký tài khoản riêng.
- Đổi mức hoa hồng áp dụng từ kỳ sau khi chương trình đã có người tham gia. Kỳ nào tính theo biểu của kỳ đó. Mức có thể là phần trăm theo doanh số hoặc số tiền cố định mỗi đơn.
- Link của người đã ngừng, hoặc tự mua qua link của mình: đơn vẫn hợp lệ nhưng không có hoa hồng. Quy tắc tự mua là phần thêm so với báo cáo.
- Hoàn trong thời gian giữ thì tính lại hoa hồng; hoàn sau thời gian giữ thì trừ vào lần chi kế tiếp.
- Hai người cùng mua món cuối, hoặc bấm trả tiền hai lần: cơ sở dữ liệu chỉ nhận một.
- Mỗi yêu cầu đều được kiểm tra quyền ở máy chủ. Mật khẩu chỉ lưu dạng băm Argon2.

## 5. Giới hạn

Tài khoản, tiền và đơn hàng đều là mô phỏng; web không kết nối Zalo hay ZaloPay. Không có vận chuyển. Thuế trên hoa hồng tắt sẵn, shop bật và nhập mức được. Không nhập họ tên, số điện thoại hay địa chỉ thật vào web.
