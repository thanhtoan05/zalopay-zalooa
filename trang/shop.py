import io
import json
import re
from datetime import timedelta
from types import SimpleNamespace

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import delete, func, select
from werkzeug.datastructures import MultiDict

from kiem_duyet import TRANG_THAI, gui_duyet, khieu_nai
from mo_hinh import (BieuHoaHong, ChiTra, ChuongTrinh, DieuChinh, DonHang, KiemDuyet, NguoiDung, NhatKy, QuanTam, SanPham, SanPhamCT, Shop, ThanhVien, TinNhan,
                     YeuCauHoan, phien as db)
from nghiep_vu import (NGAY_CHI, THAM_SO_DAU, TIN_DA_GIAO, ChinhSach, Loi, anh_huong_hoan, bang_phi, bao, cac_chuong_trinh, cap_nhat_trang_thai, chay_tu_chi, chi_tieu, chi_tra,
                       doi_tham_so, gan_bieu, ghi, hoan_theo_lich, hoan_tien, khoa_shop, kiem_bac, ky_chu, ky_ap_dung, ky_cua, ky_sau, loi_nhuan, ma_ngau_nhien, mo_ta_bieu, ngay_chi,
                       nhan_don, pct, quyet_toan, tao_bieu, tao_chuong_trinh, them_sp, tinh_shop, trung_ten, vnd)
from tai_chinh import CoDinh, chi_tiet_bac, tiered_commission

from .chung import NGANH, bao_loi, bo_dau_cham, can_dang_nhap, chu, cua_shop, khong_dau, la_tuan_thu, ma_qr, mot_cua, phan_tram, shop_cua_toi, so_nguyen

bp = Blueprint("shop", __name__)
TRANG = 50


def ve(ten, shop, **k):
    return redirect(url_for("shop." + ten, ma=shop.ma, **k))


def duoc_mo_shop():
    """Tài khoản shop tách khỏi tài khoản khách: đã mua hàng hoặc làm cộng tác viên thì không mở shop được."""
    return not la_tuan_thu() and bool(shop_cua_toi()) or not la_tuan_thu() and not any(db.scalar(select(cot).where(cot == g.nguoi.id).limit(1))
                                           for cot in (TinNhan.nguoi_id, QuanTam.nguoi_id, DonHang.nguoi_mua_id, ThanhVien.nguoi_id))


@bp.route("/mo-shop", methods=["GET", "POST"])
@can_dang_nhap
def mo_shop():
    if not duoc_mo_shop():
        flash("Tài khoản này đã dùng để mua hàng hoặc làm cộng tác viên. Hãy đăng ký tài khoản khác để mở shop.", "loi")
        return redirect(url_for("tai_khoan.toi"))
    if request.method == "POST":
        try:
            if db.scalar(select(func.count(Shop.id)).where(Shop.chu_id == g.nguoi.id)) >= 5:
                raise Loi("Mỗi tài khoản mở tối đa 5 shop.")
            ten = chu("ten", "Tên shop", 60)
            nganh = request.form.get("nganh_hang")
            if nganh not in NGANH:
                raise Loi("Hãy chọn ngành hàng.")
            ma = re.sub(r"[^a-z0-9]+", "-", khong_dau(ten)).strip("-")[:30].strip("-") or "shop"
            if db.scalar(select(Shop.id).where(Shop.ma == ma)):
                ma += "-" + ma_ngau_nhien("", 4).lower()
            shop = Shop(ma=ma, ten=ten, nganh_hang=nganh, mo_ta=chu("mo_ta", "Giới thiệu", 500, False), chu_id=g.nguoi.id)
            db.add(shop)
            db.commit()
            return ve("tong_quan", shop)
        except Loi as e:
            bao_loi(e)
    return render_template("mo_shop.html", nganh=NGANH)


@bp.get("/shop/<ma>")
@cua_shop
def tong_quan(shop):
    kq = tinh_shop(shop)
    ky, cts = ky_cua(kq["d"]), cac_chuong_trinh(shop)
    thang, tv = [x for x in kq["don"] if x["ky"] == ky], kq["tv"]
    dem = lambda *dk: db.scalar(select(func.count(DonHang.id)).where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong", *dk))
    theta = lambda c: kq["cs"][c.id].tham_so(ky).theta
    sp = db.scalars(select(SanPham).where(SanPham.shop_id == shop.id)).all()
    return render_template("shop/tong_quan.html", ky=ky, nganh=NGANH, bc=bao_cao(kq, cts), loi=kq["loi"], so={
        "don": len(thang), "ban": sum(x["P"] for x in thang), "nr": sum(x["NR"] for x in thang), "hh": sum(h["C"] for (_, k), h in kq["hoa_hong"].items() if k == ky)},
        cho_giao=dem(DonHang.da_giao.is_(False), DonHang.da_hoan < DonHang.gia_tri),
        cho_hoan=db.scalar(select(func.count(YeuCauHoan.id)).join(DonHang).where(DonHang.shop_id == shop.id, YeuCauHoan.trang_thai == "cho")),
        cho_duyet=sum(t.trang_thai == "xin" for t in tv.values()),
        den_han=[] if shop.tu_chi else [(t, q["con"]) for t in tv.values() if (q := quyet_toan(kq, t))["con"]],
        canh_bao=[(c, None, r) for c in cts if (r := loi_nhuan(kq, theta(c), ky, ct=c.id)) and r["canh_bao"]]
        + [(t.chuong_trinh, t, r) for t in tv.values() if (r := loi_nhuan(kq, theta(t.chuong_trinh), ky, t.id)) and r["canh_bao"]],
        het_hang=sorted((p for p in sp if p.dang_ban and p.ton_kho <= 5), key=lambda p: p.ton_kho), xem_lai=[p for p in sp if p.duyet in ("bo_sung", "tu_choi", "go")],
        co_sp=bool(sp), co_ct=bool(cts), co_ctv=bool(tv),
        moi=db.scalars(select(DonHang).where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong").order_by(DonHang.tra_luc.desc(), DonHang.id.desc()).limit(8)).all())


def bao_cao(kq, cts):
    """US-02. Báo cáo của một chương trình theo cộng tác viên và kỳ, lọc bằng tham số trên địa chỉ."""
    if not cts:
        return None
    a = request.args
    ct = next((c for c in cts if str(c.id) == a.get("ct")), None) or next((c for c in cts if any(x["ct"] == c.id for x in kq["don"])), cts[0])
    ds_ky = sorted({x["ky"] for x in kq["don"]} | {ky_cua(kq["d"])}, reverse=True)
    ky = a.get("ky") if a.get("ky") in ds_ky else None
    ds_tv = sorted((t for t in kq["tv"].values() if t.chuong_trinh_id == ct.id and t.dong_y_luc), key=lambda t: t.ma)
    tv = next((t for t in ds_tv if str(t.id) == a.get("tv")), None)
    cs = kq["cs"][ct.id]
    theta = cs.tham_so(ky or ky_cua(kq["d"])).theta
    hang = [(t, r) for t in ds_tv if (not tv or t is tv) and (r := loi_nhuan(kq, theta, ky, t.id))]
    cm = [r["CM"] for _, r in hang if r["CM"] is not None] + [0]
    thap, rong = min(cm), (max(cm) - min(cm)) or 1     # mốc 0 nằm ở -thap / rong, số âm vẽ về bên trái
    return {"ct": ct, "cts": cts, "ds_ky": ds_ky, "ky": ky, "ds_tv": ds_tv, "tv": tv, "theta": theta, "hang": hang, "tong": loi_nhuan(kq, theta, ky, tv and tv.id, ct.id),
            "ct_kq": loi_nhuan(kq, theta, ky, ct=ct.id), "moc0": round(-thap / rong * 100, 1), "cot": [(t, r, round((min(0, r["CM"]) - thap) / rong * 100, 1), round(abs(r["CM"]) / rong * 100, 1)) for t, r in hang if r["CM"] is not None], "chi_tieu": chi_tieu(kq, ct.id, ky),
            "theo_ky": [(k, r) for k in reversed(ds_ky) if not ky and (r := loi_nhuan(kq, cs.tham_so(k).theta, k, tv and tv.id, ct.id))]}


@bp.post("/shop/<ma>/thong-tin")
@cua_shop
def thong_tin(shop):
    nganh = request.form.get("nganh_hang")
    shop.ten, shop.mo_ta = chu("ten", "Tên shop", 60), chu("mo_ta", "Giới thiệu", 500, False)
    shop.nganh_hang = nganh if nganh in NGANH else shop.nganh_hang
    db.commit()
    flash("Đã lưu.")
    return ve("tong_quan", shop)


# ---------- Đơn hàng ----------
@bp.get("/shop/<ma>/don")
@cua_shop
def ds_don(shop):
    a = request.args
    q = select(DonHang).where(DonHang.shop_id == shop.id)
    loc = {"giao": (DonHang.thanh_toan == "xong", DonHang.da_giao.is_(False), DonHang.da_hoan < DonHang.gia_tri),
           "yeucau": (select(YeuCauHoan.id).where(YeuCauHoan.don_id == DonHang.id, YeuCauHoan.trang_thai == "cho").exists(),),
           "hoan": (DonHang.da_hoan > 0,), "loi": (DonHang.thanh_toan.in_(("cho", "loi")),), "huy": (DonHang.thanh_toan == "huy",)}
    q = q.where(*loc.get(a.get("loc"), (DonHang.thanh_toan == "xong",)))
    if a.get("nguon") == "truc_tiep":
        q = q.where(DonHang.thanh_vien_id.is_(None))
    elif a.get("nguon", "").isascii() and a.get("nguon", "").isdigit():
        q = q.where(DonHang.thanh_vien_id == int(a["nguon"][:9]))
    if a.get("ky"):
        q = q.where(DonHang.ky == a["ky"][:7])
    if a.get("tim"):
        q = q.where(DonHang.ma.contains(a["tim"].strip().upper()[:20], autoescape=True))
    tong = db.scalar(select(func.count()).select_from(q.subquery()))
    so_trang = max(1, -(-tong // TRANG))
    trang = min(max(a.get("trang", 1, int), 1), so_trang)
    ds = db.scalars(q.order_by(func.coalesce(DonHang.tra_luc, DonHang.tao_luc).desc(), DonHang.id.desc()).limit(TRANG).offset((trang - 1) * TRANG)).all()
    return render_template("shop/ds_don.html", ds=ds, tong=tong, trang=trang, so_trang=so_trang,
                           ds_ky=db.scalars(select(DonHang.ky).where(DonHang.shop_id == shop.id, DonHang.ky.isnot(None)).distinct().order_by(DonHang.ky.desc())).all(),
                           ds_tv=db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.dong_y_luc.isnot(None)).order_by(ThanhVien.ma)).all())


def lay_don(shop, ma_don):
    return db.scalar(select(DonHang).where(DonHang.ma == ma_don, DonHang.shop_id == shop.id)) or abort(404)


@bp.get("/shop/<ma>/don/<ma_don>")
@cua_shop
def don(shop, ma_don):
    d, xem, tien = lay_don(shop, ma_don), None, None
    if request.args.get("hoan"):
        try:
            s = bo_dau_cham(request.args["hoan"])
            tien = int(s) if re.fullmatch(r"[0-9]{1,13}", s) else 0
            xem = {"a": anh_huong_hoan(shop, d, tien)}
        except Loi as e:
            bao_loi(e)
    return render_template("shop/don.html", don=d, xem=xem, tien=tien, loi_nhan=" ".join(request.args.get("loi_nhan", "").split())[:100], so=None if d.thanh_toan != "xong" else next((x for x in tinh_shop(shop)["don"] if x["id"] == d.id), None),
                           yc=db.scalars(select(YeuCauHoan).where(YeuCauHoan.don_id == d.id).order_by(YeuCauHoan.id.desc())).all(),
                           dieu_chinh=db.scalars(select(DieuChinh).where(DieuChinh.don_id == d.id).order_by(DieuChinh.id)).all())


@bp.post("/shop/<ma>/don/<ma_don>/giao")
@cua_shop
def giao(shop, ma_don):
    d = lay_don(shop, ma_don)
    if d.thanh_toan != "xong" or d.da_giao or d.da_hoan >= d.gia_tri:
        raise Loi("Đơn này không ở trạng thái chờ giao.")
    d.da_giao = True
    nhan_don(d, *TIN_DA_GIAO)
    db.commit()
    flash(f"Đã giao {d.ma}.")
    return ve("don", shop, ma_don=ma_don)


@bp.get("/shop/<ma>/don/<ma_don>/nhap-hoan")
@cua_shop
def nhap_hoan(shop, ma_don):
    d = lay_don(shop, ma_don)
    con = d.gia_tri - d.da_hoan
    if d.thanh_toan != "xong" or con <= 0:
        flash("Đơn này không còn tiền để hoàn.", "loi")
        return ve("don", shop, ma_don=ma_don)
    tien = min(max(request.args.get("hoan", 0, int), 0), con)
    return render_template("shop/nhap_hoan.html", don=d, khach=db.get(NguoiDung, d.nguoi_mua_id) if d.nguoi_mua_id else None, con=con, tien=tien, loi_nhan=" ".join(request.args.get("loi_nhan", "").split())[:100])


@bp.post("/shop/<ma>/don/<ma_don>/hoan")
@cua_shop
def hoan(shop, ma_don):
    d = lay_don(shop, ma_don)
    tien = so_nguyen("so_tien", "Số tiền hoàn", 1)
    hoan_tien(shop, d, tien, chu("loi_nhan", "Ghi chú", 100, False))
    db.commit()
    flash(f"Đã hoàn {vnd(tien)} cho {d.ma}.")
    return ve("don", shop, ma_don=ma_don)


@bp.post("/shop/<ma>/don/<ma_don>/tu-choi-hoan")
@cua_shop
def tu_choi_hoan(shop, ma_don):
    d = lay_don(shop, ma_don)
    yc = db.scalar(select(YeuCauHoan).where(YeuCauHoan.don_id == d.id, YeuCauHoan.trang_thai == "cho")) or abort(404)
    yc.trang_thai = "tu_choi"
    nhan_don(d, "Yêu cầu hoàn tiền bị từ chối", "Shop không nhận yêu cầu này.")
    db.commit()
    return ve("don", shop, ma_don=ma_don)


# ---------- Sản phẩm ----------
@bp.get("/shop/<ma>/san-pham")
@cua_shop
def ds_sp(shop):
    return render_template("shop/ds_sp.html", ds=db.scalars(select(SanPham).where(SanPham.shop_id == shop.id).order_by(SanPham.dang_ban.desc(), SanPham.id.desc())).all(), tt=TRANG_THAI)


def doc_anh(f):
    """Đọc lại và nén ảnh, không lưu file gốc người dùng gửi lên."""
    try:
        a = Image.open(f.stream, formats=["JPEG", "PNG", "WEBP"])
        if a.width * a.height > 40_000_000:
            raise Loi("Ảnh quá lớn, tối đa 40 triệu điểm ảnh.")
        a = ImageOps.exif_transpose(a).convert("RGBA")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise Loi("Ảnh phải là file JPG, PNG hoặc WEBP.")
    a.thumbnail((800, 800))
    nen = Image.new("RGB", a.size, "white")
    nen.paste(a, mask=a.getchannel("A"))
    b = io.BytesIO()
    nen.save(b, "JPEG", quality=82, optimize=True)
    return b.getvalue()


@bp.route("/shop/<ma>/san-pham/moi", methods=["GET", "POST"])
@bp.route("/shop/<ma>/san-pham/<int:id_>", methods=["GET", "POST"])
@cua_shop
def sua_sp(shop, id_=None):
    sp = mot_cua(SanPham, shop, id_) if id_ else None
    if request.method == "POST":
        try:
            if not sp:
                if db.scalar(select(func.count(SanPham.id)).where(SanPham.shop_id == shop.id)) >= 200:
                    raise Loi("Mỗi shop có tối đa 200 sản phẩm.")
                sp = SanPham(shop_id=shop.id, co_anh=0, duyet="nhap", giay_to="", nhom_hang="")
            truoc = (sp.ten, sp.mo_ta, sp.nhom_hang, sp.giay_to, sp.co_anh)
            sp.ten, sp.mo_ta = chu("ten", "Tên sản phẩm", 120), chu("mo_ta", "Mô tả", 2000, False)
            sp.gia, sp.gia_von = so_nguyen("gia", "Giá bán", 1000), so_nguyen("gia_von", "Giá vốn") if request.form.get("gia_von", "").strip() else 0
            sp.co_gia_von = bool(request.form.get("gia_von", "").strip())
            nhom = request.form.get("nhom_hang", "")
            sp.nhom_hang, sp.giay_to = nhom if nhom in NGANH else "", chu("giay_to", "Giấy tờ", 300, False)
            sp.ton_kho, sp.dang_ban = so_nguyen("ton_kho", "Tồn kho", 0, 1_000_000), request.form.get("dang_ban") == "1"
            f = request.files.get("anh")
            if f and f.filename:
                sp.anh, sp.co_anh = doc_anh(f), (sp.co_anh or 0) + 1
            db.add(sp)
            db.flush()
            gui = sp.duyet not in ("nhap", "go", "tu_choi") and truoc != (sp.ten, sp.mo_ta, sp.nhom_hang, sp.giay_to, sp.co_anh)
            if gui:                                     # sửa thông tin hàng hóa thì phải duyệt lại; giá và tồn kho thì không
                gui_duyet(sp, nguoi=g.nguoi, ly_do="Shop sửa thông tin sản phẩm.")
            db.commit()
            flash("Đã lưu và gửi duyệt lại. Link của sản phẩm này mở lại khi được duyệt." if gui else "Đã lưu sản phẩm.")
            return ve("ds_sp", shop)
        except Loi as e:
            bao_loi(e)
            sp = mot_cua(SanPham, shop, id_) if id_ else None
    return render_template("shop/sua_sp.html", sp=sp, nganh=NGANH, tt=TRANG_THAI, lich_su=nhat_ky_duyet(KiemDuyet.san_pham_id == sp.id) if sp else [])


def nhat_ky_duyet(*dk):
    return db.scalars(select(KiemDuyet).where(*dk).order_by(KiemDuyet.id.desc()).limit(30)).all()


@bp.post("/shop/<ma>/san-pham/<int:id_>/khieu-nai")
@cua_shop
def khieu_nai_sp(shop, id_):
    khieu_nai(shop, g.nguoi, chu("noi_dung", "Nội dung khiếu nại", 500), sp=mot_cua(SanPham, shop, id_))
    db.commit()
    flash("Đã gửi khiếu nại.")
    return ve("sua_sp", shop, id_=id_)


# ---------- Cộng tác viên ----------
@bp.get("/shop/<ma>/ctv")
@cua_shop
def ds_ctv(shop):
    kq, ky = tinh_shop(shop), ky_cua(shop.bay_gio())
    tv = sorted(kq["tv"].values(), key=lambda t: t.ma)
    return render_template("shop/ds_ctv.html", tv=tv, ky=ky, cs=kq["cs"], cts=cac_chuong_trinh(shop), hh={t.id: kq["hoa_hong"].get((t.id, ky)) for t in tv})


@bp.post("/shop/<ma>/ctv/moi")
@cua_shop
def moi_ctv(shop):
    ten = request.form.get("ten", "").strip().lower()[:30]
    n = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == ten))
    if not n:
        raise Loi(f"Không có tài khoản “{ten}”.")
    if n.id == shop.chu_id:
        raise Loi("Chủ shop không thể làm cộng tác viên của chính shop mình.")
    ct = mot_cua(ChuongTrinh, shop, request.form.get("ct", 0, int))
    if ct.trang_thai != "dang":
        raise Loi("Chương trình chưa hoạt động nên chưa mời được.")
    cu = db.scalar(select(ThanhVien).where(ThanhVien.chuong_trinh_id == ct.id, ThanhVien.nguoi_id == n.id))
    if cu and cu.trang_thai in ("moi", "dang"):
        raise Loi(f"{n.ten} đã được mời hoặc đang là cộng tác viên.")
    if n.vai or db.scalar(select(Shop.id).where(Shop.chu_id == n.id).limit(1)):
        raise Loi(f"{n.ten} không phải tài khoản khách, không làm cộng tác viên được.")
    if not cu and not any(db.scalar(select(b.id).where(b.shop_id == shop.id, cot == n.id).limit(1))
                          for b, cot in ((TinNhan, TinNhan.nguoi_id), (DonHang, DonHang.nguoi_mua_id), (QuanTam, QuanTam.nguoi_id))):
        raise Loi(f"{n.ten} chưa từng liên hệ shop. Gửi mã chương trình {ct.ma} để họ tự tham gia.")
    tv = cu or ThanhVien(shop_id=shop.id, chuong_trinh_id=ct.id, nguoi_id=n.id, ma=ma_ngau_nhien("CTV", 5))
    _moi(shop, tv)
    db.commit()
    flash(f"Đã gửi lời mời cho {n.ten}.")
    return ve("ds_ctv", shop)


def _moi(shop, tv):
    tv.trang_thai = "moi"
    db.add(tv)
    db.flush()
    bao(tv.nguoi_id, shop.bay_gio(), f"{shop.ten} mời bạn làm cộng tác viên", f"{tv.chuong_trinh.ten}. Xem chính sách hoa hồng rồi chọn tham gia hoặc từ chối.",
        url_for("ctv.loi_moi", tv_id=tv.id), shop)


@bp.get("/shop/<ma>/ctv/<int:tv_id>")
@cua_shop
def mot_ctv(shop, tv_id):
    tv = mot_cua(ThanhVien, shop, tv_id)
    kq, ky = tinh_shop(shop), ky_cua(shop.bay_gio())
    cs, toi = kq["cs"][tv.chuong_trinh_id], ky_sau(ky)
    hang = [(k, h, loi_nhuan(kq, cs.tham_so(k).theta, k, tv.id)) for (t, k), h in sorted(kq["hoa_hong"].items(), key=lambda x: x[0][1], reverse=True) if t == tv.id]
    luc_hoan = {x.hoan_id: x.hh_sau - x.hh_truoc for x in db.scalars(select(DieuChinh).where(DieuChinh.thanh_vien_id == tv.id))}
    return render_template("shop/mot_ctv.html", tv=tv, hang=hang, q=quyet_toan(kq, tv), nay=cs.bieu(tv.id, ky), sau=cs.bieu(tv.id, toi), rieng=cs.rieng(tv.id, toi),
                           mac_dinh=cs.bieu(None, toi), ky_toi=toi, ds_bieu=bieu_dang_dung(shop), dieu_chinh=[(x, luc_hoan.get(x["hoan_id"])) for x in reversed(kq["dieu_chinh"]) if x["tv"] == tv.id])


@bp.post("/shop/<ma>/ctv/<int:tv_id>")
@cua_shop
def sua_ctv(shop, tv_id):
    tv, viec = mot_cua(ThanhVien, shop, tv_id), request.form.get("viec")
    if viec == "duyet" and tv.trang_thai == "xin":
        _moi(shop, tv)
        flash(f"Đã duyệt. {tv.nguoi.ten} cần đồng ý chính sách để nhận mã.")
    elif viec == "tu_choi" and tv.trang_thai in ("xin", "moi"):
        tv.trang_thai = "ngung" if tv.dong_y_luc else "tu_choi"
        bao(tv.nguoi_id, shop.bay_gio(), "Yêu cầu làm cộng tác viên không được duyệt", shop.ten, "", shop)
    elif viec == "ngung" and tv.trang_thai == "dang":
        tv.trang_thai, tv.ngung_luc, tv.ngung_boi = "ngung", shop.bay_gio(), "shop"
        ghi(shop, g.nguoi, f"Ngừng {tv.ma}")
        bao(tv.nguoi_id, shop.bay_gio(), "Shop đã ngừng hợp tác", f"{shop.ten}. Hoa hồng đã có vẫn được chi đúng kỳ.", url_for("ctv.tong_quan", tv_id=tv.id), shop)
        flash(f"Đã ngừng {tv.ma}. Đơn mới qua link này không còn tính hoa hồng.")
    elif viec == "moi_lai" and tv.trang_thai in ("ngung", "tu_choi"):
        _moi(shop, tv)
        flash("Đã gửi lại lời mời.")
    elif viec == "bieu":
        tu = gan_bieu(tv.chuong_trinh, g.nguoi, request.form.get("bieu", 0, int), tv)
        flash(f"Đã lưu, áp dụng từ kỳ {ky_chu(tu)}.")
    else:
        raise Loi("Trạng thái vừa thay đổi, hãy xem lại.")
    db.commit()
    return ve("ds_ctv", shop) if viec in ("duyet", "tu_choi") else ve("mot_ctv", shop, tv_id=tv.id)


# ---------- Hoa hồng ----------
def bieu_dang_dung(shop):
    return db.scalars(select(BieuHoaHong).where(BieuHoaHong.shop_id == shop.id, BieuHoaHong.ngung.is_(False)).order_by(BieuHoaHong.id)).all()


def doc_bac(nguon):
    if nguon.get("cach") == "don":
        s = bo_dau_cham(nguon.get("tien_don")) or ""
        if not re.fullmatch(r"[0-9]{1,12}", s):
            raise Loi("Số tiền mỗi đơn: nhập số tiền.", "tien_don")
        bac = CoDinh(int(s))
        kiem_bac(bac)
        return bac
    moc, ty = nguon.getlist("moc"), nguon.getlist("ty_le")
    bac = []
    for i, (m, r) in enumerate(zip(moc, ty)):
        s = bo_dau_cham(m) or ("0" if i == 0 else "")
        if not re.fullmatch(r"[0-9]{1,12}", s):
            raise Loi(f"Bậc {i + 1}: mốc doanh số chưa đúng.", f"moc{i}")
        bac.append((int(s), phan_tram(r, f"Bậc {i + 1}, hoa hồng", f"ty_le{i}")))
    kiem_bac(bac)
    return bac


def doc_tham_so():
    f = request.form
    khau = f.get("thue") == "withhold"
    return {"so_ngay_giu": so_nguyen("so_ngay_giu", "Thời gian giữ", 0, 60), "delta": so_nguyen("delta", "Cơ sở tính", 0, 1), "theta": phan_tram(f.get("theta"), "Ngưỡng cảnh báo", "theta"),
            "ngay_chi": so_nguyen("ngay_chi", "Kỳ chi trả", 1, 28), "thue": "withhold" if khau else "none",
            "thue_suat": phan_tram(f.get("thue_suat"), "Thuế suất", "thue_suat") if khau else 0.0, "thue_nguong": so_nguyen("thue_nguong", "Ngưỡng khấu trừ") if khau else 0}


@bp.get("/shop/<ma>/tinh-hoa-hong")
@cua_shop
def tinh_hoa_hong(shop):
    """Ô tính hoa hồng: trả về bảng kết quả mỗi khi người dùng gõ. Cùng hàm với hoa hồng thật, không ghi gì."""
    return render_template("shop/_tinh.html", **ket_qua_tinh(shop, request.args))


def ket_qua_tinh(shop, a):
    try:
        bac = doc_bac(a)
        co_dinh = getattr(bac, "tien", 0)
        s = "0" if co_dinh else bo_dau_cham(a.get("doanh_thu")) or "0"
        if not re.fullmatch(r"[0-9]{1,12}", s):
            raise Loi("Doanh thu: nhập số tiền.", "doanh_thu")
    except Loi as e:
        return {"loi_tinh": str(e)}
    S, so = int(s), None
    ct = db.scalar(select(ChuongTrinh).where(ChuongTrinh.id == a.get("ct", 0, int), ChuongTrinh.shop_id == shop.id))
    if ct:                                              # áp mức này lên đơn thật của kỳ gần nhất có đơn
        kq = tinh_shop(shop)
        ky = max((x["ky"] for x in kq["don"] if x["ct"] == ct.id), default=None)
        if ky:
            th = kq["cs"][ct.id].tham_so(ky).theta
            so = {"ky": ky, "nay": loi_nhuan(kq, th, ky, ct=ct.id), "moi": loi_nhuan(tinh_shop(shop, thu_bieu=(ct.id, bac)), th, ky, ct=ct.id)}
    if co_dinh:
        return {"co_dinh": co_dinh, "mau": [(n, n * co_dinh) for n in (1, 5, 10, 20, 50)], "so": so}
    mau = sorted({5_000_000, 10_000_000, 20_000_000, 50_000_000, 100_000_000} | {m for m, _ in bac if m})[:8]
    return {"S": S, "C": tiered_commission(S, bac), "tung_bac": chi_tiet_bac(S, bac), "mau": [(m, tiered_commission(m, bac)) for m in mau], "so": so}


@bp.get("/shop/<ma>/hoa-hong")
@cua_shop
def hoa_hong(shop):
    cts = cac_chuong_trinh(shop)
    if not cts:
        return redirect(url_for(".chuong_trinh_moi", ma=shop.ma)) if db.scalar(select(SanPham.id).where(SanPham.shop_id == shop.id).limit(1)) else render_template("shop/hoa_hong_trong.html")
    return trang_hoa_hong(shop, next((c for c in cts if str(c.id) == request.args.get("ct")), cts[0]), cts)


def trang_hoa_hong(shop, ct, cts, loi=None, form=None):
    cs, ky, toi = ChinhSach(ct), ky_cua(shop.bay_gio()), ky_sau(ky_cua(shop.bay_gio()))
    ds = bieu_dang_dung(shop)
    tv = db.scalars(select(ThanhVien).where(ThanhVien.chuong_trinh_id == ct.id, ThanhVien.trang_thai == "dang")).all()
    sau = cs.bieu(None, toi)
    a = form if form is not None and (form.getlist("moc") or form.get("cach")) else _nguon(ct, sau.bang(), "35.000.000")
    trong = {p.id for p in ct.san_pham}
    return render_template("shop/hoa_hong.html", ct=ct, cts=cts, ds=ds, muc=_muc(a), tt=TRANG_THAI, loi=loi, f=form or {}, nay=cs.bieu(None, ky), sau=sau, ts=cs.tham_so(ky), ts_sau=cs.tham_so(toi),
                           ky_toi=toi, tu_ky=ky_ap_dung(ct), ngay_chi=NGAY_CHI, phi=bang_phi(shop), so_ctv=len(tv), dung={b.id: [t for t in tv if (r := cs.rieng(t.id, toi)) and r.id == b.id] for b in ds},
                           them=[p for p in db.scalars(select(SanPham).where(SanPham.shop_id == shop.id, SanPham.dang_ban.is_(True)).order_by(SanPham.id)) if p.id not in trong],
                           **ket_qua_tinh(shop, a),
                           lich_su=db.scalars(select(NhatKy).where(NhatKy.shop_id == shop.id).order_by(NhatKy.id.desc()).limit(50)).all())


def _nguon(ct, bang, doanh_thu):
    """Giá trị ban đầu của các ô mức hoa hồng, cùng dạng với biểu mẫu gửi lên."""
    tien = getattr(bang, "tien", 0)
    return MultiDict([("ct", ct.id if ct else 0), ("doanh_thu", doanh_thu), ("cach", "don" if tien else "ty_le"), ("tien_don", vnd(tien or 20_000)[:-1])]
                     + [x for m, r in ([(0, 0.05)] if tien else bang) for x in (("moc", vnd(m)[:-1]), ("ty_le", pct(r)[:-1]))])


def _muc(a):
    return {"cach": a.get("cach"), "tien_don": a.get("tien_don", "20.000"), "doanh_thu": a.get("doanh_thu", "35.000.000"), "bac": list(zip(a.getlist("moc"), a.getlist("ty_le"))) or [("0", "5")]}


@bp.route("/shop/<ma>/hoa-hong/moi", methods=["GET", "POST"])
@cua_shop
def chuong_trinh_moi(shop):
    f, loi = request.form, None
    sp = db.scalars(select(SanPham).where(SanPham.shop_id == shop.id, SanPham.dang_ban.is_(True)).order_by(SanPham.id)).all()
    if request.method == "POST":
        try:
            chon = [p for p in sp if str(p.id) in f.getlist("sp")]
            ct = tao_chuong_trinh(shop, g.nguoi, chu("ten", "Tên chương trình", 60), chon, doc_bac(f), doc_tham_so())
            db.commit()
            flash(f"Đã tạo chương trình, mã {ct.ma}." + (" Chờ sản phẩm được duyệt." if ct.trang_thai == "cho" else ""))
            return ve("hoa_hong", shop, ct=ct.id)
        except Loi as e:
            bao_loi(e)
            loi = e
    a = f if f.getlist("moc") or f.get("cach") else _nguon(None, [(0, .05), (10_000_000, .08), (30_000_000, .1)], "35.000.000")
    return render_template("shop/chuong_trinh_moi.html", sp=sp, f=f, loi=loi, muc=_muc(a), ts=SimpleNamespace(**THAM_SO_DAU), ngay_chi=NGAY_CHI, tt=TRANG_THAI, **ket_qua_tinh(shop, a))


@bp.post("/shop/<ma>/hoa-hong")
@cua_shop
def luu_hoa_hong(shop):
    viec, ct = request.form.get("viec"), mot_cua(ChuongTrinh, shop, request.form.get("ct", 0, int))
    try:
        _luu_hoa_hong(shop, ct, viec)
        db.commit()
    except Loi as e:
        bao_loi(e)
        if viec in ("luu_muc", "tao", "tham_so"):       # giữ lại số vừa nhập và chỉ ô sai
            return trang_hoa_hong(shop, db.get(ChuongTrinh, ct.id), cac_chuong_trinh(shop), e, request.form)
    return ve("hoa_hong", shop, ct=ct.id)


def _luu_hoa_hong(shop, ct, viec):
    if viec in ("luu_muc", "tao"):
        if len(bieu_dang_dung(shop)) >= 20:
            raise Loi("Tối đa 20 biểu đang dùng.")
        bac = doc_bac(request.form)
        ten = chu("ten_bieu", "Tên mức", 60, False) or (f"{vnd(bac.tien)} mỗi đơn" if isinstance(bac, CoDinh) else " / ".join(pct(r) for _, r in bac))
        b = tao_bieu(shop, g.nguoi, ten, bac)
        flash(f"Đã lưu mức “{b.ten}”" + (f", áp dụng từ kỳ {ky_chu(gan_bieu(ct, g.nguoi, b.id))}." if viec == "luu_muc" else "."))
    elif viec == "mac_dinh":
        flash(f"Đã đổi mức mặc định, áp dụng từ kỳ {ky_chu(gan_bieu(ct, g.nguoi, request.form.get('bieu', 0, int)))}.")
    elif viec == "ngung":
        b, nay = mot_cua(BieuHoaHong, shop, request.form.get("bieu", 0, int)), ky_cua(shop.bay_gio())
        for c in cac_chuong_trinh(shop):
            cs = ChinhSach(c)
            tv = [None] + list(db.scalars(select(ThanhVien.id).where(ThanhVien.chuong_trinh_id == c.id, ThanhVien.trang_thai != "tu_choi")))
            if any((x := cs.bieu(t, k)) and x.id == b.id for t in tv for k in (nay, ky_sau(nay))):
                raise Loi("Mức này đang được áp dụng, hãy đổi sang mức khác trước.")
        b.ngung = True
        ghi(shop, g.nguoi, "Ngừng dùng biểu hoa hồng", mo_ta_bieu(b))
    elif viec == "tham_so":
        flash(f"Đã lưu, áp dụng từ kỳ {ky_chu(doi_tham_so(ct, g.nguoi, doc_tham_so()))}.")
    elif viec == "phi":
        phi = {t: phan_tram(request.form.get(f"phi{i}"), f"Phí {t}") for i, t in enumerate(bang_phi(shop))}
        cu, cu2 = bang_phi(shop), (shop.mdr_hoan, shop.thu_hoi)
        shop.mdr, shop.mdr_hoan, shop.thu_hoi = json.dumps(phi, ensure_ascii=False), request.form.get("mdr_hoan") == "1", request.form.get("thu_hoi") == "1"
        mo = lambda p, x: "; ".join(f"{t} {pct(r)}" for t, r in p.items()) + f"; phí {'được' if x[0] else 'không'} trả lại khi hoàn; hàng hoàn {'có' if x[1] else 'không'} nhập lại kho"
        if (cu, cu2) != (phi, (shop.mdr_hoan, shop.thu_hoi)):
            ghi(shop, g.nguoi, "Đổi phí và giá vốn hàng hoàn", mo(cu, cu2), mo(phi, (shop.mdr_hoan, shop.thu_hoi)))
        flash("Đã lưu, áp dụng cho đơn thanh toán từ bây giờ.")
    elif viec == "them_sp":
        sp = mot_cua(SanPham, shop, request.form.get("sp", 0, int))
        if sp in ct.san_pham:
            raise Loi("Sản phẩm đã có trong chương trình.")
        them_sp(ct, sp, gui_duyet)
        cap_nhat_trang_thai(ct)
        ghi(shop, g.nguoi, f"Thêm sản phẩm, {ct.ma}", moi=sp.ten)
        flash(f"Đã thêm {sp.ten}." + ("" if sp.duyet == "dat" else " Link mở được sản phẩm này khi được duyệt."))
    elif viec == "bo_sp":
        sp = mot_cua(SanPham, shop, request.form.get("sp", 0, int))
        db.execute(delete(SanPhamCT).where(SanPhamCT.chuong_trinh_id == ct.id, SanPhamCT.san_pham_id == sp.id))
        cap_nhat_trang_thai(ct)
        ghi(shop, g.nguoi, f"Bỏ sản phẩm, {ct.ma}", cu=sp.ten)
        flash(f"Đã bỏ {sp.ten} khỏi chương trình.")
    elif viec == "dung" and ct.trang_thai in ("cho", "dang"):
        ct.trang_thai = "ngung"
        ghi(shop, g.nguoi, f"Ngừng chương trình {ct.ma}")
        flash("Đã ngừng. Link không mở được nữa, hoa hồng đã có vẫn được chi đúng kỳ.")
    elif viec == "mo_lai" and ct.trang_thai == "ngung":
        khoa_shop(shop)
        if trung_ten(shop, ct.ten, ct.id):
            raise Loi("Tên này trùng với một chương trình chưa ngừng của shop.")
        ct.trang_thai = "cho"
        cap_nhat_trang_thai(ct)
        ghi(shop, g.nguoi, f"Mở lại chương trình {ct.ma}")
    elif viec == "khieu_nai":
        khieu_nai(shop, g.nguoi, chu("noi_dung", "Nội dung khiếu nại", 500), ct=ct)
        flash("Đã gửi khiếu nại.")
    else:
        raise Loi("Trạng thái vừa thay đổi, hãy xem lại.")


# ---------- Chi trả ----------
@bp.route("/shop/<ma>/chi-tra", methods=["GET", "POST"])
@cua_shop
def trang_chi_tra(shop):
    if request.method == "POST" and request.form.get("viec") == "tu_chi":
        shop.tu_chi = request.form.get("tu_chi") == "1"
        ghi(shop, g.nguoi, "Bật tự động chi hoa hồng" if shop.tu_chi else "Tắt tự động chi hoa hồng")
        db.flush()
        so, tong = chay_tu_chi(shop)
        db.commit()
        flash(("Đã bật tự động chi." + (f" Đã chi {vnd(tong)} đang đến hạn cho {so} cộng tác viên." if so else "")) if shop.tu_chi else "Đã tắt tự động chi.")
        return ve("trang_chi_tra", shop)
    kq = tinh_shop(shop)
    tv = sorted((t for t in kq["tv"].values() if t.dong_y_luc), key=lambda t: t.ma)
    if request.method == "POST":
        id_ = request.form.get("tv", 0, int)
        chon = [t for t in tv if t.id == id_] if id_ else [t for t in tv if quyet_toan(kq, t)["con"]]
        if not chon:
            raise Loi("Không có khoản nào đến hạn chi.")
        tong = sum(chi_tra(shop, t, kq) for t in chon)
        db.commit()
        flash(f"Đã chi {vnd(tong)} cho {len(chon)} cộng tác viên.")
        return ve("trang_chi_tra", shop)
    hang = [(t, quyet_toan(kq, t)) for t in tv]
    return render_template("shop/chi_tra.html", hang=hang, toi=min((q["toi"]["ngay"] for _, q in hang), default=None),
                           da_chi=db.execute(select(ChiTra, ThanhVien).join(ThanhVien, ThanhVien.id == ChiTra.thanh_vien_id)
                                             .where(ThanhVien.shop_id == shop.id).order_by(ChiTra.id.desc()).limit(100)).all())


# ---------- Ngày demo, mã QR ----------
@bp.post("/shop/<ma>/tua-ngay")
@cua_shop
def tua_ngay(shop):
    """Chỉ shop mẫu có ngày riêng. Ngày chỉ tiến; muốn lùi thì đặt lại cả shop."""
    if not shop.ngay_demo:
        abort(404)
    if shop.ngay_demo.year >= 2028:
        raise Loi("Không tua thêm được nữa.")
    n, cu = request.form.get("ngay"), shop.ngay_demo
    if n == "chi":                                      # tới ngày chi gần nhất của các chương trình
        ky, truoc_ky = ky_cua(cu), ky_cua(cu.replace(day=1) - timedelta(days=1))
        ngay = {ChinhSach(c).tham_so(k).ngay_chi for c in cac_chuong_trinh(shop) for k in (ky, truoc_ky)} or {5}
        shop.ngay_demo = min(t for k in (truoc_ky, ky) for x in ngay if (t := ngay_chi(k, x).replace(hour=9)) > cu)
    elif n in ("1", "7"):
        shop.ngay_demo += timedelta(days=int(n))
    else:
        abort(400)
    hoan_theo_lich(shop, cu, shop.ngay_demo)
    db.flush()
    chay_tu_chi(shop)
    db.commit()
    dich = request.form.get("ve", "")
    return redirect(dich if re.match(r"/shop/[^\\\s]*$", dich) else url_for(".tong_quan", ma=shop.ma))


@bp.post("/shop/<ma>/ve-ngay-dau")
@cua_shop
def ve_ngay_dau(shop):
    """Đưa shop mẫu về dữ liệu ban đầu. Shop tự tạo không có đường này."""
    if not shop.ngay_demo:
        abort(404)
    from nap_du_lieu import dat_lai_shop                # nap_du_lieu dùng lại các module trong trang/ nên nạp muộn
    ma, g.shop = shop.ma, None
    dat_lai_shop(shop)
    db.commit()
    flash("Đã đưa shop về ngày đầu.")
    return redirect(url_for(".tong_quan", ma=ma))


@bp.get("/shop/<ma>/qr.svg")
@cua_shop
def qr(shop):
    return ma_qr(url_for("oa.chat", ma=shop.ma, _external=True))
