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
| `khach01` | Khách mua hàng |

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
- [ ] Dùng điện thoại quét QR của `ctv03`, mở đúng trang shop Lan Anh
- [ ] Mua một món qua link đó, `ctv03` thấy đơn mới
- [ ] Mở shop mới, thêm sản phẩm có ảnh; vào Render bấm *Restart service*, ảnh và đơn vẫn còn

Mỗi lần sửa mã, commit rồi push, Render tự cập nhật.

## 3. Khi trình bày

- Web miễn phí ngủ sau khoảng 15 phút không ai dùng, lần mở đầu chờ khoảng một phút. **Mở web trước giờ bảo vệ vài phút.**
- Shop mẫu có ngày riêng, bắt đầu từ 30/11/2026. Nút *+7 ngày*, *Tới ngày chi* cho thấy hoa hồng chuyển từ Chờ xác nhận sang Khả dụng rồi được chi. Ngày chỉ tiến, không lùi. Shop tự tạo dùng ngày thật.
- Kịch bản gợi ý với bộ dưỡng ẩm 1.250.000đ: khách mở link `ctv03`, mua bằng Ví ZaloPay → hoa hồng `ctv03` từ 2.070.655đ lên 2.187.318đ, từ bậc 2 lên bậc 3 → tua 7 ngày → `lananh` hoàn toàn bộ → cấn trừ 116.664đ.
- Muốn làm lại từ đầu: đặt `DATABASE_URL` như bước 3 rồi chạy `nap_du_lieu.py --lam-lai`. Lệnh này **xóa hết** dữ liệu.
- Dự phòng khi mất mạng: chạy theo mục 1.

## 4. Mã nguồn gồm những gì

| File | Nội dung |
|---|---|
| `tinh_toan.py` | Công thức tài chính, chép nguyên từ notebook |
| `nghiep_vu.py` | Chính sách theo kỳ, đơn hàng, hoàn tiền, chi trả |
| `mo_hinh.py` | Các bảng dữ liệu |
| `trang/` | Xử lý từng trang: tài khoản, mua hàng, cộng tác viên, shop |
| `app.py` | Khởi tạo và bảo mật |
| `kiem_thu/` | Kiểm thử, ví dụ `python -X utf8 kiem_thu/test_tinh_toan.py` |

Các quy tắc nên nắm khi bị hỏi:

- Đổi mức hoa hồng áp dụng từ kỳ sau nếu kỳ này đã có đơn. Kỳ nào tính theo biểu của kỳ đó.
- Link của người đã ngừng, hoặc tự mua qua link của mình: đơn vẫn hợp lệ nhưng không có hoa hồng. Quy tắc tự mua là phần thêm so với báo cáo.
- Hoàn trong thời gian giữ thì tính lại hoa hồng; hoàn sau thời gian giữ thì trừ vào lần chi kế tiếp.
- Hai người cùng mua món cuối, hoặc bấm trả tiền hai lần: cơ sở dữ liệu chỉ nhận một.
- Mỗi yêu cầu đều được kiểm tra quyền ở máy chủ. Mật khẩu chỉ lưu dạng băm Argon2.

## 5. Giới hạn

Tài khoản, tiền và đơn hàng đều là mô phỏng; web không kết nối Zalo hay ZaloPay. Không có chat, vận chuyển và thuế. Không nhập họ tên, số điện thoại hay địa chỉ thật vào web.
