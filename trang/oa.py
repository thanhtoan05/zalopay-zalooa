"""Khung chat với Official Account: danh sách trò chuyện, tin giao dịch.

Theo tài liệu Zalo OA: khách mở Mini App bán hàng từ menu trong khung chat; tin về đơn hàng có tiêu đề, nội dung,
bảng thông tin và tối đa 4 nút. Khách chỉ thấy shop mình đã mua hoặc đã xin làm cộng tác viên.
Không có ô nhập tin vì phía shop không có hộp thư; khách dùng menu của khung chat.
"""
from datetime import datetime

from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from sqlalchemy import func, select, update

from mo_hinh import SanPham, Shop, ThanhVien, TinNhan, phien as db

from .chung import can_dang_nhap, cua_khach, khong_dau, la_tuan_thu, shop_dang_mo

bp = Blueprint("oa", __name__)
SO_TIN = 80
MOI_NHAT = (TinNhan.luc.desc(), TinNhan.id.desc())
KHONG_QC = TinNhan.bai_id.is_(None)                     # dữ liệu nạp từ bản cũ còn tin quảng cáo, nay không hiện nữa


def lay_shop(ma):
    return db.scalar(select(Shop).where(Shop.ma == ma)) or abort(404)


def lam_ctv(shop):
    """Tư cách cộng tác viên của người đang xem ở shop: ưu tiên chương trình đang làm."""
    ds = db.scalars(select(ThanhVien).where(ThanhVien.shop_id == shop.id, ThanhVien.nguoi_id == g.nguoi.id).order_by(ThanhVien.id)).all()
    return min(ds, key=lambda t: ["dang", "moi", "xin", "ngung", "tu_choi"].index(t.trang_thai), default=None)


def tin_cuoi(*dieu_kien, theo):
    """Tin mới nhất của từng cuộc trò chuyện: {khóa: tin}."""
    x = select(TinNhan.id, func.row_number().over(partition_by=theo, order_by=MOI_NHAT).label("thu")).where(*dieu_kien).subquery()
    return {getattr(t, theo.key): t for t in db.scalars(select(TinNhan).join(x, x.c.id == TinNhan.id).where(x.c.thu == 1))}


@bp.get("/")
@can_dang_nhap
def ds():
    """Chỉ hiện shop đã có tin nhắn với khách. Shop khác thì khách tự tìm tên, hoặc mở link, mã QR của shop."""
    if la_tuan_thu():
        return redirect(url_for("tuan_thu.ds"))
    if shop := shop_dang_mo():
        return redirect(url_for("shop.tong_quan", ma=shop.ma))
    toi, tim = g.nguoi.id, request.args.get("tim", "").strip()[:60]
    cuoi = tin_cuoi(TinNhan.nguoi_id == toi, KHONG_QC, theo=TinNhan.shop_id)
    chua = dict(db.execute(select(TinNhan.shop_id, func.count()).where(TinNhan.nguoi_id == toi, KHONG_QC, TinNhan.tu_shop.is_(True), TinNhan.da_doc.is_(False))
                           .group_by(TinNhan.shop_id)).all())
    if tim:
        co_hang = select(SanPham.id).where(SanPham.shop_id == Shop.id, SanPham.dang_ban.is_(True), SanPham.bi_go.is_(False)).exists()
        shops = [s for s in db.scalars(select(Shop).where(Shop.id.in_(cuoi) | co_hang).order_by(Shop.id).limit(500)) if khong_dau(tim) in khong_dau(s.ten)][:30]
    else:
        shops = db.scalars(select(Shop).where(Shop.id.in_(cuoi))).all()
    shops = sorted(shops, key=lambda s: (cuoi[s.id].luc, cuoi[s.id].id) if s.id in cuoi else (datetime.min, 0), reverse=True)
    return render_template("tin_nhan.html", shops=shops, cuoi=cuoi, chua=chua, tim=tim)


@bp.get("/oa/<ma>")
@cua_khach
def chat(ma):
    shop = lay_shop(ma)
    dk = (TinNhan.shop_id == shop.id, TinNhan.nguoi_id == g.nguoi.id)
    tin = lay_tin(shop, g.nguoi.id)
    if any(t.tu_shop and not t.da_doc for t in tin):
        db.execute(update(TinNhan).where(*dk, TinNhan.tu_shop.is_(True)).values(da_doc=True))
        db.commit()
    return render_template("chat.html", oa=shop, tin=tin, tv=lam_ctv(shop))


def lay_tin(shop, khach_id):
    return db.scalars(select(TinNhan).where(TinNhan.shop_id == shop.id, TinNhan.nguoi_id == khach_id, KHONG_QC).order_by(*MOI_NHAT).limit(SO_TIN)).all()[::-1]
