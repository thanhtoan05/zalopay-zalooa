"""Các phần bổ sung để khớp báo cáo tổng hợp đến mục 3.2: khóa kỳ đã chi, mức cố định mỗi đơn, ngưỡng cấn trừ 8%, CTV chỉ thấy đơn của mình,
rút đồng ý chia sẻ dữ liệu, thuế điền sẵn."""
import re
from datetime import datetime as T
from random import Random

from chung import CHINH_SACH, Khach, Kiem, app_tam, link

import nap_du_lieu
from mo_hinh import BieuHoaHong, ChiTra, ChuongTrinh, DongY, DonHang, NguoiDung, SanPham, Shop, ThamSo, ThanhVien, TinNhan, phien as db
from nghiep_vu import chi_tieu, chi_tra, hoan_tien, ky_cua, quyet_toan, tinh_shop, vnd
from sqlalchemy import func, select
from tai_chinh import CoDinh, apply_refund, settle_payout, tiered_commission

k = Kiem("bổ sung")
app = app_tam()
nap_du_lieu.nap(noi=lambda *_: 0, demo=True)
lay = lambda b, *dk: db.scalar(select(b).where(*dk).order_by(b.id.desc()).limit(1).execution_options(populate_existing=True))


def vao(t):
    c = Khach(app)
    c.dang_nhap(t, t)
    return c


chu_trang = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c.chu))

# ===== Ngưỡng cấn trừ 8% =====
for ma, vuot in (("my-pham-lan-anh", True), ("gia-dung-nhat-minh", False), ("thoi-trang-mint", False)):
    s = lay(Shop, Shop.ma == ma)
    kq = tinh_shop(s, T(2026, 12, 31, 23))
    k(chi_tieu(kq, lay(ChuongTrinh, ChuongTrinh.shop_id == s.id).id)["vuot"] == vuot, "ngưỡng 8% " + ma)
k("vượt ngưỡng 8%" in vao("lananh").get("/shop/my-pham-lan-anh").chu and "vượt ngưỡng 8%" not in vao("mint").get("/shop/thoi-trang-mint").chu, "cảnh báo trên Tổng quan")
db.remove()

# ===== Khóa kỳ đã chi: ví dụ ở mục 2.5.4 của báo cáo =====
s = lay(Shop, Shop.ma == "my-pham-lan-anh")
S, G = s.id, "/shop/" + s.ma
ct = lay(ChuongTrinh, ChuongTrinh.shop_id == S)
u = lay(NguoiDung, NguoiDung.ten_dang_nhap == "khach20")
tv = ThanhVien(shop_id=S, chuong_trinh_id=ct.id, nguoi_id=u.id, ma="CTVKHOA", trang_thai="dang", dong_y_luc=T(2026, 8, 1))
db.add(tv)
db.flush()
TV = tv.id


def don(ma, p, t):
    x = DonHang(ma=ma, shop_id=S, thanh_vien_id=TV, gia_tri=p, gia_von=p // 2, mdr=0.0, thanh_toan="xong", tao_luc=t, tra_luc=t, ky=ky_cua(t), phuong_thuc="QR")
    db.add(x)
    db.flush()
    return x


def toi_ngay(*n):
    s.ngay_demo = T(*n)
    db.flush()
    return quyet_toan(tinh_shop(s), tv)


don("KK1", 29_000_000, T(2026, 9, 1, 10))
b = don("KK2", 6_000_000, T(2026, 9, 30, 10))
don("KK3", 4_000_000, T(2026, 10, 10, 10))
k(toi_ngay(2026, 10, 5, 9)["con"] == 2_154_286, "số chi ngày 05/10 như báo cáo")
chi_tra(s, tv)
s.ngay_demo = T(2026, 10, 6, 9)
hoan_tien(s, b, 6_000_000)
db.flush()
q = toi_ngay(2026, 10, 20, 9)
k((q["toi"]["A"], q["toi"]["truoc"], q["toi"]["tra"]) == (200_000, -134_286, 65_714), f"dự kiến đã trừ khoản chi thừa {q['toi']}")
k(q["bang"][1]["tra"] == 2_154_286 and q["bang"][1]["du"] == -134_286, "kỳ đã chi giữ nguyên số đã chi")
db.commit()
c = vao("khach20")
c.get(f"/ctv/{TV}")
k("65.714đ" in c.chu and "−134.286đ" in c.chu and "Trừ khoản kỳ trước chuyển sang" in c.chu, "màn hình cộng tác viên")
k("đã trừ 134.286đ của kỳ trước" in c.get(f"/ctv/{TV}/chi-tra").chu and "134.286đ trừ vào kỳ sau" in c.chu, "trang chi trả của cộng tác viên")
L = vao("lananh")
dong = next(x for x in re.findall(r"<tr>.*?</tr>", L.get(G + "/chi-tra").chu, re.S) if "CTVKHOA" in x and "05/11/2026" in x)
k("65.714đ" in dong and "−134.286đ" in dong, "trang chi trả của shop")
s, tv = db.get(Shop, S), db.get(ThanhVien, TV)
q = toi_ngay(2026, 11, 5, 9)
k(q["con"] == 65_714 == q["bang"][1]["tra"], "đến hạn đúng bằng số dự kiến")
chi_tra(s, tv)
q = toi_ngay(2026, 12, 31, 9)
k(q["con"] == 0 and q["toi"]["tra"] == 0 and q["toi"]["truoc"] == 0, "hết nợ")
k(db.scalar(select(func.sum(ChiTra.so_tien)).where(ChiTra.thanh_vien_id == TV)) == sum(h["C"] for (t, _), h in tinh_shop(s)["hoa_hong"].items() if t == TV), "tổng chi bằng tổng hoa hồng")
db.commit()

# ngẫu nhiên: số dự kiến luôn bằng số chi thật ở lần chi đó nếu không có gì phát sinh thêm; tổng chi không vượt hoa hồng cộng nợ
R = Random(20261229)
for lan in range(40):
    db.execute(DonHang.__table__.update().where(DonHang.thanh_vien_id == TV).values(thanh_vien_id=None))
    db.execute(ChiTra.__table__.delete().where(ChiTra.thanh_vien_id == TV))
    db.expunge_all()
    s, tv = db.get(Shop, S), db.get(ThanhVien, TV)
    ds = [don(f"R{lan}-{i}", R.randint(1, 200) * 100_000, T(2026, R.choice((9, 10, 11)), R.randint(1, 30), 10)) for i in range(8)]
    for th in (10, 11, 12):
        for x in ds:
            if x.tra_luc.month < th and x.da_hoan == 0 and R.random() < .3:
                s.ngay_demo = max(T(2026, th - 1, 28, 8), x.tra_luc)
                hoan_tien(s, x, R.randint(1, x.gia_tri // 100_000) * 100_000)
        q = toi_ngay(2026, th, 4, 9)                    # q["con"] khác 0 khi shop quên chi kỳ trước
        cho = q["con"] + q["toi"]["tra"] + (q["toi"]["du"] if q["con"] else 0)
        nay = toi_ngay(2026, th, 5, 9)
        k(max(0, cho) == nay["con"], f"lần {lan} tháng {th}: dự kiến {cho}, thực chi {nay['con']}")
        k(all(x["tra"] >= 0 and x["du"] <= 0 for x in nay["bang"]), "không chi số âm")
        if nay["con"] and R.random() < .8:              # đôi khi shop quên chi, kỳ sau phải gộp
            chi_tra(s, tv)
db.rollback()
db.remove()

# ===== Số tiền cố định mỗi đơn =====
h = T(2026, 9, 8)
D3 = [{"id": i, "P": p, "mdr": .01, "h_k": h} for i, p in enumerate((500_000, 200_000, 10_000))]
r = apply_refund(D3, [], CoDinh(20_000), 1)
k(r["c_k"] == [20_000, 20_000, 9_900] and r["C"] == 49_900, f"mỗi đơn 20.000đ, đơn nhỏ không vượt cơ sở {r['c_k']}")
r = apply_refund(D3, [{"id": 0, "so_tien": 250_000, "luc": T(2026, 9, 7)}, {"id": 1, "so_tien": 200_000, "luc": h}], CoDinh(20_000), 1)
k(r["c_k"] == [10_000, 0, 9_900] and r["C"] == 19_900, "hoàn một phần giảm theo tỷ lệ, hoàn đủ thì bằng 0")
k([(x["can_tru"], x["delta_C"]) for x in r["dieu_chinh"]] == [(False, -10_000), (True, -20_000)] and sum(r["ghi_nhan"]) + sum(x["delta_C"] for x in r["dieu_chinh"] if x["can_tru"]) == r["C"], "trước và sau h_k")
H = vao("haan")
GH, SH = "/shop/nha-sach-ha-an", lay(Shop, Shop.ma == "nha-sach-ha-an").id
for sai, cau in (("", "nhập số tiền"), ("0", "từ 1đ"), ("abc", "nhập số tiền"), ("200.000.000", "từ 1đ")):
    H.post(GH + "/hoa-hong/moi", GH + "/hoa-hong/moi", ten="Cố định", sp="1", cach="don", tien_don=sai, **CHINH_SACH)
    k(cau in H.chu and not lay(ChuongTrinh, ChuongTrinh.ten == "Cố định"), f"nhập sai {sai!r}")
xem = H.get(GH + "/tinh-hoa-hong?cach=don&tien_don=25.000").chu
k("25.000đ" in xem and "250.000đ" in xem and "Số đơn" in xem, "xem trước mức cố định")
p = next(x for x in lay(ChuongTrinh, ChuongTrinh.ma == "SACHHAAN").dat() if x.gia > 30_000)
P, GIA = p.id, p.gia
db.remove()
H.post(GH + "/hoa-hong/moi", GH + "/hoa-hong/moi", ten="Cố định", sp=str(P), cach="don", tien_don="25.000", **CHINH_SACH)
ct = lay(ChuongTrinh, ChuongTrinh.ten == "Cố định")
k(ct and ct.trang_thai == "dang" and "25.000đ mỗi đơn" in H.chu, "tạo chương trình mức cố định " + H.bao())
CT, MA = ct.id, ct.ma
db.remove()
n = vao("khach19")
n.post("/toi/xac-thuc", "/toi/xac-thuc", dong_y="1")
k("Hoa hồng mỗi đơn" in n.get("/ct/" + MA).chu and "25.000đ" in n.chu and "Dữ liệu của bạn" in n.chu and "pháp luật kế toán" in n.chu, "trang tham gia")
if not lay(NguoiDung, NguoiDung.ten_dang_nhap == "khach19").xac_thuc_luc:
    lay(NguoiDung, NguoiDung.ten_dang_nhap == "khach19").xac_thuc_luc = T(2026, 9, 1)
    db.commit()
n.post("/ct/" + MA, "/ct/" + MA, dieu_khoan="1", du_lieu="1")
t = lay(ThanhVien, ThanhVien.chuong_trinh_id == CT)
TC, MC = t.id, t.ma
db.remove()
m = vao("khach18")


def mua(c, sl):
    c.post(f"/sp/{P}/mua", f"/sp/{P}", so_luong=str(sl))
    ma = c.url.split("/")[-1]
    c.post("/thanh-toan/" + ma, "/thanh-toan/" + ma, nguon="Ví ZaloPay")
    return ma


m.get(link(app, MC))
A, B = mua(m, 1), mua(m, 2)
kq = tinh_shop(db.get(Shop, SH))
hh = next(h for (x, _), h in kq["hoa_hong"].items() if x == TC)
k(hh["C"] == 50_000 and hh["so_don"] == 2, f"hai đơn, mỗi đơn 25.000đ: {hh['C']}")
db.remove()
k("50.000đ" in n.get(f"/ctv/{TC}").chu and "đang ở bậc" not in n.chu and "Hoa hồng mỗi đơn" in n.chu, "màn hình cộng tác viên mức cố định")
H.post(f"{GH}/don/{B}/hoan", f"{GH}/don/{B}", so_tien=str(GIA))
k(next(h for (x, _), h in tinh_shop(db.get(Shop, SH))["hoa_hong"].items() if x == TC)["C"] == 37_500, "hoàn nửa đơn còn 37.500đ " + H.bao())
db.remove()
for u_ in ("/hoa-hong?ct=%d" % CT, "/ctv", f"/ctv/{TC}", "?ct=%d" % CT, "/chi-tra", f"/don/{B}"):
    k(H.get(GH + u_).ma == 200 and "None" not in chu_trang(H), "mở được " + u_)
H.post(GH + "/hoa-hong", GH + "/hoa-hong", ct=str(CT), viec="luu_muc", cach="ty_le", moc="0", ty_le="6")
k("áp dụng từ kỳ" in H.bao() and lay(BieuHoaHong, BieuHoaHong.shop_id == SH).co_dinh == 0, "đổi về phần trăm " + H.bao())
H.post(GH + "/hoa-hong", GH + "/hoa-hong", ct=str(CT), viec="tao", cach="don", tien_don="30.000")
k(lay(BieuHoaHong, BieuHoaHong.shop_id == SH).ten == "30.000đ mỗi đơn", "tên tự đặt")
db.remove()

# ===== Cộng tác viên chỉ thấy tin về đơn của mình (Bảng 3.7) =====
for ma in ("CTV01", "CTV03", "CTV05", "CTV09"):
    t = lay(ThanhVien, ThanhVien.ma == ma)
    minh = set(db.scalars(select(DonHang.ma).where(DonHang.thanh_vien_id == t.id)))
    tu_go = {x for x in db.scalars(select(TinNhan.noi_dung).where(TinNhan.shop_id == t.shop_id, TinNhan.don_id.is_(None), TinNhan.tu_shop.is_(False))) if len(x) > 15}
    id_ = t.id
    db.remove()
    c = vao(ma.lower())
    thay, chu_ = set(), ""
    for x in set(re.findall(rf"/ctv/{id_}/tin-nhan/\d+", c.get(f"/ctv/{id_}/tin-nhan").chu)):
        chu_ += c.get(x).chu
    thay = set(re.findall(r"OD\d{4}", chu_))
    k(thay and thay <= minh, f"{ma} thấy đơn của người khác {thay - minh}")
    k(not any(x in chu_ for x in tu_go), f"{ma} thấy tin khách tự gõ")

# ===== Rút đồng ý chia sẻ dữ liệu =====
t = lay(ThanhVien, ThanhVien.ma == "HAAN01")
T1, SO = t.id, sum(h["C"] for (x, _), h in tinh_shop(t.shop)["hoa_hong"].items() if x == t.id)
ten = t.nguoi.ten_dang_nhap
L1 = link(app, "HAAN01")
c = vao(ten)
k("Rút lại đồng ý chia sẻ dữ liệu" in c.get(f"/ctv/{T1}/chinh-sach").chu, "có nút rút lại")
c.post(f"/ctv/{T1}/chinh-sach", f"/ctv/{T1}/chinh-sach", viec="rut")
t = lay(ThanhVien, ThanhVien.id == T1)
k(t.trang_thai == "ngung" and t.ngung_boi == "ctv" and "Đã rút lại" in c.chu and 'value="rut"' not in c.chu and "data-dong-y" not in c.chu, "rút lại thì rời chương trình " + c.bao())
k([x.loai for x in db.scalars(select(DongY).where(DongY.thanh_vien_id == T1).order_by(DongY.id))][-1] == "rut_du_lieu", "lưu thời điểm rút, giữ bản ghi đồng ý cũ")
k(sum(h["C"] for (x, _), h in tinh_shop(t.shop)["hoa_hong"].items() if x == T1) == SO, "hoa hồng đã có giữ nguyên")
db.remove()
c.post(f"/ctv/{T1}/chinh-sach", f"/ctv/{T1}/chinh-sach", viec="rut")
k("đã rút lại rồi" in c.bao(), "rút lần hai")
m.get(L1)
ma = mua(m, 1)
k(lay(DonHang, DonHang.ma == ma).thanh_vien_id is None, "đơn mới không tính hoa hồng")
MACT = lay(ThanhVien, ThanhVien.id == T1).chuong_trinh.ma
db.remove()
c.post("/ct/" + MACT, "/ct/" + MACT, dieu_khoan="1")
k(lay(ThanhVien, ThanhVien.id == T1).trang_thai == "ngung", "thiếu đồng ý dữ liệu thì chưa vào lại được")
db.remove()
c.post("/ct/" + MACT, "/ct/" + MACT, dieu_khoan="1", du_lieu="1")
k(lay(ThanhVien, ThanhVien.id == T1).trang_thai == "dang" and 'value="rut"' in c.get(f"/ctv/{T1}/chinh-sach").chu and "Đã rút lại" not in c.chu, "đồng ý lại thì làm tiếp")
db.remove()

# ===== Lịch sử chính sách cho cộng tác viên, thuế điền sẵn =====
H.get(GH + "/hoa-hong?ct=%d" % CT)
k('name="thue_suat" inputmode="decimal" maxlength="5" value="10"' in H.chu and 'value="5.000.000"' in H.chu and "Thuế đang tắt" in H.chu, "thuế điền sẵn nhưng tắt")
H.post(GH + "/hoa-hong", GH + "/hoa-hong", ct=str(CT), viec="tham_so", **{**CHINH_SACH, "so_ngay_giu": "9", "thue_suat": "10", "thue_nguong": "5.000.000"})
x = lay(ThamSo, ThamSo.chuong_trinh_id == CT)
k((x.so_ngay_giu, x.thue, x.thue_suat) == (9, "none", 0.0), "để tắt thì không lưu mức thuế")
db.remove()
k("Đã áp dụng trước đây" not in n.get(f"/ctv/{TC}/chinh-sach").chu, "chưa có thay đổi nào có hiệu lực")
s = db.get(Shop, SH)
s.ngay_demo = T(2027, 1, 2, 9)
db.commit()
db.remove()
n.get(f"/ctv/{TC}/chinh-sach")
sau = n.chu.split("Đã áp dụng trước đây")
k(len(sau) == 2 and "25.000đ" in sau[1] and "9 ngày" in sau[0] and "Biên tối thiểu" not in n.chu, "thấy mức cũ và mức mới")
db.remove()
k.xong()
