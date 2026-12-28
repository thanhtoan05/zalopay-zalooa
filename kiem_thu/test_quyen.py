"""Mỗi địa chỉ được thử bằng: chưa đăng nhập, khách, cộng tác viên, chủ shop khác, chủ shop đúng, bộ phận tuân thủ."""
import re

from chung import Khach, Kiem, app_tam, link

import nap_du_lieu
from mo_hinh import BieuHoaHong, DonHang, NguoiDung, SanPham, Shop, ThanhVien, TinNhan, phien as db
from sqlalchemy import select

k = Kiem("quyền")
app = app_tam()
tk = {t: m for _, t, m in nap_du_lieu.nap(noi=lambda *_: 0, demo=True)}


def vao(t):
    c = Khach(app)
    c.dang_nhap(t, tk[t])
    k("Đăng nhập" not in c.chu, "đăng nhập " + t)
    return c


ai = {t: vao(t) for t in ("lananh", "mint", "ctv03", "ctv04", "khach01", "tuanthu")}
ai["nguoi_la"] = Khach(app)
s = db.scalar(select(Shop).where(Shop.ma == "my-pham-lan-anh"))
lay = lambda b, *d: db.scalar(select(b).where(b.shop_id == s.id, *d).limit(1))
tv, sp, bieu = lay(ThanhVien, ThanhVien.ma == "CTV03"), lay(SanPham), lay(BieuHoaHong)
don = lay(DonHang, DonHang.thanh_vien_id == tv.id)
gia_tri = {"khach_id": db.scalar(select(NguoiDung.id).where(NguoiDung.ten_dang_nhap == "khach01")), "ma": s.ma, "ma_don": don.ma, "tv_id": tv.id, "id_": sp.id, "duoi": "svg"}
truoc = (s.ten, don.da_giao, don.da_hoan, sp.gia, tv.trang_thai, s.ngay_demo)
db.remove()

# khách mua một đơn để có địa chỉ riêng của khách
kh = ai["khach01"].post(f"/sp/{sp.id}/mua", f"/sp/{sp.id}", so_luong="1")
ma_mua = kh.url.split("/")[-1]
k(kh.url.startswith("/thanh-toan/"), "tạo đơn " + kh.url)
kh.post(f"/thanh-toan/{ma_mua}", f"/thanh-toan/{ma_mua}", nguon="QR")

so = 0
for r in app.url_map.iter_rules():
    nhom = r.endpoint.split(".")[0]
    if nhom == "tuan_thu":
        dung = "tuanthu"
    elif nhom == "shop" and r.endpoint != "shop.mo_shop":
        dung = "lananh"
    elif nhom in ("ctv", "oa") and "tv_id" in r.arguments:
        dung = "ctv03"
    elif r.endpoint in ("mua_hang.don", "mua_hang.thanh_toan", "mua_hang.xin_hoan", "mua_hang.huy"):
        dung = "khach01"
    else:
        continue
    v = {**gia_tri, "ma": ma_mua if dung == "khach01" else s.ma}
    with app.test_request_context():
        u = r.build({a: v[a] for a in r.arguments}, append_unknown=False)[1]
    for t, c in ai.items():
        for cach in r.methods & {"GET", "POST"}:
            if t == dung and cach == "POST":
                continue                                # phần ghi của người đúng quyền nằm ở test_nghiep_vu
            so += 1
            c.get(u) if cach == "GET" else c.post(u, viec="go", can_cu="khac", noi_dung="x", nhom="cam", tu_khoa="bộ", ct="1", ngay="7", so_tien="1000", ten="x", dong_y="1", nguon="QR", ly_do="x")
            if dung == "khach01" and t in ("lananh", "mint"):
                k(c.url.startswith("/shop/") and "Tài khoản shop không" in c.bao(), f"tài khoản shop {cach} {u} -> {c.url}")
            elif t == dung:
                k(c.ma == 200 or r.endpoint in ("ctv.loi_moi",), f"{t} {cach} {u} -> {c.ma}")
            elif t == "nguoi_la":
                k("/dang-nhap" in c.url, f"chưa đăng nhập {cach} {u} -> {c.url} {c.ma}")
            else:
                k(c.ma == 404, f"{t} {cach} {u} -> {c.ma}")
                k("SECRET" not in c.chu and "Traceback" not in c.chu, "lộ lỗi " + u)
s, sp, tv, don = db.get(Shop, s.id), db.get(SanPham, sp.id), db.get(ThanhVien, tv.id), db.get(DonHang, don.id)
k((s.ten, don.da_giao, don.da_hoan, sp.gia, tv.trang_thai, s.ngay_demo) == truoc, "dữ liệu bị đổi bởi người không có quyền")

# trộn đối tượng của shop khác vào địa chỉ shop mình
khac = db.scalar(select(Shop).where(Shop.ma == "thoi-trang-mint"))
o = {b: db.scalar(select(b).where(b.shop_id == khac.id).limit(1)) for b in (SanPham, ThanhVien, DonHang, BieuHoaHong)}
ids = {b.__name__: x.id for b, x in o.items()}
ma_khac, L = o[DonHang].ma, ai["lananh"]
db.remove()
for u in (f"san-pham/{ids['SanPham']}", f"ctv/{ids['ThanhVien']}", f"don/{ma_khac}"):
    k(L.get(f"/shop/{gia_tri['ma']}/{u}").ma == 404, "đọc chéo " + u)
k(L.post(f"/shop/{gia_tri['ma']}/don/{ma_khac}/hoan", so_tien="1000").ma == 404, "hoàn chéo")
k(L.post(f"/shop/{gia_tri['ma']}/chi-tra", f"/shop/{gia_tri['ma']}/chi-tra", tv=ids["ThanhVien"]).ma == 200 and "Không có khoản" in L.chu, "chi chéo")
L.post(f"/shop/{gia_tri['ma']}/hoa-hong", f"/shop/{gia_tri['ma']}/hoa-hong", viec="mac_dinh", ct="1", bieu=ids["BieuHoaHong"])
k("không tồn tại" in L.bao(), "gán biểu của shop khác: " + L.bao())
k(L.post(f"/shop/{gia_tri['ma']}/hoa-hong", viec="dung", ct="2").ma == 404, "sửa chương trình của shop khác")

# cộng tác viên không thấy người mua, giá vốn, cộng tác viên khác
c = ai["ctv03"]
for duoi in ("", "/link", "/chi-tra", "/chinh-sach"):
    c.get(f"/ctv/{gia_tri['tv_id']}{duoi}")
    k(c.ma == 200 and not re.search(r"Anh Tuấn|khach01|[Gg]iá vốn|CTV0[124-9]|CTV1", c.chu), "lộ dữ liệu ở trang ctv" + duoi)
    k("/shop/" not in c.chu, "trang ctv có đường dẫn quản lý shop")
for u in ("/", "/oa/" + gia_tri["ma"], "/s/" + gia_tri["ma"], "/s/" + gia_tri["ma"] + "/don", f"/sp/{gia_tri['id_']}", "/don", "/don/" + ma_mua, "/thong-bao"):
    kh.get(u)
    k(not re.search(r"[Gg]iá vốn|CTV\d|/shop/", kh.chu), "lộ dữ liệu ở trang khách " + u)

# chưa đăng nhập: mọi trang đều dẫn về trang đăng nhập, không thấy hàng hóa
for u in ("/", "/oa/" + gia_tri["ma"], "/s/" + gia_tri["ma"], f"/sp/{gia_tri['id_']}", link(app, "CTV03"), "/don", "/ctv", "/toi"):
    x = Khach(app).get(u)
    k("/dang-nhap" in x.url and "Bộ dưỡng ẩm" not in x.chu, f"chưa đăng nhập {u} -> {x.url}")
# mỗi người chỉ thấy cuộc trò chuyện của mình
for t in ("mint", "ctv03", "khach01"):                 # khach01 đã mua ở ba shop, ctv03 chỉ quan tâm một shop
    n = ai[t].get("/").chu.count('href="/oa/')
    k(n == {"mint": 0, "ctv03": 1, "khach01": 3}[t], f"{t} thấy {n} cuộc trò chuyện")
k("thoi-trang-mint" in kh.get("/?tim=thoi trang").chu and "gia-dung" not in kh.chu, "tìm shop không dấu")
for u in ("/oa/", "/s/"):                               # tài khoản shop không vào được phía khách của shop nào
    for t in ("mint", "lananh"):
        k(ai[t].get(u + gia_tri["ma"]).url.startswith("/shop/") and "Tài khoản shop không" in ai[t].bao(), f"{t} mở {u}")
for u in (f"/oa/{gia_tri['ma']}/quan-tam", f"/sp/{gia_tri['id_']}/mua", f"/s/{gia_tri['ma']}/xin-lam-ctv"):
    ai["mint"].post(u, noi_dung="mua hàng", so_luong="1")
    k("Tài khoản shop không" in ai["mint"].bao(), "shop gửi " + u)
k(not db.scalar(select(TinNhan.id).join(NguoiDung, NguoiDung.id == TinNhan.nguoi_id).where(NguoiDung.ten_dang_nhap == "mint")), "shop vẫn nhắn được")
# cộng tác viên đang làm xem được tin của shop với khách, không trả lời được, không vào được đơn
c, U = ai["ctv03"], f"/ctv/{gia_tri['tv_id']}/tin-nhan"
k(f"Khách {gia_tri['khach_id']}" in c.get(U).chu and "Khách của Shop mỹ phẩm" in c.get("/").chu, "ctv thấy khách của shop")
ten_khach = [n.ten for n in db.scalars(select(NguoiDung).where(NguoiDung.ten_dang_nhap.like("khach%")))]
k(not any(t in c.get(U).chu for t in ten_khach), "ctv thấy tên người mua")
c.get(f"{U}/{gia_tri['khach_id']}")
k("Thanh toán thành công" in c.chu and "Chỉ xem" not in c.chu and "/shop/" not in c.chu and "<form" not in c.chu and not any(t in c.chu for t in ten_khach) and not re.search("[Gg]iá vốn", c.chu), "ctv đọc tin của khách")
k(c.post(f"{U}/{gia_tri['khach_id']}", "/", noi_dung="a").ma == 405, "ctv không trả lời được")
bon = {t.ma: (t.id, t.nguoi_id) for t in db.scalars(select(ThanhVien))}
db.add(TinNhan(shop_id=db.scalar(select(Shop.id).where(Shop.ma == gia_tri["ma"])), nguoi_id=bon["CTV01"][1], tu_shop=False, noi_dung="Chuyện riêng CTV01", luc=nap_du_lieu.NGAY_DEMO))
db.commit()
db.remove()
k("Chuyện riêng" not in c.get(U).chu and c.get(f"{U}/{bon['CTV01'][1]}").ma == 404, "không thấy tin riêng của cộng tác viên khác")
k(c.get(f"/ctv/{bon['CTV04'][0]}/tin-nhan").ma == 404, "không xem được khách của shop khác")
for ten, id_ in [(t.nguoi.ten_dang_nhap, t.id) for t in db.scalars(select(ThanhVien).where(ThanhVien.trang_thai == "ngung"))]:
    db.remove()
    x = Khach(app)
    x.dang_nhap(ten, ten)
    k(x.get(f"/ctv/{id_}/tin-nhan").ma == 404 and "Khách của" not in x.get("/").chu, "đã ngừng thì không xem được: " + ten)
db.remove()
for t, x in ai.items():
    k(x.get("/khong-co-trang-nay").ma == 404 and "Không tìm thấy trang" in x.chu, f"{t} gõ sai địa chỉ {x.ma}")
# chủ shop: vào thẳng Tổng quan, không còn tin nhắn, báo cáo riêng, cài đặt
L = ai["lananh"]
k(L.get("/").url == f"/shop/{gia_tri['ma']}", "chủ shop vào " + L.url)
for u in ("/", "/thong-bao", "/toi", "/toi/mat-khau", "/toi/xac-thuc"):
    L.get(u)
    k(all(f'href="/shop/{gia_tri["ma"]}{x}"' in L.chu for x in ("", "/don", "/san-pham", "/ctv", "/hoa-hong", "/chi-tra")), "menu chủ shop thiếu mục ở " + u)
    k(not re.search(r"/tin-nhan|/tin-truyen-thong|/bao-cao|/cai-dat|/tuan-thu", L.chu), "chủ shop còn lối vào trang đã bỏ ở " + u)
for u in ("tin-nhan", f"tin-nhan/{gia_tri['khach_id']}", "tin-truyen-thong", "bao-cao", "cai-dat"):
    k(L.get(f"/shop/{gia_tri['ma']}/{u}").ma == 404, "trang đã bỏ còn mở được: " + u)
# tuân thủ: chỉ thấy màn hình kiểm duyệt
x = ai["tuanthu"]
k(x.get("/").url == "/tuan-thu/" and not re.search(r'href="/(shop|ctv|oa|don)', x.chu), "tuân thủ vào " + x.url)
k("tuan-thu" not in "".join(ai[t].get("/").chu + ai[t].get("/toi").chu for t in ("mint", "ctv03", "khach01")), "vai khác thấy lối vào kiểm duyệt")
k(x.get("/mo-shop").url == "/toi", "tuân thủ mở shop " + x.url)
for duoi in ("nhat-ky.csv", "tiep-thi.csv"):
    t = x.get("/tuan-thu/" + duoi).chu
    k(t.startswith("\ufeff") and "Anh Tuấn" not in t and "khach0" not in t and len(t.splitlines()) > 5, "file trích xuất " + duoi)

# CSRF, tiêu đề bảo mật, chuyển hướng ra ngoài
k(ai["lananh"].c.post(f"/shop/{gia_tri['ma']}/tua-ngay", data={"ngay": "1"}).status_code == 400, "thiếu CSRF")
r = ai["lananh"].c.get("/")
k("frame-ancestors 'none'" in r.headers["Content-Security-Policy"] and "noindex" in r.headers["X-Robots-Tag"], "tiêu đề bảo mật")
ck = Khach(app).c.get("/dang-nhap").headers["Set-Cookie"]
k("HttpOnly" in ck and "SameSite=Lax" in ck, "cookie " + ck)
for x in ("https://evil.example", "//evil.example", "/\\evil.example", "/%09/evil.example"):
    r = ai["mint"].c.get("/dang-nhap", query_string={"tiep": x})
    k("evil" not in r.headers["Location"] or r.headers["Location"].startswith("/%"), f"chuyển hướng {x} -> {r.headers['Location']}")
db.remove()
k.xong(f"({so} lượt thử địa chỉ)")
