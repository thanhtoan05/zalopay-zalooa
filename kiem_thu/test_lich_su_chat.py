"""Lịch sử chat phải khớp từng đơn, từng khoản hoàn trong dữ liệu mô phỏng."""
import collections
import json
from datetime import datetime
from pathlib import Path

from chung import Khach, Kiem, app_tam

import lich_su_chat
import nap_du_lieu
from mo_hinh import BaiViet, DonHang, HoanTien, NguoiDung, QuanTam, Shop, TinNhan, phien as db
from nghiep_vu import vnd
from sqlalchemy import delete, func, select

k = Kiem("lịch sử chat")
app = app_tam()
nap_du_lieu.nap(noi=lambda *_: 0)
GOC = Path(nap_du_lieu.__file__).parent
D = json.loads((GOC / "du_lieu_mau.json").read_text(encoding="utf8"))
NAY = nap_du_lieu.NGAY_DEMO

# có file Excel gốc của nhóm bên cạnh thì đối chiếu thẳng với Excel
f = GOC.parent / "du_lieu_mo_phong.xlsx"
if f.exists():
    import pandas as pd
    x = pd.read_excel(f, sheet_name="don_hang").drop_duplicates("order_id").set_index("order_id")
    h = pd.read_excel(f, sheet_name="hoan_tien").set_index("refund_id")
    for ma, p, c, P, _, pt, _, luc in D["orders"]:
        o = x.loc[ma]
        k(o.program_id == p and o.order_value == P and o.payment_method == pt and pd.Timestamp(o.paid_at) == pd.Timestamp(luc), "khác Excel " + ma)
    for ma, don_, tien, luc in D["refunds"]:
        o = h.loc[ma]
        k(o.order_id == don_ and pd.Timestamp(o.refunded_at) == pd.Timestamp(luc), "khoản hoàn khác Excel " + ma)
    bo = x[~x.index.isin([o[0] for o in D["orders"]])]
    print("  Excel:", len(x), "mã đơn, không dùng", len(bo), {a: int(b) for a, b in bo.txn_status.value_counts().items()})


def chup():
    return [(t.shop_id, t.nguoi_id, t.tu_shop, t.don_id, t.tieu_de, t.noi_dung, t.luc) for t in db.scalars(select(TinNhan).order_by(TinNhan.luc, TinNhan.id))]


tat_ca = db.scalars(select(TinNhan).order_by(TinNhan.luc, TinNhan.id)).all()
qt = {(q.shop_id, q.nguoi_id): q.luc for q in db.scalars(select(QuanTam))}
bai = [t for t in tat_ca if t.bai_id]
k(len(qt) == 35 + 12 and len({t.bai_id for t in bai}) == 9, f"quan tâm {len(qt)}")
for t in bai:
    k(qt[t.shop_id, t.nguoi_id] <= t.luc <= NAY and t.bai.shop_id == t.shop_id and t.bai.san_pham.shop_id == t.shop_id, "tin truyền thông gửi sai người")
    k(t.da_doc or not any(x.luc > t.luc and x.nguoi_id == t.nguoi_id and x.shop_id == t.shop_id for x in tat_ca), "chưa đọc bài mà đã nhắn sau đó")
tin = [t for t in tat_ca if not t.bai_id]
don = {d.ma: d for d in db.scalars(select(DonHang))}
theo, hoan = collections.defaultdict(list), collections.defaultdict(list)
for t in tin:
    if t.don_id:
        theo[t.don.ma].append(t)
        k(t.nguoi_id == t.don.nguoi_mua_id and t.shop_id == t.don.shop_id, "tin gửi sai người " + t.don.ma)
for _, ma, tien, luc in D["refunds"]:
    if datetime.fromisoformat(luc) <= NAY:
        hoan[ma].append((datetime.fromisoformat(luc), tien))
for ma, _, c, P, _, _, _, luc in D["orders"]:
    k((don[ma].thanh_vien.ma if don[ma].thanh_vien_id else None) == c, "sai cộng tác viên " + ma)
    x = collections.defaultdict(list)
    for t in theo[ma]:
        x[t.tieu_de].append(t)
    k([t.luc for t in x["Thanh toán thành công"]] == [datetime.fromisoformat(luc)] and don[ma].gia_tri == P, "tin thanh toán " + ma)
    k([(t.luc, t.noi_dung) for t in x["Đã hoàn tiền"]] == [(a, f"Shop đã hoàn {vnd(b)} về {don[ma].phuong_thuc}.") for a, b in sorted(hoan[ma])], "tin hoàn " + ma)
    g = x["Đơn hàng đã giao"]
    k(len(g) <= 1 and (bool(g) == don[ma].da_giao or hoan[ma]), "tin giao " + ma)
k(all(a.luc <= b.luc for a, b in zip(tin, tin[1:])) and tin[-1].luc <= NAY, "thứ tự thời gian")
hoi = collections.Counter((t.shop_id, t.nguoi_id, t.noi_dung) for t in tin if not t.don_id and not t.tu_shop and "?" in t.noi_dung)
k(max(hoi.values()) == 1, f"lặp câu hỏi {hoi.most_common(1)}")
truoc = {}
for t in tin:
    khoa = t.shop_id, t.nguoi_id
    k(khoa in truoc or not t.tu_shop, "khách phải nhắn trước")
    if t.tu_shop and not t.don_id:
        k(not truoc[khoa].tu_shop, f"shop nói khi khách chưa hỏi: {t.noi_dung} {t.luc}")
    truoc[khoa] = t
print(f"  {len(tin)} tin, {len(truoc)} cuộc trò chuyện, {sum(not d.da_giao for d in don.values())} đơn chờ giao")

# nâng cấp cơ sở dữ liệu cũ: kết quả như nạp mới, giữ tin và tài khoản có sẵn
goc = chup()
for d in don.values():
    d.nguoi_mua_id, d.da_giao = None, True
for b in (TinNhan, QuanTam, BaiViet):
    db.execute(delete(b))
db.flush()
la = db.scalar(select(NguoiDung.id).where(NguoiDung.ten_dang_nhap == "khach01"))
s = db.scalar(select(Shop.id).where(Shop.ma == "my-pham-lan-anh"))
db.add(TinNhan(shop_id=s, nguoi_id=la, tu_shop=False, noi_dung="Tin có sẵn", luc=NAY))
db.commit()
k(lich_su_chat.tao() == (183, len(tin)) and lich_su_chat.tao_bai() == len(bai), "nâng cấp")
db.commit()
moi = chup()
bo_id = lambda ds: sorted((*x[:6], x[6]) if x[3] else (*x[:3], 0, *x[4:]) for x in ds if x[5] != "Tin có sẵn")
k(bo_id(moi) == bo_id(goc) and moi[-1][5] == "Tin có sẵn", "nâng cấp cho kết quả giống nạp mới, tin cũ ở cuối")
k(lich_su_chat.tao() == (0, 0) and lich_su_chat.tao_bai() == 0 and chup() == moi, "chạy lại không trùng")
x = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == "khach05"))
x.tao_luc = datetime(2026, 12, 1)
k(x.id not in [n.id for _, n in lich_su_chat.cac_khach()], "không dùng tài khoản người khác đã đăng ký")
db.rollback()
db.remove()

# tua ngày: khoản hoàn mới cũng vào khung chat
G, c = "/shop/my-pham-lan-anh", Khach(app)
c.dang_nhap("lananh", "lananh")
dem = lambda b, *dk: db.scalar(select(func.count(b.id)).where(*dk))
dau = dem(HoanTien)
db.remove()
for _ in range(3):
    c.post(G + "/tua-ngay", G, ngay="7")
sau = dem(HoanTien)
k(sau > dau and dem(TinNhan, TinNhan.tieu_de == "Đã hoàn tiền") == sau, f"hoàn khi tua ngày có tin {dau} {sau}")
db.remove()
for i in range(1, 21):
    c = Khach(app)
    c.dang_nhap(f"khach{i:02d}", f"khach{i:02d}")
    k(c.url == "/" and 'href="/oa/' in c.chu, f"khach{i:02d} có cuộc trò chuyện")
for i in range(1, 13):
    c = Khach(app)
    c.dang_nhap(f"ctv{i:02d}", f"ctv{i:02d}")
    k(c.chu.count('href="/oa/') == 1 and 'class="moi"' in c.chu, f"ctv{i:02d} có tin OA")
k.xong()
