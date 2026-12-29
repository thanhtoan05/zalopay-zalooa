"""Nút Về ngày đầu: chỉ đặt lại đúng shop mẫu đang mở, kết quả giống lần nạp đầu."""
from chung import Khach, Kiem, app_tam

app = app_tam()
from datetime import datetime
from threading import Thread

from sqlalchemy import func, select

import nap_du_lieu
from mo_hinh import BaiViet, ChiTra, DonHang, HoanTien, NguoiDung, QuanTam, SanPham, Shop, ThanhVien, TinNhan
from mo_hinh import phien as db

nap_du_lieu.nap(noi=lambda *_: 0, demo=True)
k = Kiem("về ngày đầu")
MAU = {"lananh": "my-pham-lan-anh", "mint": "thoi-trang-mint", "nhatminh": "gia-dung-nhat-minh", "haan": "nha-sach-ha-an"}


def anh_chup(ma):
    """Nội dung của shop, không tính các mã số tự tăng."""
    db.remove()
    s = db.scalar(select(Shop).where(Shop.ma == ma))
    x = lambda *cot, tu, dk: sorted(map(repr, db.execute(select(*cot).select_from(tu).where(dk)).all()))
    don, tv = select(DonHang.id).where(DonHang.shop_id == s.id), select(ThanhVien.id).where(ThanhVien.shop_id == s.id)
    return (s.ngay_demo, s.ten,
            x(DonHang.ma, DonHang.nguoi_mua_id, DonHang.gia_tri, DonHang.da_hoan, DonHang.thanh_toan, DonHang.da_giao, DonHang.ky, tu=DonHang, dk=DonHang.shop_id == s.id),
            x(TinNhan.nguoi_id, TinNhan.tu_shop, TinNhan.tieu_de, TinNhan.noi_dung, TinNhan.luc, TinNhan.da_doc, tu=TinNhan, dk=TinNhan.shop_id == s.id),
            x(ThanhVien.ma, ThanhVien.nguoi_id, ThanhVien.trang_thai, tu=ThanhVien, dk=ThanhVien.shop_id == s.id),
            x(ChiTra.ky, ChiTra.so_tien, ChiTra.luc, tu=ChiTra, dk=ChiTra.thanh_vien_id.in_(tv)),
            x(HoanTien.so_tien, HoanTien.luc, tu=HoanTien, dk=HoanTien.don_id.in_(don)),
            x(SanPham.ten, SanPham.gia, SanPham.ton_kho, SanPham.duyet, tu=SanPham, dk=SanPham.shop_id == s.id),
            x(BaiViet.tieu_de, BaiViet.luc, tu=BaiViet, dk=BaiViet.shop_id == s.id), x(QuanTam.nguoi_id, tu=QuanTam, dk=QuanTam.shop_id == s.id))


def tai_khoan():
    return db.execute(select(NguoiDung.id, NguoiDung.ten_dang_nhap, NguoiDung.mat_khau, NguoiDung.vai, NguoiDung.phien).order_by(NguoiDung.id)).all()


# shop thật do người dùng tự mở
that = Khach(app)
that.post("/dang-ky", "/dang-ky", ten="chuthat", ten_hien_thi="Chủ thật", mat_khau="mat-khau-thu-1", nhap_lai="mat-khau-thu-1")
db.add(Shop(ma="shop-that", ten="Shop thật", nganh_hang="Sách", mo_ta="", chu_id=db.scalar(select(NguoiDung.id).where(NguoiDung.ten_dang_nhap == "chuthat"))))
db.commit()

goc = {ma: anh_chup(ma) for ma in MAU.values()}
nguoi = tai_khoan()
for tk, ma in MAU.items():
    G, c = f"/shop/{ma}", Khach(app).dang_nhap(tk, tk)
    k("Về ngày đầu" in c.get(G).chu, f"{ma}: có nút")
    for _ in range(6):
        c.post(G + "/tua-ngay", G, ngay="chi")
    c.post(G + "/tua-ngay", G, ngay="7")
    c.post(G + "/chi-tra", G + "/chi-tra", viec="tat_ca")
    khac = {m: anh_chup(m) for m in MAU.values() if m != ma}
    k(anh_chup(ma) != goc[ma], f"{ma}: đã khác ban đầu")
    c.post(G + "/ve-ngay-dau", G)
    k(c.ma == 200 and "Đã đưa shop về ngày đầu" in c.chu and "30/11/2026" in c.chu, f"{ma}: đặt lại xong, về Tổng quan")
    moi = anh_chup(ma)
    for i, (a, b) in enumerate(zip(goc[ma], moi)):
        k(a == b, f"{ma}: phần {i} giống lần nạp đầu")
    k(all(anh_chup(m) == v for m, v in khac.items()), f"{ma}: shop khác giữ nguyên")
    c.post(G + "/ve-ngay-dau", G)
    k(c.ma == 200 and anh_chup(ma) == goc[ma], f"{ma}: bấm lần nữa vẫn đúng")
    for u in ("", "/don", "/san-pham", "/ctv", "/hoa-hong", "/chi-tra"):
        k(c.get(G + u).ma == 200, f"{ma}{u}: mở được sau khi đặt lại")
    c.post(G + "/tua-ngay", G, ngay="chi")
    k("05/12/2026" in c.chu, f"{ma}: tua tiếp được")
k(tai_khoan() == nguoi, "tài khoản, mật khẩu, phiên đăng nhập giữ nguyên")

# hai máy cùng bấm một lúc
cs = [Khach(app).dang_nhap("mint", "mint") for _ in range(2)]
ts = [Thread(target=lambda c=c: c.post("/shop/thoi-trang-mint/ve-ngay-dau", "/shop/thoi-trang-mint")) for c in cs]
[x.start() for x in ts], [x.join() for x in ts]
k(all(c.ma == 200 for c in cs) and anh_chup("thoi-trang-mint") == goc["thoi-trang-mint"], f"bấm cùng lúc {[c.ma for c in cs]}")

# quyền
truoc = {ma: anh_chup(ma) for ma in MAU.values()}
for tk in ("mint", "ctv01", "khach01", "tuanthu"):
    k(Khach(app).dang_nhap(tk, tk).post("/shop/my-pham-lan-anh/ve-ngay-dau").ma == 404, f"{tk} không đặt lại được shop người khác")
Khach(app).post("/shop/my-pham-lan-anh/ve-ngay-dau")
la = Khach(app).dang_nhap("lananh", "lananh")
k(la.c.post("/shop/my-pham-lan-anh/ve-ngay-dau").status_code == 400, "thiếu CSRF bị chặn")
k(la.c.get("/shop/my-pham-lan-anh/ve-ngay-dau").status_code == 405, "mở bằng GET không đặt lại")
k({ma: anh_chup(ma) for ma in MAU.values()} == truoc, "các lần bị chặn không đổi dữ liệu")
that.dang_nhap("chuthat", "mat-khau-thu-1")
k(that.post("/shop/shop-that/ve-ngay-dau").ma == 404, "shop tự tạo không đặt lại được")
k("Về ngày đầu" not in that.get("/shop/shop-that").chu, "shop tự tạo không có nút")
k(db.scalar(select(func.count()).select_from(Shop).where(Shop.ma == "shop-that")) == 1, "shop tự tạo còn nguyên")
# shop tự tạo bị gắn ngày riêng vẫn không xóa được
s = db.scalar(select(Shop).where(Shop.ma == "shop-that"))
s.ngay_demo = datetime(2026, 12, 1)
db.commit()
that.post("/shop/shop-that/ve-ngay-dau", "/shop/shop-that")
k("Chỉ đặt lại được shop mẫu" in that.chu and db.scalar(select(func.count()).select_from(Shop).where(Shop.ma == "shop-that")) == 1, "chỉ nhận shop mẫu")
k.xong()
