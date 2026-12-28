"""Công cụ nhỏ cho kiểm thử: mỗi file chạy trên một cơ sở dữ liệu tạm riêng.

Mặc định dùng SQLite trong thư mục tạm. Đặt KIEM_THU_DB để chạy trên PostgreSQL tạm (dữ liệu trong đó sẽ bị xóa).
"""
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
os.environ.pop("DATABASE_URL", None)
os.environ["SECRET_KEY"] = "khoa-chi-dung-khi-kiem-thu"
os.environ.pop("MA_MOI", None)


class Kiem:
    def __init__(self, ten):
        self.ten, self.dat, self.hong = ten, 0, []

    def __call__(self, dung, mo_ta):
        if dung:
            self.dat += 1
        else:
            self.hong.append(mo_ta)

    def xong(self, them=""):
        for x in self.hong[:25]:
            print("  HỎNG:", x)
        print(f"{self.ten}: đạt {self.dat}, hỏng {len(self.hong)} {them}")
        sys.exit(bool(self.hong))


def app_tam():
    from app import tao_app
    from mo_hinh import Base, ket_noi
    url = os.environ.get("KIEM_THU_DB") or "sqlite:///" + str(Path(tempfile.mkdtemp()) / "thu.db")
    if "KIEM_THU_DB" in os.environ:
        assert "127.0.0.1" in url or "localhost" in url, "Chỉ kiểm thử trên PostgreSQL ở máy này"
        Base.metadata.drop_all(ket_noi(url))
    return tao_app(url)


class Khach:
    """Trình duyệt giả: giữ cookie, tự gửi mã CSRF, tự theo chuyển hướng."""

    def __init__(self, app):
        self.c = app.test_client()

    def get(self, u):
        r = self.c.get(u, follow_redirects=True)
        self.chu, self.ma, self.url = r.get_data(as_text=True), r.status_code, r.request.full_path.rstrip("?")
        return self

    def post(self, u, tu=None, **d):
        self.get(tu or "/dang-nhap")
        with self.c.session_transaction() as s:
            csrf = s.setdefault("csrf", "x" * 32)
        r = self.c.post(u, data={"csrf": csrf, **d}, follow_redirects=True, content_type="multipart/form-data" if "anh" in d else None,
                        headers={"Referer": "http://localhost" + tu} if tu else None)
        self.chu, self.ma, self.url = r.get_data(as_text=True), r.status_code, r.request.full_path.rstrip("?")
        return self

    def bao(self):
        return " | ".join(re.findall(r'<p class="bao [a-z]+" role="\w+">(.*?)</p>', self.chu))

    def dang_ky(self, ten, hien="Bạn Thử", mk="matkhau123"):
        return self.post("/dang-ky", "/dang-ky", ten=ten, ten_hien_thi=hien, mat_khau=mk, nhap_lai=mk)

    def dang_nhap(self, ten, mk):
        return self.post("/dang-nhap", "/dang-nhap", ten=ten, mat_khau=mk)


def link(app, ma_ctv, sp=None):
    """Link giới thiệu có chữ ký, dạng đường dẫn trong web."""
    from mo_hinh import ThanhVien, phien as db
    from sqlalchemy import select
    from trang.chung import link_ctv
    with app.test_request_context():
        u = link_ctv(db.scalar(select(ThanhVien).where(ThanhVien.ma == ma_ctv)), sp).removeprefix("http://localhost")
    db.remove()
    return u


CHINH_SACH = {"so_ngay_giu": "7", "ngay_chi": "5", "theta": "10", "delta": "1", "thue": "none"}
