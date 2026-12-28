"""Nâng cấp cơ sở dữ liệu của bản cũ: dựng lại lược đồ cũ, chép dữ liệu mẫu vào, nâng cấp hai lần rồi so số dòng và số tiền."""
import os
import tempfile
from pathlib import Path

from chung import Kiem

import nap_du_lieu
from di_tru import _thieu, di_tru
from mo_hinh import Base, ChiTra, ChuongTrinh, DieuChinh, DongY, KiemDuyet, NguoiDung, SanPham, Shop, ThamSo, ThanhVien, ket_noi, phien as db
from nghiep_vu import quyet_toan, tinh_shop
from sqlalchemy import Column, ForeignKey, MetaData, Table, UniqueConstraint, func, inspect, select, text

k = Kiem("di trú")
BANG_MOI = {"chuong_trinh", "san_pham_ct", "dong_y", "dieu_chinh", "kiem_duyet", "danh_muc_cam"}
COT_MOI = {"nguoi_dung": "vai xac_thuc_luc", "shop": "tu_chi tu_chi_ngay mdr mdr_hoan thu_hoi", "san_pham": "nhom_hang giay_to co_gia_von duyet bi_go ly_do", "thanh_vien": "chuong_trinh_id ngung_boi",
           "ap_dung": "chuong_trinh_id", "tham_so": "chuong_trinh_id ngay_chi thue thue_suat thue_nguong", "don_hang": "co_gia_von mdr_hoan thu_hoi", "chi_tra": "thue tu_dong"}
KHOA_CU = {"thanh_vien": ("shop_id", "nguoi_id"), "tham_so": ("shop_id", "tu_ky")}

# dữ liệu mẫu bằng mã hiện tại, đọc ra bộ nhớ
ket_noi("sqlite:///" + str(Path(tempfile.mkdtemp()) / "nguon.db"))
nap_du_lieu.nap(noi=lambda *_: 0)
cu = MetaData()
for t in Base.metadata.sorted_tables:
    if t.name not in BANG_MOI:
        bo = COT_MOI.get(t.name, "").split()
        cot = [Column(c.name, c.type, *[ForeignKey(f.target_fullname) for f in c.foreign_keys], primary_key=c.primary_key, nullable=c.nullable, unique=c.unique) for c in t.columns if c.name not in bo]
        khoa = [KHOA_CU[t.name]] if t.name in KHOA_CU else [tuple(c.name for c in u.columns) for u in t.constraints if isinstance(u, UniqueConstraint) and len(u.columns) > 1]
        Table(t.name, cu, *cot, *[UniqueConstraint(*x) for x in khoa])
du_lieu = {t.name: [dict(r._mapping) for r in db.execute(select(t))] for t in cu.sorted_tables}


def so_lieu():
    """Số dòng từng bảng cũ và mọi con số hoa hồng, chi trả."""
    dem = {t.name: db.scalar(select(func.count()).select_from(t)) for t in cu.sorted_tables}
    tien = {}
    for s in db.scalars(select(Shop).order_by(Shop.id)).all():
        kq = tinh_shop(s)
        for (t, ky), h in kq["hoa_hong"].items():
            tien[kq["tv"][t].ma, ky] = tuple(h[c] for c in ("S", "C", "bac", "cho", "kha_dung", "can_tru"))
        for t in kq["tv"].values():
            q = quyet_toan(kq, t)
            tien[t.ma] = (q["con"], q["toi"]["tra"], q["toi"]["du"])
    return dem, tien


truoc = so_lieu()
SO_DC = db.scalar(select(func.count(DieuChinh.id)))
db.remove()

url = os.environ.get("KIEM_THU_DB") or "sqlite:///" + str(Path(tempfile.mkdtemp()) / "cu.db")
may = ket_noi(url)
if "KIEM_THU_DB" in os.environ:
    assert "127.0.0.1" in url, "Chỉ kiểm thử trên PostgreSQL ở máy này"
    Base.metadata.drop_all(may)
cu.create_all(may)
with may.begin() as c:
    for t in cu.sorted_tables:
        if du_lieu[t.name]:
            c.execute(t.insert(), du_lieu[t.name])
        if may.dialect.name != "sqlite" and t.name != "lan_thu":
            c.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.name}', 'id'), (SELECT COALESCE(MAX(id), 1) FROM {t.name}))"))
k(len(_thieu(may)[1]) == len(COT_MOI) and set(_thieu(may)[2]) == set(KHOA_CU), f"dựng được lược đồ cũ {_thieu(may)}")

for lan in (1, 2, 3):
    di_tru(may)
    k(_thieu(may)[1:] == ({}, {}), f"lần {lan}: còn thiếu {_thieu(may)[1:]}")
    sau = so_lieu()
    k(sau[0] == truoc[0], f"lần {lan}: số dòng {[(t, truoc[0][t], sau[0][t]) for t in sau[0] if truoc[0][t] != sau[0][t]]}")
    k(sau[1] == truoc[1], f"lần {lan}: số tiền")
    k([c.ma for c in db.scalars(select(ChuongTrinh).order_by(ChuongTrinh.id))] == ["PRG01", "PRG02", "PRG03"], f"lần {lan}: chương trình")
    k((db.scalar(select(func.count(KiemDuyet.id))), db.scalar(select(func.count(DongY.id))), db.scalar(select(func.count(DieuChinh.id)))) == (9, 24, SO_DC), f"lần {lan}: kiểm duyệt, đồng ý, điều chỉnh {db.scalar(select(func.count(DieuChinh.id)))}")
    db.remove()
k(all(p.duyet == "dat" and p.nhom_hang for p in db.scalars(select(SanPham))) and all("bản cũ" in x.ly_do for x in db.scalars(select(KiemDuyet))), "sản phẩm cũ ghi rõ nguồn")
k(all(t.chuong_trinh_id and t.nguoi.xac_thuc_luc for t in db.scalars(select(ThanhVien))) and not db.scalar(select(NguoiDung.id).where(NguoiDung.vai != "")), "thành viên thuộc chương trình, không ai thành tuân thủ")
k(all((t.ngay_chi, t.thue) == (5, "none") for t in db.scalars(select(ThamSo))) and not any(s.tu_chi for s in db.scalars(select(Shop))), "mặc định: chi ngày 05, tắt thuế, tắt tự chi")
db.remove()
u = {t: [set(x["column_names"]) for x in inspect(may).get_unique_constraints(t)] for t in KHOA_CU}
k({"chuong_trinh_id", "nguoi_id"} in u["thanh_vien"] and {"chuong_trinh_id", "tu_ky"} in u["tham_so"] and not any(set(c) in u[t] for t, c in KHOA_CU.items()), f"ràng buộc duy nhất {u}")
db.add(ChiTra(thanh_vien_id=db.scalar(select(ThanhVien.id).limit(1)), ky="2030-01", so_tien=1, luc=nap_du_lieu.NGAY_DEMO))
db.commit()                                             # thêm được bản ghi mới sau khi nâng cấp
db.remove()
if may.dialect.name == "sqlite":
    ban = list(Path(may.url.database).parent.glob("*.truoc_di_tru_*.db"))
    k(len(ban) == 1 and ban[0].stat().st_size > 100_000, f"một bản sao lưu {ban}")
    with may.connect() as c:
        k(not c.exec_driver_sql("PRAGMA foreign_key_check").fetchall() and c.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok", "liên kết nguyên vẹn")
k.xong(f"({may.dialect.name})")
