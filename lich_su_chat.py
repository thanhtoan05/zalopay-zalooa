"""Tạo lịch sử chat mô phỏng khớp với các đơn hàng mẫu.

Bộ dữ liệu gốc không ghi người mua, nên mỗi đơn được gán cho một khách mô phỏng. Tin giao dịch lấy đúng mã đơn, số tiền,
thời điểm thanh toán và hoàn tiền của đơn. Phần hỏi đáp là lời thoại viết sẵn. Chạy lại luôn ra cùng một kết quả.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path
from random import Random

from sqlalchemy import func, select

from mo_hinh import BaiViet, DonHang, NguoiDung, QuanTam, SanPham, Shop, ThanhVien, TinNhan, phien as db
from nghiep_vu import TIN_DA_GIAO, TIN_DA_TRA, gui_bai, tin_hoan
from trang.tai_khoan import bam

TAO_LUC = datetime(2026, 9, 1)                          # dấu nhận ra tài khoản mẫu
TEN_KHACH = ["Anh Tuấn", "Thảo Vy", "Hoài Nam", "Bích Ngọc", "Trung Kiên", "Lan Chi", "Mỹ Duyên", "Quang Huy", "Kim Oanh", "Hồng Nhung",
             "Việt Dũng", "Thu Trang", "Diễm My", "Hữu Phước", "Cẩm Tú", "Nhật Hạ", "Tuấn Kiệt", "Yến Nhi", "Xuân Mai", "Thành Đạt"]
CHUNG = [("Mình trả bằng ví ZaloPay được không shop?", "Dạ được ạ, bạn chọn ở bước thanh toán nhé."),
         ("Đặt hôm nay thì khi nào giao vậy shop?", "Dạ khoảng 1 đến 2 ngày ạ."),
         ("Shop gói kỹ giúp mình nhé, mình mua tặng.", "Dạ shop gói cẩn thận cho mình ạ.")]
MUA_LAI = ("Mình mua thêm lần nữa nha shop.", "Dạ cảm ơn bạn đã quay lại ạ.")
HOI = {"my-pham-lan-anh": [("Da mình hơi khô, dùng loại nào hợp shop?", "Dạ bạn tham khảo bộ dưỡng ẩm da mặt, có đủ sữa rửa mặt, nước cân bằng và kem dưỡng ạ."),
                           ("Kem chống nắng dùng cho mặt được không shop?", "Dạ được ạ, tuýp 50 ml dùng cho mặt."),
                           ("Son dưỡng màu gì vậy shop?", "Dạ màu hồng đất ạ."),
                           ("Shop còn hàng không ạ?", "Dạ còn ạ, bạn bấm Xem hàng để đặt nhé.")],
       "thoi-trang-mint": [("Áo khoác có size M không shop?", "Dạ có đủ size S, M, L ạ."),
                           ("Chân váy dài bao nhiêu vậy shop?", "Dạ dài 75 cm, cạp chun ạ."),
                           ("Túi vải có khóa kéo không shop?", "Dạ có khóa kéo ạ."),
                           ("Hàng có sẵn hay phải đặt trước ạ?", "Dạ hàng có sẵn, bạn đặt là shop chuẩn bị luôn.")],
       "gia-dung-nhat-minh": [("Đồ bên shop bảo hành bao lâu?", "Dạ bảo hành 12 tháng ạ."),
                              ("Nồi chiên có tháo lòng ra rửa được không shop?", "Dạ lòng nồi tháo rời được ạ."),
                              ("Ấm siêu tốc có tự ngắt không shop?", "Dạ nước sôi là ấm tự ngắt ạ."),
                              ("Đèn bàn chỉnh được mấy mức sáng?", "Dạ ba mức ạ, cổ đèn xoay được.")]}
CAM_ON = [("Mình nhận hàng rồi nhé, cảm ơn shop.", "Dạ shop cảm ơn bạn ạ."), ("Hàng tới rồi shop ơi.", "Dạ cảm ơn bạn đã mua hàng ạ."),
          ("Shop giao nhanh ghê, cảm ơn nha.", "Dạ có gì cần bạn cứ nhắn shop nhé.")]
HOAN_DU = [("Đơn {ma} mình muốn trả lại, shop hoàn tiền giúp mình nhé.", "Dạ được ạ, shop hoàn toàn bộ tiền cho bạn."),
           ("Mình đổi ý rồi, cho mình trả lại đơn {ma} nhé shop.", "Dạ shop nhận lại hàng và hoàn đủ tiền cho bạn ạ.")]
HOAN_PHAN = [("Mình trả lại một phần đơn {ma} được không shop?", "Dạ được ạ, shop hoàn lại phần đó cho bạn."),
             ("Đơn {ma} có một món bị lỗi, shop hoàn phần đó giúp mình nhé.", "Dạ shop xin lỗi bạn, shop hoàn lại phần đó ạ.")]

BAI = {   # tin truyền thông mẫu: thời điểm, sản phẩm lấy ảnh bìa, tiêu đề, nội dung
    "my-pham-lan-anh": [
        ("2026-09-10T10:00", "Kem chống nắng SPF 50", "Ra đường nhớ bôi chống nắng nhé", "Tuýp 50 ml, dùng cho mặt. Bôi trước khi ra ngoài và bôi lại khi ở ngoài trời lâu."),
        ("2026-10-15T10:00", "Son dưỡng có màu", "Son dưỡng màu hồng đất", "Thỏi 3,5 g, vừa dưỡng vừa có màu, hợp dùng hằng ngày."),
        ("2026-11-27T10:00", "Bộ dưỡng ẩm da mặt", "Trời hanh rồi, da bạn có khô không?", "Bộ dưỡng ẩm gồm sữa rửa mặt, nước cân bằng và kem dưỡng. Chưa biết chọn gì thì nhắn shop nhé.")],
    "thoi-trang-mint": [
        ("2026-09-12T19:30", "Túi vải đeo vai", "Túi vải đi học, đi làm", "Vải canvas dày, có khóa kéo."),
        ("2026-10-16T19:30", "Chân váy xếp ly", "Chân váy xếp ly dài 75 cm", "Cạp chun, dễ phối với áo sơ mi hoặc áo len."),
        ("2026-11-28T19:30", "Áo khoác dạ nữ", "Áo khoác dạ cho mùa lạnh", "Dáng dài, có lót, đủ size S, M, L. Hàng có sẵn.")],
    "gia-dung-nhat-minh": [
        ("2026-09-08T09:00", "Đèn bàn chống cận", "Đèn bàn cho năm học mới", "Ba mức sáng, cổ đèn xoay được. Bảo hành 12 tháng."),
        ("2026-10-20T09:00", "Nồi chiên không dầu 6 lít", "Nồi chiên 6 lít cho cả nhà", "Công suất 1.500 W, lòng nồi tháo rời để rửa. Bảo hành 12 tháng."),
        ("2026-11-26T09:00", "Ấm siêu tốc 1,7 lít", "Có nước nóng pha trà ngày lạnh", "Ấm 1,7 lít, thân inox, tự ngắt khi sôi.")]}


def ten_khach():
    return [f"khach{i:02d}" for i in range(1, len(TEN_KHACH) + 1)]


def cac_khach():
    """Lấy hoặc tạo tài khoản khách mẫu. Tên đã có người khác đăng ký thì bỏ qua, không dùng tài khoản của họ."""
    co = {n.ten_dang_nhap: n for n in db.scalars(select(NguoiDung).where(NguoiDung.ten_dang_nhap.in_(ten_khach())))}
    ds = []
    for i, (tk, ten) in enumerate(zip(ten_khach(), TEN_KHACH)):
        n = co.get(tk)
        if not n:
            n = NguoiDung(ten_dang_nhap=tk, ten=ten, mat_khau=bam.hash(tk), tao_luc=TAO_LUC)
            db.add(n)
        if n.tao_luc == TAO_LUC:
            ds.append((i, n))
    db.flush()
    return ds


def tin_cua_don(d, n, lan_dau, kho):
    """Các tin quanh một đơn: hỏi trước khi mua, thanh toán, giao hàng, hoàn tiền."""
    r, t, nay, tin = Random("tin" + d.ma), d.tra_luc, d.shop.bay_gio(), []

    def them(luc, tu_shop, noi_dung, tieu_de="", don_id=None):
        tin.append(TinNhan(shop_id=d.shop_id, nguoi_id=n.id, tu_shop=tu_shop, don_id=don_id, tieu_de=tieu_de, noi_dung=noi_dung, da_doc=True, luc=luc))

    def hoi_dap(luc, cau):
        them(luc, False, cau[0].format(ma=d.ma))
        them(luc + timedelta(minutes=r.randint(2, 6)), True, cau[1])

    if lan_dau or r.random() < .5:
        cau = kho.pop() if kho else MUA_LAI
        if lan_dau and d.thanh_vien_id:
            cau = (f"Chào shop, mình mở link bạn {d.thanh_vien.nguoi.ten} gửi. {cau[0]}", cau[1])
        hoi_dap(t - timedelta(minutes=r.randint(12, 40)), cau)
    them(t, True, TIN_DA_TRA[1], TIN_DA_TRA[0], d.id)

    hoan = sorted(d.hoan, key=lambda h: h.luc)
    giao = (t + timedelta(days=r.randint(1, 2))).replace(hour=r.randint(9, 17), minute=r.randint(0, 59))
    if giao > nay:
        d.da_giao = False                               # mới đặt, chưa kịp giao
    elif not hoan or giao < hoan[0].luc:
        them(giao, True, TIN_DA_GIAO[1], TIN_DA_GIAO[0], d.id)
        if not hoan and r.random() < .4 and giao + timedelta(hours=4) < nay:
            hoi_dap(giao + timedelta(minutes=r.randint(20, 180)), r.choice(CAM_ON))
    for h in hoan:
        moc = tin[-1].luc                               # khách xin hoàn sau tin gần nhất và trước lúc shop hoàn
        luc = max(h.luc - timedelta(hours=r.randint(3, 20)), moc + (h.luc - moc) / 2)
        hoi_dap(luc.replace(second=0, microsecond=0), r.choice(HOAN_DU if h.so_tien >= d.gia_tri else HOAN_PHAN))
        tieu_de, noi_dung = tin_hoan(h.so_tien, d)
        them(h.luc, True, noi_dung, tieu_de, d.id)
    return tin


def tao():
    """Gán người mua và tạo tin cho các đơn mẫu chưa có người mua. Trả về (số đơn, số tin). Người gọi tự commit."""
    ma_mau = [o[0] for o in json.loads(Path(__file__).with_name("du_lieu_mau.json").read_text(encoding="utf8"))["orders"]]
    ds = db.scalars(select(DonHang).join(Shop).where(DonHang.ma.in_(ma_mau), DonHang.nguoi_mua_id.is_(None), Shop.ma.in_(HOI))
                    .order_by(DonHang.tra_luc, DonHang.ma)).all()
    if not ds:
        return 0, 0
    khach, thu_tu, lan_cuoi, kho, tin = cac_khach(), list(HOI), {}, {}, []
    for d in ds:
        so, r = thu_tu.index(d.shop.ma), Random(d.ma)
        # khach01 mua ở cả ba shop, mỗi khách khác quen một hoặc hai shop; hai lần mua cách nhau vài ngày
        quen = [n for i, n in khach if i == 0 or so in (i % 3, i // 3 % 3)]
        xa = lambda n: d.tra_luc - lan_cuoi.get((n.id, d.shop_id), datetime.min)
        n = r.choice([n for n in quen if xa(n) > timedelta(days=5)] or [max(quen, key=xa)])
        khoa = n.id, d.shop_id
        if khoa not in kho:                             # mỗi cuộc trò chuyện không lặp lại câu hỏi
            kho[khoa] = HOI[d.shop.ma] + CHUNG
            r.shuffle(kho[khoa])
        tin += tin_cua_don(d, n, khoa not in lan_cuoi, kho[khoa])
        lan_cuoi[khoa], d.nguoi_mua_id = d.tra_luc, n.id
    db.add_all(sorted(tin, key=lambda x: x.luc))
    db.flush()
    return len(ds), len(tin)


def tao_bai():
    """Khách mẫu quan tâm shop từ lần mua đầu, cộng tác viên mẫu từ 01/09; rồi gửi các tin truyền thông mẫu. Trả về số tin."""
    so = 0
    for shop in db.scalars(select(Shop).where(Shop.ma.in_(BAI), Shop.tao_luc == TAO_LUC).order_by(Shop.id)).all():
        if db.scalar(select(BaiViet.id).where(BaiViet.shop_id == shop.id).limit(1)):
            continue
        dau = dict(db.execute(select(TinNhan.nguoi_id, func.min(TinNhan.luc)).join(NguoiDung, NguoiDung.id == TinNhan.nguoi_id).where(
            TinNhan.shop_id == shop.id, NguoiDung.tao_luc == TAO_LUC, NguoiDung.ten_dang_nhap.in_(ten_khach())).group_by(TinNhan.nguoi_id)).all())
        dau |= {n: TAO_LUC for n in db.scalars(select(ThanhVien.nguoi_id).join(NguoiDung).where(ThanhVien.shop_id == shop.id, NguoiDung.tao_luc == TAO_LUC))}
        co = set(db.scalars(select(QuanTam.nguoi_id).where(QuanTam.shop_id == shop.id)))
        db.add_all(QuanTam(shop_id=shop.id, nguoi_id=n, luc=luc) for n, luc in sorted(dau.items()) if n not in co)
        cuoi = dict(db.execute(select(TinNhan.nguoi_id, func.max(TinNhan.luc)).where(TinNhan.shop_id == shop.id).group_by(TinNhan.nguoi_id)).all())
        sp = {p.ten: p.id for p in db.scalars(select(SanPham).where(SanPham.shop_id == shop.id))}
        for i, (luc, ten_sp, tieu_de, noi_dung) in enumerate(BAI[shop.ma]):
            tin = gui_bai(shop, BaiViet(shop_id=shop.id, san_pham_id=sp.get(ten_sp), tieu_de=tieu_de, noi_dung=noi_dung, luc=datetime.fromisoformat(luc)))
            for x in tin:                               # bài mới nhất còn chưa đọc, trừ người đã nhắn hoặc mua sau đó
                x.da_doc = i < len(BAI[shop.ma]) - 1 or cuoi.get(x.nguoi_id, TAO_LUC) > x.luc
            so += len(tin)
    db.flush()
    return so
