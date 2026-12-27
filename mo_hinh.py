"""Bảng dữ liệu. Giờ lưu theo giờ Việt Nam, tiền lưu bằng số nguyên (đồng)."""
import os
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from sqlalchemy import (BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String,
                        Text, UniqueConstraint, create_engine, event)
from sqlalchemy.orm import DeclarativeBase, Mapped, deferred, mapped_column, relationship, scoped_session, sessionmaker


def gio_vn():
    return (datetime.now(timezone.utc) + timedelta(hours=7)).replace(tzinfo=None, microsecond=0)


class Base(DeclarativeBase):
    type_annotation_map = {int: Integer, str: String(200), datetime: DateTime, float: Float, bool: Boolean}


def khoa_ngoai(cot, **k):
    return mapped_column(ForeignKey(cot), index=True, **k)


class NguoiDung(Base):
    __tablename__ = "nguoi_dung"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten_dang_nhap: Mapped[str] = mapped_column(String(30), unique=True)
    mat_khau: Mapped[str]
    ten: Mapped[str] = mapped_column(String(60))
    phien: Mapped[int] = mapped_column(default=0)       # tăng lên khi đổi mật khẩu để đăng xuất các máy khác
    tao_luc: Mapped[datetime] = mapped_column(default=gio_vn)


class Shop(Base):
    __tablename__ = "shop"
    id: Mapped[int] = mapped_column(primary_key=True)
    ma: Mapped[str] = mapped_column(String(40), unique=True)
    ten: Mapped[str] = mapped_column(String(60))
    nganh_hang: Mapped[str] = mapped_column(String(40))
    mo_ta: Mapped[str] = mapped_column(Text, default="")
    chu_id: Mapped[int] = khoa_ngoai("nguoi_dung.id")
    ngay_demo: Mapped[datetime | None]                  # chỉ shop mẫu có, để tua ngày khi trình bày
    tao_luc: Mapped[datetime] = mapped_column(default=gio_vn)
    chu: Mapped[NguoiDung] = relationship()

    def bay_gio(self):
        return self.ngay_demo or gio_vn()


class SanPham(Base):
    __tablename__ = "san_pham"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    ten: Mapped[str] = mapped_column(String(120))
    mo_ta: Mapped[str] = mapped_column(Text, default="")
    gia: Mapped[int] = mapped_column(BigInteger)
    gia_von: Mapped[int] = mapped_column(BigInteger)
    ton_kho: Mapped[int]
    dang_ban: Mapped[bool] = mapped_column(default=True)
    co_anh: Mapped[int] = mapped_column(default=0)      # số lần đổi ảnh, 0 là chưa có
    anh: Mapped[bytes | None] = deferred(mapped_column(LargeBinary))
    shop: Mapped[Shop] = relationship()


class BieuHoaHong(Base):
    """Biểu hoa hồng không sửa được sau khi tạo; muốn đổi thì tạo biểu mới rồi gán từ kỳ sau."""
    __tablename__ = "bieu_hoa_hong"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    ten: Mapped[str] = mapped_column(String(60))
    ngung: Mapped[bool] = mapped_column(default=False)
    bac: Mapped[list["Bac"]] = relationship(order_by="Bac.moc", cascade="all, delete-orphan")

    def bang(self):
        return [(b.moc, b.ty_le) for b in self.bac]


class Bac(Base):
    __tablename__ = "bac"
    id: Mapped[int] = mapped_column(primary_key=True)
    bieu_id: Mapped[int] = khoa_ngoai("bieu_hoa_hong.id")
    moc: Mapped[int] = mapped_column(BigInteger)
    ty_le: Mapped[float]


class ThanhVien(Base):
    """Một người làm CTV cho một shop."""
    __tablename__ = "thanh_vien"
    __table_args__ = (UniqueConstraint("shop_id", "nguoi_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi_id: Mapped[int] = khoa_ngoai("nguoi_dung.id")
    ma: Mapped[str] = mapped_column(String(20), unique=True)
    trang_thai: Mapped[str] = mapped_column(String(10))  # moi: được mời, xin: chờ duyệt, dang, ngung, tu_choi
    dong_y_luc: Mapped[datetime | None]
    ngung_luc: Mapped[datetime | None]
    nguoi: Mapped[NguoiDung] = relationship()
    shop: Mapped[Shop] = relationship()


class ApDung(Base):
    """Biểu hoa hồng áp dụng từ một kỳ. thanh_vien_id rỗng là mặc định của shop; bieu_id rỗng là quay về mặc định."""
    __tablename__ = "ap_dung"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    thanh_vien_id: Mapped[int | None] = khoa_ngoai("thanh_vien.id")
    bieu_id: Mapped[int | None] = khoa_ngoai("bieu_hoa_hong.id")
    tu_ky: Mapped[str] = mapped_column(String(7))
    bieu: Mapped[BieuHoaHong | None] = relationship()


class ThamSo(Base):
    """Thời gian giữ, cơ sở tính (1: sau phí MDR) và ngưỡng cảnh báo, áp dụng từ một kỳ."""
    __tablename__ = "tham_so"
    __table_args__ = (UniqueConstraint("shop_id", "tu_ky"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    tu_ky: Mapped[str] = mapped_column(String(7))
    so_ngay_giu: Mapped[int]
    delta: Mapped[int]
    theta: Mapped[float]


class DonHang(Base):
    __tablename__ = "don_hang"
    id: Mapped[int] = mapped_column(primary_key=True)
    ma: Mapped[str] = mapped_column(String(20), unique=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi_mua_id: Mapped[int | None] = khoa_ngoai("nguoi_dung.id")
    thanh_vien_id: Mapped[int | None] = khoa_ngoai("thanh_vien.id")
    ghi_chu_nguon: Mapped[str] = mapped_column(default="")
    gia_tri: Mapped[int] = mapped_column(BigInteger)
    gia_von: Mapped[int] = mapped_column(BigInteger)
    da_hoan: Mapped[int] = mapped_column(BigInteger, default=0)
    phuong_thuc: Mapped[str] = mapped_column(String(20), default="")
    mdr: Mapped[float] = mapped_column(default=0.0)
    thanh_toan: Mapped[str] = mapped_column(String(10), default="cho")   # cho, xong, loi
    da_giao: Mapped[bool] = mapped_column(default=False)
    tao_luc: Mapped[datetime]
    tra_luc: Mapped[datetime | None]
    ky: Mapped[str | None] = mapped_column(String(7))
    dong: Mapped[list["DongDon"]] = relationship()
    shop: Mapped[Shop] = relationship()
    thanh_vien: Mapped[ThanhVien | None] = relationship()
    hoan: Mapped[list["HoanTien"]] = relationship(order_by="HoanTien.luc")


class DongDon(Base):
    __tablename__ = "dong_don"
    id: Mapped[int] = mapped_column(primary_key=True)
    don_id: Mapped[int] = khoa_ngoai("don_hang.id")
    san_pham_id: Mapped[int] = khoa_ngoai("san_pham.id")
    ten: Mapped[str] = mapped_column(String(120))
    so_luong: Mapped[int]
    don_gia: Mapped[int] = mapped_column(BigInteger)


class HoanTien(Base):
    __tablename__ = "hoan_tien"
    id: Mapped[int] = mapped_column(primary_key=True)
    don_id: Mapped[int] = khoa_ngoai("don_hang.id")
    so_tien: Mapped[int] = mapped_column(BigInteger)
    luc: Mapped[datetime]


class YeuCauHoan(Base):
    __tablename__ = "yeu_cau_hoan"
    id: Mapped[int] = mapped_column(primary_key=True)
    don_id: Mapped[int] = khoa_ngoai("don_hang.id")
    ly_do: Mapped[str] = mapped_column(String(300))
    trang_thai: Mapped[str] = mapped_column(String(10), default="cho")   # cho, xong, tu_choi
    luc: Mapped[datetime]
    don: Mapped[DonHang] = relationship()


class ChiTra(Base):
    __tablename__ = "chi_tra"
    __table_args__ = (UniqueConstraint("thanh_vien_id", "ky"),)          # mỗi kỳ chỉ chi một lần
    id: Mapped[int] = mapped_column(primary_key=True)
    thanh_vien_id: Mapped[int] = khoa_ngoai("thanh_vien.id")
    ky: Mapped[str] = mapped_column(String(7))
    so_tien: Mapped[int] = mapped_column(BigInteger)
    luc: Mapped[datetime]


class ThongBao(Base):
    __tablename__ = "thong_bao"
    id: Mapped[int] = mapped_column(primary_key=True)
    nguoi_id: Mapped[int] = khoa_ngoai("nguoi_dung.id")
    shop_id: Mapped[int | None] = khoa_ngoai("shop.id")
    tieu_de: Mapped[str] = mapped_column(String(120))
    noi_dung: Mapped[str] = mapped_column(Text, default="")
    lien_ket: Mapped[str] = mapped_column(default="")
    da_doc: Mapped[bool] = mapped_column(default=False)
    luc: Mapped[datetime]


class NhatKy(Base):
    __tablename__ = "nhat_ky"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi: Mapped[str] = mapped_column(String(60))
    viec: Mapped[str] = mapped_column(String(120))
    cu: Mapped[str] = mapped_column(Text, default="")
    moi: Mapped[str] = mapped_column(Text, default="")
    luc: Mapped[datetime]


class LanThu(Base):
    """Đếm đăng nhập sai và đăng ký, khóa đã được băm nên không lưu địa chỉ mạng thật."""
    __tablename__ = "lan_thu"
    id: Mapped[int] = mapped_column(primary_key=True)
    khoa: Mapped[str] = mapped_column(String(64), index=True)
    luc: Mapped[datetime] = mapped_column(default=gio_vn)


phien = scoped_session(sessionmaker(expire_on_commit=False))
dang_ghi = ContextVar("dang_ghi", default=True)         # SQLite: yêu cầu có ghi thì giữ khóa ghi ngay từ đầu


def ket_noi(url=None):
    url = url or os.environ.get("DATABASE_URL") or "sqlite:///" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "split_pay.db")
    for dau in ("postgres://", "postgresql://"):
        if url.startswith(dau):
            url = "postgresql+psycopg2://" + url[len(dau):]
    if url.startswith("sqlite"):
        may = create_engine(url, connect_args={"timeout": 15})

        @event.listens_for(may, "connect")
        def _(k, _r):
            k.isolation_level = None
            k.execute("PRAGMA foreign_keys=ON")
            k.execute("PRAGMA journal_mode=WAL")

        @event.listens_for(may, "begin")
        def _bat_dau(k):
            k.exec_driver_sql("BEGIN IMMEDIATE" if dang_ghi.get() else "BEGIN")
    else:                                               # Neon tự ngủ nên phải thử kết nối trước khi dùng
        may = create_engine(url, pool_pre_ping=True, pool_recycle=240, pool_size=4, max_overflow=2)
    phien.remove()
    phien.configure(bind=may)
    return may
