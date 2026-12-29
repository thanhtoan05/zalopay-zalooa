"""Split-Pay: web bán hàng mô phỏng có chia hoa hồng cộng tác viên. Bài tập nhóm FIN122A."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy import func, select
from werkzeug.middleware.proxy_fix import ProxyFix

import nghiep_vu
from bieu_tuong import BIEU_TUONG
from di_tru import di_tru
from kiem_duyet import nap_danh_muc
from mo_hinh import NguoiDung, Shop, ThongBao, TinNhan, dang_ghi, ket_noi, phien as db
from trang import ctv, mua_hang, oa, shop, tai_khoan, tuan_thu
from trang.chung import la_tuan_thu, shop_cua_toi, shop_dang_mo


def khoa_bi_mat():
    k = os.environ.get("SECRET_KEY")
    if k:
        return k
    if os.environ.get("RENDER") or os.environ.get("DATABASE_URL"):
        raise RuntimeError("Chưa đặt biến môi trường SECRET_KEY.")
    f = Path(__file__).with_name(".khoa_bi_mat")        # chỉ dùng khi chạy trên máy cá nhân
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text()


def tao_app(url=None):
    app = Flask(__name__)
    app.secret_key = khoa_bi_mat()
    app.config.update(MA_MOI=os.environ.get("MA_MOI", "").strip(), MAX_CONTENT_LENGTH=8 * 1024 * 1024,
                      SESSION_COOKIE_NAME="split_pay", SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")), PERMANENT_SESSION_LIFETIME=timedelta(days=14))
    if os.environ.get("RENDER"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    di_tru(ket_noi(url))
    nap_danh_muc()
    db.commit()
    db.remove()
    for m in (tai_khoan, oa, mua_hang, ctv, shop, tuan_thu):
        app.register_blueprint(m.bp)

    @app.before_request
    def truoc():
        g.nguoi = g.shop = None
        if request.endpoint in ("static", "song"):
            return
        dang_ghi.set(request.method == "POST" or request.endpoint == "oa.chat")   # mở khung chat thì ghi đã đọc
        den_han = [s.id for s in nghiep_vu.tu_chi_den_han()]
        if den_han:                                     # ngày mới của shop bật tự chi: chi trước khi hiện trang
            ghi_truoc = dang_ghi.get()
            db.remove()
            dang_ghi.set(True)
            for i in den_han:
                try:
                    nghiep_vu.chay_tu_chi(db.get(Shop, i))
                    db.commit()
                except Exception:                       # lỗi tự chi không được chặn người đang mở trang; lần sau thử lại
                    app.logger.exception("Tự chi shop %s bị lỗi", i)
                    db.rollback()
            db.remove()
            dang_ghi.set(ghi_truoc)
        if session.get("uid"):
            n = db.get(NguoiDung, session["uid"])
            if n and n.phien == session.get("phien"):
                g.nguoi = n
            else:
                session.pop("uid")
        if request.method == "POST" and not secrets.compare_digest(
                request.form.get("csrf", "").encode(), session.get("csrf", secrets.token_hex(8)).encode()):
            abort(400, "Trang đã mở quá lâu. Tải lại trang rồi thử lại.")

    @app.teardown_request
    def sau(_e):
        db.remove()

    @app.after_request
    def tieu_de(r):
        r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
                          "X-Robots-Tag": "noindex, nofollow",
                          "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                                                     "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        if request.is_secure:
            r.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.endpoint not in ("static", "mua_hang.anh"):
            r.headers["Cache-Control"] = "no-store"
        return r

    @app.errorhandler(nghiep_vu.Loi)
    def loi_nghiep_vu(e):
        """Lỗi nghiệp vụ: hủy mọi thay đổi, quay về trang trước và hiện lý do."""
        db.rollback()
        flash(str(e), "loi")
        truoc = request.referrer or ""
        return redirect(truoc if truoc.startswith(request.host_url) else url_for("oa.ds"))

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def loi_trang(e):
        db.rollback()
        chu = {404: "Không tìm thấy trang này.", 405: "Thao tác không hợp lệ.", 413: "File quá lớn, tối đa 8 MB.", 500: "Có lỗi ở máy chủ. Thử lại sau ít phút."}
        return render_template("loi.html", chu=chu.get(e.code, e.description)), e.code

    @app.context_processor
    def dung_chung():
        # trang tài khoản, thông báo của chủ shop vẫn nằm trong khung quản lý shop
        chu_shop = bool(g.get("nguoi") and shop_cua_toi())
        if chu_shop and not g.shop:
            g.shop = shop_dang_mo()

        def csrf():
            if "csrf" not in session:
                session["csrf"] = secrets.token_hex(16)
            return session["csrf"]

        def chua_doc():
            return db.scalar(select(func.count(ThongBao.id)).where(ThongBao.nguoi_id == g.nguoi.id, ThongBao.da_doc.is_(False))) if g.nguoi else 0

        def tin_moi():
            return db.scalar(select(func.count(TinNhan.id)).where(TinNhan.nguoi_id == g.nguoi.id, TinNhan.bai_id.is_(None), TinNhan.tu_shop.is_(True), TinNhan.da_doc.is_(False)))
        return {"csrf": csrf, "khung_tk": "tuan_thu/khung.html" if la_tuan_thu() else "shop/khung.html" if chu_shop else "dt.html", "la_tuan_thu": la_tuan_thu, "shop_cua_toi": shop_cua_toi, "tin_moi": tin_moi, "chua_doc": chua_doc, "nguoi": g.get("nguoi"), "shop": g.get("shop"), "mo_ta_bieu": nghiep_vu.mo_ta_bieu}

    def luc_ngan(t, nay):
        """Giờ trong danh sách trò chuyện: hôm nay hiện giờ, trong tuần hiện thứ, xa hơn hiện ngày."""
        cach = (nay.date() - t.date()).days
        return t.strftime("%H:%M") if cach <= 0 else ("CN" if t.weekday() == 6 else f"T{t.weekday() + 2}") if cach < 7 else t.strftime("%d/%m")

    app.jinja_env.filters.update(luc_ngan=luc_ngan, vnd=nghiep_vu.vnd, pct=lambda x: "Không xác định" if x is None else nghiep_vu.pct(x),
                                 ngay=lambda t: t.strftime("%d/%m/%Y"), gio=lambda t: t.strftime("%H:%M %d/%m/%Y"), ky=nghiep_vu.ky_chu,
                                 so=lambda x: f"{int(x):,}".replace(",", "."))
    app.jinja_env.globals.update(BIEU_TUONG=BIEU_TUONG, thue_goi_y=nghiep_vu.THUE_GOI_Y, nguong_can_tru=nghiep_vu.NGUONG_CAN_TRU)
    app.jinja_env.trim_blocks = app.jinja_env.lstrip_blocks = True

    @app.get("/song")
    def song():
        return "ok"

    @app.get("/robots.txt")
    def robots():
        return "User-agent: *\nDisallow: /\n", 200, {"Content-Type": "text/plain"}
    return app


if __name__ == "__main__":
    tao_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), threaded=True)
