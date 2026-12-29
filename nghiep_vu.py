"""Nghiệp vụ: chính sách theo kỳ, đơn hàng, hoàn tiền, hoa hồng, chi trả.

Mọi con số tài chính đều đi qua các hàm trong tai_chinh.py.
"""
import json
import secrets
import unicodedata
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from mo_hinh import (ApDung, Bac, BieuHoaHong, ChiTra, ChuongTrinh, DieuChinh, DonHang, DongDon, HoanTien, KiemDuyet, NhatKy, QuanTam, SanPham, SanPhamCT, Shop,
                     ThamSo, ThanhVien, ThongBao, TinNhan, YeuCauHoan, phien as db)
from tai_chinh import (CoDinh, LoiBac, apply_refund, commission_status, contribution_margin, kiem_tra_bieu_bac, net_revenue, settle_payout,
                       validate_inputs, withhold_tax)


PHUONG_THUC = {"Ví ZaloPay": 0.008, "QR": 0.011, "Thẻ": 0.015}   # phí giả định, mỗi shop sửa được
NGAY_CHI = (5, 10, 15)                                  # kỳ chi trả cho chọn: ngày này của tháng sau
THAM_SO_DAU = {"so_ngay_giu": 7, "delta": 1, "theta": 0.1, "ngay_chi": 5, "thue": "none", "thue_suat": 0.0, "thue_nguong": 0}
TIEN_TOI_DA = 1_000_000_000
NGUONG_CAN_TRU = 0.08                                   # KPI ở Bảng 3.3: hoa hồng phải cấn trừ không quá 8% hoa hồng đã khả dụng
THUE_GOI_Y = (0.1, 5_000_000)                           # mức điền sẵn khi shop bật khấu trừ thuế, theo mục 3.2.1


class Loi(Exception):
    """Lỗi nghiệp vụ, nội dung hiển thị thẳng cho người dùng. o là tên ô nhập bị sai, nếu có."""

    def __init__(self, chu, o=None):
        super().__init__(chu)
        self.o = o


def ky_cua(t):
    return t.strftime("%Y-%m")


def ky_sau(ky):
    y, m = map(int, ky.split("-"))
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def ngay_chi(ky, ngay=5):
    return datetime(*map(int, ky_sau(ky).split("-")), ngay)


def ky_chu(ky):
    return f"{ky[5:]}/{ky[:4]}"


def ma_ngau_nhien(dau, n=6):
    return dau + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(n))


def bao(nguoi_id, luc, tieu_de, noi_dung="", lien_ket="", shop=None):
    db.add(ThongBao(nguoi_id=nguoi_id, luc=luc, tieu_de=tieu_de, noi_dung=noi_dung, lien_ket=lien_ket,
                    shop_id=shop.id if shop else None))


TIN_DA_TRA = "Thanh toán thành công", "Cảm ơn bạn đã mua hàng. Shop sẽ sớm chuẩn bị đơn."
TIN_DA_GIAO = "Đơn hàng đã giao", "Shop đã giao đơn của bạn."


def tin_hoan(so_tien, don):
    return "Đã hoàn tiền", f"Shop đã hoàn {vnd(so_tien)} về {don.phuong_thuc}."


def nhan_don(don, tieu_de, noi_dung, luc=None):
    """Gửi tin giao dịch vào khung chat của khách với shop."""
    if don.nguoi_mua_id:
        db.add(TinNhan(shop_id=don.shop_id, nguoi_id=don.nguoi_mua_id, tu_shop=True, don_id=don.id, tieu_de=tieu_de,
                       noi_dung=noi_dung, luc=luc or don.shop.bay_gio()))


def gui_bai(shop, bai):
    """Gửi bài cho mọi người đang quan tâm, trả về các tin đã tạo."""
    db.add(bai)
    db.flush()
    nguoi = db.scalars(select(QuanTam.nguoi_id).where(QuanTam.shop_id == shop.id, QuanTam.luc <= bai.luc)).all()
    tin = [TinNhan(shop_id=shop.id, nguoi_id=n, tu_shop=True, bai_id=bai.id, tieu_de=bai.tieu_de, noi_dung=bai.noi_dung, luc=bai.luc) for n in nguoi]
    db.add_all(tin)
    return tin


def ghi(shop, nguoi, viec, cu="", moi=""):
    db.add(NhatKy(shop_id=shop.id, nguoi=nguoi.ten_dang_nhap if nguoi else "hệ thống", viec=viec, cu=cu, moi=moi, luc=shop.bay_gio()))


def khoa_shop(shop):
    """Giữ khóa hàng của shop đến hết giao dịch, để hai yêu cầu đổi chính sách hoặc chi trả không chen nhau."""
    db.execute(select(Shop.id).where(Shop.id == shop.id).with_for_update())


def khong_dau(s):
    return unicodedata.normalize("NFD", s.lower().replace("đ", "d")).encode("ascii", "ignore").decode()


def vnd(x):
    return f"{int(round(x)):,}".replace(",", ".").replace("-", "−") + "đ"


def pct(x):
    return f"{float(x) * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",").replace("-", "−") + "%"


def bang_phi(shop):
    """Phí thanh toán theo phương thức đang áp dụng cho đơn mới của shop."""
    return {**PHUONG_THUC, **(json.loads(shop.mdr) if shop.mdr else {})}


# ---------- Chính sách theo kỳ ----------
class ChinhSach:
    """Đọc một lần toàn bộ chính sách của một chương trình rồi tra theo kỳ."""

    def __init__(self, ct):
        self.ap = db.scalars(select(ApDung).where(ApDung.chuong_trinh_id == ct.id).order_by(ApDung.tu_ky, ApDung.id)).all()
        self.ts = db.scalars(select(ThamSo).where(ThamSo.chuong_trinh_id == ct.id).order_by(ThamSo.tu_ky)).all()

    def tham_so(self, ky):
        dung = [t for t in self.ts if t.tu_ky <= ky]
        return dung[-1] if dung else self.ts[0]

    def _moi_nhat(self, tv_id, ky):
        g = [a for a in self.ap if a.thanh_vien_id == tv_id and a.tu_ky <= ky]
        return g[-1] if g else None

    def bieu(self, tv_id, ky):
        a = self._moi_nhat(tv_id, ky) if tv_id else None
        if a and a.bieu_id:
            return a.bieu
        g = self._moi_nhat(None, ky) or next(a for a in self.ap if a.thanh_vien_id is None)
        return g.bieu

    def rieng(self, tv_id, ky):
        a = self._moi_nhat(tv_id, ky)
        return a.bieu if a and a.bieu_id else None


def cac_chuong_trinh(shop):
    return db.scalars(select(ChuongTrinh).where(ChuongTrinh.shop_id == shop.id).order_by(ChuongTrinh.id)).all()


def kiem_bac(bac):
    if isinstance(bac, CoDinh):
        if not 1 <= bac.tien <= 100_000_000:
            raise Loi("Số tiền mỗi đơn: từ 1đ đến 100.000.000đ.", "tien_don")
        return
    if len(bac) > 10:
        raise Loi("Biểu hoa hồng có tối đa 10 bậc.", "bac")
    try:
        kiem_tra_bieu_bac(bac)
    except LoiBac as e:
        raise Loi(str(e), f"{e.o}{e.bac}")


def tao_bieu(shop, nguoi, ten, bac):
    ten = ten.strip()
    if not 1 <= len(ten) <= 60:
        raise Loi("Tên biểu hoa hồng cần từ 1 đến 60 ký tự.", "ten_bieu")
    kiem_bac(bac)
    b = BieuHoaHong(shop_id=shop.id, ten=ten, co_dinh=getattr(bac, "tien", 0), bac=[Bac(moc=m, ty_le=r) for m, r in bac])
    db.add(b)
    db.flush()
    ghi(shop, nguoi, "Tạo biểu hoa hồng", moi=mo_ta_bieu(b))
    return b


def mo_ta_bieu(b):
    if b is None:
        return "Theo mặc định của chương trình"
    if b.co_dinh:
        return f"{b.ten}: {vnd(b.co_dinh)} mỗi đơn"
    g = b.bang()
    return f"{b.ten}: " + (pct(g[0][1]) if len(g) == 1 else "; ".join(f"{'trên' if m else 'từ'} {vnd(m)} {pct(r)}" for m, r in g))


def trung_ten(shop, ten, tru=None):
    """Tên không được trùng chương trình chưa ngừng của cùng shop."""
    return any(c.ten.casefold() == ten.casefold() and c.trang_thai != "ngung" and c.id != tru for c in cac_chuong_trinh(shop))


def tao_chuong_trinh(shop, nguoi, ten, sp, bac, tham_so):
    """US-01. Chương trình mới ở trạng thái Chờ duyệt, sản phẩm được gửi kiểm duyệt."""
    from kiem_duyet import gui_duyet
    if not nguoi.xac_thuc_luc:
        raise Loi("Cần xác thực danh tính chủ shop trước khi tạo chương trình.")
    khoa_shop(shop)
    if not ten:
        raise Loi("Tên chương trình: chưa nhập.", "ten")
    if trung_ten(shop, ten):
        raise Loi("Tên này trùng với một chương trình chưa ngừng của shop.", "ten")
    if not sp:
        raise Loi("Chọn ít nhất một sản phẩm.", "sp")
    kiem_bac(bac)
    kiem_tham_so(tham_so)
    luc = shop.bay_gio()
    ct = ChuongTrinh(shop_id=shop.id, ma=ma_ngau_nhien("CT"), ten=ten, trang_thai="cho", tao_luc=luc)
    db.add(ct)
    db.flush()
    ghi(shop, nguoi, "Tạo chương trình", moi=f"{ct.ma} · {ten}")
    b = tao_bieu(shop, nguoi, ten, bac)
    db.add_all([ApDung(shop_id=shop.id, chuong_trinh_id=ct.id, bieu_id=b.id, tu_ky=ky_cua(luc)),
                ThamSo(shop_id=shop.id, chuong_trinh_id=ct.id, tu_ky=ky_cua(luc), **tham_so)])
    for p in sp:
        them_sp(ct, p, gui_duyet)
    cap_nhat_trang_thai(ct)
    return ct


def them_sp(ct, sp, gui_duyet):
    db.add(SanPhamCT(chuong_trinh_id=ct.id, san_pham_id=sp.id))
    db.flush()
    db.expire(ct, ["san_pham"])
    if sp.duyet == "nhap":
        gui_duyet(sp)


def cap_nhat_trang_thai(ct):
    """Đang hoạt động khi có ít nhất một sản phẩm đạt kiểm duyệt; hết sản phẩm đạt thì về Chờ duyệt."""
    db.flush()
    db.expire(ct, ["san_pham"])
    co = any(p.duyet == "dat" for p in ct.san_pham)
    moi = "dang" if ct.trang_thai == "cho" and co else "cho" if ct.trang_thai == "dang" and not co else None
    if moi:
        ct.trang_thai = moi
        ghi(ct.shop, None, f"Chương trình {ct.ma}", moi="Đang hoạt động" if co else "Chờ duyệt, chưa có sản phẩm đạt kiểm duyệt")
        bao(ct.shop.chu_id, ct.shop.bay_gio(), "Chương trình đã hoạt động" if co else "Chương trình tạm dừng nhận đơn", f"{ct.ten} ({ct.ma})" + ("" if co else ": chưa có sản phẩm đạt kiểm duyệt."),
            f"/shop/{ct.shop.ma}/hoa-hong?ct={ct.id}", ct.shop)


def ky_ap_dung(ct, tv=None):
    """Thay đổi chính sách áp dụng từ kỳ sau (Bảng 2.3). Chỉ áp dụng ngay khi chưa có ai tham gia theo chính sách cũ."""
    nay = ky_cua(ct.shop.bay_gio())
    q = select(ThanhVien.id).where(ThanhVien.chuong_trinh_id == ct.id, ThanhVien.dong_y_luc.isnot(None))
    return ky_sau(nay) if db.scalar(q.where(ThanhVien.id == tv.id) if tv else q.limit(1)) else nay


def gan_bieu(ct, nguoi, bieu_id, tv=None):
    shop = ct.shop
    khoa_shop(shop)
    bieu = None
    if bieu_id:
        bieu = db.scalar(select(BieuHoaHong).where(BieuHoaHong.id == bieu_id, BieuHoaHong.shop_id == shop.id, BieuHoaHong.ngung.is_(False)))
        if not bieu:
            raise Loi("Biểu hoa hồng không tồn tại hoặc đã ngừng dùng.")
    elif tv is None:
        raise Loi("Hãy chọn biểu hoa hồng mặc định.")
    tu, cs = ky_ap_dung(ct, tv), ChinhSach(ct)
    cu = cs.rieng(tv.id, tu) if tv else cs.bieu(None, tu)
    if (cu.id if cu else None) == (bieu.id if bieu else None):
        return tu
    for a in cs.ap:                                     # lựa chọn cho cùng kỳ hoặc kỳ xa hơn được thay bằng lần chọn này; lịch sử nằm ở nhật ký
        if a.thanh_vien_id == (tv.id if tv else None) and a.tu_ky >= tu:
            db.delete(a)
    db.add(ApDung(shop_id=shop.id, chuong_trinh_id=ct.id, thanh_vien_id=tv.id if tv else None, bieu_id=bieu.id if bieu else None, tu_ky=tu))
    ghi(shop, nguoi, f"Đổi hoa hồng của {tv.ma}" if tv else f"Đổi hoa hồng mặc định, {ct.ma}", mo_ta_bieu(cu), f"{mo_ta_bieu(bieu)} (từ kỳ {ky_chu(tu)})")
    dang = [tv] if tv else [t for t in db.scalars(select(ThanhVien).where(ThanhVien.chuong_trinh_id == ct.id)) if not cs.rieng(t.id, tu)]
    for t in dang:
        if t.trang_thai == "dang":
            bao(t.nguoi_id, shop.bay_gio(), "Mức hoa hồng thay đổi", f"{shop.ten}: {mo_ta_bieu(bieu)}, từ kỳ {ky_chu(tu)}.", f"/ctv/{t.id}/chinh-sach", shop)
    return tu


def kiem_tham_so(m):
    if not 0 <= m["so_ngay_giu"] <= 60:
        raise Loi("Thời gian giữ: số ngày từ 0 đến 60.", "so_ngay_giu")
    if m["delta"] not in (0, 1):
        raise Loi("Hãy chọn cơ sở tính hoa hồng.", "delta")
    if not 0 <= m["theta"] < 1:
        raise Loi("Ngưỡng cảnh báo: từ 0% đến dưới 100%.", "theta")
    if m["ngay_chi"] not in NGAY_CHI:
        raise Loi("Hãy chọn kỳ chi trả trong danh sách.", "ngay_chi")
    try:
        withhold_tax(0, m["thue"], m["thue_suat"], m["thue_nguong"])
    except ValueError as e:
        raise Loi(str(e), "thue_suat")


def mo_ta_tham_so(t):
    lay = t.get if isinstance(t, dict) else lambda c: getattr(t, c)
    return (f"giữ {lay('so_ngay_giu')} ngày, tính {'sau' if lay('delta') else 'trước'} phí, ngưỡng {pct(lay('theta'))}, chi ngày {lay('ngay_chi'):02d} tháng sau, "
            + (f"thuế {pct(lay('thue_suat'))} từ {vnd(lay('thue_nguong'))} mỗi lần chi" if lay("thue") != "none" else "không khấu trừ thuế"))


def doi_tham_so(ct, nguoi, moi):
    kiem_tham_so(moi)
    shop = ct.shop
    khoa_shop(shop)
    tu, cs = ky_ap_dung(ct), ChinhSach(ct)
    cu = cs.tham_so(tu)
    if all(getattr(cu, c) == v for c, v in moi.items()):
        return tu
    ghi(shop, nguoi, f"Đổi chính sách, {ct.ma}", mo_ta_tham_so(cu), f"{mo_ta_tham_so(moi)} (từ kỳ {ky_chu(tu)})")
    t = next((t for t in cs.ts if t.tu_ky == tu), None)
    if not t:
        t = ThamSo(shop_id=shop.id, chuong_trinh_id=ct.id, tu_ky=tu)
        db.add(t)
    for c, v in moi.items():
        setattr(t, c, v)
    for tv in db.scalars(select(ThanhVien).where(ThanhVien.chuong_trinh_id == ct.id, ThanhVien.trang_thai == "dang")):
        bao(tv.nguoi_id, shop.bay_gio(), "Chính sách hoa hồng thay đổi", f"{shop.ten}, từ kỳ {ky_chu(tu)}.", f"/ctv/{tv.id}/chinh-sach", shop)
    return tu


# ---------- Tính hoa hồng ----------
def tinh_shop(shop, d=None, them_hoan=None, thu_bieu=None, bo_hoan=None):
    """Tính lại từ đơn gốc cho mọi chương trình của shop đến thời điểm d.

    them_hoan: (don_id, so_tien, luc) để xem trước một khoản hoàn. bo_hoan: bỏ một khoản hoàn ra.
    thu_bieu : (chuong_trinh_id, [(moc, ty_le)]) để so với mức khác trên cùng các đơn.
    """
    d = d or shop.bay_gio()
    tv = {t.id: t for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id))}
    cs = {c.id: ChinhSach(c) for c in cac_chuong_trinh(shop)}
    don = [{"id": x.id, "ma": x.ma, "P": x.gia_tri, "cogs": x.gia_von if x.co_gia_von else None, "mdr": x.mdr, "paid": x.tra_luc, "ky": x.ky, "tv": x.thanh_vien_id,
            "tu_link": bool(x.thanh_vien_id or x.ghi_chu_nguon), "mdr_hoan": x.mdr_hoan, "thu_hoi": x.thu_hoi}
           for x in db.execute(select(DonHang.id, DonHang.ma, DonHang.gia_tri, DonHang.gia_von, DonHang.co_gia_von, DonHang.mdr, DonHang.tra_luc, DonHang.ky, DonHang.thanh_vien_id,
                                      DonHang.ghi_chu_nguon, DonHang.mdr_hoan, DonHang.thu_hoi)
                               .where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong", DonHang.tra_luc <= d).order_by(DonHang.tra_luc, DonHang.id))]
    hoan = [{"hoan_id": h.id, "id": h.don_id, "so_tien": h.so_tien, "luc": h.luc} for h in db.execute(
        select(HoanTien.id, HoanTien.don_id, HoanTien.so_tien, HoanTien.luc).join(DonHang).where(DonHang.shop_id == shop.id, HoanTien.luc <= d).order_by(HoanTien.luc, HoanTien.id)) if h.id != bo_hoan]
    if them_hoan:
        hoan.append({"hoan_id": None, **dict(zip(("id", "so_tien", "luc"), them_hoan))})
    don, hoan, loi = validate_inputs(don, hoan, {i: t.ngung_luc for i, t in tv.items()})
    kq = {"d": d, "don": don, "loi": loi, "hoa_hong": {}, "dieu_chinh": [], "A": {}, "ky_don": sorted({x["ky"] for x in don}), "ky_qt": [], "cs": cs, "tv": tv}
    k = kq["ky_don"][0] if don else ky_cua(d)
    while k <= ky_cua(d):
        kq["ky_qt"].append(k)
        k = ky_sau(k)
    ref, nhom = {}, {}
    for h in hoan:
        ref[h["id"]] = ref.get(h["id"], 0) + h["so_tien"]
    for x in don:
        x["Ref"], x["c_k"], x["h_k"], x["trang_thai"] = ref.get(x["id"], 0), 0, None, ""
        x["Fee"], x["NR"] = net_revenue(x["P"], x["mdr"], x["Ref"], x["mdr_hoan"])
        x["ct"] = tv[x["tv"]].chuong_trinh_id if x["tv"] else None
        if x["tv"]:
            x["h_k"], x["trang_thai"] = commission_status(x["paid"], cs[x["ct"]].tham_so(x["ky"]).so_ngay_giu, d)
            nhom.setdefault((x["tv"], x["ky"]), []).append(x)
    for (t, ky), g in nhom.items():
        A, ct = kq["A"].setdefault(t, dict.fromkeys(kq["ky_qt"], 0)), tv[t].chuong_trinh_id
        bac = thu_bieu[1] if thu_bieu and thu_bieu[0] == ct else cs[ct].bieu(t, ky).bang()
        ids = {x["id"] for x in g}
        r = apply_refund(g, [h for h in hoan if h["id"] in ids], bac, cs[ct].tham_so(ky).delta)
        cho = 0
        for x, c, c0 in zip(g, r["c_k"], r["ghi_nhan"]):
            x["c_k"] = c
            if x["trang_thai"] == "Khả dụng":
                A[ky_cua(x["h_k"])] += c0
            else:
                cho += c0
        ma = {x["id"]: x["ma"] for x in g}
        for x in r["dieu_chinh"]:
            kq["dieu_chinh"].append({"tv": t, "ky": ky, "ma": ma[x["id"]], **x})
            if x["can_tru"]:
                A[ky_cua(x["luc"])] += x["delta_C"]
        kq["hoa_hong"][t, ky] = {"so_don": len(g), "S": r["S"], "C": r["C"], "bac": sum(r["S"] > m for m, _ in bac), "bang": bac, "cho": cho,
                                 "kha_dung": sum(r["ghi_nhan"]) - cho, "can_tru": sum(x["delta_C"] for x in r["dieu_chinh"] if x["can_tru"]),
                                 "h_toi": min((x["h_k"] for x in g if x["trang_thai"] != "Khả dụng" and x["Ref"] < x["P"]), default=None)}
    return kq


def loi_nhuan(kq, theta, ky=None, tv=None, ct=None):
    """Lợi nhuận đóng góp của kênh CTV (CT 2.9). Trả về None nếu không có đơn."""
    g = [x for x in kq["don"] if x["tv"] and (not ky or x["ky"] == ky) and (not tv or x["tv"] == tv) and (not ct or x["ct"] == ct)]
    if not g:
        return None
    return {**contribution_margin(g, theta), "so_don": len(g), "theta": theta, **{c: sum(x[c] for x in g) for c in ("P", "Fee", "Ref")}}


def chi_tieu(kq, ct_id, ky=None):
    """Các chỉ tiêu ở Bảng 2.2 của một chương trình. None là chưa có mẫu số."""
    don = [x for x in kq["don"] if not ky or x["ky"] == ky]
    link = [x for x in don if x["tu_link"]]
    hh = [h for (t, k), h in kq["hoa_hong"].items() if kq["tv"][t].chuong_trinh_id == ct_id and (not ky or k == ky)]
    kha, can, nr = sum(h["kha_dung"] for h in hh), -sum(h["can_tru"] for h in hh), sum(x["NR"] for x in don if x["ct"] == ct_id)
    return {"nguon": sum(bool(x["tv"]) for x in link) / len(link) if link else None, "can_tru": can / kha if kha > 0 else None, "vuot": kha > 0 and can / kha > NGUONG_CAN_TRU, "chi_phi": sum(h["C"] for h in hh) / nr if nr > 0 else None,
            "cho": sum(h["cho"] for h in hh), "kha_dung": kha, "tien_can_tru": -can}


def quyet_toan(kq, tv):
    """Bảng chi trả từng kỳ của một CTV (CT 2.8, 2.10) và số còn phải trả tính đến kỳ đã đến ngày chi.

    Kỳ đã chi là kỳ đã khóa: khoản hoàn đến sau ngày chi không sửa số đã chi mà trừ vào lần chi kế tiếp.
    Kỳ đến hạn mà chưa chi thì gộp vào kỳ đến hạn gần nhất.
    """
    A, cs = kq["A"].get(tv.id, dict.fromkeys(kq["ky_qt"], 0)), kq["cs"][tv.chuong_trinh_id]
    ts = {k: cs.tham_so(k) for k in A}
    da = {c.ky: c for c in db.scalars(select(ChiTra).where(ChiTra.thanh_vien_id == tv.id))}
    ngay = {k: ngay_chi(k, ts[k].ngay_chi) for k in A}
    den_han = [k for k in A if ngay[k] <= kq["d"]]
    ky, bang, no = den_han[-1] if den_han else None, [], 0
    for k, dinh_muc in zip(A, settle_payout(A.values())[1]):
        truoc, c, gop = no, da.get(k), False
        no += A[k]
        if c:
            tra, th = c.so_tien, c.thue
            no -= tra
            if abs(no - dinh_muc) <= len(da):
                no = dinh_muc                           # lệch dưới 1đ mỗi lần chi, do bản cũ làm tròn khác
        elif gop := k != ky and k in den_han:           # chưa chi, để dồn sang kỳ đến hạn sau
            tra, th = 0, 0
        else:
            tra, no = max(0, no), min(0, no)
            th = withhold_tax(tra, ts[k].thue, ts[k].thue_suat, ts[k].thue_nguong)[0]
        bang.append({"ky": k, "A": A[k], "truoc": truoc, "tra": tra, "du": min(0, no), "thue": th, "nhan": tra - th, "ngay": ngay[k], "da_chi": c, "gop": gop})
    han = next((x for x in bang if x["ky"] == ky and not x["da_chi"]), {"tra": 0, "thue": 0, "nhan": 0, "truoc": 0})
    toi = next(x for x in bang if x["ngay"] > kq["d"])  # lần chi tới là kỳ gần nhất chưa đến ngày chi
    return {"bang": bang[::-1], "ky": ky, "con": han["tra"], "thue": han["thue"], "nhan": han["nhan"], "truoc": han["truoc"], "toi": toi}


def chi_tra(shop, tv, kq=None, tu_dong=False):
    khoa_shop(shop)
    q = quyet_toan(kq or tinh_shop(shop), tv)
    if not q["con"]:
        raise Loi(f"{tv.ma} không có khoản nào đến hạn chi.")
    luc = shop.bay_gio()
    try:
        with db.begin_nested():
            db.add(ChiTra(thanh_vien_id=tv.id, ky=q["ky"], so_tien=q["con"], thue=q["thue"], tu_dong=tu_dong, luc=luc))
    except IntegrityError:
        raise Loi("Kỳ này đã được chi trả.")
    bao(tv.nguoi_id, luc, "Đã nhận hoa hồng", f"{shop.ten} chi {vnd(q['nhan'])}" + (f", đã trừ thuế {vnd(q['thue'])}" if q["thue"] else "") + f", tính đến hết kỳ {ky_chu(q['ky'])}.",
        f"/ctv/{tv.id}/chi-tra", shop)
    return q["con"]


def chay_tu_chi(shop):
    """Shop bật tự chi: chi mọi khoản đã đến hạn. Chạy lại không chi trùng vì mỗi CTV mỗi kỳ chỉ có một bản ghi chi trả."""
    khoa_shop(shop)
    db.refresh(shop)
    if not shop.tu_chi:
        return 0, 0
    kq, so, tong = tinh_shop(shop), 0, 0
    for tv in kq["tv"].values():
        if tv.dong_y_luc and quyet_toan(kq, tv)["con"]:
            tong += chi_tra(shop, tv, kq, True)
            so += 1
    shop.tu_chi_ngay = shop.bay_gio().strftime("%Y-%m-%d")
    if so:
        ghi(shop, None, "Tự động chi hoa hồng", moi=f"{vnd(tong)} cho {so} cộng tác viên")
        bao(shop.chu_id, shop.bay_gio(), "Đã tự động chi hoa hồng", f"{vnd(tong)} cho {so} cộng tác viên.", f"/shop/{shop.ma}/chi-tra", shop)
    return so, tong


def tu_chi_den_han():
    """Các shop bật tự chi mà hôm nay chưa kiểm tra."""
    return [s for s in db.scalars(select(Shop).where(Shop.tu_chi.is_(True))) if s.tu_chi_ngay != s.bay_gio().strftime("%Y-%m-%d")]


def xoa_shop(shop):
    """Xóa hẳn một shop cùng mọi dữ liệu của nó. Chỉ dùng để đặt lại shop mẫu: dòng lệnh --dat-lai-demo và nút Về ngày đầu."""
    import mo_hinh as m
    don = select(m.DonHang.id).where(m.DonHang.shop_id == shop.id).scalar_subquery()
    tv = select(ThanhVien.id).where(ThanhVien.shop_id == shop.id).scalar_subquery()
    for b, dk in ((m.DieuChinh, m.DieuChinh.don_id.in_(don)), (HoanTien, HoanTien.don_id.in_(don)), (YeuCauHoan, YeuCauHoan.don_id.in_(don)), (TinNhan, TinNhan.shop_id == shop.id),
                  (DongDon, DongDon.don_id.in_(don)), (m.BaiViet, m.BaiViet.shop_id == shop.id), (ChiTra, ChiTra.thanh_vien_id.in_(tv)), (m.DongY, m.DongY.thanh_vien_id.in_(tv)),
                  (DonHang, DonHang.shop_id == shop.id), (ApDung, ApDung.shop_id == shop.id), (ThamSo, ThamSo.shop_id == shop.id), (ThanhVien, ThanhVien.shop_id == shop.id),
                  (KiemDuyet, KiemDuyet.shop_id == shop.id), (SanPhamCT, SanPhamCT.chuong_trinh_id.in_(select(ChuongTrinh.id).where(ChuongTrinh.shop_id == shop.id).scalar_subquery())),
                  (ChuongTrinh, ChuongTrinh.shop_id == shop.id), (Bac, Bac.bieu_id.in_(select(BieuHoaHong.id).where(BieuHoaHong.shop_id == shop.id).scalar_subquery())),
                  (BieuHoaHong, BieuHoaHong.shop_id == shop.id), (SanPham, SanPham.shop_id == shop.id), (QuanTam, QuanTam.shop_id == shop.id),
                  (ThongBao, ThongBao.shop_id == shop.id), (NhatKy, NhatKy.shop_id == shop.id), (Shop, Shop.id == shop.id)):
        db.execute(delete(b).where(dk).execution_options(synchronize_session=False))
    db.expunge(shop)
    db.expire_all()


# ---------- Đơn hàng ----------
def ban_duoc(sp):
    return sp.dang_ban and not sp.bi_go


def tao_don(nguoi, sp, so_luong, tv_id=None):
    if sp.bi_go:
        raise Loi("Sản phẩm đã bị gỡ, không đặt mua được.")
    if not sp.dang_ban:
        raise Loi("Sản phẩm đã ngừng bán.")
    if not 1 <= so_luong <= 99:
        raise Loi("Số lượng từ 1 đến 99.")
    if sp.ton_kho < so_luong:
        raise Loi("Hết hàng." if sp.ton_kho <= 0 else f"Chỉ còn {sp.ton_kho} sản phẩm.")
    if sp.gia * so_luong > TIEN_TOI_DA:
        raise Loi("Giá trị đơn vượt mức cho phép.")
    don = DonHang(ma=ma_ngau_nhien("DH"), shop_id=sp.shop_id, nguoi_mua_id=nguoi.id, thanh_vien_id=None, gia_tri=sp.gia * so_luong,
                  gia_von=sp.gia_von * so_luong, co_gia_von=sp.co_gia_von, tao_luc=sp.shop.bay_gio(),
                  dong=[DongDon(san_pham_id=sp.id, ten=sp.ten, so_luong=so_luong, don_gia=sp.gia)])
    tv = db.get(ThanhVien, tv_id) if tv_id else None
    if tv and tv.shop_id == sp.shop_id and sp in tv.chuong_trinh.dat():     # sản phẩm ngoài chương trình là đơn trực tiếp
        don.thanh_vien_id = tv.id
    db.add(don)
    db.flush()
    return don


def tra_tien(don, phuong_thuc, thanh_cong=True):
    """Mô phỏng thanh toán. Hai yêu cầu cùng lúc thì chỉ một yêu cầu đổi được trạng thái đơn."""
    if phuong_thuc not in PHUONG_THUC:
        raise Loi("Hãy chọn nguồn tiền.")
    shop, luc = don.shop, don.shop.bay_gio()
    dieu_kien = (DonHang.id == don.id, DonHang.thanh_toan.in_(("cho", "loi")))
    if don.thanh_toan == "huy":
        raise Loi("Đơn này đã hủy.")
    if any(db.get(SanPham, x.san_pham_id).bi_go for x in don.dong):
        raise Loi("Sản phẩm trong đơn đã bị gỡ nên không thanh toán được.")
    if not thanh_cong:
        db.execute(update(DonHang).where(*dieu_kien).values(thanh_toan="loi", phuong_thuc=phuong_thuc))
        db.refresh(don)
        return False
    tv, ghi_chu = don.thanh_vien, ""
    if tv:
        db.refresh(tv)
        if tv.trang_thai != "dang":
            ghi_chu = f"{tv.ma} không còn trong chương trình"
        elif tv.chuong_trinh.trang_thai in ("ngung", "khoa"):
            ghi_chu = f"Chương trình {tv.chuong_trinh.ma} đã ngừng"
        elif don.nguoi_mua_id in (tv.nguoi_id, shop.chu_id):
            ghi_chu = f"Tự mua qua link {tv.ma}"
    r = db.execute(update(DonHang).where(*dieu_kien).values(
        thanh_toan="xong", phuong_thuc=phuong_thuc, mdr=bang_phi(shop)[phuong_thuc], mdr_hoan=shop.mdr_hoan, thu_hoi=shop.thu_hoi, tra_luc=luc, ky=ky_cua(luc),
        thanh_vien_id=None if ghi_chu else don.thanh_vien_id, ghi_chu_nguon=ghi_chu))
    if r.rowcount != 1:
        raise Loi("Đơn này đã được thanh toán.")
    for x in don.dong:
        r = db.execute(update(SanPham).where(SanPham.id == x.san_pham_id, SanPham.ton_kho >= x.so_luong)
                       .values(ton_kho=SanPham.ton_kho - x.so_luong))
        if r.rowcount != 1:
            raise Loi(f"{x.ten} vừa hết hàng.")
    db.refresh(don)
    nhan_don(don, *TIN_DA_TRA)
    bao(shop.chu_id, luc, "Đơn hàng mới", f"{don.ma}, {vnd(don.gia_tri)}" + (f", qua {tv.ma}" if tv and not ghi_chu else ""),
        f"/shop/{shop.ma}/don/{don.ma}", shop)
    if tv and not ghi_chu:
        h = tinh_shop(shop)["hoa_hong"][tv.id, don.ky]
        bao(tv.nguoi_id, luc, "Có đơn mới từ link của bạn", f"{don.ma}, {vnd(don.gia_tri)}. Doanh số kỳ này {vnd(h['S'])}, bậc {h['bac']}.",
            f"/ctv/{tv.id}?ky={don.ky}", shop)
    return True


def huy_don(don):
    """Người mua hủy đơn chưa thanh toán. Đơn đã trả tiền thì đi theo đường hoàn tiền."""
    r = db.execute(update(DonHang).where(DonHang.id == don.id, DonHang.thanh_toan.in_(("cho", "loi"))).values(thanh_toan="huy"))
    if r.rowcount != 1:
        raise Loi("Đơn đã thanh toán hoặc đã hủy.")
    db.refresh(don)


def kiem_tra_hoan(don, so_tien, luc):
    if don.thanh_toan != "xong":
        raise Loi("Đơn chưa thanh toán.")
    if so_tien <= 0:
        raise Loi("Nhập số tiền hoàn lớn hơn 0.")
    if luc < don.tra_luc:
        raise Loi("Thời điểm hoàn sớm hơn thời điểm thanh toán.")
    if don.da_hoan + so_tien > don.gia_tri:
        raise Loi(f"Chỉ còn hoàn được tối đa {vnd(don.gia_tri - don.da_hoan)}.")


def anh_huong_hoan(shop, don, so_tien):
    """So sánh hoa hồng của CTV trước và sau khi hoàn, chưa ghi gì vào cơ sở dữ liệu."""
    luc = shop.bay_gio()
    kiem_tra_hoan(don, so_tien, luc)
    if not don.thanh_vien_id:
        return None
    k = (don.thanh_vien_id, don.ky)
    truoc, sau = tinh_shop(shop), tinh_shop(shop, them_hoan=(don.id, so_tien, luc))
    h = next(x["h_k"] for x in truoc["don"] if x["id"] == don.id)
    return {"truoc": truoc["hoa_hong"][k], "sau": sau["hoa_hong"][k], "h": h, "muon": luc >= h}


def hoan_tien(shop, don, so_tien, loi_nhan=""):
    luc, a = shop.bay_gio(), anh_huong_hoan(shop, don, so_tien)
    r = db.execute(update(DonHang).where(DonHang.id == don.id, DonHang.da_hoan + so_tien <= DonHang.gia_tri)
                   .values(da_hoan=DonHang.da_hoan + so_tien))
    if r.rowcount != 1:
        raise Loi("Tổng tiền hoàn vượt giá trị đơn.")
    h = HoanTien(don_id=don.id, so_tien=so_tien, luc=luc)
    db.add(h)
    db.flush()
    db.execute(update(YeuCauHoan).where(YeuCauHoan.don_id == don.id, YeuCauHoan.trang_thai == "cho").values(trang_thai="xong"))
    db.refresh(don)
    if don.da_hoan == don.gia_tri:                      # hoàn đủ thì hàng nhập lại kho
        for x in don.dong:
            db.execute(update(SanPham).where(SanPham.id == x.san_pham_id).values(ton_kho=SanPham.ton_kho + x.so_luong))
    tieu_de, noi_dung = tin_hoan(so_tien, don)
    nhan_don(don, tieu_de, noi_dung + (f" Lời nhắn: {loi_nhan}" if loi_nhan else ""))
    ghi_dieu_chinh(shop, h, don)
    return a


def ghi_dieu_chinh(shop, h, don, thong_bao=True):
    """F-05: ghi một bản ghi điều chỉnh mới cho khoản hoàn h và báo cho hai bên."""
    if not don.thanh_vien_id:
        return
    k = don.thanh_vien_id, don.ky
    truoc, sau = tinh_shop(shop, h.luc, bo_hoan=h.id), tinh_shop(shop, h.luc)
    if k not in sau["hoa_hong"]:                        # đơn không còn được tính hoa hồng, ví dụ CTV rời trước khi khách trả tiền
        return
    hk = next(x["h_k"] for x in sau["don"] if x["id"] == don.id)
    c = DieuChinh(hoan_id=h.id, don_id=don.id, thanh_vien_id=don.thanh_vien_id, ky=don.ky, can_tru=h.luc >= hk, hh_truoc=truoc["hoa_hong"][k]["C"], hh_sau=sau["hoa_hong"][k]["C"], luc=h.luc)
    db.add(c)
    if thong_bao:
        dC = c.hh_sau - c.hh_truoc
        noi = f"Đơn {don.ma} hoàn {vnd(h.so_tien)}. " + (f"Cấn trừ {vnd(dC)}." if c.can_tru else f"Hoa hồng tính lại, giảm {vnd(-dC)}.")
        bao(don.thanh_vien.nguoi_id, h.luc, "Hoa hồng được điều chỉnh", noi, f"/ctv/{don.thanh_vien_id}?ky={don.ky}", shop)
        bao(shop.chu_id, h.luc, f"Điều chỉnh hoa hồng {don.thanh_vien.ma}", noi, f"/shop/{shop.ma}/don/{don.ma}", shop)


def bu_dieu_chinh(shop):
    """Ghi bản ghi điều chỉnh cho các khoản hoàn có từ trước khi có bảng này."""
    for h, don in db.execute(select(HoanTien, DonHang).join(DonHang).outerjoin(DieuChinh, DieuChinh.hoan_id == HoanTien.id).where(
            DonHang.shop_id == shop.id, DonHang.thanh_vien_id.isnot(None), DieuChinh.id.is_(None)).order_by(HoanTien.luc, HoanTien.id)).all():
        ghi_dieu_chinh(shop, h, don, thong_bao=False)
    db.flush()


def thong_tin_sp(p):
    return f"{p.ten} | {p.nhom_hang or 'chưa chọn nhóm hàng'} | {vnd(p.gia)} | giấy tờ: {p.giay_to or 'không'} | {'có ảnh' if p.co_anh else 'chưa có ảnh'} | {p.mo_ta[:200]}"


def hoan_theo_lich(shop, tu, den):
    """Shop mẫu: ghi các khoản hoàn trong bộ dữ liệu mô phỏng có ngày nằm trong đoạn vừa tua qua."""
    D = json.loads(Path(__file__).with_name("du_lieu_mau.json").read_text(encoding="utf8"))
    for _, ma, tien, luc in D["refunds"]:
        luc = datetime.fromisoformat(luc)
        if tu < luc <= den:
            don = db.scalar(select(DonHang).where(DonHang.ma == ma, DonHang.shop_id == shop.id))
            if don and don.da_hoan + tien <= don.gia_tri:
                don.da_hoan += tien
                h = HoanTien(don_id=don.id, so_tien=tien, luc=luc)
                db.add(h)
                db.flush()
                ghi_dieu_chinh(shop, h, don)
                nhan_don(don, *tin_hoan(tien, don), luc)
