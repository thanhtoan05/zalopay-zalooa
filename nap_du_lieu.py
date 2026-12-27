"""Nạp 3 shop, 12 cộng tác viên, 183 đơn từ dữ liệu mô phỏng của nhóm.

    python nap_du_lieu.py             nạp vào cơ sở dữ liệu còn trống
    python nap_du_lieu.py --lam-lai   XÓA HẾT rồi nạp lại từ đầu
    python nap_du_lieu.py --dat-lai-mat-khau   chỉ đưa mật khẩu tài khoản mẫu về mặc định, giữ nguyên dữ liệu

Mật khẩu của mỗi tài khoản mẫu trùng với tên đăng nhập.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from mo_hinh import (ApDung, Bac, Base, BieuHoaHong, ChiTra, DonHang, HoanTien, NguoiDung, SanPham, Shop, ThamSo, ThanhVien, ket_noi,
                     phien as db)
from nghiep_vu import ky_cua, ngay_chi, quyet_toan, tinh_shop
from trang.tai_khoan import bam

GOC = Path(__file__).parent
KY_DAU, NGAY_DEMO = "2026-09", datetime(2026, 11, 30, 23, 0)
SHOP = {   # mã, chủ shop, giới thiệu, sản phẩm: (tên, giá bán, giá vốn, tồn kho, ảnh, mô tả)
    "PRG01": ("my-pham-lan-anh", "lananh", "Lan Anh", "Mỹ phẩm chăm sóc da hằng ngày.", [
        ("Bộ dưỡng ẩm da mặt", 1250000, 675000, 40, "duong_am", "Gồm sữa rửa mặt, nước cân bằng và kem dưỡng."),
        ("Son dưỡng có màu", 185000, 96000, 120, "son", "Thỏi 3,5 g, màu hồng đất."),
        ("Kem chống nắng SPF 50", 320000, 172000, 80, "chong_nang", "Tuýp 50 ml, dùng cho mặt.")]),
    "PRG02": ("thoi-trang-mint", "mint", "Shop Mint", "Quần áo nữ, có hàng sẵn.", [
        ("Áo khoác dạ nữ", 890000, 516000, 25, "ao_khoac", "Dáng dài, có lót. Size S, M, L."),
        ("Chân váy xếp ly", 340000, 197000, 45, "chan_vay", "Cạp chun, dài 75 cm."),
        ("Túi vải đeo vai", 210000, 118000, 60, "tui", "Vải canvas dày, có khóa kéo.")]),
    "PRG03": ("gia-dung-nhat-minh", "nhatminh", "Nhật Minh", "Đồ gia dụng, bảo hành 12 tháng.", [
        ("Nồi chiên không dầu 6 lít", 1890000, 1455000, 12, "noi_chien", "Công suất 1.500 W, lòng nồi tháo rời."),
        ("Ấm siêu tốc 1,7 lít", 420000, 323000, 35, "am", "Thân inox, tự ngắt khi sôi."),
        ("Đèn bàn chống cận", 360000, 277000, 30, "den", "Ba mức sáng, cổ đèn xoay được.")])}
TEN_CTV = ["Thu Hà", "Minh Khang", "Khánh Vy", "Hải Yến", "Bảo Trân", "Quốc Đạt", "Ngọc Mai", "Phương Linh", "Thanh Tâm", "Gia Hân", "Đức Huy", "Tú Anh"]


def nap(noi=print, lam_lai=False):
    may = db.get_bind()
    if lam_lai:
        Base.metadata.drop_all(may)
    Base.metadata.create_all(may)
    if db.scalar(select(NguoiDung.id).where(NguoiDung.ten_dang_nhap == "ctv01")):
        raise SystemExit("Đã có dữ liệu mẫu. Muốn làm lại từ đầu thì thêm --lam-lai (xóa hết dữ liệu hiện có).")
    D = json.loads((GOC / "du_lieu_mau.json").read_text(encoding="utf8"))
    ds_tk = []

    def nguoi(tk, ten, vai):
        n = NguoiDung(ten_dang_nhap=tk, ten=ten, mat_khau=bam.hash(tk), tao_luc=datetime(2026, 9, 1))
        db.add(n)
        ds_tk.append((vai, tk, tk))
        return n

    shop, tv, don = {}, {}, {}
    for p in D["programs"]:
        ma, tk, ten, mo_ta, ds_sp = SHOP[p["id"]]
        s = shop[p["id"]] = Shop(ma=ma, ten=p["shop"], nganh_hang=p["cat"], mo_ta=mo_ta, chu=nguoi(tk, ten, "Chủ " + p["shop"]),
                                 ngay_demo=NGAY_DEMO, tao_luc=datetime(2026, 9, 1))
        db.add(s)
        db.flush()
        for t, gia, von, ton, anh, mt in ds_sp:
            f = GOC / "anh_mau" / f"{anh}.jpg"
            db.add(SanPham(shop_id=s.id, ten=t, gia=gia, gia_von=von, ton_kho=ton, mo_ta=mt, anh=f.read_bytes(), co_anh=1))
        b = BieuHoaHong(shop_id=s.id, ten="Lũy tiến 3 bậc", bac=[Bac(moc=m, ty_le=r) for m, r in p["tiers"]])
        db.add(b)
        db.flush()
        db.add_all([ApDung(shop_id=s.id, bieu_id=b.id, tu_ky=KY_DAU),
                    ThamSo(shop_id=s.id, tu_ky=KY_DAU, so_ngay_giu=p["hold"], delta=p["delta"], theta=p["theta"])])
    for c, ten in zip(D["ctvs"], TEN_CTV):
        t = tv[c["id"]] = ThanhVien(shop_id=shop[c["prog"]].id, nguoi=nguoi(c["id"].lower(), ten, "CTV của " + shop[c["prog"]].ten), ma=c["id"],
                                    trang_thai="ngung" if c["left"] else "dang", dong_y_luc=datetime(2026, 9, 1),
                                    ngung_luc=datetime.fromisoformat(c["left"]) if c["left"] else None)
        db.add(t)
    nguoi("khach01", "Anh Tuấn", "Khách mua hàng")
    db.flush()
    hoan = {}
    for _, o, tien, luc in D["refunds"]:              # khoản hoàn sau ngày demo sẽ được ghi khi tua ngày
        if datetime.fromisoformat(luc) <= NGAY_DEMO:
            hoan.setdefault(o, []).append(HoanTien(so_tien=tien, luc=datetime.fromisoformat(luc)))
    for ma, p, c, P, von, pt, r, t in D["orders"]:
        t = datetime.fromisoformat(t)
        don[ma] = DonHang(ma=ma, shop_id=shop[p].id, thanh_vien_id=tv[c].id if c else None, gia_tri=P, gia_von=von, phuong_thuc=pt, mdr=r,
                          thanh_toan="xong", da_giao=True, tao_luc=t, tra_luc=t, ky=ky_cua(t), hoan=hoan.get(ma, []),
                          da_hoan=sum(h.so_tien for h in hoan.get(ma, [])))
    db.add_all(don.values())
    db.flush()
    for s in shop.values():                             # hai kỳ đầu đã chi đúng ngày 05 hằng tháng
        for ky in ("2026-09", "2026-10"):
            luc = ngay_chi(ky).replace(hour=9)
            kq = tinh_shop(s, luc)
            for t in tv.values():
                if t.shop_id == s.id and (con := quyet_toan(kq, t.id)["con"]):
                    db.add(ChiTra(thanh_vien_id=t.id, ky=ky, so_tien=con, luc=luc))
            db.flush()
    db.commit()
    noi(f"Đã nạp {len(shop)} shop, {len(tv)} cộng tác viên, {len(don)} đơn, {sum(map(len, hoan.values()))} khoản hoàn.")
    return ds_tk


def dat_lai_mat_khau():
    """Đặt mật khẩu tài khoản mẫu về trùng tên đăng nhập. Không đụng tới tài khoản người dùng tự đăng ký."""
    ten = [s[1] for s in SHOP.values()] + [f"ctv{i:02d}" for i in range(1, 13)] + ["khach01"]
    ds = db.scalars(select(NguoiDung).where(NguoiDung.ten_dang_nhap.in_(ten), NguoiDung.tao_luc == datetime(2026, 9, 1))).all()
    for n in ds:
        n.mat_khau = bam.hash(n.ten_dang_nhap)
        n.phien += 1                                    # đăng xuất các máy đang dùng mật khẩu cũ
    db.commit()
    return len(ds)


if __name__ == "__main__":
    may = ket_noi()
    if "--dat-lai-mat-khau" in sys.argv:
        print(f"Đã đặt lại mật khẩu cho {dat_lai_mat_khau()} tài khoản mẫu.")
        raise SystemExit
    lam_lai = "--lam-lai" in sys.argv
    if lam_lai and input(f"Sẽ XÓA HẾT dữ liệu tại {may.url.host or may.url.database}. Gõ XOA để tiếp tục: ") != "XOA":
        raise SystemExit("Đã hủy.")
    nap(lam_lai=lam_lai)
    print("Mật khẩu của tài khoản mẫu trùng với tên đăng nhập.")
