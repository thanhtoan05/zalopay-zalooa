"""Shop demo "Nhà Sách Hạ An": đủ các tình huống trong đặc tả, chạy lại luôn ra cùng một kết quả với cùng HAT.

Mọi người, đơn hàng và số tiền ở đây đều do nhóm đặt ra. Kịch bản trình bày nằm ở docs/DEMO_GUIDE.md.
"""
from datetime import datetime, timedelta
from pathlib import Path
from random import Random

from sqlalchemy import select

import lich_su_chat
from kiem_duyet import CAN_CU_KHAC, NHOM
from mo_hinh import (ApDung, Bac, BieuHoaHong, ChiTra, ChuongTrinh, DongDon, DongY, DonHang, HoanTien, KiemDuyet, SanPham, SanPhamCT, Shop, ThamSo, ThanhVien, TinNhan,
                     phien as db)
from nghiep_vu import PHUONG_THUC, TIN_DA_GIAO, TIN_DA_TRA, bu_dieu_chinh, ky_cua, ngay_chi, nhan_don, quyet_toan, thong_tin_sp, tin_hoan, tinh_shop

HAT = 20261130                                          # đổi số này thì các đơn không qua cộng tác viên thay đổi theo
MA_SHOP, NGAY_DEMO, DAU = "nha-sach-ha-an", datetime(2026, 11, 30, 23, 0), datetime(2026, 9, 1)
CHU, CTV, TUAN_THU = ("haan", "Hạ An"), [("demo01", "Gia Bảo"), ("demo02", "Tuệ Nhi"), ("demo03", "Hoàng Long"), ("demo04", "An Nhiên"), ("demo05", "Đức Trí")], ("tuanthu", "Bộ phận tuân thủ")
BAC = [(0, .05), (10_000_000, .08), (30_000_000, .1)]
SACH = "Sách, văn phòng phẩm"
# khóa: tên, giá, giá vốn (None là chưa khai), tồn kho, ảnh, mô tả, kết quả kiểm duyệt, căn cứ, lý do
SP = {
    "truyen": ("Bộ truyện thiếu nhi 50 cuốn", 2_900_000, 1_740_000, 30, "truyen", "Trọn bộ 50 cuốn, bìa mềm, có hộp đựng.", "dat", "", ""),
    "ban": ("Bàn học gấp gọn", 1_200_000, 720_000, 25, "ban_hoc", "Mặt gỗ 80 x 50 cm, chân thép gấp được.", "dat", "", ""),
    "tudien": ("Từ điển Anh Việt", 500_000, 300_000, 60, "tu_dien", "Bìa cứng, khổ 16 x 24 cm.", "dat", "", ""),
    "maydoc": ("Máy đọc sách 6 inch", 4_000_000, 2_800_000, 12, "may_doc", "Màn hình 6 inch, có đèn nền, bộ nhớ 16 GB.", "dat", "", ""),
    "khung": ("Khung ảnh để bàn", 250_000, None, 40, "khung_anh", "Khung gỗ, vừa ảnh 13 x 18 cm.", "dat", "", ""),
    "vo": ("Vở ô ly 10 quyển", 90_000, 54_000, 200, "vo", "Vở 96 trang, giấy trắng ngà.", "cho", "", ""),
    "den": ("Đèn kẹp đọc sách", 180_000, 108_000, 45, "den_kep", "Kẹp vào bìa sách, sạc bằng USB.", "cho", "", ""),
    "but": ("Bút máy luyện chữ", 150_000, 85_000, 70, None, "Ngòi thanh đậm, kèm 5 ống mực.", "bo_sung", "", "Thiếu ảnh."),
    "so": ("Sổ tay đầu tư tiền ảo", 120_000, 50_000, 50, "so_tay", "Hướng dẫn mua bán tiền ảo cho người mới.", "tu_choi", NHOM["rui_ro"], "Nội dung về tiền ảo chưa được nhận ở giai đoạn này."),
    "the": ("Bộ thẻ học chữ", 160_000, 80_000, 35, "the_hoc", "Bộ 100 thẻ, chất liệu an toàn cho trẻ.", "go", CAN_CU_KHAC["ro_rang"], "Ghi là an toàn cho trẻ nhưng không có giấy chứng nhận.")}
CT = [("SACHHAAN", "Sách và đồ dùng học tập", "dang", ("truyen", "ban", "tudien", "maydoc", "but", "so", "the")), ("TRANGTRI", "Đồ trang trí bàn học", "ngung", ("khung",)),
      ("HOCTAP", "Đèn và vở học sinh", "cho", ("vo", "den"))]
# cộng tác viên, chương trình, sản phẩm, số lượng, khách, thời điểm trả tiền, phương thức, [(tiền hoàn, thời điểm)]
DON = [
    (1, 0, "tudien", 20, 2, "2026-09-10T09:20", "QR", []),
    (1, 0, "truyen", 10, 3, "2026-10-08T10:05", "Ví ZaloPay", []),
    (1, 0, "ban", 5, 4, "2026-10-20T15:40", "Ví ZaloPay", [(6_000_000, "2026-11-10T10:00")]),       # 35 triệu còn 29 triệu, hoàn sau thời gian giữ
    (1, 0, "tudien", 20, 5, "2026-11-12T08:30", "Thẻ", []),
    (1, 0, "truyen", 1, 6, "2026-11-28T19:15", "Ví ZaloPay", []),                                   # còn trong thời gian giữ
    (2, 0, "truyen", 10, 7, "2026-11-06T11:00", "Ví ZaloPay", []),                                  # đủ 35 triệu, để hoàn 6 triệu khi trình bày
    (2, 0, "ban", 5, 8, "2026-11-16T14:25", "Ví ZaloPay", []),
    (3, 0, "maydoc", 1, 9, "2026-11-05T20:10", "Ví ZaloPay", []),                                   # mức riêng 25%, biên lợi nhuận thấp
    (3, 0, "maydoc", 2, 10, "2026-11-10T09:45", "QR", [(4_000_000, "2026-11-14T16:00")]),           # hoàn trong thời gian giữ
    (4, 0, "ban", 1, 2, "2026-11-07T13:30", "Ví ZaloPay", [(1_200_000, "2026-11-12T09:00")]),       # hoàn đủ, doanh thu thuần âm
    (4, 1, "khung", 4, 3, "2026-10-15T18:05", "QR", []),                                            # chưa khai giá vốn
    (5, 0, "tudien", 20, 4, "2026-09-15T10:50", "Ví ZaloPay", [(10_000_000, "2026-11-08T11:20")]),  # đã chi rồi mới hoàn, đã rời chương trình
    (0, 0, "tudien", 1, 9, "2026-11-20T21:00", "QR", [])]                                           # mở link của người đã rời
ROI = {5: datetime(2026, 11, 1, 9, 0)}


def tao(nguoi):
    """nguoi(tên đăng nhập, tên hiển thị, vai) lấy hoặc tạo tài khoản mẫu. Người gọi tự commit. Trả về số đơn."""
    if db.scalar(select(Shop.id).where(Shop.ma == MA_SHOP)):
        return 0
    r = Random(HAT)
    chu, tt = nguoi(*CHU, "Chủ Nhà Sách Hạ An"), nguoi(*TUAN_THU, "Bộ phận tuân thủ")
    tt.vai = "tuan_thu"
    shop = Shop(ma=MA_SHOP, ten="Nhà Sách Hạ An", nganh_hang=SACH, mo_ta="Sách và đồ dùng học tập cho học sinh.", chu=chu, ngay_demo=NGAY_DEMO, tao_luc=DAU)
    db.add(shop)
    db.flush()
    sp, cts = {}, []

    def kd(p, viec, ng, luc, can_cu="", ly_do=""):
        db.add(KiemDuyet(shop_id=shop.id, san_pham_id=p.id, nguoi=ng, viec=viec, can_cu=can_cu, ly_do=ly_do, noi_dung=thong_tin_sp(p), luc=luc))
    for i, (k, (ten, gia, von, ton, anh, mo_ta, duyet, can_cu, ly_do)) in enumerate(SP.items()):
        p = sp[k] = SanPham(shop_id=shop.id, ten=ten, gia=gia, gia_von=von or 0, co_gia_von=von is not None, ton_kho=ton, mo_ta=mo_ta, nhom_hang=SACH, duyet=duyet, ly_do=ly_do, bi_go=duyet == "go",
                            anh=(Path(__file__).parent / "anh_mau" / f"{anh}.jpg").read_bytes() if anh else None, co_anh=int(anh is not None))
        db.add(p)
        db.flush()
        gui = datetime(2026, 11, 29, 15, i) if duyet in ("cho", "bo_sung", "tu_choi") else DAU + timedelta(hours=8, minutes=i)
        kd(p, "gui", "haan", gui, ly_do=ly_do if duyet == "bo_sung" else "")
        if duyet in ("dat", "go"):
            kd(p, "dat", "tuanthu", DAU + timedelta(hours=10, minutes=i))
        if duyet in ("tu_choi", "go"):
            kd(p, duyet, "tuanthu", datetime(2026, 11, 30, 9, i), can_cu, ly_do)
    b = BieuHoaHong(shop_id=shop.id, ten="Lũy tiến 5, 8, 10%", bac=[Bac(moc=m, ty_le=t) for m, t in BAC])
    rieng = BieuHoaHong(shop_id=shop.id, ten="Riêng máy đọc sách 25%", bac=[Bac(moc=0, ty_le=.25)])
    db.add_all([b, rieng])
    db.flush()
    for ma, ten, tt_, ds in CT:
        c = ChuongTrinh(shop_id=shop.id, ma=ma, ten=ten, trang_thai=tt_, ly_do="Shop ngừng chương trình." if tt_ == "ngung" else "", tao_luc=DAU)
        db.add(c)
        db.flush()
        db.add_all([SanPhamCT(chuong_trinh_id=c.id, san_pham_id=sp[k].id) for k in ds] + [
            ApDung(shop_id=shop.id, chuong_trinh_id=c.id, bieu_id=b.id, tu_ky="2026-09"), ThamSo(shop_id=shop.id, chuong_trinh_id=c.id, tu_ky="2026-09", so_ngay_giu=7, delta=0, theta=.1)])
        cts.append(c)
    tv = {}
    for i, (tk, ten) in enumerate(CTV, 1):
        n = nguoi(tk, ten, "CTV của Nhà Sách Hạ An")
        for c in (0, 1) if i == 4 else (0,):
            t = tv[i, c] = ThanhVien(shop_id=shop.id, chuong_trinh_id=cts[c].id, nguoi_id=n.id, ma=f"HAAN{i:02d}" + ("B" if c else ""), trang_thai="ngung" if i in ROI else "dang", dong_y_luc=DAU,
                                     ngung_luc=ROI.get(i), ngung_boi="ctv" if i in ROI else "")
            db.add(t)
            db.flush()
            db.add_all(DongY(thanh_vien_id=t.id, loai=x, phien_ban="dữ liệu mẫu", luc=DAU) for x in ("dieu_khoan", "du_lieu"))
    db.add(ApDung(shop_id=shop.id, chuong_trinh_id=cts[0].id, thanh_vien_id=tv[3, 0].id, bieu_id=rieng.id, tu_ky="2026-09"))
    khach = {i + 1: n for i, n in lich_su_chat.cac_khach()}
    ds = [(*x, "xong") for x in DON]
    for _ in range(12):                                 # đơn khách tự mua, không qua cộng tác viên
        luc = DAU + timedelta(days=r.randint(1, 88), hours=r.randint(8, 21), minutes=r.randint(0, 59))
        ds.append((None, 0, r.choice(("truyen", "ban", "tudien", "khung")), r.randint(1, 2), r.randint(2, 12), luc.isoformat(), r.choice(list(PHUONG_THUC)), [], "xong"))
    ds += [(None, 0, "ban", 1, 11, "2026-11-30T20:10", "Thẻ", [], "loi"), (None, 0, "tudien", 2, 12, "2026-11-30T20:40", "", [], "huy"), (2, 0, "tudien", 1, 5, "2026-11-30T21:30", "", [], "cho")]
    quen = set()
    for i, (c, ct, k, sl, kh, luc, pt, hoan, tt_) in enumerate(sorted(ds, key=lambda x: x[5]), 1):
        p, luc, n, xong = sp[k], datetime.fromisoformat(luc), khach.get(kh) or next(iter(khach.values())), tt_ == "xong"
        giao = luc + timedelta(days=1, hours=2)
        d = DonHang(ma=f"HA{i:04d}", shop_id=shop.id, nguoi_mua_id=n.id, thanh_vien_id=tv[c, ct].id if c else None, ghi_chu_nguon="HAAN05 không còn trong chương trình" if c == 0 else "",
                    gia_tri=p.gia * sl, gia_von=p.gia_von * sl, co_gia_von=p.co_gia_von, phuong_thuc=pt, mdr=PHUONG_THUC.get(pt, 0.0), thanh_toan=tt_, da_giao=xong and giao < NGAY_DEMO, tao_luc=luc,
                    tra_luc=luc if xong else None, ky=ky_cua(luc) if xong else None, da_hoan=sum(t for t, _ in hoan), hoan=[HoanTien(so_tien=t, luc=datetime.fromisoformat(l)) for t, l in hoan],
                    dong=[DongDon(san_pham_id=p.id, ten=p.ten, so_luong=sl, don_gia=p.gia)])
        d.shop = shop
        db.add(d)
        db.flush()
        if n.id not in quen:
            quen.add(n.id)
            db.add_all([TinNhan(shop_id=shop.id, nguoi_id=n.id, tu_shop=t, noi_dung=x, da_doc=True, luc=luc - timedelta(minutes=m)) for t, x, m in (
                (False, f"{p.ten} còn hàng không shop?", 25), (True, "Dạ còn ạ, bạn bấm Xem hàng để đặt nhé.", 21))])
        if xong:
            nhan_don(d, *TIN_DA_TRA, luc)
            if d.da_giao:
                nhan_don(d, *TIN_DA_GIAO, giao)
            for h in d.hoan:
                nhan_don(d, *tin_hoan(h.so_tien, d), h.luc)
    db.flush()
    for ky in ("2026-09", "2026-10"):                   # hai kỳ đầu đã chi đúng ngày 05 hằng tháng
        luc = ngay_chi(ky).replace(hour=9)
        kq = tinh_shop(shop, luc)
        for t in kq["tv"].values():
            if con := quyet_toan(kq, t)["con"]:
                db.add(ChiTra(thanh_vien_id=t.id, ky=ky, so_tien=con, luc=luc))
        db.flush()
    bu_dieu_chinh(shop)
    return len(ds)
