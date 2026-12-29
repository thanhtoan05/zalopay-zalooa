"""Khung chat với Official Account: danh sách trò chuyện, tin giao dịch, nút Quan tâm.

Theo tài liệu Zalo OA: khách mở Mini App bán hàng từ menu trong khung chat; tin về đơn hàng có tiêu đề, nội dung,
bảng thông tin và tối đa 4 nút. Khách chỉ thấy shop mình đã mua, đã bấm menu hoặc đang quan tâm.
Không có ô nhập tin vì phía shop không có hộp thư; khách dùng menu của khung chat.
"""
from datetime import datetime
from types import SimpleNamespace

from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from mo_hinh import DonHang, NguoiDung, QuanTam, SanPham, Shop, ThanhVien, TinNhan, phien as db

from .chung import can_dang_nhap, cua_ctv, cua_khach, khong_dau, la_tuan_thu, shop_dang_mo

bp = Blueprint("oa", __name__)
SO_TIN = 80
MOI_NHAT = (TinNhan.luc.desc(), TinNhan.id.desc())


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
    cuoi = tin_cuoi(TinNhan.nguoi_id == toi, theo=TinNhan.shop_id)
    chua = dict(db.execute(select(TinNhan.shop_id, func.count()).where(TinNhan.nguoi_id == toi, TinNhan.tu_shop.is_(True), TinNhan.da_doc.is_(False))
                           .group_by(TinNhan.shop_id)).all())
    if tim:
        co_hang = select(SanPham.id).where(SanPham.shop_id == Shop.id, SanPham.dang_ban.is_(True), SanPham.bi_go.is_(False)).exists()
        shops = [s for s in db.scalars(select(Shop).where(Shop.id.in_(cuoi) | co_hang).order_by(Shop.id).limit(500)) if khong_dau(tim) in khong_dau(s.ten)][:30]
    else:
        shops = db.scalars(select(Shop).where(Shop.id.in_(cuoi))).all()
    shops = sorted(shops, key=lambda s: (cuoi[s.id].luc, cuoi[s.id].id) if s.id in cuoi else (datetime.min, 0), reverse=True)
    return render_template("tin_nhan.html", shops=shops, cuoi=cuoi, chua=chua, tim=tim, lam_ctv=dang_lam_ctv())


@bp.get("/oa/<ma>")
@cua_khach
def chat(ma):
    shop = lay_shop(ma)
    dk = (TinNhan.shop_id == shop.id, TinNhan.nguoi_id == g.nguoi.id)
    tin = lay_tin(shop, g.nguoi.id)
    if any(t.tu_shop and not t.da_doc for t in tin):
        db.execute(update(TinNhan).where(*dk, TinNhan.tu_shop.is_(True)).values(da_doc=True))
        db.commit()
    return render_template("chat.html", oa=shop, tin=tin, xem=luot_xem(tin), tv=lam_ctv(shop), quan_tam=db.scalar(
        select(QuanTam.id).where(QuanTam.shop_id == shop.id, QuanTam.nguoi_id == g.nguoi.id)))


@bp.post("/oa/<ma>/quan-tam")
@cua_khach
def quan_tam(ma):
    shop = lay_shop(ma)
    q = db.scalar(select(QuanTam).where(QuanTam.shop_id == shop.id, QuanTam.nguoi_id == g.nguoi.id))
    if q:
        db.delete(q)
    else:
        db.add(QuanTam(shop_id=shop.id, nguoi_id=g.nguoi.id, luc=shop.bay_gio()))
    try:
        db.commit()
    except IntegrityError:                              # bấm hai lần cùng lúc
        db.rollback()
    return redirect(url_for(".chat", ma=ma))


# ---------- Danh sách và nội dung các cuộc trò chuyện ----------
def cac_cuoc(shop, *dk):
    """Các cuộc trò chuyện của shop, mới nhất trước: (khách, tin cuối). Người chỉ mới quan tâm mà chưa nhắn hay mua thì không có."""
    cuoi = tin_cuoi(TinNhan.shop_id == shop.id, TinNhan.bai_id.is_(None), *dk, theo=TinNhan.nguoi_id)
    khach = {n.id: n for n in db.scalars(select(NguoiDung).where(NguoiDung.id.in_(cuoi)))}
    return [(khach[k], t) for k, t in sorted(cuoi.items(), key=lambda x: (x[1].luc, x[1].id), reverse=True)]


def luot_xem(tin):
    """Số người đã mở khung chat sau khi nhận từng tin truyền thông."""
    ids = {t.bai_id for t in tin if t.bai_id}
    return dict(db.execute(select(TinNhan.bai_id, func.count()).where(TinNhan.bai_id.in_(ids), TinNhan.da_doc.is_(True)).group_by(TinNhan.bai_id)).all()) if ids else {}


def lay_tin(shop, khach_id, *dk):
    return db.scalars(select(TinNhan).where(TinNhan.shop_id == shop.id, TinNhan.nguoi_id == khach_id, *dk).order_by(*MOI_NHAT).limit(SO_TIN)).all()[::-1]


# ---------- Cộng tác viên đang làm xem tin về đơn từ link của mình, không trả lời, không thấy tên khách (US-06) ----------
def dang_lam_ctv():
    return db.scalars(select(ThanhVien).where(ThanhVien.nguoi_id == g.nguoi.id, ThanhVien.trang_thai == "dang").order_by(ThanhVien.id)).all()


def khach_an(n):
    """Thay tên khách bằng một số, cùng một khách luôn là cùng một số."""
    return SimpleNamespace(id=n.id, ten=f"Khách {n.id}", xac_thuc=False)


def tin_don_minh(tv):
    """Chỉ tin về đơn từ link của chính cộng tác viên này (Bảng 3.7 của báo cáo); bỏ tin khách tự gõ và tin về đơn của người khác."""
    return TinNhan.don_id.in_(select(DonHang.id).where(DonHang.thanh_vien_id == tv.id))


def la_khach(shop):
    """Bỏ cuộc trò chuyện riêng của shop với các cộng tác viên."""
    return TinNhan.nguoi_id.not_in(select(ThanhVien.nguoi_id).where(ThanhVien.shop_id == shop.id, ThanhVien.dong_y_luc.isnot(None)))


@bp.get("/ctv/<int:tv_id>/tin-nhan")
@cua_ctv("dang")
def tin_khach(tv):
    return render_template("tin_khach.html", tv=tv, lam_ctv=dang_lam_ctv(), ds=[(khach_an(k), t) for k, t in cac_cuoc(tv.shop, la_khach(tv.shop), tin_don_minh(tv))])


@bp.get("/ctv/<int:tv_id>/tin-nhan/<int:khach_id>")
@cua_ctv("dang")
def mot_khach(tv, khach_id):
    tin = lay_tin(tv.shop, khach_id, la_khach(tv.shop), tin_don_minh(tv))
    if not tin:
        abort(404)
    return render_template("mot_khach.html", tv=tv, tin=tin, khach=khach_an(db.get(NguoiDung, khach_id)))
