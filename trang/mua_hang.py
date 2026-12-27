from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import func, select

from mo_hinh import DonHang, SanPham, Shop, ThanhVien, YeuCauHoan, phien as db
from nghiep_vu import PHUONG_THUC, Loi, bao, tao_don, tra_tien, vnd

from .chung import can_dang_nhap, chu, so_nguyen

bp = Blueprint("mua_hang", __name__)


@bp.get("/")
def trang_chu():
    tim = request.args.get("tim", "").strip()[:60]
    q = select(SanPham).where(SanPham.dang_ban.is_(True))
    shops = []
    if tim:                                             # lọc bằng Python để không phân biệt hoa thường với chữ có dấu
        sp = [x for x in db.scalars(q.order_by(SanPham.id.desc()).limit(2000)) if tim.lower() in (x.ten + " " + x.shop.ten).lower()][:60]
    else:
        sp = db.scalars(q.order_by(SanPham.id.desc()).limit(40)).all()
        shops = db.scalars(select(Shop).where(select(SanPham.id).where(SanPham.shop_id == Shop.id, SanPham.dang_ban.is_(True)).exists())
                           .order_by(Shop.id.desc()).limit(20)).all()
    return render_template("trang_chu.html", sp=sp, shops=shops, tim=tim)


@bp.get("/s/<ma>")
def trang_shop(ma):
    shop = db.scalar(select(Shop).where(Shop.ma == ma)) or abort(404)
    sp = db.scalars(select(SanPham).where(SanPham.shop_id == shop.id, SanPham.dang_ban.is_(True)).order_by(SanPham.id)).all()
    tv = g.nguoi and db.scalar(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.nguoi_id == g.nguoi.id))
    return render_template("trang_shop.html", shop=shop, sp=sp, tv=tv)


@bp.get("/l/<ma_ctv>")
def link_ctv(ma_ctv):
    """Link giới thiệu. Chỉ ghi nhớ mã trong cookie đã ký; lúc thanh toán máy chủ kiểm tra lại mã còn hiệu lực không."""
    tv = db.scalar(select(ThanhVien).where(ThanhVien.ma == ma_ctv.upper(), ThanhVien.dong_y_luc.isnot(None)))
    if not tv:
        flash("Link giới thiệu không đúng.", "loi")
        return redirect(url_for(".trang_chu"))
    gt = dict(list(session.get("gt", {}).items())[-19:])
    gt.pop(str(tv.shop_id), None)
    gt[str(tv.shop_id)] = tv.id
    session["gt"], session.permanent = gt, True
    return redirect(url_for(".trang_shop", ma=tv.shop.ma))


@bp.get("/anh/<int:id_>-<int:lan>.jpg")
def anh(id_, lan):
    x = db.scalar(select(SanPham.anh).where(SanPham.id == id_, SanPham.co_anh == lan)) or abort(404)
    return Response(bytes(x), mimetype="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@bp.get("/sp/<int:id_>")
def san_pham(id_):
    sp = db.get(SanPham, id_)
    if not sp or not sp.dang_ban:
        abort(404)
    return render_template("san_pham.html", sp=sp)


@bp.post("/sp/<int:id_>/mua")
@can_dang_nhap
def mua(id_):
    sp = db.get(SanPham, id_) or abort(404)
    don = tao_don(g.nguoi, sp, so_nguyen("so_luong", "Số lượng", 1, 99), session.get("gt", {}).get(str(sp.shop_id)))
    db.commit()
    return redirect(url_for(".thanh_toan", ma=don.ma))


def don_cua_toi(ma):
    return db.scalar(select(DonHang).where(DonHang.ma == ma, DonHang.nguoi_mua_id == g.nguoi.id)) or abort(404)


@bp.route("/thanh-toan/<ma>", methods=["GET", "POST"])
@can_dang_nhap
def thanh_toan(ma):
    don = don_cua_toi(ma)
    if request.method == "POST":
        ok = tra_tien(don, request.form.get("nguon", ""), request.form.get("ket_qua") != "loi")
        db.commit()
        if ok:
            return redirect(url_for(".don", ma=ma, moi=1))
        flash("Thanh toán không thành công. Bạn chưa bị trừ tiền.", "loi")
        return redirect(url_for(".thanh_toan", ma=ma))
    if don.thanh_toan == "xong":
        return redirect(url_for(".don", ma=ma))
    return render_template("thanh_toan.html", don=don, nguon=list(PHUONG_THUC))


@bp.get("/don")
@can_dang_nhap
def ds_don():
    ds = db.scalars(select(DonHang).where(DonHang.nguoi_mua_id == g.nguoi.id).order_by(DonHang.id.desc()).limit(100)).all()
    return render_template("ds_don.html", ds=ds)


@bp.get("/don/<ma>")
@can_dang_nhap
def don(ma):
    d = don_cua_toi(ma)
    yc = db.scalar(select(YeuCauHoan).where(YeuCauHoan.don_id == d.id).order_by(YeuCauHoan.id.desc()))
    return render_template("don.html", don=d, yc=yc)


@bp.post("/don/<ma>/hoan")
@can_dang_nhap
def xin_hoan(ma):
    d = don_cua_toi(ma)
    db.execute(select(DonHang.id).where(DonHang.id == d.id).with_for_update())
    if d.thanh_toan != "xong" or d.da_hoan >= d.gia_tri:
        raise Loi("Đơn này không còn tiền để hoàn.")
    if db.scalar(select(func.count(YeuCauHoan.id)).where(YeuCauHoan.don_id == d.id, YeuCauHoan.trang_thai == "cho")):
        raise Loi("Bạn đã gửi yêu cầu, shop chưa trả lời.")
    ly_do, luc = chu("ly_do", "Lý do", 300), d.shop.bay_gio()
    db.add(YeuCauHoan(don_id=d.id, ly_do=ly_do, luc=luc))
    bao(d.shop.chu_id, luc, "Khách xin hoàn tiền", f"{d.ma}, {vnd(d.gia_tri)}. {ly_do}", url_for("shop.don", ma=d.shop.ma, ma_don=d.ma), d.shop)
    db.commit()
    flash("Đã gửi yêu cầu cho shop.")
    return redirect(url_for(".don", ma=ma))
