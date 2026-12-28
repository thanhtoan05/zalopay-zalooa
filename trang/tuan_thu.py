"""Màn hình của bộ phận tuân thủ (US-07): hàng chờ duyệt, quyết định, gỡ, khóa chương trình, danh mục, nhật ký và trích xuất."""
import csv
import io

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy import func, select

from kiem_duyet import CAN_CU_KHAC, NHOM, TRANG_THAI, VIEC, chuong_trinh_cua, con_thieu, khoa, mo_khoa, nghi_van, quyet_dinh, so_lan_go, them_tu_khoa
from mo_hinh import ChuongTrinh, DanhMucCam, DonHang, KiemDuyet, SanPham, SanPhamCT, ThanhVien, gio_vn, phien as db

from .chung import chu, cua_tuan_thu

bp = Blueprint("tuan_thu", __name__, url_prefix="/tuan-thu")


@bp.context_processor
def _chung():
    return {"tt": TRANG_THAI, "VIEC": VIEC}


@bp.get("/")
@cua_tuan_thu
def ds():
    dem = dict(db.execute(select(SanPham.duyet, func.count()).group_by(SanPham.duyet)).all())
    loc = request.args.get("loc") if request.args.get("loc") in TRANG_THAI else "cho"
    sp = db.scalars(select(SanPham).where(SanPham.duyet == loc).order_by(SanPham.id.desc()).limit(200)).all()
    kn = set(db.scalars(select(KiemDuyet.san_pham_id).where(KiemDuyet.id.in_(select(func.max(KiemDuyet.id)).group_by(KiemDuyet.san_pham_id)), KiemDuyet.viec == "khieu_nai")))
    return render_template("tuan_thu/ds.html", sp=sp, dem=dem, loc=loc, nghi={p.id: nghi_van(p) for p in sp} if loc in ("cho", "bo_sung") else {}, khieu_nai=kn, NHOM=NHOM)


@bp.route("/san-pham/<int:id_>", methods=["GET", "POST"])
@cua_tuan_thu
def san_pham(id_):
    p = db.get(SanPham, id_)
    if not p or p.duyet == "nhap":
        abort(404)
    if request.method == "POST":
        db.execute(select(SanPham.id).where(SanPham.id == p.id).with_for_update())
        db.refresh(p)
        quyet_dinh(p, g.nguoi, request.form.get("viec"), request.form.get("can_cu", ""), chu("ly_do", "Lý do", 300, False))
        db.commit()
        flash(f"{p.ten}: {TRANG_THAI[p.duyet].lower()}.")
        return redirect(url_for(".ds") if p.duyet != "go" else url_for(".san_pham", id_=id_))
    return render_template("tuan_thu/san_pham.html", p=p, nghi=nghi_van(p), thieu=con_thieu(p), cts=chuong_trinh_cua(p), so_go=so_lan_go(p.shop), NHOM=NHOM, CAN_CU_KHAC=CAN_CU_KHAC,
                           nk=db.scalars(select(KiemDuyet).where(KiemDuyet.san_pham_id == p.id).order_by(KiemDuyet.id.desc())).all())


@bp.get("/chuong-trinh")
@cua_tuan_thu
def chuong_trinh():
    ds_ = db.scalars(select(ChuongTrinh).order_by(ChuongTrinh.id.desc()).limit(300)).all()
    ctv = dict(db.execute(select(ThanhVien.chuong_trinh_id, func.count()).where(ThanhVien.trang_thai == "dang").group_by(ThanhVien.chuong_trinh_id)).all())
    return render_template("tuan_thu/chuong_trinh.html", ds=ds_, ctv=ctv, go={c.shop_id: so_lan_go(c.shop) for c in ds_})


@bp.route("/chuong-trinh/<int:id_>", methods=["GET", "POST"])
@cua_tuan_thu
def mot_chuong_trinh(id_):
    ct = db.get(ChuongTrinh, id_) or abort(404)
    if request.method == "POST":
        viec, ly_do = request.form.get("viec"), chu("ly_do", "Lý do", 300)
        if viec not in ("khoa", "mo_khoa"):
            abort(400)
        (khoa if viec == "khoa" else mo_khoa)(ct, g.nguoi, ly_do)
        db.commit()
        flash("Đã khóa chương trình." if viec == "khoa" else "Đã mở khóa chương trình.")
        return redirect(url_for(".mot_chuong_trinh", id_=id_))
    return render_template("tuan_thu/mot_chuong_trinh.html", ct=ct, so_go=so_lan_go(ct.shop), nk=db.scalars(select(KiemDuyet).where(
        KiemDuyet.shop_id == ct.shop_id, (KiemDuyet.chuong_trinh_id == ct.id) | KiemDuyet.san_pham_id.in_([p.id for p in ct.san_pham])).order_by(KiemDuyet.id.desc()).limit(200)).all())


@bp.route("/danh-muc", methods=["GET", "POST"])
@cua_tuan_thu
def danh_muc():
    if request.method == "POST":
        so = them_tu_khoa(g.nguoi, request.form.get("nhom"), chu("tu_khoa", "Từ khóa", 60))
        db.commit()
        flash("Đã thêm từ khóa." + (f" {so} sản phẩm đã duyệt phải rà soát lại." if so else ""))
        return redirect(url_for(".danh_muc"))
    ds_ = db.scalars(select(DanhMucCam).order_by(DanhMucCam.id)).all()
    return render_template("tuan_thu/danh_muc.html", nhom=[(t, [x for x in ds_ if x.nhom == k]) for k, t in NHOM.items()], NHOM=NHOM)


@bp.get("/nhat-ky")
@cua_tuan_thu
def nhat_ky():
    return render_template("tuan_thu/nhat_ky.html", nk=db.scalars(select(KiemDuyet).order_by(KiemDuyet.id.desc()).limit(200)).all())


def _csv(ten, dau, hang):
    """CSV mở được bằng Excel. Ô bắt đầu bằng ký tự công thức được thêm dấu nháy để Excel không chạy nó."""
    b = io.StringIO()
    w = csv.writer(b)
    w.writerow(dau)
    w.writerows([f"'{x}" if isinstance(x, str) and x[:1] in ("=", "+", "-", "@", "\t", "\r") else x for x in h] for h in hang)
    return Response("\ufeff" + b.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename={ten}_{gio_vn():%Y%m%d}.csv"})


@bp.get("/nhat-ky.csv")
@cua_tuan_thu
def xuat_nhat_ky():
    return _csv("nhat_ky_kiem_duyet", ["Mã", "Thời điểm", "Người thực hiện", "Việc", "Shop", "Chương trình", "Sản phẩm", "Căn cứ", "Lý do", "Thông tin lúc đó"], [
        (x.id, f"{x.luc:%Y-%m-%d %H:%M:%S}", x.nguoi, VIEC[x.viec], x.shop.ten, x.chuong_trinh.ma if x.chuong_trinh else "", x.san_pham.ten if x.san_pham else "", x.can_cu, x.ly_do, x.noi_dung)
        for x in db.scalars(select(KiemDuyet).order_by(KiemDuyet.id))])


@bp.get("/tiep-thi.csv")
@cua_tuan_thu
def xuat_tiep_thi():
    """Hoạt động tiếp thị liên kết theo chương trình và cộng tác viên. Không có thông tin người mua."""
    don = {i: (n, t) for i, n, t in db.execute(select(DonHang.thanh_vien_id, func.count(), func.sum(DonHang.gia_tri - DonHang.da_hoan)).where(
        DonHang.thanh_toan == "xong", DonHang.thanh_vien_id.isnot(None)).group_by(DonHang.thanh_vien_id))}
    sp = {}
    for c, t in db.execute(select(SanPhamCT.chuong_trinh_id, SanPham.ten).join(SanPham, SanPham.id == SanPhamCT.san_pham_id).where(SanPham.duyet == "dat")):
        sp.setdefault(c, []).append(t)
    return _csv("tiep_thi_lien_ket", ["Shop", "Mã chương trình", "Tên chương trình", "Trạng thái", "Sản phẩm đạt kiểm duyệt", "Mã CTV", "Đã xác thực lúc", "Tham gia lúc", "Ngừng lúc", "Số đơn", "Giá trị sau hoàn"], [
        (t.shop.ten, t.chuong_trinh.ma, t.chuong_trinh.ten, t.chuong_trinh.trang_thai, "; ".join(sp.get(t.chuong_trinh_id, [])), t.ma, t.nguoi.xac_thuc_luc or "", t.dong_y_luc, t.ngung_luc or "", *don.get(t.id, (0, 0)))
        for t in db.scalars(select(ThanhVien).where(ThanhVien.dong_y_luc.isnot(None)).order_by(ThanhVien.id))])
