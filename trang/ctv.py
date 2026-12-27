import io

import qrcode
import qrcode.image.svg
from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from mo_hinh import DonHang, Shop, ThanhVien, phien as db
from nghiep_vu import ChinhSach, Loi, bao, ky_cua, ma_ngau_nhien, quyet_toan, tinh_shop

from .chung import can_dang_nhap, cua_ctv

bp = Blueprint("ctv", __name__)


@bp.get("/ctv")
@can_dang_nhap
def ds():
    tv = db.scalars(select(ThanhVien).where(ThanhVien.nguoi_id == g.nguoi.id, ThanhVien.trang_thai != "tu_choi").order_by(ThanhVien.id)).all()
    so = {}
    for t in tv:
        if t.dong_y_luc:
            so[t.id] = tinh_shop(t.shop)["hoa_hong"].get((t.id, ky_cua(t.shop.bay_gio())))
    return render_template("ctv_ds.html", tv=tv, so=so)


@bp.post("/s/<ma>/xin-lam-ctv")
@can_dang_nhap
def xin(ma):
    shop = db.scalar(select(Shop).where(Shop.ma == ma)) or abort(404)
    if shop.chu_id == g.nguoi.id:
        raise Loi("Đây là shop của bạn.")
    tv = db.scalar(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.nguoi_id == g.nguoi.id))
    if tv and tv.trang_thai in ("moi", "xin", "dang"):
        raise Loi("Bạn đã gửi yêu cầu hoặc đang là cộng tác viên của shop.")
    if tv:
        tv.trang_thai = "xin"
    else:
        db.add(ThanhVien(shop_id=shop.id, nguoi_id=g.nguoi.id, ma=ma_ngau_nhien("CTV", 5), trang_thai="xin"))
    bao(shop.chu_id, shop.bay_gio(), "Có người xin làm cộng tác viên", f"{g.nguoi.ten} ({g.nguoi.ten_dang_nhap})", url_for("shop.ds_ctv", ma=ma), shop)
    try:
        db.commit()
    except IntegrityError:
        raise Loi("Bạn đã gửi yêu cầu.")
    flash("Đã gửi yêu cầu cho shop.")
    return redirect(url_for("mua_hang.trang_shop", ma=ma))


@bp.route("/ctv/<int:tv_id>/loi-moi", methods=["GET", "POST"])
@cua_ctv("moi")
def loi_moi(tv):
    shop = tv.shop
    if request.method == "POST":
        if request.form.get("viec") == "tu_choi":
            tv.trang_thai = "ngung" if tv.dong_y_luc else "tu_choi"
            bao(shop.chu_id, shop.bay_gio(), "Lời mời bị từ chối", f"{g.nguoi.ten} không tham gia.", url_for("shop.ds_ctv", ma=shop.ma), shop)
            db.commit()
            return redirect(url_for(".ds"))
        if request.form.get("dong_y") != "1":
            raise Loi("Bạn cần đánh dấu đồng ý với chính sách.")
        tv.trang_thai, tv.dong_y_luc, tv.ngung_luc = "dang", shop.bay_gio(), None
        bao(shop.chu_id, shop.bay_gio(), "Cộng tác viên mới", f"{g.nguoi.ten} đã tham gia, mã {tv.ma}.", url_for("shop.mot_ctv", ma=shop.ma, tv_id=tv.id), shop)
        db.commit()
        return redirect(url_for(".link", tv_id=tv.id))
    return render_template("ctv_loi_moi.html", tv=tv, **chinh_sach_cua(tv))


def chinh_sach_cua(tv):
    cs, ky = ChinhSach(tv.shop), ky_cua(tv.shop.bay_gio())
    sau = sorted({a.tu_ky for a in cs.ap if a.tu_ky > ky} | {t.tu_ky for t in cs.ts if t.tu_ky > ky})
    doi = [(k, cs.bieu(tv.id, k), cs.tham_so(k)) for k in sau]
    nay = (cs.bieu(tv.id, ky), cs.tham_so(ky))
    return {"bieu": nay[0], "ts": nay[1], "sap_doi": [d for d in doi if (d[1], d[2].so_ngay_giu, d[2].delta) != (nay[0], nay[1].so_ngay_giu, nay[1].delta)]}


@bp.get("/ctv/<int:tv_id>")
@cua_ctv("dang", "ngung")
def tong_quan(tv):
    kq = tinh_shop(tv.shop)
    nay = ky_cua(kq["d"])
    ds_ky = sorted({k for t, k in kq["hoa_hong"] if t == tv.id} | {nay}, reverse=True)
    ky = request.args.get("ky", nay)
    if ky not in ds_ky:
        ky = nay
    h = kq["hoa_hong"].get((tv.id, ky))
    bang = h["bang"] if h else ChinhSach(tv.shop).bieu(tv.id, ky).bang()
    don = []
    if h:
        x = kq["don"]
        x = x[(x["tv"] == tv.id) & (x["ky"] == ky)].sort_values("paid_at", ascending=False)
        don = x[["ma", "order_value", "Ref", "paid_at", "h_k", "trang_thai"]].to_dict("records")
    return render_template("ctv.html", tv=tv, h=h, bang=bang, don=don, ky=ky, ds_ky=ds_ky, can_tru=[
        c for c in kq["can_tru"] if c["tv"] == tv.id and c["ky"] == ky], ma_don=dict(db.execute(
            select(DonHang.id, DonHang.ma).where(DonHang.thanh_vien_id == tv.id)).all()))


@bp.get("/ctv/<int:tv_id>/link")
@cua_ctv("dang")
def link(tv):
    return render_template("ctv_link.html", tv=tv, url=url_for("mua_hang.link_ctv", ma_ctv=tv.ma, _external=True))


@bp.get("/ctv/<int:tv_id>/qr.svg")
@cua_ctv("dang")
def qr(tv):
    b = io.BytesIO()
    qrcode.make(url_for("mua_hang.link_ctv", ma_ctv=tv.ma, _external=True), image_factory=qrcode.image.svg.SvgPathFillImage, border=3).save(b)
    return Response(b.getvalue(), mimetype="image/svg+xml", headers={"Cache-Control": "private, no-store"})


@bp.get("/ctv/<int:tv_id>/chi-tra")
@cua_ctv("dang", "ngung")
def chi_tra(tv):
    return render_template("ctv_chi_tra.html", tv=tv, q=quyet_toan(tinh_shop(tv.shop), tv.id))


@bp.get("/ctv/<int:tv_id>/chinh-sach")
@cua_ctv("dang", "ngung")
def chinh_sach(tv):
    return render_template("ctv_chinh_sach.html", tv=tv, **chinh_sach_cua(tv))


@bp.post("/ctv/<int:tv_id>/roi")
@cua_ctv("dang")
def roi(tv):
    tv.trang_thai, tv.ngung_luc = "ngung", tv.shop.bay_gio()
    bao(tv.shop.chu_id, tv.ngung_luc, "Cộng tác viên rời chương trình", f"{g.nguoi.ten}, mã {tv.ma}.", url_for("shop.mot_ctv", ma=tv.shop.ma, tv_id=tv.id), tv.shop)
    db.commit()
    flash("Bạn đã rời chương trình. Hoa hồng đã có vẫn được chi đúng kỳ.")
    return redirect(url_for(".tong_quan", tv_id=tv.id))
