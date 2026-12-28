"""F-14, F-15: kiểm duyệt hàng hóa trước khi link mở được, gỡ link vi phạm, khóa chương trình, khiếu nại.

Hệ thống chỉ gợi ý bằng từ khóa. Người của bộ phận tuân thủ quyết định. Không hàm nào ở đây đụng tới hoa hồng đã ghi nhận.
"""
from sqlalchemy import func, select

from mo_hinh import ChuongTrinh, DanhMucCam, KiemDuyet, SanPham, SanPhamCT, ThanhVien, gio_vn, phien as db
from nghiep_vu import Loi, bao, cap_nhat_trang_thai, ghi, khong_dau, thong_tin_sp

NHOM = {   # bốn nhóm theo điểm b khoản 1 Điều 25 như đặc tả nêu, thêm nhóm rủi ro cao của giai đoạn đầu
    "cam": "Hàng cấm đầu tư kinh doanh", "da_cap": "Hàng kinh doanh đa cấp không có giấy chứng nhận đăng ký", "yeu_cau": "Cơ quan nhà nước yêu cầu từ chối",
    "vi_pham": "Đã bị công khai thông báo vi phạm", "rui_ro": "Ngành hàng rủi ro cao hoặc cần điều kiện đặc biệt"}
CAN_CU_KHAC = {"ro_rang": "Thông tin sai hoặc gây nhầm lẫn", "phan_anh": "Phản ánh của người dùng", "khac": "Lý do khác"}
TU_KHOA_DAU = {"cam": ["pháo nổ", "vũ khí", "ma túy", "thuốc lá điện tử", "động vật hoang dã"], "da_cap": ["đa cấp"],
               "rui_ro": ["thuốc kê đơn", "thực phẩm chức năng", "rượu", "thuốc lá", "chứng khoán", "tiền ảo", "vay tiền"]}
TRANG_THAI = {"nhap": "Chưa gửi duyệt", "cho": "Chờ duyệt", "bo_sung": "Chờ bổ sung", "dat": "Đạt", "tu_choi": "Từ chối", "go": "Đã gỡ"}
VIEC = {"gui": "Gửi duyệt", "bo_sung": "Yêu cầu bổ sung", "dat": "Duyệt", "tu_choi": "Từ chối", "go": "Gỡ sản phẩm", "khoa": "Khóa chương trình", "mo_khoa": "Mở khóa chương trình",
        "khieu_nai": "Khiếu nại", "ra_soat": "Rà soát lại"}


def nap_danh_muc():
    if not db.scalar(select(DanhMucCam.id).limit(1)):
        db.add_all(DanhMucCam(nhom=n, tu_khoa=t, nguoi="hệ thống", luc=gio_vn()) for n, ds in TU_KHOA_DAU.items() for t in ds)
        db.flush()


def nghi_van(sp):
    """Từ khóa trong danh mục có mặt ở tên, mô tả hoặc nhóm hàng: [(nhóm, từ khóa)]."""
    chu = f" {khong_dau(' '.join(f'{sp.ten} {sp.mo_ta} {sp.nhom_hang}'.split()))} "
    chu = "".join(c if c.isalnum() else " " for c in chu)
    return [(x.nhom, x.tu_khoa) for x in db.scalars(select(DanhMucCam).order_by(DanhMucCam.id)) if f" {khong_dau(x.tu_khoa)} " in chu]


def con_thieu(sp):
    return [t for t, co in (("ảnh", sp.co_anh), ("mô tả", sp.mo_ta.strip()), ("nhóm hàng", sp.nhom_hang)) if not co]


def ghi_kd(shop, nguoi, viec, sp=None, ct=None, can_cu="", ly_do=""):
    db.add(KiemDuyet(shop_id=shop.id, san_pham_id=sp and sp.id, chuong_trinh_id=ct and ct.id, nguoi=nguoi.ten_dang_nhap if nguoi else "hệ thống", viec=viec, can_cu=can_cu, ly_do=ly_do,
                     noi_dung=thong_tin_sp(sp) if sp else "", luc=gio_vn()))


def chuong_trinh_cua(sp):
    return db.scalars(select(ChuongTrinh).join(SanPhamCT, SanPhamCT.chuong_trinh_id == ChuongTrinh.id).where(SanPhamCT.san_pham_id == sp.id)).all()


def _ctv_lien_quan(cts):
    return {t.nguoi_id: t for t in db.scalars(select(ThanhVien).where(ThanhVien.chuong_trinh_id.in_([c.id for c in cts]), ThanhVien.trang_thai == "dang"))}.values()


def gui_duyet(sp, viec="gui", ly_do="", nguoi=None):
    """Đưa sản phẩm vào hàng chờ. Thiếu thông tin thì báo shop bổ sung, chưa mở link."""
    thieu = con_thieu(sp)
    sp.duyet, sp.ly_do = ("bo_sung", "Thiếu " + ", ".join(thieu) + ".") if thieu else ("cho", "")
    db.flush()
    ghi_kd(sp.shop, nguoi, viec, sp, ly_do=ly_do or sp.ly_do)
    if thieu:
        bao(sp.shop.chu_id, sp.shop.bay_gio(), "Sản phẩm cần bổ sung thông tin", f"{sp.ten}: thiếu {', '.join(thieu)}.", f"/shop/{sp.shop.ma}/san-pham/{sp.id}", sp.shop)
    for c in chuong_trinh_cua(sp):
        cap_nhat_trang_thai(c)


def quyet_dinh(sp, nguoi, viec, can_cu="", ly_do=""):
    """Bộ phận tuân thủ duyệt, yêu cầu bổ sung, từ chối hoặc gỡ. Kết quả lưu người duyệt, thời điểm, lý do."""
    duoc = {"dat": ("cho",), "bo_sung": ("cho",), "tu_choi": ("cho", "bo_sung"), "go": ("dat", "cho", "bo_sung")}
    if viec not in duoc or sp.duyet not in duoc[viec]:
        raise Loi("Trạng thái sản phẩm vừa thay đổi, hãy xem lại.")
    if viec != "dat" and not ly_do:
        raise Loi("Ghi lý do để báo cho shop.", "ly_do")
    if viec in ("tu_choi", "go") and can_cu not in {**NHOM, **CAN_CU_KHAC}:
        raise Loi("Chọn căn cứ.", "can_cu")
    if viec == "dat" and con_thieu(sp):
        raise Loi(f"Sản phẩm còn thiếu {', '.join(con_thieu(sp))}, chưa duyệt được.")
    sp.duyet, sp.ly_do = viec, "" if viec == "dat" else ly_do
    sp.bi_go = viec == "go" or (sp.bi_go and viec != "dat")
    ghi_kd(sp.shop, nguoi, viec, sp, can_cu={**NHOM, **CAN_CU_KHAC}.get(can_cu, ""), ly_do=ly_do)
    cts, luc = chuong_trinh_cua(sp), sp.shop.bay_gio()
    for c in cts:
        cap_nhat_trang_thai(c)
    chu = {"dat": "Sản phẩm đạt kiểm duyệt", "bo_sung": "Sản phẩm cần bổ sung thông tin", "tu_choi": "Sản phẩm bị từ chối", "go": "Sản phẩm bị gỡ khỏi mọi link"}[viec]
    bao(sp.shop.chu_id, luc, chu, sp.ten + (f": {ly_do}" if ly_do else "."), f"/shop/{sp.shop.ma}/san-pham/{sp.id}", sp.shop)
    if viec == "go":
        for t in _ctv_lien_quan(cts):
            bao(t.nguoi_id, luc, "Sản phẩm đã bị gỡ", f"{sp.shop.ten}, {sp.ten}: {ly_do} Hãy gỡ link đã chia sẻ cho sản phẩm này.", f"/ctv/{t.id}/link", sp.shop)


def so_lan_go(shop):
    return db.scalar(select(func.count(KiemDuyet.id)).where(KiemDuyet.shop_id == shop.id, KiemDuyet.viec == "go"))


def khoa(ct, nguoi, ly_do):
    if ct.trang_thai == "khoa":
        raise Loi("Chương trình đã bị khóa.")
    if not ly_do:
        raise Loi("Ghi lý do để báo cho shop.", "ly_do")
    ct.trang_thai, ct.ly_do = "khoa", ly_do
    ghi_kd(ct.shop, nguoi, "khoa", ct=ct, ly_do=ly_do)
    luc = ct.shop.bay_gio()
    bao(ct.shop.chu_id, luc, "Chương trình bị khóa", f"{ct.ten} ({ct.ma}): {ly_do}", f"/shop/{ct.shop.ma}/hoa-hong?ct={ct.id}", ct.shop)
    for t in _ctv_lien_quan([ct]):
        bao(t.nguoi_id, luc, "Chương trình bị khóa", f"{ct.shop.ten}, {ct.ten}: {ly_do} Hãy gỡ các link đã chia sẻ. Hoa hồng đã ghi nhận giữ nguyên.", f"/ctv/{t.id}", ct.shop)


def mo_khoa(ct, nguoi, ly_do):
    if ct.trang_thai != "khoa":
        raise Loi("Chương trình không bị khóa.")
    ct.trang_thai, ct.ly_do = "cho", ""
    ghi_kd(ct.shop, nguoi, "mo_khoa", ct=ct, ly_do=ly_do)
    cap_nhat_trang_thai(ct)


def khieu_nai(shop, nguoi, noi_dung, sp=None, ct=None):
    """Shop khiếu nại: sản phẩm vào lại hàng chờ, link vẫn đóng cho tới khi kết quả là Đạt."""
    if sp and sp.duyet not in ("tu_choi", "go"):
        raise Loi("Chỉ khiếu nại khi sản phẩm bị từ chối hoặc bị gỡ.")
    if sp:
        gui_duyet(sp, "khieu_nai", noi_dung, nguoi)
    else:
        if ct.trang_thai != "khoa":
            raise Loi("Chương trình không bị khóa.")
        ghi_kd(shop, nguoi, "khieu_nai", ct=ct, ly_do=noi_dung)


def them_tu_khoa(nguoi, nhom, tu_khoa):
    """Danh mục thay đổi thì sản phẩm đã duyệt có từ khóa mới phải duyệt lại. Trả về số sản phẩm phải duyệt lại."""
    tu_khoa = " ".join(tu_khoa.lower().split())
    if nhom not in NHOM or len(khong_dau(tu_khoa)) < 2:
        raise Loi("Chọn nhóm và nhập từ khóa từ 2 ký tự.")
    if db.scalar(select(DanhMucCam.id).where(DanhMucCam.tu_khoa == tu_khoa)):
        raise Loi("Từ khóa đã có trong danh mục.")
    db.add(DanhMucCam(nhom=nhom, tu_khoa=tu_khoa, nguoi=nguoi.ten_dang_nhap, luc=gio_vn()))
    db.flush()
    ds = [p for p in db.scalars(select(SanPham).where(SanPham.duyet == "dat")).all() if any(t == tu_khoa for _, t in nghi_van(p))]
    for p in ds:
        gui_duyet(p, "ra_soat", f"Danh mục thêm từ khóa “{tu_khoa}”.")
        bao(p.shop.chu_id, p.shop.bay_gio(), "Sản phẩm được rà soát lại", f"{p.ten}: link tạm đóng tới khi có kết quả.", f"/shop/{p.shop.ma}/san-pham/{p.id}", p.shop)
    return len(ds)
