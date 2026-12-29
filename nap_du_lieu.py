"""Nạp dữ liệu mẫu: 3 shop, 12 cộng tác viên, 183 đơn từ bộ dữ liệu mô phỏng của nhóm, 20 khách kèm lịch sử chat, và shop demo Nhà Sách Hạ An.

    python nap_du_lieu.py                      nạp vào cơ sở dữ liệu còn trống
    python nap_du_lieu.py --them-demo          chỉ thêm shop demo và tài khoản tuân thủ, giữ nguyên dữ liệu khác
    python nap_du_lieu.py --dat-lai-demo       đưa 4 shop mẫu về trạng thái ban đầu, không đụng tới shop và tài khoản người dùng tự tạo
    python nap_du_lieu.py --cap-tuan-thu <tên> cho một tài khoản đã đăng ký làm bộ phận tuân thủ
    python nap_du_lieu.py --them-chat          chỉ thêm khách mẫu và lịch sử chat cho các đơn mẫu, giữ nguyên dữ liệu khác
    python nap_du_lieu.py --dat-lai-mat-khau   chỉ đưa mật khẩu tài khoản mẫu về mặc định, giữ nguyên dữ liệu
    python nap_du_lieu.py --lam-lai            XÓA HẾT rồi nạp lại từ đầu

Mật khẩu của mỗi tài khoản mẫu trùng với tên đăng nhập.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

import du_lieu_demo
import lich_su_chat
from di_tru import di_tru
from mo_hinh import (ApDung, Bac, Base, BieuHoaHong, ChiTra, ChuongTrinh, DongY, DonHang, HoanTien, KiemDuyet, NguoiDung, SanPham, SanPhamCT, Shop, ThamSo, ThanhVien, ket_noi,
                     phien as db)
from nghiep_vu import Loi, bu_dieu_chinh, khoa_shop, ky_cua, ngay_chi, quyet_toan, thong_tin_sp, tinh_shop, xoa_shop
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


MAU = datetime(2026, 9, 1)                              # dấu nhận ra tài khoản và shop mẫu


class TaiKhoan:
    """Lấy hoặc tạo tài khoản mẫu. Tên đã có người thật đăng ký thì dừng, không dùng tài khoản của họ."""

    def __init__(self):
        self.ds = []

    def __call__(self, tk, ten, vai):
        n = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == tk))
        if n and n.tao_luc != MAU:
            raise SystemExit(f"Tên đăng nhập {tk} đã có người khác đăng ký, không nạp được.")
        if not n:
            n = NguoiDung(ten_dang_nhap=tk, ten=ten, mat_khau=bam.hash(tk), tao_luc=MAU, xac_thuc_luc=MAU)
            db.add(n)
        n.xac_thuc_luc = n.xac_thuc_luc or MAU
        db.flush()
        self.ds.append((vai, tk, tk))
        return n


def nap(noi=print, lam_lai=False, demo=False):
    may = db.get_bind()
    if lam_lai:
        Base.metadata.drop_all(may)
    Base.metadata.create_all(may)
    if db.scalar(select(NguoiDung.id).where(NguoiDung.ten_dang_nhap == "ctv01")):
        raise SystemExit("Đã có dữ liệu mẫu. Muốn làm lại từ đầu thì thêm --lam-lai (xóa hết dữ liệu hiện có).")
    nguoi = TaiKhoan()
    noi(ba_shop(nguoi))
    if demo:
        noi(f"Đã nạp Nhà Sách Hạ An, {du_lieu_demo.tao(nguoi)} đơn.")
    db.commit()
    return nguoi.ds + [("Khách mua hàng", n, n) for n in lich_su_chat.ten_khach()]


def ba_shop(nguoi, chi=None):
    """chi: mã của một shop, để chỉ nạp shop đó."""
    D = json.loads((GOC / "du_lieu_mau.json").read_text(encoding="utf8"))
    ct_nap = {p for p, x in SHOP.items() if chi in (None, x[0])}
    D["programs"] = [p for p in D["programs"] if p["id"] in ct_nap]
    D["orders"] = [o for o in D["orders"] if o[1] in ct_nap]
    ma_don = {o[0] for o in D["orders"]}
    shop, tv, don, ct = {}, {}, {}, {}
    for p in D["programs"]:
        ma, tk, ten, mo_ta, ds_sp = SHOP[p["id"]]
        s = shop[p["id"]] = Shop(ma=ma, ten=p["shop"], nganh_hang=p["cat"], mo_ta=mo_ta, chu=nguoi(tk, ten, "Chủ " + p["shop"]),
                                 ngay_demo=NGAY_DEMO, tao_luc=MAU)
        db.add(s)
        db.flush()
        c = ct[p["id"]] = ChuongTrinh(shop_id=s.id, ma=p["id"], ten="Cộng tác viên " + s.ten, trang_thai="dang", tao_luc=MAU)
        db.add(c)
        db.flush()
        for t, gia, von, ton, anh, mt in ds_sp:
            f = GOC / "anh_mau" / f"{anh}.jpg"
            x = SanPham(shop_id=s.id, ten=t, gia=gia, gia_von=von, ton_kho=ton, mo_ta=mt, anh=f.read_bytes(), co_anh=1, nhom_hang=s.nganh_hang, duyet="dat")
            db.add(x)
            db.flush()
            db.add_all([SanPhamCT(chuong_trinh_id=c.id, san_pham_id=x.id),
                        KiemDuyet(shop_id=s.id, san_pham_id=x.id, nguoi="hệ thống", viec="dat", ly_do="Dữ liệu mẫu", noi_dung=thong_tin_sp(x), luc=MAU)])
        b = BieuHoaHong(shop_id=s.id, ten="Lũy tiến 3 bậc", bac=[Bac(moc=m, ty_le=r) for m, r in p["tiers"]])
        db.add(b)
        db.flush()
        db.add_all([ApDung(shop_id=s.id, chuong_trinh_id=c.id, bieu_id=b.id, tu_ky=KY_DAU),
                    ThamSo(shop_id=s.id, chuong_trinh_id=c.id, tu_ky=KY_DAU, so_ngay_giu=p["hold"], delta=p["delta"], theta=p["theta"])])
    for c, ten in zip(D["ctvs"], TEN_CTV):
        if c["prog"] not in ct_nap:
            continue
        t = tv[c["id"]] = ThanhVien(shop_id=shop[c["prog"]].id, chuong_trinh_id=ct[c["prog"]].id, nguoi=nguoi(c["id"].lower(), ten, "CTV của " + shop[c["prog"]].ten), ma=c["id"],
                                    trang_thai="ngung" if c["left"] else "dang", dong_y_luc=MAU,
                                    ngung_luc=datetime.fromisoformat(c["left"]) if c["left"] else None)
        db.add(t)
        db.flush()
        db.add_all(DongY(thanh_vien_id=t.id, loai=x, phien_ban="dữ liệu mẫu", luc=MAU) for x in ("dieu_khoan", "du_lieu"))
    hoan = {}
    for _, o, tien, luc in D["refunds"]:              # khoản hoàn sau ngày demo sẽ được ghi khi tua ngày
        if o in ma_don and datetime.fromisoformat(luc) <= NGAY_DEMO:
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
                if t.shop_id == s.id and (con := quyet_toan(kq, t)["con"]):
                    db.add(ChiTra(thanh_vien_id=t.id, ky=ky, so_tien=con, luc=luc))
            db.flush()
        bu_dieu_chinh(s)
    so_tin = lich_su_chat.tao()[1] + lich_su_chat.tao_bai()
    return f"Đã nạp {len(shop)} shop, {len(tv)} cộng tác viên, {len(don)} đơn, {sum(map(len, hoan.values()))} khoản hoàn, {so_tin} tin nhắn."


def dat_lai_shop(shop):
    """Nút Về ngày đầu: đưa đúng một shop mẫu về trạng thái ban đầu. Shop khác và mọi tài khoản giữ nguyên. Người gọi tự commit."""
    ma = shop.ma
    if ma not in {x[0] for x in SHOP.values()} | {du_lieu_demo.MA_SHOP} or shop.tao_luc != MAU or not shop.ngay_demo:
        raise Loi("Chỉ đặt lại được shop mẫu.")
    khoa_shop(shop)
    if not db.scalar(select(Shop.id).where(Shop.id == shop.id)):
        return                                          # một yêu cầu khác vừa đặt lại xong
    xoa_shop(shop)
    try:
        du_lieu_demo.tao(TaiKhoan()) if ma == du_lieu_demo.MA_SHOP else ba_shop(TaiKhoan(), ma)
    except SystemExit as e:                             # tên tài khoản mẫu đã có người khác dùng
        raise Loi(str(e))


def dat_lai_demo():
    """Xóa 4 shop mẫu rồi nạp lại. Tài khoản, kể cả của người thật, và shop khác giữ nguyên."""
    ma = [x[0] for x in SHOP.values()] + [du_lieu_demo.MA_SHOP]
    for s in db.scalars(select(Shop).where(Shop.ma.in_(ma), Shop.tao_luc == MAU, Shop.ngay_demo.isnot(None))).all():
        xoa_shop(s)
    if con := db.scalars(select(Shop.ma).where(Shop.ma.in_(ma))).all():
        raise SystemExit(f"Shop {', '.join(con)} không phải shop mẫu, không đặt lại được.")
    nguoi = TaiKhoan()
    chu = ba_shop(nguoi)
    so = du_lieu_demo.tao(nguoi)
    db.commit()
    return f"{chu}\nĐã nạp Nhà Sách Hạ An, {so} đơn."


def dat_lai_mat_khau():
    """Đặt mật khẩu tài khoản mẫu về trùng tên đăng nhập. Không đụng tới tài khoản người dùng tự đăng ký."""
    ten = [s[1] for s in SHOP.values()] + [f"ctv{i:02d}" for i in range(1, 13)] + [du_lieu_demo.CHU[0], du_lieu_demo.TUAN_THU[0]] + [c[0] for c in du_lieu_demo.CTV] + lich_su_chat.ten_khach()
    ds = db.scalars(select(NguoiDung).where(NguoiDung.ten_dang_nhap.in_(ten), NguoiDung.tao_luc == MAU)).all()
    for n in ds:
        n.mat_khau = bam.hash(n.ten_dang_nhap)
        n.phien += 1                                    # đăng xuất các máy đang dùng mật khẩu cũ
    db.commit()
    return len(ds)


if __name__ == "__main__":
    may = ket_noi()
    if "--lam-lai" not in sys.argv:
        di_tru(may)
    if "--them-demo" in sys.argv:
        so = du_lieu_demo.tao(TaiKhoan())
        db.commit()
        print(f"Đã thêm Nhà Sách Hạ An, {so} đơn, và tài khoản tuân thủ tuanthu." if so else "Đã có shop demo, không cần thêm.")
        raise SystemExit
    if "--dat-lai-demo" in sys.argv:
        print("Sẽ xóa đơn, tin nhắn và cộng tác viên của 4 shop mẫu, kể cả những gì người dùng đã làm ở các shop đó, rồi nạp lại.")
        if input(f"Dữ liệu tại {may.url.host or may.url.database}. Gõ DAT LAI để tiếp tục: ") != "DAT LAI":
            raise SystemExit("Đã hủy.")
        print(dat_lai_demo())
        raise SystemExit
    if "--cap-tuan-thu" in sys.argv:
        ten = sys.argv[-1]
        n = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == ten))
        if not n:
            raise SystemExit(f"Không có tài khoản {ten}.")
        if db.scalar(select(Shop.id).where(Shop.chu_id == n.id).limit(1)) or db.scalar(select(ThanhVien.id).where(ThanhVien.nguoi_id == n.id).limit(1)):
            raise SystemExit("Tài khoản này đang có shop hoặc đang làm cộng tác viên nên không kiểm duyệt được.")
        n.vai, n.phien = "tuan_thu", n.phien + 1
        db.commit()
        print(f"{ten} đã là tài khoản tuân thủ. Đăng nhập lại để dùng.")
        raise SystemExit
    if "--dat-lai-mat-khau" in sys.argv:
        print(f"Đã đặt lại mật khẩu cho {dat_lai_mat_khau()} tài khoản mẫu.")
        raise SystemExit
    if "--them-chat" in sys.argv:
        so_don, so_tin = lich_su_chat.tao()
        so_bai = lich_su_chat.tao_bai()
        db.commit()
        print(f"Đã thêm {so_tin} tin cho {so_don} đơn mẫu và {so_bai} tin truyền thông." if so_don or so_bai else "Đã có lịch sử chat, không cần thêm.")
        raise SystemExit
    lam_lai = "--lam-lai" in sys.argv
    if lam_lai and input(f"Sẽ XÓA HẾT dữ liệu tại {may.url.host or may.url.database}. Gõ XOA để tiếp tục: ") != "XOA":
        raise SystemExit("Đã hủy.")
    nap(lam_lai=lam_lai, demo=True)
    print("Mật khẩu của tài khoản mẫu trùng với tên đăng nhập.")
