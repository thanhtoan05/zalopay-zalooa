import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from mo_hinh import NguoiDung, ThongBao, gio_vn, phien as db
from nghiep_vu import Loi

from .chung import bao_loi, can_dang_nhap, chu, la_tuan_thu, qua_nhieu, them_lan
from .shop import duoc_mo_shop

bp = Blueprint("tai_khoan", __name__)
bam = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)     # vừa đủ cho máy chủ 512 MB
BAM_GIA = bam.hash("không dùng cho tài khoản nào")


def dung_mat_khau(da_bam, mk):
    try:
        return bam.verify(da_bam, mk)
    except (VerificationError, InvalidHashError):
        return False


def vao(nguoi):
    session["uid"], session["phien"] = nguoi.id, nguoi.phien
    session.permanent = True


def noi_tiep():
    t = request.values.get("tiep") or ""
    return t if re.match(r"/(?![/\\])[^\\\s]*$", t) else url_for("oa.ds")


def mat_khau_moi(ten):
    mk = request.form.get("mat_khau", "")
    if not 8 <= len(mk) <= 100:
        raise Loi("Mật khẩu cần từ 8 đến 100 ký tự.")
    if mk.lower() == ten:
        raise Loi("Mật khẩu không được trùng tên đăng nhập.")
    if mk != request.form.get("nhap_lai", ""):
        raise Loi("Hai lần nhập mật khẩu không giống nhau.")
    return bam.hash(mk)


@bp.route("/dang-nhap", methods=["GET", "POST"])
def dang_nhap():
    if g.nguoi:
        return redirect(noi_tiep())
    if request.method == "POST":
        ten, mk = request.form.get("ten", "").strip().lower()[:30], request.form.get("mat_khau", "")[:100]
        k1, k2 = f"dn:{ten}:{request.remote_addr}", f"dn:{ten}"
        if qua_nhieu(k1, 6, 10) or qua_nhieu(k2, 30, 10):
            flash("Nhập sai nhiều lần. Thử lại sau 10 phút.", "loi")
            return render_template("dang_nhap.html"), 429
        n = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == ten))
        if dung_mat_khau(n.mat_khau if n else BAM_GIA, mk) and n:
            vao(n)
            return redirect(noi_tiep())
        them_lan(k1, k2)
        db.commit()
        flash("Sai tên đăng nhập hoặc mật khẩu.", "loi")
    return render_template("dang_nhap.html")


@bp.route("/dang-ky", methods=["GET", "POST"])
def dang_ky():
    if g.nguoi:
        return redirect(noi_tiep())
    ma_moi = current_app.config["MA_MOI"]
    if request.method == "POST":
        try:
            if qua_nhieu(f"dk:{request.remote_addr}", 60, 60):
                raise Loi("Quá nhiều lượt đăng ký. Thử lại sau.")
            if ma_moi and request.form.get("ma_moi", "").strip() != ma_moi:
                them_lan(f"dk:{request.remote_addr}")
                db.commit()
                raise Loi("Mã mời không đúng.")
            ten = request.form.get("ten", "").strip().lower()
            if not re.fullmatch(r"[a-z0-9_]{4,20}", ten):
                raise Loi("Tên đăng nhập dài 4 đến 20 ký tự, chỉ gồm chữ không dấu, số và dấu gạch dưới.")
            n = NguoiDung(ten_dang_nhap=ten, ten=chu("ten_hien_thi", "Tên hiển thị", 40), mat_khau=mat_khau_moi(ten))
            db.add(n)
            them_lan(f"dk:{request.remote_addr}")
            db.commit()
            vao(n)
            return redirect(url_for("shop.mo_shop") if request.form.get("loai") == "shop" else noi_tiep())
        except IntegrityError:
            bao_loi("Tên đăng nhập đã có người dùng.")
        except Loi as e:
            bao_loi(e)
    return render_template("dang_ky.html", ma_moi=bool(ma_moi))


@bp.post("/dang-xuat")
def dang_xuat():
    session.clear()
    return redirect(url_for("tai_khoan.dang_nhap"))


@bp.route("/toi", methods=["GET", "POST"])
@can_dang_nhap
def toi():
    if request.method == "POST":
        g.nguoi.ten = chu("ten_hien_thi", "Tên hiển thị", 40)
        db.commit()
        flash("Đã lưu.")
        return redirect(url_for(".toi"))
    return render_template("toi.html", mo_shop=not la_tuan_thu() and duoc_mo_shop())


@bp.route("/toi/xac-thuc", methods=["GET", "POST"])
@can_dang_nhap
def xac_thuc():
    """F-06, mô phỏng: chỉ lưu kết quả và thời điểm. Không hỏi, không lưu giấy tờ."""
    if request.method == "POST":
        if request.form.get("cu_tru") == "nuoc_ngoai":
            raise Loi("Giai đoạn này chưa hỗ trợ người ở nước ngoài.")
        if request.form.get("cu_tru") != "viet_nam":
            raise Loi("Hãy chọn nơi cư trú.")
        g.nguoi.xac_thuc_luc = g.nguoi.xac_thuc_luc or gio_vn()
        db.commit()
        flash("Đã xác thực danh tính.")
        return redirect(noi_tiep() if request.form.get("tiep") else url_for(".toi"))
    return render_template("xac_thuc.html")


@bp.route("/toi/mat-khau", methods=["GET", "POST"])
@can_dang_nhap
def doi_mat_khau():
    if request.method == "POST":
        khoa = f"mk:{g.nguoi.id}"
        if qua_nhieu(khoa, 6, 10):
            raise Loi("Nhập sai nhiều lần. Thử lại sau 10 phút.")
        if not dung_mat_khau(g.nguoi.mat_khau, request.form.get("cu", "")[:100]):
            them_lan(khoa)
            db.commit()
            raise Loi("Mật khẩu hiện tại không đúng.")
        g.nguoi.mat_khau = mat_khau_moi(g.nguoi.ten_dang_nhap)
        g.nguoi.phien += 1
        db.commit()
        vao(g.nguoi)
        flash("Đã đổi mật khẩu. Các thiết bị khác đã bị đăng xuất.")
        return redirect(url_for(".toi"))
    return render_template("doi_mat_khau.html")


@bp.get("/thong-bao")
@can_dang_nhap
def thong_bao():
    ds = db.scalars(select(ThongBao).where(ThongBao.nguoi_id == g.nguoi.id).order_by(ThongBao.id.desc()).limit(60)).all()
    return render_template("thong_bao.html", ds=ds)


@bp.post("/thong-bao/<int:id_>")
@can_dang_nhap
def mo_thong_bao(id_):
    t = db.scalar(select(ThongBao).where(ThongBao.id == id_, ThongBao.nguoi_id == g.nguoi.id))
    if t:
        t.da_doc = True
        db.commit()
    return redirect(t.lien_ket if t and t.lien_ket else url_for(".thong_bao"))


@bp.post("/thong-bao/doc-het")
@can_dang_nhap
def doc_het():
    db.execute(update(ThongBao).where(ThongBao.nguoi_id == g.nguoi.id).values(da_doc=True))
    db.commit()
    return redirect(url_for(".thong_bao"))
