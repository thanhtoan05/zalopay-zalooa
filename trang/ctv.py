from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from mo_hinh import ChuongTrinh, DongY, Shop, ThanhVien, TinNhan, phien as db
from nghiep_vu import ChinhSach, Loi, bao, ky_cua, ma_ngau_nhien, quyet_toan, tinh_shop

from .chung import cua_ctv, cua_khach, link_ctv, ma_qr, qua_nhieu, them_lan

bp = Blueprint("ctv", __name__)
BAN_DIEU_KHOAN = "2026-12-29"                           # đổi khi sửa nội dung điều khoản, để biết ai đã đồng ý với bản nào


@bp.get("/ctv")
@cua_khach
def ds():
    tv = db.scalars(select(ThanhVien).where(ThanhVien.nguoi_id == g.nguoi.id, ThanhVien.trang_thai != "tu_choi").order_by(ThanhVien.id)).all()
    kq = {s: tinh_shop(db.get(Shop, s)) for s in {t.shop_id for t in tv if t.dong_y_luc}}
    return render_template("ctv_ds.html", tv=tv, so={t.id: kq[t.shop_id]["hoa_hong"].get((t.id, ky_cua(t.shop.bay_gio()))) for t in tv if t.dong_y_luc})


# ---------- Tham gia chương trình ----------
@bp.post("/ctv/ma")
@cua_khach
def nhap_ma():
    khoa = f"ma:{g.nguoi.id}"
    if qua_nhieu(khoa, 20, 10):
        raise Loi("Nhập sai nhiều lần. Thử lại sau 10 phút.")
    ma = request.form.get("ma", "").strip().upper()[:20]
    if not db.scalar(select(ChuongTrinh.id).where(ChuongTrinh.ma == ma)):
        them_lan(khoa)
        db.commit()
        raise Loi("Không có chương trình nào mang mã này.")
    return redirect(url_for(".tham_gia", ma_ct=ma))


def chinh_sach_cua(ct, tv_id=None, tu=None):
    """Chính sách của một CTV: đang áp dụng, sắp đổi, và các lần đã áp dụng kể từ kỳ tu."""
    cs, ky = ChinhSach(ct), ky_cua(ct.shop.bay_gio())
    sau = sorted({a.tu_ky for a in cs.ap if a.tu_ky > ky} | {t.tu_ky for t in cs.ts if t.tu_ky > ky})
    noi = lambda t: (t.so_ngay_giu, t.delta, t.ngay_chi, t.thue, t.thue_suat, t.thue_nguong)
    nay = (cs.bieu(tv_id, ky), cs.tham_so(ky))
    doi = [(k, cs.bieu(tv_id, k), cs.tham_so(k)) for k in sau]
    cu, moc = [], sorted({x.tu_ky for x in [*cs.ap, *cs.ts] if tu and tu < x.tu_ky <= ky} | ({tu} if tu else set()))
    for k in moc:                                       # chỉ giữ những kỳ có thay đổi nhìn thấy được
        b, t = cs.bieu(tv_id, k), cs.tham_so(k)
        if not cu or (cu[-1][1], noi(cu[-1][2])) != (b, noi(t)):
            cu.append((k, b, t))
    return {"ct": ct, "bieu": nay[0], "ts": nay[1], "da_dung": cu[-2::-1], "tu_ky": cu[-1][0] if len(cu) > 1 else None, "sap_doi": [d for d in doi if (d[1], noi(d[2])) != (nay[0], noi(nay[1]))]}


@bp.route("/ct/<ma_ct>", methods=["GET", "POST"])
@cua_khach
def tham_gia(ma_ct):
    """Xem điều khoản rồi tham gia, dùng chung cho lời mời của shop và mã chương trình."""
    ct = db.scalar(select(ChuongTrinh).where(ChuongTrinh.ma == ma_ct)) or abort(404)
    shop, tv = ct.shop, db.scalar(select(ThanhVien).where(ThanhVien.chuong_trinh_id == ct.id, ThanhVien.nguoi_id == g.nguoi.id))
    if tv and tv.trang_thai == "dang":                  # đã tham gia thì trả lại mã, link và QR đã cấp
        flash(f"Bạn đang tham gia chương trình này, mã {tv.ma}.")
        return redirect(url_for(".link", tv_id=tv.id))
    chan = ("Chương trình không còn nhận cộng tác viên." if ct.trang_thai != "dang" else "Shop đã ngừng hợp tác với bạn. Muốn làm lại thì cần shop mời."
            if tv and tv.trang_thai == "ngung" and tv.ngung_boi == "shop" else "")
    if request.method == "POST":
        viec, luc = request.form.get("viec"), shop.bay_gio()
        if viec == "tu_choi" and tv and tv.trang_thai == "moi":
            tv.trang_thai = "ngung" if tv.dong_y_luc else "tu_choi"
            bao(shop.chu_id, luc, "Lời mời bị từ chối", f"{g.nguoi.ten} không tham gia.", url_for("shop.ds_ctv", ma=shop.ma), shop)
            db.commit()
            return redirect(url_for(".ds"))
        if chan:
            raise Loi(chan)
        if not g.nguoi.xac_thuc_luc:
            raise Loi("Bạn cần xác thực danh tính trước khi nhận link.")
        if request.form.get("dieu_khoan") != "1" or request.form.get("du_lieu") != "1":
            raise Loi("Cần đánh dấu cả hai ô đồng ý.")
        if not tv:
            tv = ThanhVien(shop_id=shop.id, chuong_trinh_id=ct.id, nguoi_id=g.nguoi.id, ma=ma_ngau_nhien("CTV", 5))
            db.add(tv)
        tv.trang_thai, tv.dong_y_luc, tv.ngung_luc, tv.ngung_boi = "dang", tv.dong_y_luc or luc, None, ""
        try:
            db.flush()
        except IntegrityError:
            raise Loi("Bạn đã tham gia chương trình này.")
        db.add_all(DongY(thanh_vien_id=tv.id, loai=x, phien_ban=BAN_DIEU_KHOAN, luc=luc) for x in ("dieu_khoan", "du_lieu"))
        bao(shop.chu_id, luc, "Cộng tác viên mới", f"{g.nguoi.ten} đã tham gia {ct.ten}, mã {tv.ma}.", url_for("shop.mot_ctv", ma=shop.ma, tv_id=tv.id), shop)
        db.commit()
        return redirect(url_for(".link", tv_id=tv.id))
    return render_template("ctv_tham_gia.html", tv=tv, chan=chan, **chinh_sach_cua(ct, tv and tv.id))


@bp.get("/ctv/<int:tv_id>/loi-moi")
@cua_ctv("moi")
def loi_moi(tv):
    return redirect(url_for(".tham_gia", ma_ct=tv.chuong_trinh.ma))


@bp.post("/s/<ma>/xin-lam-ctv")
@cua_khach
def xin(ma):
    shop = db.scalar(select(Shop).where(Shop.ma == ma)) or abort(404)
    cts = db.scalars(select(ChuongTrinh).where(ChuongTrinh.shop_id == shop.id, ChuongTrinh.trang_thai == "dang").order_by(ChuongTrinh.id)).all()
    if not cts:
        raise Loi("Shop chưa có chương trình nào nhận cộng tác viên.")
    cu = {t.chuong_trinh_id: t for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.nguoi_id == g.nguoi.id))}
    if any(t.trang_thai in ("moi", "xin") for t in cu.values()):
        raise Loi("Bạn đã gửi yêu cầu hoặc đang có lời mời.")
    ct = next((c for c in cts if c.id not in cu or cu[c.id].trang_thai != "dang"), None)
    if not ct:
        raise Loi("Bạn đang là cộng tác viên của shop.")
    tv = cu.get(ct.id) or ThanhVien(shop_id=shop.id, chuong_trinh_id=ct.id, nguoi_id=g.nguoi.id, ma=ma_ngau_nhien("CTV", 5))
    tv.trang_thai = "xin"
    db.add_all([tv, TinNhan(shop_id=shop.id, nguoi_id=g.nguoi.id, tu_shop=False, noi_dung="Làm CTV", luc=shop.bay_gio())])
    bao(shop.chu_id, shop.bay_gio(), "Có người xin làm cộng tác viên", f"{g.nguoi.ten} ({g.nguoi.ten_dang_nhap}), {ct.ten}", url_for("shop.ds_ctv", ma=ma), shop)
    try:
        db.commit()
    except IntegrityError:
        raise Loi("Bạn đã gửi yêu cầu.")
    flash("Đã gửi yêu cầu cho shop.")
    return redirect(url_for("oa.chat", ma=ma))


# ---------- Hoa hồng của tôi ----------
@bp.get("/ctv/<int:tv_id>")
@cua_ctv("dang", "ngung")
def tong_quan(tv):
    kq = tinh_shop(tv.shop)
    nay, q = ky_cua(kq["d"]), quyet_toan(kq, tv)
    ds_ky = sorted({k for t, k in kq["hoa_hong"] if t == tv.id} | {nay}, reverse=True)
    ky = request.args.get("ky", nay)
    if ky not in ds_ky:
        ky = nay
    h, cs = kq["hoa_hong"].get((tv.id, ky)), kq["cs"][tv.chuong_trinh_id]
    return render_template("ctv.html", tv=tv, h=h, bang=h["bang"] if h else cs.bieu(tv.id, ky).bang(), ky=ky, ds_ky=ds_ky, q=q,
                           don=[x for x in reversed(kq["don"]) if x["tv"] == tv.id and x["ky"] == ky],
                           dieu_chinh=[x for x in reversed(kq["dieu_chinh"]) if x["tv"] == tv.id and x["ky"] == ky])


@bp.get("/ctv/<int:tv_id>/link")
@cua_ctv("dang")
def link(tv):
    ct = tv.chuong_trinh
    return render_template("ctv_link.html", tv=tv, ct=ct, url=link_ctv(tv), sp=[(p, link_ctv(tv, p)) for p in ct.dat()], go=[p for p in ct.san_pham if p.duyet == "go"])


@bp.get("/ctv/<int:tv_id>/qr.<duoi>")
@cua_ctv("dang")
def qr(tv, duoi):
    if duoi not in ("svg", "png") or tv.chuong_trinh.trang_thai != "dang":
        abort(404)
    sp = next((p for p in tv.chuong_trinh.dat() if p.id == request.args.get("sp", 0, int)), None)
    return ma_qr(link_ctv(tv, sp), f"QR-{tv.ma}" if duoi == "png" else None)


@bp.get("/ctv/<int:tv_id>/chi-tra")
@cua_ctv("dang", "ngung")
def chi_tra(tv):
    return render_template("ctv_chi_tra.html", tv=tv, q=quyet_toan(tinh_shop(tv.shop), tv))


@bp.route("/ctv/<int:tv_id>/chinh-sach", methods=["GET", "POST"])
@cua_ctv("dang", "ngung")
def chinh_sach(tv):
    dy = {x.loai: x for x in db.scalars(select(DongY).where(DongY.thanh_vien_id == tv.id).order_by(DongY.id))}
    rut = dy.get("rut_du_lieu")
    if rut and "du_lieu" in dy and dy["du_lieu"].id > rut.id:       # đã đồng ý lại sau khi rút
        rut = None
    if request.method == "POST":                        # người tham gia từ bản cũ chưa được hỏi riêng việc chia sẻ dữ liệu
        if request.form.get("viec") == "rut":
            if rut or "du_lieu" not in dy:
                raise Loi("Bạn chưa đồng ý hoặc đã rút lại rồi.")
            db.add(DongY(thanh_vien_id=tv.id, loai="rut_du_lieu", phien_ban=BAN_DIEU_KHOAN, luc=tv.shop.bay_gio()))
            if tv.trang_thai == "dang":
                _roi(tv, "Cộng tác viên rút đồng ý chia sẻ dữ liệu")
            db.commit()
            flash("Đã rút lại đồng ý. Bạn đã rời chương trình, hoa hồng đã có vẫn được chi đúng kỳ.")
        elif "du_lieu" not in dy and tv.trang_thai == "dang" and request.form.get("du_lieu") == "1":
            db.add(DongY(thanh_vien_id=tv.id, loai="du_lieu", phien_ban=BAN_DIEU_KHOAN, luc=tv.shop.bay_gio()))
            db.commit()
        return redirect(url_for(".chinh_sach", tv_id=tv.id))
    return render_template("ctv_chinh_sach.html", tv=tv, dy=dy, rut=rut, **chinh_sach_cua(tv.chuong_trinh, tv.id, ky_cua(tv.dong_y_luc)))


@bp.post("/ctv/<int:tv_id>/roi")
@cua_ctv("dang")
def roi(tv):
    _roi(tv, "Cộng tác viên rời chương trình")
    db.commit()
    flash("Bạn đã rời chương trình. Hoa hồng đã có vẫn được chi đúng kỳ.")
    return redirect(url_for(".tong_quan", tv_id=tv.id))


def _roi(tv, tieu_de):
    tv.trang_thai, tv.ngung_luc, tv.ngung_boi = "ngung", tv.shop.bay_gio(), "ctv"
    bao(tv.shop.chu_id, tv.ngung_luc, tieu_de, f"{g.nguoi.ten}, mã {tv.ma}.", url_for("shop.mot_ctv", ma=tv.shop.ma, tv_id=tv.id), tv.shop)
