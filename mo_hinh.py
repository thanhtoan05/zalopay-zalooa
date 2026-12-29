"""Bảng dữ liệu. Giờ lưu theo giờ Việt Nam, tiền lưu bằng số nguyên (đồng)."""
import os
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from sqlalchemy import (BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String,
                        Text, UniqueConstraint, create_engine, event, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, deferred, mapped_column, relationship, scoped_session, sessionmaker

from tai_chinh import CoDinh


def gio_vn():
    return (datetime.now(timezone.utc) + timedelta(hours=7)).replace(tzinfo=None, microsecond=0)


class Base(DeclarativeBase):
    type_annotation_map = {int: Integer, str: String(200), datetime: DateTime, float: Float, bool: Boolean}


def khoa_ngoai(cot, **k):
    return mapped_column(ForeignKey(cot), index=True, **k)


def cot_moi(kieu, mac_dinh):
    """Cột thêm sau: có giá trị mặc định ở cơ sở dữ liệu để di_tru.py thêm được vào bảng đã có dữ liệu."""
    chu = str(mac_dinh).lower() if isinstance(mac_dinh, (bool, int, float)) else f"'{mac_dinh}'"
    return mapped_column(kieu, default=mac_dinh, server_default=text(chu))


class NguoiDung(Base):
    __tablename__ = "nguoi_dung"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten_dang_nhap: Mapped[str] = mapped_column(String(30), unique=True)
    mat_khau: Mapped[str]
    ten: Mapped[str] = mapped_column(String(60))
    phien: Mapped[int] = mapped_column(default=0)       # tăng lên khi đổi mật khẩu để đăng xuất các máy khác
    tao_luc: Mapped[datetime] = mapped_column(default=gio_vn)
    vai: Mapped[str] = cot_moi(String(10), "")          # tuan_thu: bộ phận tuân thủ, chỉ cấp bằng dòng lệnh
    xac_thuc_luc: Mapped[datetime | None]               # xác thực danh tính mô phỏng, chỉ lưu kết quả và thời điểm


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
    tu_chi: Mapped[bool] = cot_moi(Boolean, False)      # tự chi hoa hồng khi đến ngày
    tu_chi_ngay: Mapped[str] = cot_moi(String(10), "")  # ngày kiểm tra tự chi gần nhất
    mdr: Mapped[str] = cot_moi(String(300), "")         # phí theo phương thức (JSON), rỗng là mức mặc định
    mdr_hoan: Mapped[bool] = cot_moi(Boolean, False)    # phí có được trả lại khi hoàn tiền không
    thu_hoi: Mapped[bool] = cot_moi(Boolean, True)      # hàng hoàn có nhập lại kho, thu hồi giá vốn không
    chu: Mapped[NguoiDung] = relationship()

    @property
    def xac_thuc(self):
        """Dấu tích của Official Account. Trong bản mô phỏng, chỉ các shop mẫu được coi là đã xác thực."""
        return self.ngay_demo is not None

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
    nhom_hang: Mapped[str] = cot_moi(String(40), "")
    giay_to: Mapped[str] = cot_moi(String(300), "")     # số giấy phép, chứng nhận do shop khai
    co_gia_von: Mapped[bool] = cot_moi(Boolean, True)
    duyet: Mapped[str] = cot_moi(String(10), "nhap")    # nhap, cho, bo_sung, dat, tu_choi, go
    bi_go: Mapped[bool] = cot_moi(Boolean, False)       # đã bị gỡ vì vi phạm và chưa được duyệt lại: không bán ở đâu cả
    ly_do: Mapped[str] = cot_moi(String(300), "")
    shop: Mapped[Shop] = relationship()


class ChuongTrinh(Base):
    """Chương trình cộng tác viên của một shop. cho: chưa có sản phẩm đạt; khoa: bộ phận tuân thủ khóa."""
    __tablename__ = "chuong_trinh"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    ma: Mapped[str] = mapped_column(String(20), unique=True)
    ten: Mapped[str] = mapped_column(String(60))
    trang_thai: Mapped[str] = mapped_column(String(10), default="cho")   # cho, dang, ngung, khoa
    ly_do: Mapped[str] = mapped_column(String(300), default="")
    tao_luc: Mapped[datetime]
    shop: Mapped[Shop] = relationship()
    san_pham: Mapped[list[SanPham]] = relationship(secondary="san_pham_ct", order_by=SanPham.id, viewonly=True)

    def dat(self):
        """Sản phẩm mở được qua link."""
        return [p for p in self.san_pham if p.duyet == "dat" and p.dang_ban]


class SanPhamCT(Base):
    __tablename__ = "san_pham_ct"
    chuong_trinh_id: Mapped[int] = mapped_column(ForeignKey("chuong_trinh.id"), primary_key=True)
    san_pham_id: Mapped[int] = mapped_column(ForeignKey("san_pham.id"), primary_key=True)


class BieuHoaHong(Base):
    """Biểu hoa hồng không sửa được sau khi tạo; muốn đổi thì tạo biểu mới rồi gán từ kỳ sau."""
    __tablename__ = "bieu_hoa_hong"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    ten: Mapped[str] = mapped_column(String(60))
    ngung: Mapped[bool] = mapped_column(default=False)
    co_dinh: Mapped[int] = cot_moi(BigInteger, 0)       # số tiền mỗi đơn; 0 là tính theo tỷ lệ trong bảng bac
    bac: Mapped[list["Bac"]] = relationship(order_by="Bac.moc", cascade="all, delete-orphan")

    def bang(self):
        return CoDinh(self.co_dinh) if self.co_dinh else [(b.moc, b.ty_le) for b in self.bac]


class Bac(Base):
    __tablename__ = "bac"
    id: Mapped[int] = mapped_column(primary_key=True)
    bieu_id: Mapped[int] = khoa_ngoai("bieu_hoa_hong.id")
    moc: Mapped[int] = mapped_column(BigInteger)
    ty_le: Mapped[float]


class ThanhVien(Base):
    """Một người làm CTV trong một chương trình."""
    __tablename__ = "thanh_vien"
    __table_args__ = (UniqueConstraint("chuong_trinh_id", "nguoi_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi_id: Mapped[int] = khoa_ngoai("nguoi_dung.id")
    ma: Mapped[str] = mapped_column(String(20), unique=True)
    trang_thai: Mapped[str] = mapped_column(String(10))  # moi: được mời, xin: chờ duyệt, dang, ngung, tu_choi
    dong_y_luc: Mapped[datetime | None]
    ngung_luc: Mapped[datetime | None]
    chuong_trinh_id: Mapped[int | None] = khoa_ngoai("chuong_trinh.id")
    ngung_boi: Mapped[str] = cot_moi(String(10), "")    # shop hoặc ctv
    chuong_trinh: Mapped[ChuongTrinh] = relationship()
    nguoi: Mapped[NguoiDung] = relationship()
    shop: Mapped[Shop] = relationship()


class DongY(Base):
    """Từng lần cộng tác viên đồng ý: dieu_khoan hoặc du_lieu. Chỉ thêm, không sửa."""
    __tablename__ = "dong_y"
    id: Mapped[int] = mapped_column(primary_key=True)
    thanh_vien_id: Mapped[int] = khoa_ngoai("thanh_vien.id")
    loai: Mapped[str] = mapped_column(String(12))
    phien_ban: Mapped[str] = mapped_column(String(20))
    luc: Mapped[datetime]


class ApDung(Base):
    """Biểu hoa hồng áp dụng từ một kỳ. thanh_vien_id rỗng là mặc định của chương trình; bieu_id rỗng là quay về mặc định."""
    __tablename__ = "ap_dung"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    thanh_vien_id: Mapped[int | None] = khoa_ngoai("thanh_vien.id")
    bieu_id: Mapped[int | None] = khoa_ngoai("bieu_hoa_hong.id")
    tu_ky: Mapped[str] = mapped_column(String(7))
    chuong_trinh_id: Mapped[int | None] = khoa_ngoai("chuong_trinh.id")
    bieu: Mapped[BieuHoaHong | None] = relationship()


class ThamSo(Base):
    """Tham số của một chương trình, áp dụng từ một kỳ. delta = 1: tính hoa hồng sau phí MDR."""
    __tablename__ = "tham_so"
    __table_args__ = (UniqueConstraint("chuong_trinh_id", "tu_ky"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    tu_ky: Mapped[str] = mapped_column(String(7))
    so_ngay_giu: Mapped[int]
    delta: Mapped[int]
    theta: Mapped[float]
    chuong_trinh_id: Mapped[int | None] = khoa_ngoai("chuong_trinh.id")
    ngay_chi: Mapped[int] = cot_moi(Integer, 5)         # chi vào ngày này của tháng sau
    thue: Mapped[str] = cot_moi(String(10), "none")     # none: tắt, withhold: khấu trừ
    thue_suat: Mapped[float] = cot_moi(Float, 0.0)
    thue_nguong: Mapped[int] = cot_moi(BigInteger, 0)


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
    thanh_toan: Mapped[str] = mapped_column(String(10), default="cho")   # cho, xong, loi, huy
    da_giao: Mapped[bool] = mapped_column(default=False)
    tao_luc: Mapped[datetime]
    tra_luc: Mapped[datetime | None]
    ky: Mapped[str | None] = mapped_column(String(7))
    co_gia_von: Mapped[bool] = cot_moi(Boolean, True)
    mdr_hoan: Mapped[bool] = cot_moi(Boolean, False)    # chính sách lúc thanh toán, đổi sau không ảnh hưởng đơn cũ
    thu_hoi: Mapped[bool] = cot_moi(Boolean, True)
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


class DieuChinh(Base):
    """Hoa hồng thay đổi do một khoản hoàn, ghi lúc hoàn. Chỉ thêm, không sửa."""
    __tablename__ = "dieu_chinh"
    id: Mapped[int] = mapped_column(primary_key=True)
    hoan_id: Mapped[int] = mapped_column(ForeignKey("hoan_tien.id"), unique=True)
    don_id: Mapped[int] = khoa_ngoai("don_hang.id")
    thanh_vien_id: Mapped[int] = khoa_ngoai("thanh_vien.id")
    ky: Mapped[str] = mapped_column(String(7))
    can_tru: Mapped[bool]                               # sai: hoàn trong thời gian giữ, chỉ tính lại
    hh_truoc: Mapped[int] = mapped_column(BigInteger)
    hh_sau: Mapped[int] = mapped_column(BigInteger)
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
    so_tien: Mapped[int] = mapped_column(BigInteger)    # trước thuế
    luc: Mapped[datetime]
    thue: Mapped[int] = cot_moi(BigInteger, 0)
    tu_dong: Mapped[bool] = cot_moi(Boolean, False)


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


class QuanTam(Base):
    """Khách quan tâm Official Account. Web không còn nút Quan tâm; bảng giữ dữ liệu cũ và dữ liệu mẫu."""
    __tablename__ = "quan_tam"
    __table_args__ = (UniqueConstraint("shop_id", "nguoi_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi_id: Mapped[int] = khoa_ngoai("nguoi_dung.id")
    luc: Mapped[datetime]


class BaiViet(Base):
    """Tin quảng cáo của bản cũ. Web không tạo và không hiện nữa; giữ bảng để đọc được dữ liệu đã nạp trước đây."""
    __tablename__ = "bai_viet"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    san_pham_id: Mapped[int | None] = khoa_ngoai("san_pham.id")     # lấy ảnh sản phẩm làm ảnh bìa
    tieu_de: Mapped[str] = mapped_column(String(100))
    noi_dung: Mapped[str] = mapped_column(Text)
    luc: Mapped[datetime]
    san_pham: Mapped[SanPham | None] = relationship()


class TinNhan(Base):
    """Tin trong khung chat giữa một khách và một shop. Có don_id là tin giao dịch, có bai_id là tin quảng cáo của bản cũ, không hiện nữa."""
    __tablename__ = "tin_nhan"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi_id: Mapped[int] = khoa_ngoai("nguoi_dung.id")
    tu_shop: Mapped[bool]
    don_id: Mapped[int | None] = khoa_ngoai("don_hang.id")
    bai_id: Mapped[int | None] = khoa_ngoai("bai_viet.id")
    tieu_de: Mapped[str] = mapped_column(String(100), default="")
    noi_dung: Mapped[str] = mapped_column(Text, default="")
    da_doc: Mapped[bool] = mapped_column(default=False)
    luc: Mapped[datetime]
    don: Mapped[DonHang | None] = relationship()
    bai: Mapped[BaiViet | None] = relationship()


class NhatKy(Base):
    __tablename__ = "nhat_ky"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    nguoi: Mapped[str] = mapped_column(String(60))
    viec: Mapped[str] = mapped_column(String(120))
    cu: Mapped[str] = mapped_column(Text, default="")
    moi: Mapped[str] = mapped_column(Text, default="")
    luc: Mapped[datetime]


class KiemDuyet(Base):
    """Nhật ký kiểm duyệt và gỡ link. Chỉ thêm, không sửa, không xóa."""
    __tablename__ = "kiem_duyet"
    id: Mapped[int] = mapped_column(primary_key=True)
    shop_id: Mapped[int] = khoa_ngoai("shop.id")
    san_pham_id: Mapped[int | None] = khoa_ngoai("san_pham.id")
    chuong_trinh_id: Mapped[int | None] = khoa_ngoai("chuong_trinh.id")
    nguoi: Mapped[str] = mapped_column(String(60))
    viec: Mapped[str] = mapped_column(String(12))       # gui, bo_sung, dat, tu_choi, go, khoa, mo_khoa, khieu_nai, ra_soat
    can_cu: Mapped[str] = mapped_column(String(120), default="")
    ly_do: Mapped[str] = mapped_column(Text, default="")
    noi_dung: Mapped[str] = mapped_column(Text, default="")     # thông tin sản phẩm tại thời điểm đó
    luc: Mapped[datetime]
    shop: Mapped[Shop] = relationship()
    san_pham: Mapped[SanPham | None] = relationship()
    chuong_trinh: Mapped[ChuongTrinh | None] = relationship()


class DanhMucCam(Base):
    """Từ khóa để hệ thống gợi ý cho người duyệt. nhom là khóa trong kiem_duyet.NHOM."""
    __tablename__ = "danh_muc_cam"
    id: Mapped[int] = mapped_column(primary_key=True)
    nhom: Mapped[str] = mapped_column(String(12))
    tu_khoa: Mapped[str] = mapped_column(String(60), unique=True)
    nguoi: Mapped[str] = mapped_column(String(60))
    luc: Mapped[datetime]


@event.listens_for(phien_lop := sessionmaker(expire_on_commit=False), "before_flush")
def _chi_them(s, *_):
    """Các bảng dấu vết chỉ được thêm bản ghi mới."""
    sai = [x for x in list(s.deleted) + [y for y in s.dirty if s.is_modified(y)] if isinstance(x, (KiemDuyet, NhatKy, DongY, DieuChinh, HoanTien))]
    if sai:
        raise RuntimeError(f"Không được sửa hoặc xóa bản ghi {type(sai[0]).__tablename__}.")


class LanThu(Base):
    """Đếm đăng nhập sai và đăng ký, khóa đã được băm nên không lưu địa chỉ mạng thật."""
    __tablename__ = "lan_thu"
    id: Mapped[int] = mapped_column(primary_key=True)
    khoa: Mapped[str] = mapped_column(String(64), index=True)
    luc: Mapped[datetime] = mapped_column(default=gio_vn)


phien = scoped_session(phien_lop)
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
