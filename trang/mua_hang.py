import hmac

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import func, select

from mo_hinh import DonHang, DongDon, ChuongTrinh, SanPham, Shop, ThanhVien, YeuCauHoan, phien as db
from nghiep_vu import PHUONG_THUC, Loi, ban_duoc, bao, huy_don, tao_don, tra_tien, vnd

from .chung import chu, chu_ky, cua_khach, so_nguyen

bp = Blueprint("mua_hang", __name__)


@bp.get("/s/<ma>")
@cua_khach
def trang_shop(ma):
    """Mini App bán hàng của shop, mở từ menu trong khung chat. Vào từ link giới thiệu thì chỉ thấy sản phẩm đã được duyệt của chương trình."""
    shop = db.scalar(select(Shop).where(Shop.ma == ma)) or abort(404)
    tv = nguoi_gioi_thieu(shop.id)
    qua_link = bool(tv) and not request.args.get("tat_ca")
    sp = tv.chuong_trinh.dat() if qua_link else db.scalars(select(SanPham).where(SanPham.shop_id == shop.id, SanPham.dang_ban.is_(True), SanPham.bi_go.is_(False)).order_by(SanPham.id)).all()
    ban = dict(db.execute(select(DongDon.san_pham_id, func.sum(DongDon.so_luong)).join(DonHang)
                          .where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong").group_by(DongDon.san_pham_id)).all())
    return render_template("trang_shop.html", oa=shop, sp=sp, ban=ban, qua_link=qua_link)


def nguoi_gioi_thieu(shop_id):
    """Cộng tác viên của link khách đã mở ở shop này, nếu link còn hiệu lực. Máy chủ đọc từ cookie đã ký, khách không thấy và không nhập mã."""
    tv = db.get(ThanhVien, i) if (i := session.get("gt", {}).get(str(shop_id))) else None
    return tv if tv and tv.shop_id == shop_id and tv.chuong_trinh.trang_thai == "dang" else None


@bp.get("/l/<ma_ctv>")
def link_cu(ma_ctv):
    flash("Link này theo mẫu cũ, đã hết hiệu lực. Hãy xin link mới từ người gửi.", "loi")
    return redirect(url_for("oa.ds"))


@bp.get("/l/<ma_ct>/<ma_ctv>")
def link_ctv(ma_ct, ma_ctv):
    """Link giới thiệu có chữ ký. Hết hiệu lực hoặc sản phẩm đã gỡ thì báo và không ghi nhận gì."""
    sp = request.args.get("sp", "")
    dung = hmac.compare_digest(request.args.get("k", "").encode(), chu_ky(ma_ct, ma_ctv, sp).encode())
    tv = db.scalar(select(ThanhVien).join(ChuongTrinh, ChuongTrinh.id == ThanhVien.chuong_trinh_id).where(
        ThanhVien.ma == ma_ctv, ChuongTrinh.ma == ma_ct, ThanhVien.dong_y_luc.isnot(None))) if dung else None
    if not tv:
        flash("Link giới thiệu không đúng.", "loi")
        return redirect(url_for("oa.ds"))
    p = next((x for x in tv.chuong_trinh.dat() if str(x.id) == sp), None)
    if tv.chuong_trinh.trang_thai != "dang" or (sp and not p):
        flash("Sản phẩm này đã bị gỡ khỏi link giới thiệu." if tv.chuong_trinh.trang_thai == "dang" else "Link giới thiệu đã hết hiệu lực.", "loi")
        return redirect(url_for("oa.ds"))
    gt = dict(list(session.get("gt", {}).items())[-19:])
    gt.pop(str(tv.shop_id), None)
    gt[str(tv.shop_id)] = tv.id
    session["gt"], session.permanent = gt, True
    return redirect(url_for(".san_pham", id_=p.id) if p else url_for("oa.chat", ma=tv.shop.ma))


@bp.get("/anh/<int:id_>-<int:lan>.jpg")
def anh(id_, lan):
    x = db.scalar(select(SanPham.anh).where(SanPham.id == id_, SanPham.co_anh == lan)) or abort(404)
    return Response(bytes(x), mimetype="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@bp.get("/sp/<int:id_>")
@cua_khach
def san_pham(id_):
    sp = db.get(SanPham, id_)
    if not sp or not ban_duoc(sp):
        return render_template("loi.html", chu="Sản phẩm này không còn bán hoặc đã bị gỡ." if sp else "Không tìm thấy trang này."), 404
    return render_template("san_pham.html", sp=sp)


@bp.post("/sp/<int:id_>/mua")
@cua_khach
def mua(id_):
    sp = db.get(SanPham, id_) or abort(404)
    tv = nguoi_gioi_thieu(sp.shop_id)
    don = tao_don(g.nguoi, sp, so_nguyen("so_luong", "Số lượng", 1, 99), tv and tv.id)
    db.commit()
    return redirect(url_for(".thanh_toan", ma=don.ma))


def don_cua_toi(ma):
    return db.scalar(select(DonHang).where(DonHang.ma == ma, DonHang.nguoi_mua_id == g.nguoi.id)) or abort(404)


@bp.route("/thanh-toan/<ma>", methods=["GET", "POST"])
@cua_khach
def thanh_toan(ma):
    don = don_cua_toi(ma)
    if request.method == "POST":
        ok = tra_tien(don, request.form.get("nguon", ""), request.form.get("ket_qua") != "loi")
        db.commit()
        if ok:
            return redirect(url_for(".don", ma=ma, moi=1))
        flash("Thanh toán không thành công. Bạn chưa bị trừ tiền.", "loi")
        return redirect(url_for(".thanh_toan", ma=ma))
    if don.thanh_toan in ("xong", "huy"):
        return redirect(url_for(".don", ma=ma))
    return render_template("thanh_toan.html", don=don, nguon=list(PHUONG_THUC))


@bp.post("/don/<ma>/huy")
@cua_khach
def huy(ma):
    huy_don(don_cua_toi(ma))
    db.commit()
    flash("Đã hủy đơn.")
    return redirect(url_for(".don", ma=ma))


@bp.get("/don")
@cua_khach
def ds_don():
    ds = db.scalars(select(DonHang).where(DonHang.nguoi_mua_id == g.nguoi.id).order_by(DonHang.id.desc()).limit(100)).all()
    return render_template("ds_don.html", ds=ds)


@bp.get("/s/<ma>/don")
@cua_khach
def don_shop(ma):
    shop = db.scalar(select(Shop).where(Shop.ma == ma)) or abort(404)
    ds = db.scalars(select(DonHang).where(DonHang.nguoi_mua_id == g.nguoi.id, DonHang.shop_id == shop.id).order_by(DonHang.id.desc()).limit(100)).all()
    return render_template("don_shop.html", ds=ds, oa=shop)


@bp.get("/don/<ma>")
@cua_khach
def don(ma):
    d = don_cua_toi(ma)
    yc = db.scalar(select(YeuCauHoan).where(YeuCauHoan.don_id == d.id).order_by(YeuCauHoan.id.desc()))
    return render_template("don.html", don=d, yc=yc)


@bp.post("/don/<ma>/hoan")
@cua_khach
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
