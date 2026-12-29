"""Kiểm từng tiêu chí chấp nhận của US-01 đến US-07 trên shop demo Nhà Sách Hạ An. Mã đứng đầu mỗi dòng là mã trong docs/REQUIREMENT_TRACEABILITY.md:
US-01.2.4 là bảng của US-01, dòng ID 2, tiêu chí thứ 4."""
import collections
import io
import re
from datetime import timedelta

from chung import CHINH_SACH, Khach, Kiem, app_tam, link

import nap_du_lieu
from mo_hinh import (ApDung, ChiTra, ChuongTrinh, DieuChinh, DongY, DonHang, HoanTien, KiemDuyet, NguoiDung, NhatKy, SanPham, Shop, ThamSo, ThanhVien, ThongBao, phien as db)
from nghiep_vu import ChinhSach, chay_tu_chi, loi_nhuan, quyet_toan, tinh_shop
from PIL import Image
from sqlalchemy import func, select, update

k_, dat = Kiem("đặc tả"), collections.OrderedDict()
app = app_tam()
nap_du_lieu.nap(noi=lambda *_: 0, demo=True)
G = "/shop/nha-sach-ha-an"
S = db.scalar(select(Shop.id).where(Shop.ma == "nha-sach-ha-an"))


def k(ma, dung, mo_ta=""):
    dat[ma] = dat.get(ma, True) and bool(dung)
    k_(dung, f"{ma} {mo_ta}")


def vao(t, mk=None):
    c = Khach(app)
    c.dang_nhap(t, mk or t)
    return c


def lay(b, *dk):
    return db.scalar(select(b).where(*dk).order_by(b.id.desc()).limit(1).execution_options(populate_existing=True))


sp = lambda ten: lay(SanPham, SanPham.shop_id == S, SanPham.ten == ten)
tv = lambda ma: lay(ThanhVien, ThanhVien.ma == ma)
ct = lambda ma: lay(ChuongTrinh, ChuongTrinh.ma == ma)
don = lambda ma: lay(DonHang, DonHang.ma == ma)
tin_bao = lambda ten, tieu_de: db.scalar(select(func.count(ThongBao.id)).join(NguoiDung, NguoiDung.id == ThongBao.nguoi_id).where(NguoiDung.ten_dang_nhap == ten, ThongBao.tieu_de == tieu_de))
han, tt, d1, d2, kh = (vao(t) for t in ("haan", "tuanthu", "demo01", "demo02", "khach20"))
CT1, ID = ct("SACHHAAN").id, {t.ma: t.id for t in db.scalars(select(ThanhVien))}
SP = {p.ten: p.id for p in db.scalars(select(SanPham).where(SanPham.shop_id == S))}
db.remove()


def mua(c, ten, sl=1, **d):
    c.post(f"/sp/{SP[ten]}/mua", f"/sp/{SP[ten]}", so_luong=str(sl))
    ma = c.url.split("/")[-1]
    c.trang_tra = c.chu
    c.post("/thanh-toan/" + ma, "/thanh-toan/" + ma, **{"nguon": "Ví ZaloPay", **d})
    return ma


# ===== US-01 =====
la = Khach(app).dang_ky("chu_moi", "Chủ Mới")
la.post("/mo-shop", "/mo-shop", ten="Shop Thử", nganh_hang="Khác")
b = io.BytesIO()
Image.new("RGB", (300, 300), "teal").save(b, "JPEG")
la.post("/shop/shop-thu/san-pham/moi", "/shop/shop-thu/san-pham/moi", ten="Hộp bút", gia="100.000", gia_von="60.000", ton_kho="9", dang_ban="1", mo_ta="Hộp vải", nhom_hang="Khác", anh=(io.BytesIO(b.getvalue()), "a.jpg"))
HB = lay(SanPham).id
db.remove()
M = "/shop/shop-thu/hoa-hong/moi"
goi = {"ten": "CTV thử", "sp": str(HB), "moc": ["0", "10.000.000", "30.000.000"], "ty_le": ["5", "8", "10"], **CHINH_SACH}
tao = lambda **d: la.post(M, M, **{**goi, **d})
k("US-01.1", "xác thực danh tính" in tao().bao() and not lay(ChuongTrinh, ChuongTrinh.ten == "CTV thử"), "chưa định danh thì không tạo được")
la.post("/toi/xac-thuc", "/toi/xac-thuc", cu_tru="viet_nam")
la.get(M)
k("US-01.2.3", re.findall(r'<option value="(\d+)"', la.chu.split('name="ngay_chi"')[1].split("</select>")[0]) == ["5", "10", "15"] and "chọn kỳ chi trả" in tao(ngay_chi="7").bao(), "kỳ chi trả chọn từ danh mục")
k("US-01.2.5", 'value="1"' in la.chu.split('name="delta"')[1].split("</select>")[0] and "Cơ sở tính" in tao(delta="2").bao(), "δ = 0 hoặc 1")
k("US-01.2.7", all(x in la.get(M).chu for x in ("500.000đ", "2.600.000đ", "50.000.000đ")), "xem trước tại các mức mẫu")
for ma, sua, chu, o in (("US-01.3.1", {"moc": ["0", "9.000", "9.000"]}, "Bậc 3", "moc"), ("US-01.3.1", {"moc": ["5", "10", "20"]}, "Bậc 1", "moc"), ("US-01.2.4", {"moc": ["0", "20.000", "10.000"]}, "Bậc 3", "moc"),
                        ("US-01.3.2", {"ty_le": ["5", "100", "10"]}, "Bậc 2", "ty_le"), ("US-01.3.2", {"ty_le": ["5", "8", "-1"]}, "Bậc 3", "ty_le"), ("US-01.3.3", {"so_ngay_giu": "-1"}, "Thời gian giữ", "so_ngay_giu"),
                        ("US-01.3.3", {"so_ngay_giu": "2,5"}, "Thời gian giữ", "so_ngay_giu"), ("US-01.2.2", {"so_ngay_giu": "abc"}, "Thời gian giữ", "so_ngay_giu"), ("US-01.2.6", {"theta": "100"}, "Ngưỡng cảnh báo", "theta"),
                        ("US-01.3.4", {"ten": " "}, "Tên chương trình", "ten"), ("US-01.3.4", {"so_ngay_giu": ""}, "Thời gian giữ", "so_ngay_giu"), ("US-01.3.4", {"sp": "0"}, "ít nhất một sản phẩm", None)):
    tao(**sua)
    k(ma, chu in la.bao() and (not o or re.search(rf'name="{o}"[^>]*aria-invalid="true"', la.chu)) and not lay(ChuongTrinh, ChuongTrinh.ten == "CTV thử"), f"{sua}: {la.bao()}")
k("US-01.2.2", "Đã tạo chương trình" in tao(so_ngay_giu="0").bao(), "T_hold = 0 hợp lệ " + la.bao())
c = lay(ChuongTrinh, ChuongTrinh.ten == "CTV thử")
MA_THU, CT_THU = c.ma, c.id
k("US-01.2.8", c.trang_thai == "cho" and c.shop.ma == "shop-thu" and re.fullmatch(r"CT\w{6}", c.ma), "mã riêng, Chờ duyệt")
k("US-01.1", c.shop_id == lay(Shop, Shop.ma == "shop-thu").id, "gắn với một shop")
db.remove()
k("US-01.2.1", "trùng" in tao().bao() and "trùng" in tao(ten="ctv THỬ").bao(), "tên trùng")
k("US-04.1", "không còn nhận" in vao("khach19").get("/ct/" + MA_THU).chu, "chờ duyệt thì chưa nhận CTV")
tt.post(f"/tuan-thu/san-pham/{HB}", f"/tuan-thu/san-pham/{HB}", viec="dat")
k("US-01.2.8", ct(MA_THU).trang_thai == "dang" and tin_bao("chu_moi", "Chương trình đã hoạt động") == 1, "có sản phẩm đạt thì hoạt động")
db.remove()
han.get(f"{G}/hoa-hong?ct={CT1}")
k("US-01.3.5", "Nội dung về tiền ảo" in han.chu and "Từ chối" in han.chu and "Sổ tay" not in d1.get(f"/ctv/{ID['HAAN01']}/link").chu, "sản phẩm không đạt bị loại, có lý do")
k("US-01.4.1", not [c.name for t in ThanhVien.metadata.tables.values() for c in t.columns if re.search("tuyen|cha_|cap_tren|gioi_thieu", c.name)], "không có quan hệ cấp trên cấp dưới")
truoc = tinh_shop(db.get(Shop, S))["hoa_hong"]
truoc = {x: h["C"] for x, h in truoc.items()}
db.remove()
han.post(G + "/hoa-hong", G + "/hoa-hong", viec="luu_muc", ct=str(CT1), moc="0", ty_le="2")
cs = ChinhSach(db.get(ChuongTrinh, CT1))
k("US-01.4.2", cs.bieu(None, "2026-11").bang()[0][1] == .05 and cs.bieu(None, "2026-12").bang() == [(0, .02)] and {x: h["C"] for x, h in tinh_shop(db.get(Shop, S))["hoa_hong"].items()} == truoc, "chỉ từ kỳ sau")
n = lay(NhatKy, NhatKy.shop_id == S, NhatKy.viec.like("Đổi hoa hồng%"))
k("US-01.4.3", n.nguoi == "haan" and "5%" in n.cu and "2%" in n.moi and n.luc and "Lịch sử thay đổi" in han.get(G + f"/hoa-hong?ct={CT1}").chu, "nhật ký chính sách")
db.remove()

# ===== US-04 =====
TG = "/ct/SACHHAAN"
moi = Khach(app).dang_ky("ctv_moi", "Người Mới")
moi.post("/ctv/ma", "/ctv", ma="sachhaan")
k("US-04.2.1", moi.url == TG and all(x in moi.chu for x in ("Phần trên 30.000.000đ", "8%", "7 ngày", "ngày 05 tháng sau")), "chính sách trước khi đồng ý")
k("US-04.3.1", "Xác thực</a>" in moi.chu and "Tham gia</button>" not in moi.chu and "xác thực danh tính" in moi.post(TG, TG, dieu_khoan="1", du_lieu="1").bao() and not lay(ThanhVien, ThanhVien.shop_id == S, ThanhVien.ma.like("CTV%")), "chưa xác thực")
k("US-04.3.4", "nước ngoài" in moi.post("/toi/xac-thuc", "/toi/xac-thuc", cu_tru="nuoc_ngoai").bao() and not lay(NguoiDung, NguoiDung.ten_dang_nhap == "ctv_moi").xac_thuc_luc, "ở nước ngoài")
moi.post("/toi/xac-thuc", "/toi/xac-thuc?tiep=" + TG, cu_tru="viet_nam", tiep=TG)
k("US-04.2.3", moi.url == TG and lay(NguoiDung, NguoiDung.ten_dang_nhap == "ctv_moi").xac_thuc_luc is not None and not [c.name for c in NguoiDung.__table__.columns if re.search("cccd|giay|cmnd|anh", c.name)], "lưu kết quả và thời điểm, không có cột giấy tờ")
o = re.findall(r"<input type=\"checkbox\"[^>]*>", moi.chu)
k("US-04.2.2", len(o) == 2 and "checked" not in "".join(o) and "cả hai ô" in moi.post(TG, TG, dieu_khoan="1").bao() and "cả hai ô" in moi.post(TG, TG, du_lieu="1").bao(), "hai ô riêng")
k("US-04.4.4", "phải gỡ link đã chia sẻ" in moi.get(TG).chu and "cơ quan nhà nước" in moi.chu)
k("US-04.4.5", "phải hoàn trả" in moi.chu and "cấn trừ" in moi.chu)
k("US-04.4.2", "Không có hoa hồng từ người khác" in moi.chu)
moi.post(TG, TG, dieu_khoan="1", du_lieu="1")
t = lay(ThanhVien, ThanhVien.nguoi_id == lay(NguoiDung, NguoiDung.ten_dang_nhap == "ctv_moi").id)
MM, TM = t.ma, t.id
k("US-04.4.3", {x.loai for x in db.scalars(select(DongY).where(DongY.thanh_vien_id == TM))} == {"dieu_khoan", "du_lieu"} and all(x.luc for x in db.scalars(select(DongY).where(DongY.thanh_vien_id == TM))), "lưu đồng ý")
db.remove()
U = link(app, MM)
k("US-04.2.5", "/SACHHAAN/" + MM in U and "k=" in U and U.replace("&", "&amp;") in moi.chu, "link đúng dạng")
k("US-04.2.6", "data-chep" in moi.chu and moi.c.get(f"/ctv/{TM}/qr.png").mimetype == "image/png" and "attachment" in moi.c.get(f"/ctv/{TM}/qr.png").headers["Content-Disposition"], "sao chép, tải QR")
moi.get(TG)
k("US-04.3.2", moi.url == f"/ctv/{TM}/link" and MM in moi.chu and db.scalar(select(func.count(ThanhVien.id)).where(ThanhVien.nguoi_id == t.nguoi_id)) == 1, "vào lại nhận mã cũ")
k("US-04.2.4", db.scalar(select(func.count(func.distinct(ThanhVien.ma)))) == db.scalar(select(func.count(ThanhVien.id))), "mã không trùng")
k("US-04.3.3", "không còn nhận" in moi.get("/ct/TRANGTRI").chu and "không còn nhận" in moi.post("/ct/TRANGTRI", "/ct/TRANGTRI", dieu_khoan="1", du_lieu="1").bao(), "chương trình đã ngừng")
db.remove()
for sai in (U.replace(MM, "HAAN01"), U.replace("SACHHAAN", "PRG01"), U[:-1] + ("0" if U[-1] != "0" else "1"), U.split("?")[0]):
    kh.get(U)                                           # link đúng mở trước, link sai mở sau phải xóa ghi nhận cũ
    kh.get(sai)
    with kh.c.session_transaction() as s_:
        k("US-04.2.5", kh.url.startswith("/oa/") and not kh.bao() and (str(S) not in s_.get("gt", {}) or "PRG01" in sai), "sửa tham số link " + sai)
        k("US-06.3.2", TM not in s_.get("gt", {}).values() or "PRG01" in sai, "không ghi nhận cho ai " + sai)
    if "PRG01" not in sai:
        m0 = mua(kh, "Từ điển Anh Việt")
        k("US-06.3.2", don(m0).thanh_toan == "xong" and don(m0).thanh_vien_id is None, "link sai mã vẫn mua được, đơn không qua CTV")
        db.remove()
k("US-06.3.1", "không đúng" in kh.get(U.replace("SACHHAAN", "KHONGCO")).bao() and not kh.url.startswith(("/oa/", "/sp/")), "không có chương trình này")
k("US-06.3.1", "đã bị gỡ" in kh.get(U.split("?")[0] + "?sp=999999&k=x").bao(), "sản phẩm không có trong chương trình")
k("US-04.2.5", "Từ điển" in kh.get(link(app, MM, sp("Từ điển Anh Việt"))).chu and kh.url == f"/sp/{SP['Từ điển Anh Việt']}", "link sản phẩm")
kh.get(U)
kh.get("/s/nha-sach-ha-an")
k("US-04.2.5", "Từ điển" in kh.chu and not re.search("Vở ô ly|Đèn kẹp|Khung ảnh|tiền ảo|Bộ thẻ", kh.chu), "chỉ mở sản phẩm đã duyệt của chương trình")

# ===== US-06 =====
m = mua(kh, "Từ điển Anh Việt", 2)
d = don(m)
k("US-06.2.1", d.thanh_vien_id == TM and MM not in kh.trang_tra, "tự gắn mã CTV")
k("US-04.4.1", d.thanh_vien_id == TM)
k("US-06.1", MM not in kh.trang_tra and set(re.findall(r'name="(\w+)"', kh.trang_tra)) <= {"csrf", "nguon", "ket_qua", "viewport", "robots", "theme"}, "người mua không nhập mã CTV")
k("US-06.2.2", kh.trang_tra.count("<form") == 2 and 'name="nguon"' in kh.trang_tra, "một bước chọn nguồn tiền và xác nhận")
k("US-06.2.3", d.gia_tri == 1_000_000 and "1.000.000đ" in kh.trang_tra, "số tiền bằng giá trị đơn")
k("US-06.2.4", "Thanh toán thành công" in kh.chu and m in kh.chu and tinh_shop(db.get(Shop, S))["hoa_hong"][TM, "2026-11"]["S"] == 1_000_000, "biên nhận và tính hoa hồng")
k("US-06.4.3", all((d.ma, d.thanh_vien_id, d.gia_tri, d.phuong_thuc, d.tra_luc)), "dữ liệu đối soát")
db.remove()
k("US-06.3.3", "đã được thanh toán" in kh.post("/thanh-toan/" + m, "/don", nguon="QR").bao(), "chặn trả trùng")
m2 = mua(kh, "Từ điển Anh Việt", 1, ket_qua="loi")
S2 = lambda: tinh_shop(db.get(Shop, S))["hoa_hong"][TM, "2026-11"]["S"]
k("US-06.2.5", "không thành công" in kh.bao() and don(m2).thanh_toan == "loi" and S2() == 1_000_000, "thất bại không có doanh số")
db.remove()
kh.post(f"/don/{m2}/huy", f"/don/{m2}")
k("US-05.3.2", "Đã hủy" in kh.chu and don(m2).thanh_toan == "huy" and S2() == 1_000_000 and "đã hủy" in kh.post("/thanh-toan/" + m2, "/don", nguon="QR").bao().lower(), "đơn hủy " + kh.bao())
k("US-06.4.2", S2() == 1_000_000)
db.remove()
k("US-06.3.1", "hết hiệu lực" in kh.get(link(app, "HAAN04B")).bao(), "chương trình ngừng")
k("US-06.3.2", "Từ điển" in kh.get(link(app, "HAAN05")).get("/s/nha-sach-ha-an").chu, "link của người đã rời vẫn mở")
m3 = mua(kh, "Từ điển Anh Việt")
k("US-06.3.2", don(m3).thanh_toan == "xong" and don(m3).thanh_vien_id is None and "HAAN05" in don(m3).ghi_chu_nguon, "đơn không qua CTV")
db.remove()
ten = [n.ten for n in db.scalars(select(NguoiDung).where(NguoiDung.ten_dang_nhap.like("khach%")))]
for u in ("", "/link", "/chi-tra", "/chinh-sach"):
    moi.get(f"/ctv/{TM}{u}")
    k("US-06.4.1", moi.ma == 200 and not any(t in moi.chu for t in ten) and "khach20" not in moi.chu, "lộ người mua ở " + u)
db.remove()

# ===== US-05 =====
T1 = ID["HAAN01"]
d1.get(f"/ctv/{T1}")
k("US-05.1", vao("demo02").get(f"/ctv/{T1}").ma == 404, "chỉ xem số của mình")
k("US-05.1", vao("demo04").get("/ctv").chu.count("Nhà Sách Hạ An") >= 2, "hai chương trình tách riêng")
k("US-05.2.1", "HA0" in d1.chu and "10.000.000đ" in d1.chu and "Khả dụng" in d1.chu and "Chờ xác nhận" in d1.chu, "danh sách đơn")
kq = tinh_shop(db.get(Shop, S))
h, q = kq["hoa_hong"][T1, "2026-11"], quyet_toan(kq, kq["tv"][T1])
v = lambda x: f"{x:,}".replace(",", ".").replace("-", "−") + "đ"
k("US-05.2.2", v(h["S"]) in d1.chu and "đang ở bậc 2" in d1.chu and f"Còn {v(30_000_000 - h['S'])}" in d1.chu, f"doanh số, bậc {h['S']}")
k("US-05.2.3", v(h["C"]) in d1.chu and h["C"] == 732_000, f"tổng kỳ {h['C']}")
k("US-05.2.4", v(h["cho"]) in d1.chu and v(h["kha_dung"]) in d1.chu and "05/12/2026" in d1.chu and h["cho"] > 0, "ba trạng thái, ngày khả dụng")
k("US-05.2.5", v(q["toi"]["nhan"] + q["nhan"]) in d1.chu and q["toi"]["nhan"] == max(0, q["toi"]["A"]) and q["toi"]["A"] == h["kha_dung"] - 580_000 or q["toi"]["A"] == h["kha_dung"] - 580_000 + h["cho"], f"số thực nhận {q['toi']}")
for (t, ky), x in kq["hoa_hong"].items():
    k("US-05.3.1", x["cho"] + x["kha_dung"] + x["can_tru"] == x["C"], f"{t} {ky}")
k("US-05.4.1", "Chưa có dữ liệu" not in d1.chu and not re.search(r"phân bổ|c_k", d1.chu) and all(v(x["c_k"]) not in d1.chu for x in kq["don"] if x["tv"] == T1 and x["ky"] == "2026-11" and x["c_k"] not in (h["C"], h["cho"], h["kha_dung"])), "không hiện hoa hồng từng đơn")
k("US-05.4.2", S2() == 1_000_000, "cập nhật ngay sau giao dịch")
han.get(f"{G}/ctv/{T1}")
k("US-05.4.3", v(h["C"]) in han.chu and v(h["S"]) in han.chu, "chủ shop thấy cùng số")
d5 = vao("demo05").get(f"/ctv/{ID['HAAN05']}")
k("US-05.3.3", "0đ" in d5.chu and "chưa có dữ liệu" in d5.chu, "kỳ không có đơn")
db.remove()

# ===== US-03 =====
D2 = lay(DonHang, DonHang.thanh_vien_id == ID["HAAN02"], DonHang.gia_tri == 6_000_000).ma
DTT = lay(DonHang, DonHang.shop_id == S, DonHang.thanh_vien_id.is_(None), DonHang.thanh_toan == "xong", DonHang.ghi_chu_nguon == "", DonHang.nguoi_mua_id.isnot(None)).ma
hoan = lambda ma, tien: han.post(f"{G}/don/{ma}/hoan", f"{G}/don/{ma}", so_tien=tien)
for tien in ("-5", "0", "6.000.001", "abc"):
    hoan(D2, tien)
    k("US-03.3.1", "Số tiền hoàn" in han.bao() or "tối đa 6.000.000đ" in han.bao(), f"hoàn {tien}")
k("US-03.3.1", don(D2).da_hoan == 0)
dc = lambda: db.scalar(select(func.count(DieuChinh.id)))
n0 = dc()
db.remove()
hoan(DTT, "1.000")
k("US-03.1", dc() == n0 and don(DTT).da_hoan == 1_000, "đơn không qua CTV không phát sinh điều chỉnh")
db.remove()
xem = han.get(f"{G}/don/{D2}?hoan=6.000.000").chu
k("US-03.2.2", "2.600.000đ" in xem and "2.020.000đ" in xem, "xem trước ảnh hưởng")
b0 = (tin_bao("haan", "Điều chỉnh hoa hồng HAAN02"), tin_bao("demo02", "Hoa hồng được điều chỉnh"))
db.remove()
hoan(D2, "2.000.000"), hoan(D2, "4.000.000")
c = db.scalars(select(DieuChinh).where(DieuChinh.don_id == don(D2).id).order_by(DieuChinh.id)).all()
k("US-03.2.2", [x.can_tru for x in c] == [True, True] and sum(x.hh_sau - x.hh_truoc for x in c) == -580_000, "cấn trừ bằng ΔC")
k("US-03.2.4", [x.hh_sau - x.hh_truoc for x in c] == [-200_000, -380_000], "trừ bậc cao nhất trước")
k("US-03.4.2", len(c) == 2 and db.scalar(select(func.count(HoanTien.id)).where(HoanTien.don_id == c[0].don_id)) == 2, "mỗi lần một bản ghi")
k("US-03.4.3", (tin_bao("haan", "Điều chỉnh hoa hồng HAAN02"), tin_bao("demo02", "Hoa hồng được điều chỉnh")) == (b0[0] + 2, b0[1] + 2), "báo hai bên")
k("US-03.3.3", "không còn tiền" in hoan(D2, "1").bao() or don(D2).da_hoan == 6_000_000, "tổng hoàn không vượt")
db.remove()
d2.get(f"/ctv/{ID['HAAN02']}")
k("US-03.2.5", all(x in d2.chu for x in (D2, "−200.000đ", "−380.000đ", "4.000.000đ", "Cấn trừ")) and D2 in han.get(f"{G}/ctv/{ID['HAAN02']}").chu, "lịch sử điều chỉnh")
kq = tinh_shop(db.get(Shop, S))
x = kq["hoa_hong"][ID["HAAN03"], "2026-11"]
k("US-03.2.1", x["can_tru"] == 0 and x["C"] == 2_000_000 and not lay(DieuChinh, DieuChinh.thanh_vien_id == ID["HAAN03"]).can_tru, "hoàn trước h_k")
q = quyet_toan(kq, kq["tv"][ID["HAAN05"]])["toi"]
k("US-03.2.3", q["tra"] == 0 and q["du"] == -500_000 and all(y["tra"] >= 0 for t in kq["tv"].values() for y in quyet_toan(kq, t)["bang"]), "không chi số âm")
k("US-03.3.4", quyet_toan(tinh_shop(db.get(Shop, S), kq["d"] + timedelta(days=40)), kq["tv"][ID["HAAN05"]])["toi"]["du"] == -500_000, "chuyển tiếp nhiều kỳ")
from nghiep_vu import Loi, kiem_tra_hoan
try:
    kiem_tra_hoan(don(D2), 1, don(D2).tra_luc - timedelta(seconds=1))
    k("US-03.3.2", False)
except Loi as e:
    k("US-03.3.2", "sớm hơn" in str(e), str(e))
for lop in (DieuChinh, KiemDuyet, NhatKy, DongY, HoanTien):
    for viec in ("sua", "xoa"):
        x = lay(lop)
        try:
            db.delete(x) if viec == "xoa" else setattr(x, "luc", x.luc + timedelta(days=1))
            db.flush()
            ok = False
        except RuntimeError:
            ok = True
        db.rollback()
        k("US-07.5.1" if lop is KiemDuyet else "US-03.4.2", ok, f"{viec} được bản ghi {lop.__name__}")
k("US-03.4.1", not [r.rule for r in app.url_map.iter_rules() if re.search("dieu-chinh|sua-hoa-hong", r.rule)], "không có đường khác để sửa hoa hồng")
db.remove()

# ===== US-02 =====
han.get(f"{G}?ct={CT1}&ky=2026-11")
kq = tinh_shop(db.get(Shop, S))
r = loi_nhuan(kq, .1, "2026-11", ct=CT1)
for ma, cot in (("US-02.2.1", ("P", "Fee", "NR")), ("US-02.2.2", ("hoa_hong",)), ("US-02.2.3", ("gia_von", "CM"))):
    k(ma, all(v(r[c]) in han.chu for c in cot), f"{[v(r[c]) for c in cot]}")
k("US-02.2.4", re.search(r"<b>HAAN03</b>: biên lợi nhuận [\d,]+%, dưới ngưỡng 10%", han.chu) and re.search(r"<b>HAAN04</b>: lợi nhuận đóng góp âm", han.chu), "cờ ở mức CTV")
k("US-02.4.3", "HAAN03" in han.chu and "dưới ngưỡng" in han.chu)
k("US-02.2.5", "hangbd" in han.chu and han.chu.count('class="hangbd"') == len({t for t, ky in kq["hoa_hong"] if ky == "2026-11" and kq["tv"][t].chuong_trinh_id == CT1}), "biểu đồ")
k("US-02.3.2", "Không xác định" in han.chu, "NR ≤ 0")
k("US-02.3.3", all(sum(x["c_k"] for x in kq["don"] if (x["tv"], x["ky"]) == key) == h["C"] for key, h in kq["hoa_hong"].items()), "tổng phân bổ")
k("US-02.4.2", not any(t in han.chu.split("Lợi nhuận kênh")[1].split("Đơn mới nhất")[0] for t in ten), "báo cáo không có tên người mua")
k("US-02.1", han.get(f"{G}?ct={ct('TRANGTRI').id}&ky=2026-10").chu.count("Chưa đủ dữ liệu") >= 1 and "1.000.000đ" in han.chu, "thiếu giá vốn")
k("US-02.1", vao("lananh").get(G).ma == 404, "chủ shop khác")
han.get(f"{G}?ct={ct('TRANGTRI').id}&ky=2026-11")
k("US-02.3.4", "Chưa có dữ liệu" in han.chu and '<td class="r">0đ</td>' in han.chu, "kỳ không có đơn")
k("US-02.3.1", all(x["ky"] == x["paid"].strftime("%Y-%m") for x in kq["don"]) and len(kq["don"]) == db.scalar(select(func.count(DonHang.id)).where(DonHang.shop_id == S, DonHang.thanh_toan == "xong")), "chỉ đơn thành công")
db.remove()
# cảnh báo mức chương trình
db.execute(update(ThamSo).where(ThamSo.chuong_trinh_id == CT1).values(theta=.9))
db.commit()
db.remove()
k("US-02.2.4", "<b>Cả chương trình</b>: biên lợi nhuận" in han.get(f"{G}?ct={CT1}&ky=2026-11").chu, "cờ ở mức chương trình")
db.execute(update(ThamSo).where(ThamSo.chuong_trinh_id == CT1).values(theta=.1))
db.commit()
db.remove()

# ===== US-07 =====
duyet = lambda ten, **d: tt.post(f"/tuan-thu/san-pham/{SP[ten]}", f"/tuan-thu/san-pham/{SP[ten]}", **d)
k("US-07.1", han.post(f"/tuan-thu/san-pham/{SP['Vở ô ly 10 quyển']}", viec="dat").ma == 404 and sp("Vở ô ly 10 quyển").duyet == "cho", "chủ shop không tự duyệt được")
db.remove()
k("US-07.2.1", all(x in tt.get("/tuan-thu/danh-muc").chu for x in ("Hàng cấm đầu tư kinh doanh", "đa cấp không có giấy chứng nhận", "Cơ quan nhà nước yêu cầu", "công khai thông báo vi phạm")), "bốn nhóm")
k("US-07.2.2", "rủi ro cao" in tt.chu and "tiền ảo" in tt.chu and "tiền ảo" in tt.get(f"/tuan-thu/san-pham/{SP['Sổ tay đầu tư tiền ảo']}").chu, "ngành hàng rủi ro cao")
k("US-07.2.3", "lý do" in duyet("Đèn kẹp đọc sách", viec="tu_choi", can_cu="rui_ro").bao().lower(), "từ chối phải có lý do " + tt.bao())
duyet("Đèn kẹp đọc sách", viec="tu_choi", can_cu="rui_ro", ly_do="Pin chưa có chứng nhận.")
x = lay(KiemDuyet, KiemDuyet.san_pham_id == SP["Đèn kẹp đọc sách"])
k("US-07.2.3", (x.viec, x.nguoi, x.ly_do) == ("tu_choi", "tuanthu", "Pin chưa có chứng nhận.") and x.luc and x.can_cu and tin_bao("haan", "Sản phẩm bị từ chối") == 1, "lưu người, lúc, lý do")
db.remove()
k("US-07.2.4", ct("HOCTAP").trang_thai == "cho" and duyet("Vở ô ly 10 quyển", viec="dat").ma == 200 and ct("HOCTAP").trang_thai == "dang", "đạt mới mở")
k("US-07.2.4", [p.ten for p in ct("HOCTAP").dat()] == ["Vở ô ly 10 quyển"], "chỉ sản phẩm đạt gắn vào link")
k("US-07.4.1", sp("Bút máy luyện chữ").duyet == "bo_sung" and "Thiếu ảnh" in han.get(f"{G}/san-pham/{SP['Bút máy luyện chữ']}").chu, "thiếu thông tin")
db.remove()
# gỡ sản phẩm đang bán, có đơn cũ
B, LB = "Bàn học gấp gọn", link(app, "HAAN01", sp("Bàn học gấp gọn"))
kq0 = tinh_shop(db.get(Shop, S))["hoa_hong"]
kq0 = {x: (h["S"], h["C"]) for x, h in kq0.items()}
db.remove()
kh.get(link(app, "HAAN01"))
kh.post(f"/sp/{SP[B]}/mua", f"/sp/{SP[B]}", so_luong="1")
cho = kh.url.split("/")[-1]                             # đơn tạo trước khi gỡ, chưa trả tiền
duyet(B, viec="go", can_cu="phan_anh", ly_do="Chân bàn bị gãy theo phản ánh.")
k("US-07.3.1", all("đã bị gỡ" in kh.get(link(app, m_, sp(B))).bao() for m_ in ("HAAN01", "HAAN02", "HAAN03")) and kh.get(f"/sp/{SP[B]}").ma == 404, "mọi link")
k("US-06.3.1", "đã bị gỡ" in kh.post(f"/sp/{SP[B]}/mua", "/don", so_luong="1").bao(), "không tạo đơn " + kh.bao())
k("US-07.3.1", "đã bị gỡ" in kh.post("/thanh-toan/" + cho, "/don", nguon="QR").bao() and don(cho).thanh_toan == "cho", "đơn chưa trả cũng không trả được")
k("US-07.3.2", kh.get(link(app, "HAAN01", sp("Từ điển Anh Việt"))).url.startswith("/sp/") and ct("SACHHAAN").trang_thai == "dang", "sản phẩm khác không ảnh hưởng")
k("US-07.3.4", {x: (h["S"], h["C"]) for x, h in tinh_shop(db.get(Shop, S))["hoa_hong"].items()} == kq0, "hoa hồng cũ giữ nguyên")
k("US-07.5.3", {x: (h["S"], h["C"]) for x, h in tinh_shop(db.get(Shop, S))["hoa_hong"].items()} == kq0)
k("US-07.3.4", tin_bao("haan", "Sản phẩm bị gỡ khỏi mọi link") == 1 and tin_bao("demo01", "Sản phẩm đã bị gỡ") == 1 and tin_bao("demo05", "Sản phẩm đã bị gỡ") == 0, "báo shop và CTV đang làm")
db.remove()
han.post(f"{G}/san-pham/{SP[B]}/khieu-nai", f"{G}/san-pham/{SP[B]}", noi_dung="Đã đổi lô chân bàn khác.")
k("US-07.4.4", sp(B).duyet == "cho" and "đã bị gỡ" in kh.get(link(app, "HAAN01", sp(B))).bao() and "Khiếu nại" in tt.get("/tuan-thu/").chu, "khiếu nại, link vẫn đóng")
duyet(B, viec="dat")
k("US-07.4.4", kh.get(LB).url == f"/sp/{SP[B]}", "đạt thì mở lại")
db.remove()
p = sp("Từ điển Anh Việt")
f_ = {"ten": p.ten, "gia": "510.000", "gia_von": "300.000", "ton_kho": "60", "dang_ban": "1", "mo_ta": p.mo_ta, "nhom_hang": p.nhom_hang, "giay_to": ""}
db.remove()
luu = lambda **d: han.post(f"{G}/san-pham/{SP['Từ điển Anh Việt']}", f"{G}/san-pham/{SP['Từ điển Anh Việt']}", **{**f_, **d})
luu()
k("US-07.4.2", sp("Từ điển Anh Việt").duyet == "dat", "đổi giá không phải duyệt lại")
luu(mo_ta="Bìa cứng, bản in mới.")
k("US-07.4.2", sp("Từ điển Anh Việt").duyet == "cho" and "đã bị gỡ" in kh.get(link(app, "HAAN01", sp("Từ điển Anh Việt"))).bao(), "đổi mô tả thì phải duyệt lại")
db.remove()
duyet("Từ điển Anh Việt", viec="dat")
tt.post("/tuan-thu/danh-muc", "/tuan-thu/danh-muc", nhom="yeu_cau", tu_khoa="máy đọc sách")
k("US-07.4.3", sp("Máy đọc sách 6 inch").duyet == "cho" and lay(KiemDuyet, KiemDuyet.san_pham_id == SP["Máy đọc sách 6 inch"]).viec == "ra_soat" and sp(B).duyet == "dat", "rà soát lại khi danh mục đổi")
db.remove()
KH_CT = f"/tuan-thu/chuong-trinh/{CT1}"
tt.post(KH_CT, KH_CT, viec="khoa", ly_do="Tái phạm hai lần.")
k("US-07.3.3", ct("SACHHAAN").trang_thai == "khoa" and "hết hiệu lực" in kh.get(link(app, "HAAN01")).bao() and "không còn nhận" in vao("khach18").get(TG).chu and "Tái phạm" in d1.get(f"/ctv/{T1}/link").chu and d1.c.get(f"/ctv/{T1}/qr.svg").status_code == 404, "khóa chương trình")
db.remove()
k("US-07.3.3", {x: (h["S"], h["C"]) for x, h in tinh_shop(db.get(Shop, S))["hoa_hong"].items()} == kq0, "khóa không đụng hoa hồng")
tt.post(KH_CT, KH_CT, viec="mo_khoa", ly_do="Shop đã khắc phục.")
k("US-07.3.3", ct("SACHHAAN").trang_thai == "dang")
db.remove()
csv_ = tt.get("/tuan-thu/tiep-thi.csv").chu
k("US-07.5.2", "SACHHAAN" in csv_ and "HAAN01" in csv_ and not any(t in csv_ for t in ten), "trích xuất")

# ===== Chi trả tự động (danh sách sửa của nhóm), thuế =====
so_chi = lambda: db.scalar(select(func.count(ChiTra.id)).join(ThanhVien, ThanhVien.id == ChiTra.thanh_vien_id).where(ThanhVien.shop_id == S))
n = so_chi()
db.remove()
han.post(G + "/tua-ngay", G, ngay="chi")
k("CHI", so_chi() == n and "Đến hạn" in han.get(G + "/chi-tra").chu, "tắt thì không tự chi")
db.remove()
db.execute(update(ThamSo).where(ThamSo.chuong_trinh_id == CT1).values(thue="withhold", thue_suat=.1, thue_nguong=1_000_000))
db.commit()
kq = tinh_shop(db.get(Shop, S))
can = {t.ma: q for t in kq["tv"].values() if (q := quyet_toan(kq, t))["con"]}
db.remove()
han.post(G + "/chi-tra", G + "/chi-tra", viec="tu_chi", tu_chi="1")
ra = {c.thanh_vien_id: c for c in db.scalars(select(ChiTra).where(ChiTra.tu_dong.is_(True)))}
k("CHI", {ID.get(m_) or TM: q["con"] for m_, q in can.items()} == {i: c.so_tien for i, c in ra.items()} and len(ra) == 2, f"bật thì chi khoản đến hạn {han.bao()}")
k("CT2.10", ra[ID["HAAN02"]].so_tien == 2_020_000 and ra[ID["HAAN02"]].thue == 202_000 and all((c.thue > 0) == (c.so_tien >= 1_000_000) for c in ra.values()), "thuế theo ngưỡng")
db.remove()
k("CT2.10", "1.818.000đ" in d2.get(f"/ctv/{ID['HAAN02']}/chi-tra").chu, "CTV thấy số thực nhận")
n = so_chi()
for _ in range(3):
    chay_tu_chi(db.get(Shop, S))
    db.commit()
    han.get(G)
k("CHI", so_chi() == n, "chạy lại không chi hai lần")
db.remove()
luc = lay(Shop, Shop.id == S).ngay_demo
db.execute(update(Shop).where(Shop.id == S).values(ngay_demo=luc.replace(year=2027, month=1, day=5)))
db.commit()
db.remove()
Khach(app).get("/dang-nhap")                            # ngày mới: bất kỳ ai mở web cũng làm khoản đến hạn được chi
han.get(G + "/chi-tra")
k("CHI", all(not quyet_toan(kq, t)["con"] for kq in [tinh_shop(db.get(Shop, S))] for t in kq["tv"].values()), "tự chi khi mở web")
db.remove()

# ===== Đặt lại dữ liệu demo =====
giu = lay(NguoiDung, NguoiDung.ten_dang_nhap == "ctv_moi").id
db.remove()
nap_du_lieu.dat_lai_demo()
kq = tinh_shop(lay(Shop, Shop.ma == "nha-sach-ha-an"))
k("DEMO", len(kq["don"]) == 25 and lay(NguoiDung, NguoiDung.id == giu) and lay(Shop, Shop.ma == "shop-thu") and db.scalar(select(func.count(Shop.id))) == 5, f"đặt lại {len(kq['don'])}")
db.remove()
for u in range(1, 8):
    print(f"  US-0{u}: {sum(v for m, v in dat.items() if m.startswith(f'US-0{u}'))}/{sum(m.startswith(f'US-0{u}') for m in dat)} tiêu chí đạt")
k_.xong(f"({len(dat)} tiêu chí)")
