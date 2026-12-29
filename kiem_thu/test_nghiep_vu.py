"""Luồng đầy đủ và các trường hợp lỗi, gồm cả yêu cầu gửi cùng lúc."""
import io
import re
import threading
from datetime import timedelta

from chung import CHINH_SACH, Khach, Kiem, app_tam, link

from kiem_duyet import quyet_dinh
from mo_hinh import ApDung, BieuHoaHong, ChiTra, ChuongTrinh, DonHang, HoanTien, NguoiDung, QuanTam, SanPham, Shop, ThamSo, ThanhVien, ThongBao, gio_vn, phien as db
from nghiep_vu import ChinhSach, ky_cua, ky_sau, quyet_toan, tinh_shop
from PIL import Image
from sqlalchemy import func, select, update

k = Kiem("nghiệp vụ")
app = app_tam()
chu, ctv, khach, khach2 = (Khach(app) for _ in range(4))
chu.dang_ky("chu_shop", "Chủ Shop")
ctv.dang_ky("ban_hang", "Bạn Bán")
khach.dang_ky("nguoi_mua", "Khách Một")
khach2.dang_ky("nguoi_mua2", "Khách Hai")

# --- tài khoản
x = Khach(app)
k("đã có người dùng" in x.dang_ky("CHU_shop").bao(), "trùng tên " + x.bao())
k("8 đến 100" in x.dang_ky("abcd", mk="ngan").bao(), "mật khẩu ngắn")
k("4 đến 20" in x.dang_ky("tên có dấu").bao(), "tên sai")
k("<script>alert" not in x.dang_ky("xss_thu", "<script>alert(1)</script>").get("/toi").chu, "XSS")

# --- mở shop, sản phẩm
k(chu.post("/mo-shop", "/mo-shop", ten="Tiệm Bánh Đậu", nganh_hang="Đồ lạ").url == "/mo-shop", "ngành hàng sai")
chu.post("/mo-shop", "/mo-shop", ten="Tiệm Bánh Đậu", nganh_hang="Đồ ăn", mo_ta="")
G = "/shop/tiem-banh-dau"
k(chu.url == G, "mở shop " + chu.url + chu.bao())
b = io.BytesIO()
Image.new("RGBA", (1600, 900), (200, 80, 40, 120)).save(b, "PNG")
sp = lambda anh=None, **d: chu.post(G + "/san-pham/moi", G + "/san-pham/moi", **{"ten": "Bánh đậu xanh", "gia": "1.000.000", "gia_von": "600.000", "ton_kho": "50", "dang_ban": "1", "nhom_hang": "Đồ ăn", "mo_ta": "Bánh nhà làm", **d,
                                    "anh": anh or (io.BytesIO(b""), "")})
sp((io.BytesIO(b.getvalue()), "a.png"))
k("Đã lưu" in chu.bao(), "thêm sản phẩm " + chu.bao())
k("JPG, PNG" in sp((io.BytesIO(b"<svg onload=alert(1)>"), "a.png")).bao(), "ảnh giả " + chu.bao())
k("Giá bán" in sp(gia="-5").bao(), "giá âm " + chu.bao())
k("Giá bán" in sp(gia="99.999.999.999").bao(), "giá quá lớn")
sp((io.BytesIO(b.getvalue()), "a.png"), ten="Hộp quà cuối", ton_kho="1")
S = db.scalar(select(Shop))
P, CUOI = db.scalars(select(SanPham).order_by(SanPham.id)).all()
k(P.co_anh == 1, "có ảnh")
r = khach.c.get(f"/anh/{P.id}-1.jpg")
k(Image.open(io.BytesIO(r.data)).size == (800, 450) and r.mimetype == "image/jpeg", "ảnh thu nhỏ")
db.remove()

# --- chương trình, biểu hoa hồng
MOI = G + "/hoa-hong/moi"
tao = lambda **d: chu.post(MOI, MOI, **{"ten": "CTV bánh", "sp": [str(P.id), str(CUOI.id)], "moc": "0", "ty_le": "5", **CHINH_SACH, **d}).bao()
k("xác thực danh tính" in tao(), "chưa xác thực " + chu.bao())
chu.post("/toi/xac-thuc", "/toi/xac-thuc", cu_tru="viet_nam")
k("Đã tạo chương trình" in tao() and "Chờ duyệt" in chu.chu, "tạo chương trình " + chu.bao())
CT = db.scalar(select(ChuongTrinh))
k(CT.trang_thai == "cho", "chờ duyệt")
nv = db.scalar(select(NguoiDung).where(NguoiDung.ten_dang_nhap == "nguoi_mua"))
for p in db.scalars(select(SanPham)):
    quyet_dinh(p, nv, "dat")
db.commit()
k(db.scalar(select(ChuongTrinh.trang_thai)) == "dang", "có sản phẩm đạt thì hoạt động")
CT, MA_CT = CT.id, CT.ma
db.remove()
def bieu(moc, ty, ten="Lũy tiến"):
    return chu.post(G + "/hoa-hong", G + "/hoa-hong", viec="tao", ct=str(CT), ten_bieu=ten, moc=moc, ty_le=ty).bao()
k("Bậc 3" in bieu(["0", "5.000.000", "5.000.000"], ["5", "8", "10"]) and "aria-invalid" in chu.chu, "mốc bằng nhau " + chu.bao())
k("Bậc 1" in bieu(["1.000", "5.000"], ["5", "8"]), "mốc đầu khác 0 " + chu.bao())
k("Bậc 1" in bieu(["0"], ["100"]), "tỷ lệ 100% " + chu.bao())
k("Bậc 1" in bieu([""], [""]), "biểu trống " + chu.bao())
k("Đã lưu mức" in bieu(["0", "2.000.000"], ["5", "10,5"]), "tạo biểu " + chu.bao())
LT = db.scalar(select(func.max(BieuHoaHong.id)))
db.remove()

# --- cộng tác viên
k("Không có tài khoản" in chu.post(G + "/ctv/moi", G + "/ctv", ct=str(CT), ten="khong_ai").bao(), "mời người không có")
k("chính shop mình" in chu.post(G + "/ctv/moi", G + "/ctv", ct=str(CT), ten="chu_shop").bao(), "tự mời")
k("chưa từng liên hệ shop" in chu.post(G + "/ctv/moi", G + "/ctv", ct=str(CT), ten="ban_hang").bao(), "mời người chưa nhắn " + chu.bao())
k(db.scalar(select(func.count(ThongBao.id)).join(NguoiDung, NguoiDung.id == ThongBao.nguoi_id).where(NguoiDung.ten_dang_nhap == "ban_hang")) == 0, "người chưa nhắn không nhận thông báo từ shop")
db.remove()
k("Chưa có tin nhắn" in ctv.get("/").chu and "Bánh Đậu" not in ctv.chu, "chưa nhắn thì không hiện shop")
k("Tiệm Bánh Đậu" in ctv.get("/?tim=banh dau").chu, "tìm shop")
db.add(QuanTam(shop_id=db.scalar(select(Shop.id).where(Shop.ma == "tiem-banh-dau")), luc=gio_vn(),       # người đã quan tâm từ bản cũ vẫn mời được
               nguoi_id=db.scalar(select(NguoiDung.id).where(NguoiDung.ten_dang_nhap == "ban_hang"))))
db.commit()
db.remove()
chu.post(G + "/ctv/moi", G + "/ctv", ct=str(CT), ten="ban_hang")
k("đã được mời" in chu.post(G + "/ctv/moi", G + "/ctv", ct=str(CT), ten="ban_hang").bao(), "mời hai lần " + chu.bao())
T = db.scalar(select(ThanhVien))
TV, MA = T.id, T.ma
db.remove()
khach.get(link(app, MA))
with khach.c.session_transaction() as s_:
    k(khach.url == "/oa/tiem-banh-dau" and not s_.get("gt"), "chưa đồng ý thì link mở được shop nhưng không ghi nhận mã")
chu.post(f"{G}/ctv/{TV}", f"{G}/ctv/{TV}", viec="bieu", bieu=str(LT))
KY = ky_cua(gio_vn())
k(ChinhSach(db.get(ChuongTrinh, CT)).bieu(TV, KY).id == LT, "chưa tham gia thì mức riêng áp dụng ngay")
db.remove()
TG = "/ct/" + MA_CT
k("xác thực danh tính" in ctv.post(TG, TG, dieu_khoan="1", du_lieu="1").bao(), "chưa xác thực thì không được cấp link " + ctv.bao())
k("nước ngoài" in ctv.post("/toi/xac-thuc", "/toi/xac-thuc", cu_tru="nuoc_ngoai").bao(), "ở nước ngoài")
ctv.post("/toi/xac-thuc", "/toi/xac-thuc", cu_tru="viet_nam")
k("checked" not in ctv.get(f"/ctv/{TV}/loi-moi").chu and ctv.url == TG, "ô đồng ý không được đánh dấu sẵn")
k("cả hai ô" in ctv.post(TG, TG, dieu_khoan="1").bao(), "chưa đồng ý " + ctv.bao())
ctv.post(TG, TG, dieu_khoan="1", du_lieu="1")
LINK = link(app, MA)
k(MA in ctv.chu and LINK.split("?")[0] in ctv.chu, "nhận link")
k(ctv.c.get(f"/ctv/{TV}/qr.svg").mimetype == "image/svg+xml", "QR")

# --- mua hàng
def dat(ai, sl="1", p=None):
    ai.post(f"/sp/{p or P.id}/mua", f"/sp/{p or P.id}", so_luong=sl)
    return ai.url.split("/")[-1]
def tra(ai, ma, **d):
    return ai.post("/thanh-toan/" + ma, "/don", **{"nguon": "Ví ZaloPay", **d})
don = lambda ma: db.scalar(select(DonHang).where(DonHang.ma == ma).execution_options(populate_existing=True))
khach.get(LINK)
k(khach.url == "/oa/tiem-banh-dau" and "Xem hàng" in khach.chu, "link mở khung chat")
k("Chỉ còn" in khach.post(f"/sp/{P.id}/mua", f"/sp/{P.id}", so_luong="51").bao(), "quá tồn kho")
k("Số lượng" in khach.post(f"/sp/{P.id}/mua", f"/sp/{P.id}", so_luong="0").bao(), "số lượng 0")
M = dat(khach, "3")
k("không thành công" in tra(khach, M, ket_qua="loi").bao(), "thanh toán lỗi")
k(don(M).thanh_toan == "loi" and db.get(SanPham, P.id).ton_kho == 50, "lỗi thì không trừ kho")
db.remove()
k("chọn nguồn tiền" in tra(khach, M, nguon="Tiền giả").bao(), "nguồn tiền lạ")
k("Thanh toán thành công" in tra(khach, M).chu, "trả lại được")
d = don(M)
k(d.gia_tri == 3_000_000 and d.mdr == 0.008 and d.thanh_vien_id == TV and db.get(SanPham, P.id).ton_kho == 47, "đơn đúng")
h = tinh_shop(d.shop)["hoa_hong"][TV, KY]
k(h["S"] == 2_976_000 and h["C"] == 202_480, f"hoa hồng {h}")
db.remove()
k("đã được thanh toán" in tra(khach, M).bao(), "trả hai lần " + khach.bao())

# --- cùng lúc
def cung_luc(viec):
    loi, rao = [], threading.Barrier(len(viec))
    def chay(f):
        try:
            rao.wait()
            f()
        except Exception as e:
            loi.append(repr(e)[:200])
        finally:
            db.remove()
    t = [threading.Thread(target=chay, args=(f,)) for f in viec]
    [x.start() for x in t], [x.join() for x in t]
    k(not loi, f"lỗi khi chạy cùng lúc: {loi}")

for _ in range(3):                                      # một đơn, trả tiền 4 lần cùng lúc
    m, truoc = dat(khach), db.get(SanPham, P.id).ton_kho
    db.remove()
    ban = []
    for _ in range(4):
        c = Khach(app)
        c.dang_nhap("nguoi_mua", "matkhau123")
        ban.append(c)
    cung_luc([lambda c=c: tra(c, m) for c in ban])
    k(db.get(SanPham, P.id).ton_kho == truoc - 1, "trả trùng làm trừ kho nhiều lần")
    db.remove()
a1, a2 = dat(khach, p=CUOI.id), dat(khach2, p=CUOI.id)  # hai người, một món cuối
cung_luc([lambda: tra(khach, a1), lambda: tra(khach2, a2)])
tt = sorted((don(a1).thanh_toan, don(a2).thanh_toan))
k(tt == ["cho", "xong"] and db.get(SanPham, CUOI.id).ton_kho == 0, f"bán quá tồn kho {tt}")
db.remove()

# --- hoàn tiền
mh = dat(khach, "2")
tra(khach, mh)
k("đã gửi yêu cầu" in khach.post(f"/don/{mh}/hoan", f"/don/{mh}", ly_do="Bánh vỡ").post(f"/don/{mh}/hoan", f"/don/{mh}", ly_do="Bánh vỡ").bao(), "xin hoàn hai lần")
k("Bánh vỡ" in chu.get(f"{G}/don/{mh}").chu, "shop thấy lý do")
k("Hoàn 500.000đ" in chu.get(f"{G}/don/{mh}?hoan=500.000").chu and don(mh).da_hoan == 0, "xem trước không ghi")
db.remove()
k("tối đa 2.000.000đ" in chu.post(f"{G}/don/{mh}/hoan", f"{G}/don/{mh}", so_tien="2.000.001").bao(), "hoàn quá " + chu.bao())
hai = [Khach(app), Khach(app)]
[c.dang_nhap("chu_shop", "matkhau123") for c in hai]
cung_luc([lambda c=c: c.post(f"{G}/don/{mh}/hoan", f"{G}/don/{mh}", so_tien="1.500.000") for c in hai])
k(don(mh).da_hoan == 1_500_000 and db.scalar(select(func.count(HoanTien.id))) == 1, f"hoàn cùng lúc {don(mh).da_hoan}")
db.remove()
ton = db.get(SanPham, P.id).ton_kho
db.remove()
chu.post(f"{G}/don/{mh}/hoan", f"{G}/don/{mh}", so_tien="500.000")
k(db.get(SanPham, P.id).ton_kho == ton + 2, "hoàn đủ thì nhập lại kho")
k(db.scalar(select(func.count(ThongBao.id)).where(ThongBao.tieu_de == "Hoa hồng được điều chỉnh")) == 2, "báo cho cộng tác viên")
db.remove()

# --- đổi biểu khi kỳ đã có đơn: chỉ từ kỳ sau
cu = tinh_shop(db.get(Shop, S.id))["hoa_hong"][TV, KY]["C"]
db.remove()
chu.post(f"{G}/ctv/{TV}", f"{G}/ctv/{TV}", viec="bieu", bieu="0")
cs = ChinhSach(db.get(ChuongTrinh, CT))
k(cs.bieu(TV, KY).id == LT and cs.bieu(TV, ky_sau(KY)).id != LT, "áp dụng từ kỳ sau")
k(tinh_shop(db.get(Shop, S.id))["hoa_hong"][TV, KY]["C"] == cu, "kỳ này không đổi")
db.remove()
chu.post(G + "/hoa-hong", G + "/hoa-hong", viec="tham_so", ct=str(CT), **{**CHINH_SACH, "so_ngay_giu": "3", "delta": "0", "theta": "12,5"})
cs = ChinhSach(db.get(ChuongTrinh, CT))
k(cs.tham_so(KY).so_ngay_giu == 7 and cs.tham_so(ky_sau(KY)).so_ngay_giu == 3, "tham số từ kỳ sau")
db.remove()
k("đang được áp dụng" in chu.post(G + "/hoa-hong", G + "/hoa-hong", viec="ngung", ct=str(CT), bieu=str(LT)).bao(), "ngừng biểu đang dùng " + chu.bao())
k("Biên lợi nhuận" in chu.get(f"{G}/tinh-hoa-hong?ct={CT}&doanh_thu=35.000.000&moc=0&ty_le=30").chu and "10.500.000đ" in chu.chu, "ô tính")
k("Bậc 1" in chu.get(G + "/tinh-hoa-hong?doanh_thu=1&moc=abc&ty_le=5").chu, "ô tính báo lỗi")

# --- khung chat OA
C = "/oa/tiem-banh-dau"
khach.get(C)
k(all(x in khach.chu for x in ("Thanh toán thành công", "Đã hoàn tiền", "Xem đơn hàng", M)), "tin giao dịch trong khung chat")
k('name="noi_dung"' not in khach.chu and khach.post(C, C, noi_dung="a").ma == 405, "khung chat không còn ô nhập")
k(chu.get("/").url == G and chu.c.get(G + "/qr.svg").mimetype == "image/svg+xml", "shop đăng nhập vào Tổng quan, có QR")
chu.post(G + "/thong-tin", G, ten="Tiệm Bánh Đậu", nganh_hang="Đồ ăn", mo_ta="Bánh mới mỗi ngày")
k("Bánh mới mỗi ngày" in khach.get(C).chu and "Đã lưu" in chu.bao(), "sửa giới thiệu ở Tổng quan")
k("tài khoản khác" in khach.get("/mo-shop").bao() and "Mở shop" not in khach.get("/toi").chu, "khách đã mua không mở shop được")
k(Khach(app).post("/dang-ky", "/dang-ky", ten="shop_moi_dk", ten_hien_thi="Shop Mới", mat_khau="matkhau123", nhap_lai="matkhau123", loai="shop").url == "/mo-shop", "đăng ký mở shop")
khach2.post(C.replace("/oa", "/s") + "/xin-lam-ctv", C)
k("Tiệm Bánh Đậu" in khach2.get("/").chu and "Làm CTV" in khach2.chu, "bấm Làm CTV thì có trong danh sách")
k("quan tâm" not in khach.get(C).chu.lower() and khach.post(C + "/quan-tam", C).ma == 404, "không còn nút Quan tâm")
la_mat = Khach(app).dang_ky("nguoi_la_1", "Người Lạ").get(C)
k("Tiệm Bánh Đậu" not in la_mat.get("/").chu, "mới mở khung chat, chưa có tin")

# --- tự mua, link đã ngừng
ctv.get(LINK)
m = dat(ctv)
tra(ctv, m)
k(don(m).thanh_toan == "xong" and don(m).thanh_vien_id is None and "Tự mua" in don(m).ghi_chu_nguon, "tự mua")
db.remove()
m = dat(khach)                                          # đặt trước khi ngừng, trả tiền sau khi ngừng
chu.post(f"{G}/ctv/{TV}", f"{G}/ctv/{TV}", viec="ngung")
tra(khach, m)
k(don(m).thanh_toan == "xong" and don(m).thanh_vien_id is None and "không còn" in don(m).ghi_chu_nguon, "link đã ngừng")
db.remove()
k(ctv.get(f"/ctv/{TV}/link").ma == 404 and ctv.get(f"/ctv/{TV}").ma == 200, "ngừng: mất link, còn xem hoa hồng")

# --- chi trả: lùi dữ liệu về hai tháng trước rồi chi
k("Không có khoản" in chu.post(G + "/chi-tra", G + "/chi-tra").bao(), "chưa đến hạn")
nay = gio_vn()
lui = (nay.replace(day=1) - timedelta(days=40)).replace(day=2)
db.execute(update(DonHang).where(DonHang.thanh_toan == "xong").values(tra_luc=lui, ky=ky_cua(lui)))
db.execute(update(HoanTien).values(luc=lui + timedelta(days=1)))
db.execute(update(ApDung).where(ApDung.tu_ky <= KY).values(tu_ky="2020-01"))
db.execute(update(ThamSo).where(ThamSo.tu_ky <= KY).values(tu_ky="2020-01"))
db.commit()
q = quyet_toan(tinh_shop(db.get(Shop, S.id)), db.get(ThanhVien, TV))
db.remove()
k(q["con"] > 0, f"đến hạn {q['con']}")
cung_luc([lambda c=c: c.post(G + "/chi-tra", G + "/chi-tra", tv=str(TV)) for c in hai])
ct = db.scalars(select(ChiTra)).all()
k(len(ct) == 1 and ct[0].so_tien == q["con"], f"chi trùng {[c.so_tien for c in ct]} / {q['con']}")
db.remove()
k("đến hạn" in chu.post(G + "/chi-tra", G + "/chi-tra", tv=str(TV)).bao(), "chi lần hai " + chu.bao())
k("Đã chi" in ctv.get(f"/ctv/{TV}/chi-tra").chu, "cộng tác viên thấy đã chi")

# --- mọi trang mở được, kể cả shop trống
moi = Khach(app)
moi.dang_ky("shop_trong", "Shop Trống")
moi.post("/mo-shop", "/mo-shop", ten="!!!", nganh_hang="Khác")
for goc, c in ((G, chu), (moi.url, moi)):
    for u in ("", "/don", "/san-pham", "/san-pham/moi", "/ctv", "/hoa-hong", "/hoa-hong/moi", "/chi-tra", "/don?tim=%25&trang=-4&nguon=9999999999999&ky=x",
              "/don?nguon=²", "?ky=x&tv=²&ct=9", "/hoa-hong?ct=999", "/tinh-hoa-hong"):
        k(c.get(goc + u).ma == 200, f"{goc + u} -> {c.ma}")
chu.post("/mo-shop", "/mo-shop", ten="Tiệm Hai", nganh_hang="Khác")
k(chu.get("/").url == "/shop/tiem-hai" and f'href="{G}"' in chu.chu, "hai shop: vào shop vừa mở, đổi shop được")
k(chu.get(G).get("/").url == G, "nhớ shop vừa quản lý")
k(chu.post(G + "/tua-ngay", ngay="7").ma == 404, "shop thật không tua ngày")

# --- mật khẩu, khóa đăng nhập, mã mời
k("hiện tại không đúng" in khach2.post("/toi/mat-khau", "/toi/mat-khau", cu="sai", mat_khau="moi-12345", nhap_lai="moi-12345").bao(), "đổi mật khẩu sai")
kh2b = Khach(app)
kh2b.dang_nhap("nguoi_mua2", "matkhau123")
khach2.post("/toi/mat-khau", "/toi/mat-khau", cu="matkhau123", mat_khau="moi-12345", nhap_lai="moi-12345")
k(khach2.get("/toi").url == "/toi" and "/dang-nhap" in kh2b.get("/toi").url, "đổi mật khẩu thì máy khác bị đăng xuất")
for _ in range(6):
    x = Khach(app)
    x.dang_nhap("nguoi_mua", "sai-roi")
k(x.dang_nhap("nguoi_mua", "matkhau123").ma == 429 or "10 phút" in x.bao(), "khóa sau 6 lần sai " + x.bao())
k("Đăng nhập" not in Khach(app).dang_nhap("chu_shop", "matkhau123").chu, "người khác không bị khóa theo")
app.config["MA_MOI"] = "fin122a"
k("Mã mời không đúng" in Khach(app).dang_ky("co_ma_moi").bao(), "thiếu mã mời")
x = Khach(app).post("/dang-ky", "/dang-ky", ten="co_ma_moi", ten_hien_thi="Có Mã", mat_khau="matkhau123", nhap_lai="matkhau123", ma_moi="fin122a")
k(x.get("/toi").url == "/toi", "đúng mã mời")
db.remove()
k.xong()
