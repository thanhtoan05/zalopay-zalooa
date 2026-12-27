import io
import re
import unicodedata
from datetime import timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select

from mo_hinh import (ApDung, BieuHoaHong, ChiTra, DonHang, NguoiDung, NhatKy, SanPham, Shop, ThamSo, ThanhVien, YeuCauHoan,
                     phien as db)
from nghiep_vu import (ChinhSach, Loi, anh_huong_hoan, bao, chi_tra, doi_tham_so, gan_bieu, ghi, hoan_theo_lich, hoan_tien, ky_cua, ky_sau,
                       loi_nhuan, ma_ngau_nhien, mo_ta_bieu, ngay_chi, quyet_toan, tao_bieu, tinh_shop, vnd)
from tinh_toan import kiem_tra_bieu_bac

from .chung import NGANH, bao_loi, can_dang_nhap, chu, cua_shop, mot_cua, phan_tram, so_nguyen

bp = Blueprint("shop", __name__)
TRANG = 50


def ve(ten, shop, **k):
    return redirect(url_for("shop." + ten, ma=shop.ma, **k))


@bp.route("/mo-shop", methods=["GET", "POST"])
@can_dang_nhap
def mo_shop():
    if request.method == "POST":
        try:
            if db.scalar(select(func.count(Shop.id)).where(Shop.chu_id == g.nguoi.id)) >= 5:
                raise Loi("Mỗi tài khoản mở tối đa 5 shop.")
            ten = chu("ten", "Tên shop", 60)
            nganh = request.form.get("nganh_hang")
            if nganh not in NGANH:
                raise Loi("Hãy chọn ngành hàng.")
            r = phan_tram(request.form.get("ty_le"), "Hoa hồng cho cộng tác viên")
            khong_dau = unicodedata.normalize("NFD", ten.lower().replace("đ", "d")).encode("ascii", "ignore").decode()
            ma = re.sub(r"[^a-z0-9]+", "-", khong_dau).strip("-")[:30].strip("-") or "shop"
            if db.scalar(select(Shop.id).where(Shop.ma == ma)):
                ma += "-" + ma_ngau_nhien("", 4).lower()
            shop = Shop(ma=ma, ten=ten, nganh_hang=nganh, mo_ta=chu("mo_ta", "Giới thiệu", 500, False), chu_id=g.nguoi.id)
            db.add(shop)
            db.flush()
            ky = ky_cua(shop.bay_gio())
            b = tao_bieu(shop, g.nguoi, "Hoa hồng cơ bản", [(0, r)])
            db.add_all([ApDung(shop_id=shop.id, bieu_id=b.id, tu_ky=ky), ThamSo(shop_id=shop.id, tu_ky=ky, so_ngay_giu=7, delta=1, theta=0.1)])
            db.commit()
            return ve("tong_quan", shop)
        except Loi as e:
            bao_loi(e)
    return render_template("mo_shop.html", nganh=NGANH)


@bp.get("/shop/<ma>")
@cua_shop
def tong_quan(shop):
    kq = tinh_shop(shop)
    ky, cs = ky_cua(kq["d"]), ChinhSach(shop)
    don = kq["don"]
    thang = don[don["ky"] == ky] if don is not None else None
    tv = {t.id: t for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id))}
    dem = lambda *dk: db.scalar(select(func.count(DonHang.id)).where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong", *dk))
    return render_template("shop/tong_quan.html", ky=ky, so={
        "don": 0 if thang is None else len(thang), "ban": 0 if thang is None else thang["order_value"].sum(),
        "nr": 0 if thang is None else thang["NR"].sum(), "hh": sum(h["C"] for (_, k), h in kq["hoa_hong"].items() if k == ky)},
        cho_giao=dem(DonHang.da_giao.is_(False), DonHang.da_hoan < DonHang.gia_tri),
        cho_hoan=db.scalar(select(func.count(YeuCauHoan.id)).join(DonHang).where(DonHang.shop_id == shop.id, YeuCauHoan.trang_thai == "cho")),
        cho_duyet=sum(t.trang_thai == "xin" for t in tv.values()),
        den_han=[(t, q["con"]) for t in tv.values() if (q := quyet_toan(kq, t.id))["con"]],
        canh_bao=[(t, r, cs.tham_so(ky).theta) for t in tv.values() if (r := loi_nhuan(kq, cs.tham_so(ky).theta, ky, t.id)) and r["canh_bao"]],
        het_hang=db.scalars(select(SanPham).where(SanPham.shop_id == shop.id, SanPham.dang_ban.is_(True), SanPham.ton_kho <= 5).order_by(SanPham.ton_kho)).all(),
        co_sp=db.scalar(select(SanPham.id).where(SanPham.shop_id == shop.id).limit(1)), co_ctv=bool(tv),
        moi=db.scalars(select(DonHang).where(DonHang.shop_id == shop.id, DonHang.thanh_toan == "xong").order_by(DonHang.tra_luc.desc(), DonHang.id.desc()).limit(8)).all())


# ---------- Đơn hàng ----------
@bp.get("/shop/<ma>/don")
@cua_shop
def ds_don(shop):
    a = request.args
    q = select(DonHang).where(DonHang.shop_id == shop.id)
    loc = {"giao": (DonHang.thanh_toan == "xong", DonHang.da_giao.is_(False), DonHang.da_hoan < DonHang.gia_tri),
           "yeucau": (select(YeuCauHoan.id).where(YeuCauHoan.don_id == DonHang.id, YeuCauHoan.trang_thai == "cho").exists(),),
           "hoan": (DonHang.da_hoan > 0,), "loi": (DonHang.thanh_toan != "xong",)}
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
            s = re.sub(r"[.\s,đ]", "", request.args["hoan"])
            tien = int(s) if re.fullmatch(r"[0-9]{1,13}", s) else 0
            xem = {"a": anh_huong_hoan(shop, d, tien)}
        except Loi as e:
            bao_loi(e)
    return render_template("shop/don.html", don=d, xem=xem, tien=tien, so=None if d.thanh_toan != "xong" else tinh_shop(shop)["don"].set_index("order_id").loc[d.id].to_dict(),
                           yc=db.scalars(select(YeuCauHoan).where(YeuCauHoan.don_id == d.id).order_by(YeuCauHoan.id.desc())).all())


@bp.post("/shop/<ma>/don/<ma_don>/giao")
@cua_shop
def giao(shop, ma_don):
    d = lay_don(shop, ma_don)
    if d.thanh_toan != "xong" or d.da_giao or d.da_hoan >= d.gia_tri:
        raise Loi("Đơn này không ở trạng thái chờ giao.")
    d.da_giao = True
    if d.nguoi_mua_id:
        bao(d.nguoi_mua_id, shop.bay_gio(), "Đơn đã giao", f"{shop.ten}, đơn {d.ma}.", url_for("mua_hang.don", ma=d.ma), shop)
    db.commit()
    flash(f"Đã giao {d.ma}.")
    return ve("don", shop, ma_don=ma_don)


@bp.post("/shop/<ma>/don/<ma_don>/hoan")
@cua_shop
def hoan(shop, ma_don):
    d = lay_don(shop, ma_don)
    tien = so_nguyen("so_tien", "Số tiền hoàn", 1)
    hoan_tien(shop, d, tien)
    db.commit()
    flash(f"Đã hoàn {vnd(tien)} cho {d.ma}.")
    return ve("don", shop, ma_don=ma_don)


@bp.post("/shop/<ma>/don/<ma_don>/tu-choi-hoan")
@cua_shop
def tu_choi_hoan(shop, ma_don):
    d = lay_don(shop, ma_don)
    yc = db.scalar(select(YeuCauHoan).where(YeuCauHoan.don_id == d.id, YeuCauHoan.trang_thai == "cho")) or abort(404)
    yc.trang_thai = "tu_choi"
    bao(d.nguoi_mua_id, shop.bay_gio(), "Yêu cầu hoàn tiền bị từ chối", f"{shop.ten}, đơn {d.ma}.", url_for("mua_hang.don", ma=d.ma), shop)
    db.commit()
    return ve("don", shop, ma_don=ma_don)


# ---------- Sản phẩm ----------
@bp.get("/shop/<ma>/san-pham")
@cua_shop
def ds_sp(shop):
    return render_template("shop/ds_sp.html", ds=db.scalars(select(SanPham).where(SanPham.shop_id == shop.id).order_by(SanPham.dang_ban.desc(), SanPham.id.desc())).all())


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
                sp = SanPham(shop_id=shop.id, co_anh=0)
            sp.ten, sp.mo_ta = chu("ten", "Tên sản phẩm", 120), chu("mo_ta", "Mô tả", 2000, False)
            sp.gia, sp.gia_von = so_nguyen("gia", "Giá bán", 1000), so_nguyen("gia_von", "Giá vốn")
            sp.ton_kho, sp.dang_ban = so_nguyen("ton_kho", "Tồn kho", 0, 1_000_000), request.form.get("dang_ban") == "1"
            f = request.files.get("anh")
            if f and f.filename:
                sp.anh, sp.co_anh = doc_anh(f), (sp.co_anh or 0) + 1
            db.add(sp)
            db.commit()
            flash("Đã lưu sản phẩm.")
            return ve("ds_sp", shop)
        except Loi as e:
            bao_loi(e)
            sp = mot_cua(SanPham, shop, id_) if id_ else None
    return render_template("shop/sua_sp.html", sp=sp)


# ---------- Cộng tác viên ----------
@bp.get("/shop/<ma>/ctv")
@cua_shop
def ds_ctv(shop):
    kq, ky, cs = tinh_shop(shop), ky_cua(shop.bay_gio()), ChinhSach(shop)
    tv = db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id).order_by(ThanhVien.ma)).all()
    return render_template("shop/ds_ctv.html", tv=tv, ky=ky, cs=cs, hh={t.id: kq["hoa_hong"].get((t.id, ky)) for t in tv})


@bp.post("/shop/<ma>/ctv/moi")
@cua_shop
def moi_ctv(shop):
    ten = request.form.get("ten", "").strip().lower()[:30]
    n = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == ten))
    if not n:
        raise Loi(f"Không có tài khoản “{ten}”.")
    if n.id == shop.chu_id:
        raise Loi("Chủ shop không thể làm cộng tác viên của chính shop mình.")
    cu = db.scalar(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.nguoi_id == n.id))
    if cu and cu.trang_thai in ("moi", "dang"):
        raise Loi(f"{n.ten} đã được mời hoặc đang là cộng tác viên.")
    tv = cu or ThanhVien(shop_id=shop.id, nguoi_id=n.id, ma=ma_ngau_nhien("CTV", 5))
    _moi(shop, tv)
    db.commit()
    flash(f"Đã gửi lời mời cho {n.ten}.")
    return ve("ds_ctv", shop)


def _moi(shop, tv):
    tv.trang_thai = "moi"
    db.add(tv)
    db.flush()
    bao(tv.nguoi_id, shop.bay_gio(), f"{shop.ten} mời bạn làm cộng tác viên", "Xem chính sách hoa hồng rồi chọn tham gia hoặc từ chối.",
        url_for("ctv.loi_moi", tv_id=tv.id), shop)


@bp.get("/shop/<ma>/ctv/<int:tv_id>")
@cua_shop
def mot_ctv(shop, tv_id):
    tv = mot_cua(ThanhVien, shop, tv_id)
    kq, cs, ky = tinh_shop(shop), ChinhSach(shop), ky_cua(shop.bay_gio())
    hang = [(k, h, loi_nhuan(kq, cs.tham_so(k).theta, k, tv.id)) for (t, k), h in sorted(kq["hoa_hong"].items(), key=lambda x: x[0][1], reverse=True) if t == tv.id]
    return render_template("shop/mot_ctv.html", tv=tv, hang=hang, q=quyet_toan(kq, tv.id), nay=cs.bieu(tv.id, ky), sau=cs.bieu(tv.id, ky_sau(ky)),
                           rieng=cs.rieng(tv.id, ky_sau(ky)), mac_dinh=cs.bieu(None, ky_sau(ky)), ky_toi=ky_sau(ky), ds_bieu=bieu_dang_dung(shop))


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
        tv.trang_thai, tv.ngung_luc = "ngung", shop.bay_gio()
        ghi(shop, g.nguoi, f"Ngừng {tv.ma}")
        bao(tv.nguoi_id, shop.bay_gio(), "Shop đã ngừng hợp tác", f"{shop.ten}. Hoa hồng đã có vẫn được chi đúng kỳ.", url_for("ctv.tong_quan", tv_id=tv.id), shop)
        flash(f"Đã ngừng {tv.ma}. Đơn mới qua link này không còn tính hoa hồng.")
    elif viec == "moi_lai" and tv.trang_thai in ("ngung", "tu_choi"):
        _moi(shop, tv)
        flash("Đã gửi lại lời mời.")
    elif viec == "bieu":
        tu = gan_bieu(shop, g.nguoi, request.form.get("bieu", 0, int), tv)
        flash(f"Đã lưu, áp dụng từ kỳ {tu[5:]}/{tu[:4]}.")
    else:
        raise Loi("Trạng thái vừa thay đổi, hãy xem lại.")
    db.commit()
    return ve("ds_ctv", shop) if viec in ("duyet", "tu_choi") else ve("mot_ctv", shop, tv_id=tv.id)


# ---------- Hoa hồng ----------
def bieu_dang_dung(shop):
    return db.scalars(select(BieuHoaHong).where(BieuHoaHong.shop_id == shop.id, BieuHoaHong.ngung.is_(False)).order_by(BieuHoaHong.id)).all()


def doc_bac(nguon):
    moc, ty = nguon.getlist("moc"), nguon.getlist("ty_le")
    bac = []
    for i, (m, r) in enumerate(zip(moc, ty)):
        if not m.strip() and not r.strip():
            continue
        s = re.sub(r"[.\s,đ]", "", m) or ("0" if i == 0 else "")
        if not re.fullmatch(r"[0-9]{1,12}", s):
            raise Loi(f"Bậc {i + 1}: mốc doanh số chưa đúng.")
        bac.append((int(s), phan_tram(r, f"Bậc {i + 1}")))
    if not bac:
        raise Loi("Nhập ít nhất một bậc.")
    try:
        kiem_tra_bieu_bac(bac)
    except ValueError:
        raise Loi("Bậc đầu bắt đầu từ 0đ, các mốc sau phải lớn dần.")
    return bac


@bp.get("/shop/<ma>/hoa-hong")
@cua_shop
def hoa_hong(shop):
    cs, ky, thu = ChinhSach(shop), ky_cua(shop.bay_gio()), None
    if request.args.get("thu"):
        try:
            bac = doc_bac(request.args)
            kq = tinh_shop(shop)
            k = kq["ky_don"][-1] if kq["ky_don"] else ky
            th = cs.tham_so(k).theta
            thu = {"ky": k, "nay": loi_nhuan(kq, th, k), "moi": loi_nhuan(tinh_shop(shop, thu_bieu=bac), th, k), "theta": th}
        except Loi as e:
            bao_loi(e)
    ds = bieu_dang_dung(shop)
    tv = db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.trang_thai == "dang")).all()
    toi = ky_sau(ky)
    return render_template("shop/hoa_hong.html", ds=ds, dung={b.id: [t for t in tv if (r := cs.rieng(t.id, toi)) and r.id == b.id] for b in ds},
                           nay=cs.bieu(None, ky), sau=cs.bieu(None, toi), ts=cs.tham_so(ky), ts_sau=cs.tham_so(toi), ky_toi=toi, thu=thu,
                           lich_su=db.scalars(select(NhatKy).where(NhatKy.shop_id == shop.id).order_by(NhatKy.id.desc()).limit(50)).all())


@bp.post("/shop/<ma>/hoa-hong")
@cua_shop
def luu_hoa_hong(shop):
    viec = request.form.get("viec")
    if viec == "tao":
        if len(bieu_dang_dung(shop)) >= 20:
            raise Loi("Tối đa 20 biểu đang dùng.")
        b = tao_bieu(shop, g.nguoi, chu("ten", "Tên biểu", 60), doc_bac(request.form))
        flash(f"Đã tạo “{b.ten}”.")
    elif viec == "mac_dinh":
        tu = gan_bieu(shop, g.nguoi, request.form.get("bieu", 0, int))
        flash(f"Đã đổi mặc định, áp dụng từ kỳ {tu[5:]}/{tu[:4]}.")
    elif viec == "ngung":
        b = mot_cua(BieuHoaHong, shop, request.form.get("bieu", 0, int))
        cs, nay = ChinhSach(shop), ky_cua(shop.bay_gio())
        tv = [None] + list(db.scalars(select(ThanhVien.id).where(ThanhVien.shop_id == shop.id, ThanhVien.trang_thai != "tu_choi")))
        if any((x := cs.bieu(t, k)) and x.id == b.id for t in tv for k in (nay, ky_sau(nay))):
            raise Loi("Biểu này đang được áp dụng, hãy đổi sang biểu khác trước.")
        b.ngung = True
        ghi(shop, g.nguoi, "Ngừng dùng biểu hoa hồng", mo_ta_bieu(b))
    elif viec == "tham_so":
        tu = doi_tham_so(shop, g.nguoi, so_nguyen("so_ngay", "Thời gian giữ", 0, 60), so_nguyen("delta", "Cơ sở tính", 0, 1),
                         phan_tram(request.form.get("theta"), "Ngưỡng lợi nhuận"))
        flash(f"Đã lưu, áp dụng từ kỳ {tu[5:]}/{tu[:4]}.")
    else:
        abort(400)
    db.commit()
    return ve("hoa_hong", shop)


# ---------- Chi trả và báo cáo ----------
@bp.route("/shop/<ma>/chi-tra", methods=["GET", "POST"])
@cua_shop
def trang_chi_tra(shop):
    kq = tinh_shop(shop)
    tv = db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.dong_y_luc.isnot(None)).order_by(ThanhVien.ma)).all()
    if request.method == "POST":
        id_ = request.form.get("tv", 0, int)
        chon = [t for t in tv if t.id == id_] if id_ else [t for t in tv if quyet_toan(kq, t.id)["con"]]
        if not chon:
            raise Loi("Không có khoản nào đến hạn chi.")
        tong = sum(chi_tra(shop, t, kq) for t in chon)
        db.commit()
        flash(f"Đã chi {vnd(tong)} cho {len(chon)} cộng tác viên.")
        return ve("trang_chi_tra", shop)
    ky = ky_cua(kq["d"])
    toi = ky if kq["d"] < ngay_chi(ky) and kq["d"].day >= 5 else (kq["ky_qt"][-2] if len(kq["ky_qt"]) > 1 and kq["d"].day < 5 else ky)
    return render_template("shop/chi_tra.html", hang=[(t, quyet_toan(kq, t.id)) for t in tv], ky_toi=toi, ngay_toi=ngay_chi(toi),
                           da_chi=db.execute(select(ChiTra, ThanhVien).join(ThanhVien, ThanhVien.id == ChiTra.thanh_vien_id)
                                             .where(ThanhVien.shop_id == shop.id).order_by(ChiTra.id.desc()).limit(100)).all())


@bp.get("/shop/<ma>/bao-cao")
@cua_shop
def bao_cao(shop):
    kq, cs = tinh_shop(shop), ChinhSach(shop)
    ky = request.args.get("ky") if request.args.get("ky") in kq["ky_don"] else None
    theta = cs.tham_so(ky or ky_cua(kq["d"])).theta
    tv = db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id).order_by(ThanhVien.ma)).all()
    return render_template("shop/bao_cao.html", ky=ky, ds_ky=kq["ky_don"][::-1], theta=theta, tong=loi_nhuan(kq, theta, ky),
                           hang=[(t, r) for t in tv if (r := loi_nhuan(kq, theta, ky, t.id))],
                           theo_ky=[(k, r) for k in kq["ky_don"] if (r := loi_nhuan(kq, cs.tham_so(k).theta, k))])


# ---------- Cài đặt ----------
@bp.route("/shop/<ma>/cai-dat", methods=["GET", "POST"])
@cua_shop
def cai_dat(shop):
    if request.method == "POST":
        nganh = request.form.get("nganh_hang")
        shop.ten, shop.mo_ta = chu("ten", "Tên shop", 60), chu("mo_ta", "Giới thiệu", 500, False)
        shop.nganh_hang = nganh if nganh in NGANH else shop.nganh_hang
        db.commit()
        flash("Đã lưu.")
        return ve("cai_dat", shop)
    return render_template("shop/cai_dat.html", nganh=NGANH)


@bp.post("/shop/<ma>/tua-ngay")
@cua_shop
def tua_ngay(shop):
    """Chỉ shop mẫu có ngày riêng. Ngày chỉ tiến, không lùi."""
    if not shop.ngay_demo:
        abort(404)
    if shop.ngay_demo.year >= 2028:
        raise Loi("Không tua thêm được nữa.")
    n, cu = request.form.get("ngay"), shop.ngay_demo
    if n == "chi":
        toi = ngay_chi(ky_cua(shop.ngay_demo)) if shop.ngay_demo.day >= 5 else shop.ngay_demo.replace(day=5)
        shop.ngay_demo = toi.replace(hour=9, minute=0)
    elif n in ("1", "7"):
        shop.ngay_demo += timedelta(days=int(n))
    else:
        abort(400)
    hoan_theo_lich(shop, cu, shop.ngay_demo)
    db.commit()
    dich = request.form.get("ve", "")
    return redirect(dich if re.match(r"/shop/[^\\\s]*$", dich) else url_for(".tong_quan", ma=shop.ma))
