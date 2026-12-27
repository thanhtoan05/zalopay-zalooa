"""Phần dùng chung: kiểm tra quyền, đọc số từ biểu mẫu, giới hạn số lần thử."""
import hashlib
import re
from datetime import timedelta
from functools import wraps

from flask import abort, current_app, flash, g, redirect, request, url_for
from sqlalchemy import delete, func, select

from mo_hinh import LanThu, Shop, ThanhVien, gio_vn, phien as db
from nghiep_vu import Loi, TIEN_TOI_DA

NGANH = ["Mỹ phẩm", "Thời trang", "Gia dụng", "Đồ ăn", "Đồ uống", "Mẹ và bé", "Điện tử", "Khác"]


def can_dang_nhap(f):
    @wraps(f)
    def g_(*a, **k):
        if not g.nguoi:
            return redirect(url_for("tai_khoan.dang_nhap", tiep=request.full_path.rstrip("?") if request.method == "GET" else None))
        return f(*a, **k)
    return g_


def cua_shop(f):
    """Chỉ chủ shop được vào. Người khác nhận 404, giống như shop không tồn tại."""
    @wraps(f)
    @can_dang_nhap
    def g_(ma, *a, **k):
        shop = db.scalar(select(Shop).where(Shop.ma == ma, Shop.chu_id == g.nguoi.id))
        if not shop:
            abort(404)
        g.shop = shop
        return f(shop, *a, **k)
    return g_


def cua_ctv(*trang_thai):
    """Chỉ chính cộng tác viên đó được vào."""
    def boc(f):
        @wraps(f)
        @can_dang_nhap
        def g_(tv_id, *a, **k):
            tv = db.scalar(select(ThanhVien).where(ThanhVien.id == tv_id, ThanhVien.nguoi_id == g.nguoi.id))
            if not tv or tv.trang_thai not in trang_thai:
                abort(404)
            return f(tv, *a, **k)
        return g_
    return boc


def mot_cua(bang, shop, id_):
    """Lấy một bản ghi thuộc đúng shop."""
    x = db.scalar(select(bang).where(bang.id == id_, bang.shop_id == shop.id))
    return x or abort(404)


def so_nguyen(ten, nhan, thap=0, cao=TIEN_TOI_DA):
    s = re.sub(r"[.\s,đ]", "", request.form.get(ten, ""))
    if not re.fullmatch(r"[0-9]{1,13}", s) or not thap <= int(s) <= cao:
        raise Loi(f"{nhan}: nhập số từ {thap:,} đến {cao:,}.".replace(",", "."))
    return int(s)


def phan_tram(s, nhan):
    s = (s or "").strip().rstrip("%").strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,2}(\.[0-9]{1,2})?", s):
        raise Loi(f"{nhan}: nhập số từ 0 đến dưới 100, tối đa 2 chữ số thập phân.")
    return round(float(s) / 100, 6)


def chu(ten, nhan, dai, bat_buoc=True):
    s = " ".join(request.form.get(ten, "").split()) if dai <= 120 else request.form.get(ten, "").strip()
    if bat_buoc and not s:
        raise Loi(f"{nhan}: chưa nhập.")
    if len(s) > dai:
        raise Loi(f"{nhan}: tối đa {dai} ký tự.")
    return s


def bao_loi(e):
    db.rollback()
    flash(str(e), "loi")


def _bam(khoa):
    return hashlib.sha256((current_app.secret_key + khoa).encode()).hexdigest()


def qua_nhieu(khoa, toi_da, phut):
    return db.scalar(select(func.count(LanThu.id)).where(LanThu.khoa == _bam(khoa), LanThu.luc > gio_vn() - timedelta(minutes=phut))) >= toi_da


def them_lan(*khoa):
    db.execute(delete(LanThu).where(LanThu.luc < gio_vn() - timedelta(days=1)))
    db.add_all(LanThu(khoa=_bam(k)) for k in khoa)
