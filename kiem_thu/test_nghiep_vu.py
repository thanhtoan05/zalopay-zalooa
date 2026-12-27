"""Luồng đầy đủ và các trường hợp lỗi, gồm cả yêu cầu gửi cùng lúc."""
import io
import re
import threading
from datetime import timedelta

from chung import Khach, Kiem, app_tam

from mo_hinh import ApDung, ChiTra, DonHang, HoanTien, SanPham, Shop, ThanhVien, ThongBao, gio_vn, phien as db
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
k(chu.post("/mo-shop", "/mo-shop", ten="Tiệm Bánh Đậu", nganh_hang="Đồ ăn", ty_le="abc").url == "/mo-shop", "tỷ lệ sai")
chu.post("/mo-shop", "/mo-shop", ten="Tiệm Bánh Đậu", nganh_hang="Đồ ăn", mo_ta="", ty_le="5")
G = "/shop/tiem-banh-dau"
k(chu.url == G, "mở shop " + chu.url + chu.bao())
b = io.BytesIO()
Image.new("RGBA", (1600, 900), (200, 80, 40, 120)).save(b, "PNG")
sp = lambda anh=None, **d: chu.post(G + "/san-pham/moi", G + "/san-pham/moi", **{"ten": "Bánh đậu xanh", "gia": "1.000.000", "gia_von": "600.000", "ton_kho": "50", "dang_ban": "1", **d,
                                    "anh": anh or (io.BytesIO(b""), "")})
sp((io.BytesIO(b.getvalue()), "a.png"))
k("Đã lưu" in chu.bao(), "thêm sản phẩm " + chu.bao())
k("JPG, PNG" in sp((io.BytesIO(b"<svg onload=alert(1)>"), "a.png")).bao(), "ảnh giả " + chu.bao())
k("Giá bán" in sp(gia="-5").bao(), "giá âm " + chu.bao())
k("Giá bán" in sp(gia="99.999.999.999").bao(), "giá quá lớn")
sp(ten="Hộp quà cuối", ton_kho="1")
S = db.scalar(select(Shop))
P, CUOI = db.scalars(select(SanPham).order_by(SanPham.id)).all()
k(P.co_anh == 1, "có ảnh")
r = khach.c.get(f"/anh/{P.id}-1.jpg")
k(Image.open(io.BytesIO(r.data)).size == (800, 450) and r.mimetype == "image/jpeg", "ảnh thu nhỏ")
db.remove()

# --- biểu hoa hồng
def bieu(moc, ty, ten="Lũy tiến"):
    return chu.post(G + "/hoa-hong", G + "/hoa-hong", viec="tao", ten=ten, moc=moc, ty_le=ty).bao()
k("lớn dần" in bieu(["0", "5.000.000", "5.000.000"], ["5", "8", "10"]), "mốc bằng nhau")
k("lớn dần" in bieu(["1.000", "5.000"], ["5", "8"]), "mốc đầu khác 0")
k("dưới 100" in bieu(["0"], ["100"]), "tỷ lệ 100%")
k("ít nhất" in bieu([""], [""]), "biểu trống")
k("Đã tạo" in bieu(["0", "2.000.000"], ["5", "10,5"]), "tạo biểu " + chu.bao())
LT = db.scalar(select(ApDung.id)) and max(b_.id for b_ in db.scalars(select(__import__("mo_hinh").BieuHoaHong)))
db.remove()

# --- cộng tác viên
k("Không có tài khoản" in chu.post(G + "/ctv/moi", G + "/ctv", ten="khong_ai").bao(), "mời người không có")
k("chính shop mình" in chu.post(G + "/ctv/moi", G + "/ctv", ten="chu_shop").bao(), "tự mời")
chu.post(G + "/ctv/moi", G + "/ctv", ten="ban_hang")
k("đã được mời" in chu.post(G + "/ctv/moi", G + "/ctv", ten="ban_hang").bao(), "mời hai lần " + chu.bao())
T = db.scalar(select(ThanhVien))
TV, MA = T.id, T.ma
db.remove()
k("Link giới thiệu không đúng" in khach.get("/l/" + MA).chu, "mã chưa có hiệu lực khi chưa đồng ý")
k("checked" not in ctv.get(f"/ctv/{TV}/loi-moi").chu, "ô đồng ý không được đánh dấu sẵn")
k("đánh dấu đồng ý" in ctv.post(f"/ctv/{TV}/loi-moi", f"/ctv/{TV}/loi-moi").bao(), "chưa đồng ý " + ctv.bao())
ctv.post(f"/ctv/{TV}/loi-moi", f"/ctv/{TV}/loi-moi", dong_y="1")
k(MA in ctv.chu and "/l/" + MA in ctv.chu, "nhận link")
k(ctv.c.get(f"/ctv/{TV}/qr.svg").mimetype == "image/svg+xml", "QR")
chu.post(f"{G}/ctv/{TV}", f"{G}/ctv/{TV}", viec="bieu", bieu=str(LT))
KY = ky_cua(gio_vn())
k(ChinhSach(db.get(Shop, S.id)).bieu(TV, KY).id == LT, "chưa có đơn thì áp dụng ngay")
db.remove()

# --- mua hàng
def dat(ai, sl="1", p=None):
    ai.post(f"/sp/{p or P.id}/mua", f"/sp/{p or P.id}", so_luong=sl)
    return ai.url.split("/")[-1]
def tra(ai, ma, **d):
    return ai.post("/thanh-toan/" + ma, "/don", **{"nguon": "Ví ZaloPay", **d})
don = lambda ma: db.scalar(select(DonHang).where(DonHang.ma == ma).execution_options(populate_existing=True))
khach.get("/l/" + MA)
k(khach.url == "/s/tiem-banh-dau", "link mở trang shop")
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
S_dung = 3_000_000 * (1 - 0.008)
k(abs(h["S"] - S_dung) < 1 and abs(h["C"] - (100_000 + (S_dung - 2_000_000) * 0.105)) < 1, f"hoa hồng {h}")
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
cs = ChinhSach(db.get(Shop, S.id))
k(cs.bieu(TV, KY).id == LT and cs.bieu(TV, ky_sau(KY)).id != LT, "áp dụng từ kỳ sau")
k(tinh_shop(db.get(Shop, S.id))["hoa_hong"][TV, KY]["C"] == cu, "kỳ này không đổi")
db.remove()
chu.post(G + "/hoa-hong", G + "/hoa-hong", viec="tham_so", so_ngay="3", delta="0", theta="12,5")
cs = ChinhSach(db.get(Shop, S.id))
k(cs.tham_so(KY).so_ngay_giu == 7 and cs.tham_so(ky_sau(KY)).so_ngay_giu == 3, "tham số từ kỳ sau")
db.remove()
k("đang được áp dụng" in chu.post(G + "/hoa-hong", G + "/hoa-hong", viec="ngung", bieu=str(LT)).bao(), "ngừng biểu đang dùng " + chu.bao())
k("Biên lợi nhuận" in chu.get(G + "/hoa-hong?thu=1&moc=0&ty_le=30").chu, "tính thử")

# --- tự mua, link đã ngừng
ctv.get("/l/" + MA)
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
db.execute(update(ApDung).values(tu_ky="2020-01"))
db.commit()
q = quyet_toan(tinh_shop(db.get(Shop, S.id)), TV)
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
moi.post("/mo-shop", "/mo-shop", ten="!!!", nganh_hang="Khác", ty_le="0")
for goc, c in ((G, chu), (moi.url, moi)):
    for u in ("", "/don", "/san-pham", "/san-pham/moi", "/ctv", "/hoa-hong", "/chi-tra", "/bao-cao", "/cai-dat", "/don?tim=%25&trang=-4&nguon=9999999999999&ky=x",
              "/don?nguon=²", "/bao-cao?ky=x", "/hoa-hong?thu=1&moc=abc&ty_le=5"):
        k(c.get(goc + u).ma == 200, f"{goc + u} -> {c.ma}")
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
