"""Nâng cơ sở dữ liệu của bản cũ lên lược đồ hiện tại. Chạy lại nhiều lần không sao, không xóa dữ liệu.

Tự chạy khi mở web. Với SQLite, file cũ được sao lưu thành split_pay.truoc_di_tru_<thời điểm>.db trước khi đổi.
"""
import sqlite3
from datetime import datetime

from sqlalchemy import inspect, select, text, update
from sqlalchemy.schema import CreateTable

from mo_hinh import (ApDung, Base, ChuongTrinh, DongY, KiemDuyet, NguoiDung, SanPham, SanPhamCT, Shop, ThamSo, ThanhVien, phien as db)

MAU = datetime(2026, 9, 1)                              # tài khoản và shop của bộ dữ liệu mẫu có thời điểm tạo này
MA_MAU = {"my-pham-lan-anh": "PRG01", "thoi-trang-mint": "PRG02", "gia-dung-nhat-minh": "PRG03"}
DOI_KHOA = {"thanh_vien": ("shop_id", "nguoi_id"), "tham_so": ("shop_id", "tu_ky")}     # ràng buộc duy nhất của bản cũ


def _thieu(may):
    i = inspect(may)
    bang = set(i.get_table_names())
    cot = {t: [c for c in b.columns if c.name not in {x["name"] for x in i.get_columns(t)}] for t, b in Base.metadata.tables.items() if t in bang}
    khoa = {t: next((u["name"] for u in i.get_unique_constraints(t) if set(u["column_names"]) == set(c)), None) if t in bang and any(
        set(u["column_names"]) == set(c) for u in i.get_unique_constraints(t)) else False for t, c in DOI_KHOA.items()}
    return bang, {t: c for t, c in cot.items() if c}, {t: k for t, k in khoa.items() if k is not False}


def _sao_luu(may):
    f = may.url.database
    if f and f != ":memory:":
        dich = f"{f.removesuffix('.db')}.truoc_di_tru_{datetime.now():%Y%m%d_%H%M%S}.db"
        a, b = sqlite3.connect(f), sqlite3.connect(dich)
        a.backup(b)
        a.close(), b.close()


def di_tru(may):
    bang, cot, khoa = _thieu(may)
    if "shop" in bang and (cot or khoa):
        if may.dialect.name == "sqlite":
            _sao_luu(may)
        Base.metadata.create_all(may)
        _doi_bang(may, cot, khoa)
    Base.metadata.create_all(may)
    for b in Base.metadata.tables.values():
        for x in b.indexes:
            x.create(may, checkfirst=True)
    if db.scalar(select(ApDung.id).where(ApDung.chuong_trinh_id.is_(None)).limit(1)) or db.scalar(select(ThanhVien.id).where(ThanhVien.chuong_trinh_id.is_(None)).limit(1)):
        _gan_chuong_trinh()
    db.remove()


def _doi_bang(may, cot, khoa):
    d, sqlite = may.dialect, may.dialect.name == "sqlite"
    lenh = []
    for t, ds in cot.items():
        for c in ds:
            s = f"ALTER TABLE {t} ADD COLUMN {c.name} {c.type.compile(d)}"
            if c.server_default is not None:
                s += f" DEFAULT {c.server_default.arg}" + ("" if c.nullable else " NOT NULL")
            for f in c.foreign_keys:
                s += f" REFERENCES {f.column.table.name} ({f.column.name})"
            lenh.append(s)
    for t, ten in khoa.items():
        b = Base.metadata.tables[t]
        if sqlite:                                      # SQLite không bỏ được ràng buộc nên dựng lại bảng rồi chép sang
            ds = ", ".join(c.name for c in b.columns)
            lenh += [str(CreateTable(b).compile(may)).replace(f"CREATE TABLE {t} ", f"CREATE TABLE {t}_moi ", 1), f"INSERT INTO {t}_moi ({ds}) SELECT {ds} FROM {t}",
                     f"DROP TABLE {t}", f"ALTER TABLE {t}_moi RENAME TO {t}"]
        else:
            moi = "nguoi_id" if t == "thanh_vien" else "tu_ky"
            lenh += [f'ALTER TABLE {t} DROP CONSTRAINT "{ten}"', f"ALTER TABLE {t} ADD UNIQUE (chuong_trinh_id, {moi})"]
    if not sqlite:
        with may.begin() as k:
            for s in lenh:
                k.execute(text(s))
        return
    k = may.raw_connection()
    try:
        c = k.cursor()
        c.execute("PRAGMA foreign_keys=OFF")            # chỉ tắt được khi chưa mở giao dịch
        c.execute("BEGIN IMMEDIATE")
        try:
            for s in lenh:
                c.execute(s)
            if c.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("Nâng cấp làm hỏng liên kết dữ liệu, đã hủy.")
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise
        finally:
            c.execute("PRAGMA foreign_keys=ON")
    finally:
        k.close()


def _gan_chuong_trinh():
    """Dữ liệu cũ: mỗi shop thành một chương trình đang hoạt động, sản phẩm đang có coi là đã duyệt và ghi rõ nguồn gốc."""
    from nghiep_vu import bu_dieu_chinh, ma_ngau_nhien, thong_tin_sp
    for s in db.scalars(select(Shop).order_by(Shop.id)).all():
        if db.scalar(select(ChuongTrinh.id).where(ChuongTrinh.shop_id == s.id).limit(1)) or not db.scalar(select(ApDung.id).where(ApDung.shop_id == s.id).limit(1)):
            continue
        sp, luc = db.scalars(select(SanPham).where(SanPham.shop_id == s.id)).all(), s.bay_gio()
        ct = ChuongTrinh(shop_id=s.id, ma=MA_MAU.get(s.ma) or ma_ngau_nhien("CT"), ten="Cộng tác viên " + s.ten[:40], trang_thai="dang" if sp else "cho", tao_luc=s.tao_luc)
        db.add(ct)
        db.flush()
        for p in sp:
            p.duyet, p.nhom_hang = "dat", p.nhom_hang or s.nganh_hang
            db.add_all([SanPhamCT(chuong_trinh_id=ct.id, san_pham_id=p.id),
                        KiemDuyet(shop_id=s.id, san_pham_id=p.id, chuong_trinh_id=ct.id, nguoi="hệ thống", viec="dat", ly_do="Chuyển từ bản cũ, chưa qua người duyệt", noi_dung=thong_tin_sp(p), luc=luc)])
        for b in (ApDung, ThamSo, ThanhVien):
            db.execute(update(b).where(b.shop_id == s.id).values(chuong_trinh_id=ct.id))
        chu = db.get(NguoiDung, s.chu_id)
        chu.xac_thuc_luc = chu.xac_thuc_luc or s.tao_luc
        for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == s.id, ThanhVien.dong_y_luc.isnot(None))).all():
            t.nguoi.xac_thuc_luc = t.nguoi.xac_thuc_luc or t.dong_y_luc
            db.add(DongY(thanh_vien_id=t.id, loai="dieu_khoan", phien_ban="bản cũ", luc=t.dong_y_luc))
            if t.nguoi.tao_luc == MAU:                  # bản cũ không hỏi riêng việc chia sẻ dữ liệu; người dùng thật phải tự đồng ý
                db.add(DongY(thanh_vien_id=t.id, loai="du_lieu", phien_ban="dữ liệu mẫu", luc=t.dong_y_luc))
        db.flush()
        bu_dieu_chinh(s)
    db.commit()
