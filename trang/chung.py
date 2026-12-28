"""Phần dùng chung: kiểm tra quyền, đọc số từ biểu mẫu, giới hạn số lần thử."""
import hashlib
import hmac
import io
import re
from datetime import timedelta
from functools import wraps

import qrcode
import qrcode.image.svg
from flask import Response, abort, current_app, flash, g, redirect, request, session, url_for
from sqlalchemy import delete, func, select

from mo_hinh import LanThu, Shop, ThanhVien, gio_vn, phien as db
from nghiep_vu import Loi, TIEN_TOI_DA, khong_dau  # noqa: F401 (khong_dau dùng ở các trang)

NGANH = ["Mỹ phẩm", "Thời trang", "Gia dụng", "Đồ ăn", "Đồ uống", "Mẹ và bé", "Điện tử", "Sách, văn phòng phẩm", "Khác"]


def can_dang_nhap(f):
    @wraps(f)
    def g_(*a, **k):
        if not g.nguoi:
            return redirect(url_for("tai_khoan.dang_nhap", tiep=request.full_path.rstrip("?") if request.method == "GET" else None))
        return f(*a, **k)
    return g_


def la_tuan_thu():
    return bool(g.nguoi and g.nguoi.vai == "tuan_thu")


def cua_tuan_thu(f):
    """Chỉ bộ phận tuân thủ. Người khác nhận 404."""
    @wraps(f)
    @can_dang_nhap
    def g_(*a, **k):
        if not la_tuan_thu():
            abort(404)
        return f(*a, **k)
    return g_


def shop_cua_toi():
    """Các shop người đang đăng nhập làm chủ. Có shop thì đây là tài khoản Official Account."""
    if "cua_toi" not in g:
        g.cua_toi = db.scalars(select(Shop).where(Shop.chu_id == g.nguoi.id).order_by(Shop.id)).all() if g.nguoi else []
    return g.cua_toi


def shop_dang_mo():
    """Shop chủ shop vừa quản lý gần nhất, dùng cho các trang không gắn với một shop cụ thể."""
    ds = shop_cua_toi()
    return next((s for s in ds if s.ma == session.get("shop")), ds[0] if ds else None)


def cua_khach(f):
    """Chỉ tài khoản khách và cộng tác viên. Official Account không nhắn tin hay mua hàng ở Official Account khác."""
    @wraps(f)
    @can_dang_nhap
    def g_(*a, **k):
        if la_tuan_thu():
            abort(404)
        if shop_cua_toi():
            flash("Tài khoản shop không mua hàng hay làm cộng tác viên ở shop khác.", "loi")
            return redirect(url_for("oa.ds"))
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
        if session.get("shop") != shop.ma:
            session["shop"] = shop.ma
        return f(shop, *a, **k)
    return g_


def cua_ctv(*trang_thai):
    """Chỉ chính cộng tác viên đó được vào."""
    def boc(f):
        @wraps(f)
        @can_dang_nhap
        def g_(tv_id, *a, **k):
            tv = db.scalar(select(ThanhVien).where(ThanhVien.id == tv_id, ThanhVien.nguoi_id == g.nguoi.id))
            if not tv or tv.trang_thai not in trang_thai or (tv.trang_thai == "moi" and shop_cua_toi()):
                abort(404)
            return f(tv, *a, **k)
        return g_
    return boc


def mot_cua(bang, shop, id_):
    """Lấy một bản ghi thuộc đúng shop."""
    x = db.scalar(select(bang).where(bang.id == id_, bang.shop_id == shop.id))
    return x or abort(404)


def bo_dau_cham(s):
    """1.000.000đ hoặc 1,000,000 thành 1000000. Dấu chấm phẩy không ngăn đúng từng ba số, như 2,5, thì giữ nguyên để bị báo sai."""
    s = re.sub(r"[\s\u00a0đ]", "", s or "")
    return re.sub(r"[.,]", "", s) if re.fullmatch(r"\d{1,3}(\.\d{3})+|\d{1,3}(,\d{3})+", s) else s


def so_nguyen(ten, nhan, thap=0, cao=TIEN_TOI_DA):
    s = bo_dau_cham(request.form.get(ten))
    if not re.fullmatch(r"[0-9]{1,13}", s) or not thap <= int(s) <= cao:
        raise Loi(f"{nhan}: nhập số từ {thap:,} đến {cao:,}.".replace(",", "."), ten)
    return int(s)


def phan_tram(s, nhan, o=None):
    s = (s or "").strip().rstrip("%").strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,2}(\.[0-9]{1,2})?", s):
        raise Loi(f"{nhan}: nhập số từ 0 đến dưới 100, tối đa 2 chữ số thập phân.", o)
    return round(float(s) / 100, 6)


def chu(ten, nhan, dai, bat_buoc=True):
    s = " ".join(request.form.get(ten, "").split()) if dai <= 120 else request.form.get(ten, "").strip()
    if bat_buoc and not s:
        raise Loi(f"{nhan}: chưa nhập.", ten)
    if len(s) > dai:
        raise Loi(f"{nhan}: tối đa {dai} ký tự.", ten)
    return s


def chu_ky(ma_ct, ma_ctv, sp=""):
    """Chữ ký của tham số link. Đổi mã chương trình, mã cộng tác viên hoặc sản phẩm thì chữ ký không còn khớp."""
    return hmac.new(current_app.secret_key.encode(), f"link|{ma_ct}|{ma_ctv}|{sp}".encode(), hashlib.sha256).hexdigest()[:20]


def link_ctv(tv, sp=None):
    ma = tv.chuong_trinh.ma
    return url_for("mua_hang.link_ctv", ma_ct=ma, ma_ctv=tv.ma, sp=sp and sp.id, k=chu_ky(ma, tv.ma, sp.id if sp else ""), _external=True)


def ma_qr(url, tai_ve=None):
    """Mã QR dạng SVG để hiện trên trang, hoặc PNG để tải về."""
    b = io.BytesIO()
    if tai_ve:
        qrcode.make(url, box_size=16, border=4).save(b, "PNG")
        return Response(b.getvalue(), mimetype="image/png", headers={"Content-Disposition": f"attachment; filename={tai_ve}.png"})
    qrcode.make(url, image_factory=qrcode.image.svg.SvgPathFillImage, border=3).save(b)
    return Response(b.getvalue(), mimetype="image/svg+xml", headers={"Cache-Control": "private, no-store"})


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
