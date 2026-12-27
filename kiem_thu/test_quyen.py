"""Mỗi địa chỉ được thử bằng: chưa đăng nhập, khách, cộng tác viên, chủ shop khác, chủ shop đúng."""
import re

from chung import Khach, Kiem, app_tam

import nap_du_lieu
from mo_hinh import BieuHoaHong, DonHang, SanPham, Shop, ThanhVien, phien as db
from sqlalchemy import select

k = Kiem("quyền")
app = app_tam()
tk = {t: m for _, t, m in nap_du_lieu.nap(noi=lambda *_: 0)}


def vao(t):
    c = Khach(app)
    c.dang_nhap(t, tk[t])
    k("Đăng nhập" not in c.chu, "đăng nhập " + t)
    return c


ai = {t: vao(t) for t in ("lananh", "mint", "ctv03", "ctv04", "khach01")}
ai["nguoi_la"] = Khach(app)
s = db.scalar(select(Shop).where(Shop.ma == "my-pham-lan-anh"))
lay = lambda b, *d: db.scalar(select(b).where(b.shop_id == s.id, *d).limit(1))
tv, sp, bieu = lay(ThanhVien, ThanhVien.ma == "CTV03"), lay(SanPham), lay(BieuHoaHong)
don = lay(DonHang, DonHang.thanh_vien_id == tv.id)
gia_tri = {"ma": s.ma, "ma_don": don.ma, "tv_id": tv.id, "id_": sp.id}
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
    if nhom == "shop" and r.endpoint != "shop.mo_shop":
        dung = "lananh"
    elif nhom == "ctv" and "tv_id" in r.arguments:
        dung = "ctv03"
    elif r.endpoint in ("mua_hang.don", "mua_hang.thanh_toan", "mua_hang.xin_hoan"):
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
            c.get(u) if cach == "GET" else c.post(u, viec="ngung", ngay="7", so_tien="1000", ten="x", dong_y="1", nguon="QR", ly_do="x")
            if t == dung:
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
L.post(f"/shop/{gia_tri['ma']}/hoa-hong", f"/shop/{gia_tri['ma']}/hoa-hong", viec="mac_dinh", bieu=ids["BieuHoaHong"])
k("không tồn tại" in L.bao(), "gán biểu của shop khác: " + L.bao())

# cộng tác viên không thấy người mua, giá vốn, cộng tác viên khác
c = ai["ctv03"]
for duoi in ("", "/link", "/chi-tra", "/chinh-sach"):
    c.get(f"/ctv/{gia_tri['tv_id']}{duoi}")
    k(c.ma == 200 and not re.search(r"Anh Tuấn|khach01|[Gg]iá vốn|CTV0[124-9]|CTV1", c.chu), "lộ dữ liệu ở trang ctv" + duoi)
    k("/shop/" not in c.chu, "trang ctv có đường dẫn quản lý shop")
for u in ("/", "/s/" + gia_tri["ma"], f"/sp/{gia_tri['id_']}", "/don", "/don/" + ma_mua, "/thong-bao"):
    kh.get(u)
    k(not re.search(r"[Gg]iá vốn|CTV\d|/shop/", kh.chu), "lộ dữ liệu ở trang khách " + u)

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
