"""Nghiệp vụ: chính sách theo kỳ, đơn hàng, hoàn tiền, hoa hồng, chi trả.

Mọi con số tài chính đều đi qua các hàm trong tinh_toan.py.
"""
import json
import secrets
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from mo_hinh import (ApDung, Bac, BieuHoaHong, ChiTra, DonHang, DongDon, HoanTien, NhatKy, SanPham, Shop, ThamSo,
                     ThanhVien, ThongBao, YeuCauHoan, phien as db)
from tinh_toan import (apply_refund, commission_status, contribution_margin, kiem_tra_bieu_bac, net_revenue,
                       settle_payout)

PHUONG_THUC = {"Ví ZaloPay": 0.008, "QR": 0.011, "Thẻ": 0.015}
TIEN_TOI_DA = 1_000_000_000


class Loi(Exception):
    """Lỗi nghiệp vụ, nội dung hiển thị thẳng cho người dùng."""


def ky_cua(t):
    return t.strftime("%Y-%m")


def ky_sau(ky):
    y, m = map(int, ky.split("-"))
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def ngay_chi(ky):
    return datetime(*map(int, ky_sau(ky).split("-")), 5)


def ma_ngau_nhien(dau, n=6):
    return dau + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(n))


def bao(nguoi_id, luc, tieu_de, noi_dung="", lien_ket="", shop=None):
    db.add(ThongBao(nguoi_id=nguoi_id, luc=luc, tieu_de=tieu_de, noi_dung=noi_dung, lien_ket=lien_ket,
                    shop_id=shop.id if shop else None))


def ghi(shop, nguoi, viec, cu="", moi=""):
    db.add(NhatKy(shop_id=shop.id, nguoi=nguoi.ten_dang_nhap, viec=viec, cu=cu, moi=moi, luc=shop.bay_gio()))


def khoa_shop(shop):
    """Giữ khóa hàng của shop đến hết giao dịch, để hai yêu cầu đổi chính sách hoặc chi trả không chen nhau."""
    db.execute(select(Shop.id).where(Shop.id == shop.id).with_for_update())


def vnd(x):
    return f"{int(round(x)):,}".replace(",", ".").replace("-", "−") + "đ"


def pct(x):
    return f"{x * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


# ---------- Chính sách theo kỳ ----------
class ChinhSach:
    """Đọc một lần toàn bộ chính sách của shop rồi tra theo kỳ."""

    def __init__(self, shop):
        self.ap = db.scalars(select(ApDung).where(ApDung.shop_id == shop.id).order_by(ApDung.tu_ky, ApDung.id)).all()
        self.ts = db.scalars(select(ThamSo).where(ThamSo.shop_id == shop.id).order_by(ThamSo.tu_ky)).all()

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


def tao_bieu(shop, nguoi, ten, bac):
    ten = ten.strip()
    if not 1 <= len(ten) <= 60:
        raise Loi("Tên biểu hoa hồng cần từ 1 đến 60 ký tự.")
    if not bac or len(bac) > 10:
        raise Loi("Biểu hoa hồng cần từ 1 đến 10 bậc.")
    try:
        kiem_tra_bieu_bac(bac, ten)
    except ValueError as e:
        raise Loi(str(e)[0].upper() + str(e)[1:] + ".")
    b = BieuHoaHong(shop_id=shop.id, ten=ten, bac=[Bac(moc=m, ty_le=r) for m, r in bac])
    db.add(b)
    db.flush()
    ghi(shop, nguoi, "Tạo biểu hoa hồng", moi=mo_ta_bieu(b))
    return b


def mo_ta_bieu(b):
    if b is None:
        return "Theo mặc định của shop"
    g = b.bang()
    return f"{b.ten}: " + (pct(g[0][1]) if len(g) == 1 else "; ".join(f"{'trên' if m else 'từ'} {vnd(m)} {pct(r)}" for m, r in g))


def gan_bieu(shop, nguoi, bieu_id, tv=None):
    """Đổi biểu chỉ áp dụng từ kỳ sau (Bảng 2.3). Nếu kỳ này chưa có đơn nào chịu ảnh hưởng thì áp dụng ngay."""
    khoa_shop(shop)
    bieu = None
    if bieu_id:
        bieu = db.scalar(select(BieuHoaHong).where(BieuHoaHong.id == bieu_id, BieuHoaHong.shop_id == shop.id,
                                                   BieuHoaHong.ngung.is_(False)))
        if not bieu:
            raise Loi("Biểu hoa hồng không tồn tại hoặc đã ngừng dùng.")
    elif tv is None:
        raise Loi("Hãy chọn biểu hoa hồng mặc định.")
    nay = ky_cua(shop.bay_gio())
    q = select(DonHang.id).where(DonHang.shop_id == shop.id, DonHang.ky == nay, DonHang.thanh_toan == "xong")
    q = q.where(DonHang.thanh_vien_id == tv.id) if tv else q.where(DonHang.thanh_vien_id.isnot(None))
    tu = ky_sau(nay) if db.scalar(q.limit(1)) else nay
    cs = ChinhSach(shop)
    cu = cs.rieng(tv.id, tu) if tv else cs.bieu(None, tu)
    if (cu.id if cu else None) == (bieu.id if bieu else None):
        return tu
    for a in cs.ap:                                     # lựa chọn cho cùng kỳ hoặc kỳ xa hơn được thay bằng lần chọn này
        if a.thanh_vien_id == (tv.id if tv else None) and a.tu_ky >= tu:
            db.delete(a)
    db.add(ApDung(shop_id=shop.id, thanh_vien_id=tv.id if tv else None, bieu_id=bieu.id if bieu else None, tu_ky=tu))
    ghi(shop, nguoi, f"Đổi hoa hồng của {tv.ma}" if tv else "Đổi hoa hồng mặc định", mo_ta_bieu(cu),
        f"{mo_ta_bieu(bieu)} (từ kỳ {tu[5:]}/{tu[:4]})")
    if tv and tv.trang_thai == "dang":
        bao(tv.nguoi_id, shop.bay_gio(), "Mức hoa hồng thay đổi", f"{shop.ten}: {mo_ta_bieu(bieu)}, từ kỳ {tu[5:]}/{tu[:4]}.",
            f"/ctv/{tv.id}", shop)
    return tu


def doi_tham_so(shop, nguoi, so_ngay, delta, theta):
    if not (0 <= so_ngay <= 60 and delta in (0, 1) and 0 <= theta < 1):
        raise Loi("Thời gian giữ từ 0 đến 60 ngày, ngưỡng lợi nhuận từ 0% đến dưới 100%.")
    khoa_shop(shop)
    nay = ky_cua(shop.bay_gio())
    co_don = db.scalar(select(DonHang.id).where(DonHang.shop_id == shop.id, DonHang.ky == nay, DonHang.thanh_toan == "xong").limit(1))
    tu, cs = (ky_sau(nay) if co_don else nay), ChinhSach(shop)
    cu = cs.tham_so(tu)
    if (cu.so_ngay_giu, cu.delta, cu.theta) == (so_ngay, delta, theta):
        return tu
    chu = lambda a, b, c: f"giữ {a} ngày, tính {'sau' if b else 'trước'} phí, ngưỡng {pct(c)}"
    ghi(shop, nguoi, "Đổi chính sách chung", chu(cu.so_ngay_giu, cu.delta, cu.theta),
        chu(so_ngay, delta, theta) + f" (từ kỳ {tu[5:]}/{tu[:4]})")
    t = next((t for t in cs.ts if t.tu_ky == tu), None)
    if not t:
        t = ThamSo(shop_id=shop.id, tu_ky=tu)
        db.add(t)
    t.so_ngay_giu, t.delta, t.theta = so_ngay, delta, theta
    return tu


# ---------- Tính hoa hồng ----------
def tinh_shop(shop, d=None, them_hoan=None, thu_bieu=None):
    """Chạy quy trình của notebook cho một shop đến thời điểm d.

    them_hoan: (don_id, so_tien, luc) để xem trước một khoản hoàn.
    thu_bieu : biểu bậc [(moc, ty_le)] để thử cho mọi CTV.
    """
    d = d or shop.bay_gio()
    cot = [DonHang.id, DonHang.ma, DonHang.gia_tri, DonHang.gia_von, DonHang.mdr, DonHang.tra_luc, DonHang.ky, DonHang.thanh_vien_id]
    dong = db.execute(select(*cot).where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong", DonHang.tra_luc <= d)
                      .order_by(DonHang.tra_luc, DonHang.id)).all()
    kq = {"d": d, "don": None, "hoa_hong": {}, "can_tru": [], "A": {}, "ky_don": [], "ky_qt": [ky_cua(d)]}
    if not dong:
        return kq
    don = pd.DataFrame(dong, columns=["order_id", "ma", "order_value", "cogs", "mdr_rate", "paid_at", "ky", "tv"])
    h = db.execute(select(HoanTien.don_id, HoanTien.so_tien, HoanTien.luc).join(DonHang)
                   .where(DonHang.shop_id == shop.id, HoanTien.luc <= d).order_by(HoanTien.luc, HoanTien.id)).all()
    h = [tuple(x) for x in h] + ([them_hoan] if them_hoan else [])
    hoan = pd.DataFrame(h, columns=["order_id", "refund_amount", "refunded_at"])
    hoan["refunded_at"] = pd.to_datetime(hoan["refunded_at"])
    cs = ChinhSach(shop)
    don["hold_days"] = [cs.tham_so(k).so_ngay_giu for k in don["ky"]]
    don["Ref"] = don["order_id"].map(hoan.groupby("order_id")["refund_amount"].sum()).fillna(0.0).astype(float)
    don["Fee"], don["NR"] = net_revenue(don["order_value"], don["mdr_rate"], don["Ref"])
    don["h_k"], don["trang_thai"] = commission_status(don["paid_at"], don["hold_days"], d)
    don["c_k"] = 0.0
    kq["ky_don"] = sorted(don["ky"].unique())
    kq["ky_qt"] = [str(k) for k in pd.period_range(kq["ky_don"][0], pd.Timestamp(d).to_period("M"), freq="M")]
    for (tv, ky), g in don[don["tv"].notna()].groupby(["tv", "ky"]):
        tv = int(tv)
        A = kq["A"].setdefault(tv, dict.fromkeys(kq["ky_qt"], 0.0))
        bac = thu_bieu or cs.bieu(tv, ky).bang()
        r = apply_refund(g, hoan[hoan["order_id"].isin(g["order_id"])], bac, cs.tham_so(ky).delta)
        don.loc[g.index, "c_k"] = r["c_k"].values
        ghi_nhan, kha = r["c_ghi_nhan"].values, (g["h_k"] <= d).values
        for hk, c in zip(g["h_k"][kha], ghi_nhan[kha]):
            A[ky_cua(hk)] += c
        for x in r["can_tru"]:
            A[ky_cua(x["refunded_at"])] += x["delta_C"]
            kq["can_tru"].append({"tv": tv, "ky": ky, **x})
        kq["hoa_hong"][tv, ky] = {"so_don": len(g), "S": r["S"], "C": r["C"], "bac": sum(r["S"] > m for m, _ in bac), "bang": bac,
                                  "cho": float(ghi_nhan[~kha].sum()), "kha_dung": float(ghi_nhan[kha].sum()),
                                  "can_tru": sum(x["delta_C"] for x in r["can_tru"])}
    kq["don"] = don
    return kq


def loi_nhuan(kq, theta, ky=None, tv=None):
    """Lợi nhuận đóng góp của kênh CTV (CT 2.9). Trả về None nếu không có đơn."""
    if kq["don"] is None:
        return None
    g = kq["don"][kq["don"]["tv"].notna()]
    if ky:
        g = g[g["ky"] == ky]
    if tv:
        g = g[g["tv"] == tv]
    if g.empty:
        return None
    r = contribution_margin(g["NR"], g["cogs"], g["order_value"], g["Ref"], g["c_k"], theta)
    r["m"] = None if pd.isna(r["m"]) else r["m"]
    return {**r, "so_don": len(g), "P": float(g["order_value"].sum()), "Fee": float(g["Fee"].sum()), "Ref": float(g["Ref"].sum())}


def quyet_toan(kq, tv_id):
    """Bảng chi trả từng kỳ của một CTV và số còn phải trả tính đến kỳ đã đến ngày chi."""
    A = kq["A"].get(tv_id, dict.fromkeys(kq["ky_qt"], 0.0))
    tra, du = settle_payout(A.values())
    da = {c.ky: c for c in db.scalars(select(ChiTra).where(ChiTra.thanh_vien_id == tv_id))}
    bang = [{"ky": k, "A": A[k], "tra": t, "du": x, "ngay": ngay_chi(k), "da_chi": da.get(k)} for k, t, x in zip(A, tra, du)]
    den_han = [k for k in A if ngay_chi(k) <= kq["d"]]
    ky = den_han[-1] if den_han else None
    # Tính trên tổng tích lũy để một khoản hoàn làm thay đổi kỳ đã chi sẽ được bù vào lần chi sau
    con = sum(A[k] for k in den_han) - sum(c.so_tien for c in da.values()) if ky else 0
    if ky and abs(con - tra[den_han.index(ky)]) <= len(da) * 0.5 + 0.01:
        con = tra[den_han.index(ky)]                    # chỉ lệch do làm tròn các lần chi trước
    con = int(round(con)) if con >= 0.5 and ky not in da else 0
    return {"bang": bang[::-1], "ky": ky, "con": con}


def chi_tra(shop, tv, kq=None):
    khoa_shop(shop)
    q = quyet_toan(kq or tinh_shop(shop), tv.id)
    if not q["con"]:
        raise Loi(f"{tv.ma} không có khoản nào đến hạn chi.")
    luc = shop.bay_gio()
    try:
        with db.begin_nested():
            db.add(ChiTra(thanh_vien_id=tv.id, ky=q["ky"], so_tien=q["con"], luc=luc))
    except IntegrityError:
        raise Loi("Kỳ này đã được chi trả.")
    bao(tv.nguoi_id, luc, "Đã nhận hoa hồng", f"{shop.ten} chi {vnd(q['con'])}, tính đến hết kỳ {q['ky'][5:]}/{q['ky'][:4]}.",
        f"/ctv/{tv.id}/chi-tra", shop)
    return q["con"]


# ---------- Đơn hàng ----------
def tao_don(nguoi, sp, so_luong, tv_id=None):
    if not sp.dang_ban:
        raise Loi("Sản phẩm đã ngừng bán.")
    if not 1 <= so_luong <= 99:
        raise Loi("Số lượng từ 1 đến 99.")
    if sp.ton_kho < so_luong:
        raise Loi("Hết hàng." if sp.ton_kho <= 0 else f"Chỉ còn {sp.ton_kho} sản phẩm.")
    if sp.gia * so_luong > TIEN_TOI_DA:
        raise Loi("Giá trị đơn vượt mức cho phép.")
    don = DonHang(ma=ma_ngau_nhien("DH"), shop_id=sp.shop_id, nguoi_mua_id=nguoi.id, thanh_vien_id=None, gia_tri=sp.gia * so_luong,
                  gia_von=sp.gia_von * so_luong, tao_luc=sp.shop.bay_gio(),
                  dong=[DongDon(san_pham_id=sp.id, ten=sp.ten, so_luong=so_luong, don_gia=sp.gia)])
    tv = db.get(ThanhVien, tv_id) if tv_id else None
    if tv and tv.shop_id == sp.shop_id:
        don.thanh_vien_id = tv.id
    db.add(don)
    db.flush()
    return don


def tra_tien(don, phuong_thuc, thanh_cong=True):
    """Mô phỏng thanh toán. Hai yêu cầu cùng lúc thì chỉ một yêu cầu đổi được trạng thái đơn."""
    if phuong_thuc not in PHUONG_THUC:
        raise Loi("Hãy chọn nguồn tiền.")
    shop, luc = don.shop, don.shop.bay_gio()
    dieu_kien = (DonHang.id == don.id, DonHang.thanh_toan != "xong")
    if not thanh_cong:
        db.execute(update(DonHang).where(*dieu_kien).values(thanh_toan="loi", phuong_thuc=phuong_thuc))
        db.refresh(don)
        return False
    tv, ghi_chu = don.thanh_vien, ""
    if tv:
        db.refresh(tv)
        if tv.trang_thai != "dang":
            ghi_chu = f"{tv.ma} không còn trong chương trình"
        elif don.nguoi_mua_id in (tv.nguoi_id, shop.chu_id):
            ghi_chu = f"Tự mua qua link {tv.ma}"
    r = db.execute(update(DonHang).where(*dieu_kien).values(
        thanh_toan="xong", phuong_thuc=phuong_thuc, mdr=PHUONG_THUC[phuong_thuc], tra_luc=luc, ky=ky_cua(luc),
        thanh_vien_id=None if ghi_chu else don.thanh_vien_id, ghi_chu_nguon=ghi_chu))
    if r.rowcount != 1:
        raise Loi("Đơn này đã được thanh toán.")
    for x in don.dong:
        r = db.execute(update(SanPham).where(SanPham.id == x.san_pham_id, SanPham.ton_kho >= x.so_luong)
                       .values(ton_kho=SanPham.ton_kho - x.so_luong))
        if r.rowcount != 1:
            raise Loi(f"{x.ten} vừa hết hàng.")
    db.refresh(don)
    bao(shop.chu_id, luc, "Đơn hàng mới", f"{don.ma}, {vnd(don.gia_tri)}" + (f", qua {tv.ma}" if tv and not ghi_chu else ""),
        f"/shop/{shop.ma}/don/{don.ma}", shop)
    if tv and not ghi_chu:
        h = tinh_shop(shop)["hoa_hong"][tv.id, don.ky]
        bao(tv.nguoi_id, luc, "Có đơn mới từ link của bạn", f"{don.ma}, {vnd(don.gia_tri)}. Doanh số kỳ này {vnd(h['S'])}, bậc {h['bac']}.",
            f"/ctv/{tv.id}?ky={don.ky}", shop)
    return True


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
    h = truoc["don"].set_index("order_id").loc[don.id, "h_k"].to_pydatetime()
    return {"truoc": truoc["hoa_hong"][k], "sau": sau["hoa_hong"][k], "h": h, "muon": luc >= h}


def hoan_tien(shop, don, so_tien):
    luc, a = shop.bay_gio(), anh_huong_hoan(shop, don, so_tien)
    r = db.execute(update(DonHang).where(DonHang.id == don.id, DonHang.da_hoan + so_tien <= DonHang.gia_tri)
                   .values(da_hoan=DonHang.da_hoan + so_tien))
    if r.rowcount != 1:
        raise Loi("Tổng tiền hoàn vượt giá trị đơn.")
    db.add(HoanTien(don_id=don.id, so_tien=so_tien, luc=luc))
    db.execute(update(YeuCauHoan).where(YeuCauHoan.don_id == don.id, YeuCauHoan.trang_thai == "cho").values(trang_thai="xong"))
    db.refresh(don)
    if don.da_hoan == don.gia_tri:                      # hoàn đủ thì hàng nhập lại kho
        for x in don.dong:
            db.execute(update(SanPham).where(SanPham.id == x.san_pham_id).values(ton_kho=SanPham.ton_kho + x.so_luong))
    if don.nguoi_mua_id:
        bao(don.nguoi_mua_id, luc, "Đã hoàn tiền", f"{shop.ten} hoàn {vnd(so_tien)} cho đơn {don.ma}.", f"/don/{don.ma}", shop)
    if a:
        dC = a["sau"]["C"] - a["truoc"]["C"]
        noi = f"Đơn {don.ma} hoàn {vnd(so_tien)}. " + (f"Cấn trừ {vnd(dC)}." if a["muon"] else f"Hoa hồng tính lại, giảm {vnd(-dC)}.")
        bao(don.thanh_vien.nguoi_id, luc, "Hoa hồng được điều chỉnh", noi, f"/ctv/{don.thanh_vien_id}?ky={don.ky}", shop)
        bao(shop.chu_id, luc, f"Điều chỉnh hoa hồng {don.thanh_vien.ma}", noi, f"/shop/{shop.ma}/don/{don.ma}", shop)
    return a


def hoan_theo_lich(shop, tu, den):
    """Shop mẫu: ghi các khoản hoàn trong bộ dữ liệu mô phỏng có ngày nằm trong đoạn vừa tua qua."""
    D = json.loads(Path(__file__).with_name("du_lieu_mau.json").read_text(encoding="utf8"))
    for _, ma, tien, luc in D["refunds"]:
        luc = datetime.fromisoformat(luc)
        if tu < luc <= den:
            don = db.scalar(select(DonHang).where(DonHang.ma == ma, DonHang.shop_id == shop.id))
            if don and don.da_hoan + tien <= don.gia_tri:
                don.da_hoan += tien
                db.add(HoanTien(don_id=don.id, so_tien=tien, luc=luc))
