"""Công thức tài chính CT 2.1–2.10, Quy tắc 2.1 và Bảng 2.9 của "Đặc tả tính năng.docx".

Tiền là số nguyên (đồng), tỷ lệ là Decimal. Chỉ làm tròn (nửa lên) khi ra số tiền: phí, cơ sở hoa hồng, hoa hồng của kỳ,
giá vốn còn lại, thuế. Hoa hồng phân bổ cho từng đơn luôn cộng lại đúng bằng hoa hồng của kỳ.
Các hàm không đổi dữ liệu đầu vào. Mọi màn hình đều lấy số từ đây; tinh_toan.py là bản notebook, giữ lại để đối chiếu.
"""
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal


def D(x):
    """Tỷ lệ lưu dạng float (0.008) đổi sang Decimal đúng bằng số đã nhập."""
    return x if isinstance(x, Decimal) else Decimal(str(x))


def lam_tron(x):
    return int(D(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


class LoiBac(ValueError):
    """Biểu bậc sai; bac là thứ tự bậc sai (từ 0), o là "moc" hoặc "ty_le"."""

    def __init__(self, bac, o, chu):
        super().__init__(f"Bậc {bac + 1}: {chu}")
        self.bac, self.o = bac, o


class CoDinh(list):
    """Mức hoa hồng là một số tiền cho mỗi đơn (mục 1.4.5 của báo cáo). Có dạng biểu một bậc 0% để dùng chung chỗ với biểu theo tỷ lệ."""

    def __init__(self, tien):
        super().__init__([(0, 0.0)])
        self.tien = tien


def fixed_commission(don, ref, B, tien):
    """Hoa hồng từng đơn theo mức cố định. Đơn hoàn một phần thì giảm theo phần đã hoàn; không vượt cơ sở hoa hồng của đơn."""
    return [min(b, lam_tron(tien * (1 - Decimal(r) / x["P"]))) for x, r, b in zip(don, ref, B)]


def kiem_tra_bieu_bac(bac):
    """L_1 = 0, mốc tăng nghiêm ngặt, 0 ≤ r_j < 1. Chỉ rõ bậc sai."""
    if not bac:
        raise LoiBac(0, "moc", "nhập ít nhất một bậc.")
    for i, (moc, r) in enumerate(bac):
        if i == 0 and moc != 0:
            raise LoiBac(i, "moc", "bậc đầu phải bắt đầu từ 0đ.")
        if i and moc <= bac[i - 1][0]:
            raise LoiBac(i, "moc", "mốc doanh số phải lớn hơn mốc của bậc trước.")
        if not 0 <= r < 1:
            raise LoiBac(i, "ty_le", "hoa hồng phải từ 0% đến dưới 100%.")


def net_revenue(P, r_mdr, Ref=0, mdr_hoan=False):
    """CT 2.1–2.2. Trả về (Fee, NR). mdr_hoan: phí của phần tiền đã hoàn có được trả lại không (mặc định không)."""
    fee = lam_tron((P - Ref if mdr_hoan else P) * D(r_mdr))
    return fee, P - fee - Ref


def ctv_sales(don, delta):
    """CT 2.3–2.4. don: [(P, Ref, r_mdr)]. Trả về (danh sách B_k, S_i)."""
    B = [lam_tron(max(0, P - Ref) * (1 - delta * D(r))) for P, Ref, r in don]
    return B, sum(B)


def chi_tiet_bac(S, bac):
    """Phần doanh số và hoa hồng của từng bậc, chưa làm tròn: [(L_j, r_j, phần, hoa hồng)]."""
    tran = [L for L, _ in bac[1:]] + [None]
    phan = [max(0, (S if t is None else min(S, t)) - L) for (L, _), t in zip(bac, tran)]
    return [(L, r, p, p * D(r)) for (L, r), p in zip(bac, phan)]


def tiered_commission(S, bac):
    """CT 2.5, lũy tiến từng phần."""
    return lam_tron(sum((x[3] for x in chi_tiet_bac(S, bac)), Decimal(0)))


def allocate_commission(C, B, S):
    """CT 2.6. Chia C theo tỷ trọng B_k/S_i bằng phần dư lớn nhất, nên tổng c_k luôn bằng C. S = 0 thì c_k = 0."""
    if S <= 0:
        return [0] * len(B)
    c = [C * b // S for b in B]
    du = sorted(range(len(B)), key=lambda i: (-(C * B[i] % S), i))
    for i in du[:C - sum(c)]:
        c[i] += 1
    return c


def commission_status(t_k, T_hold, d):
    """Quy tắc 2.1. Trả về (h_k, trạng thái)."""
    h = t_k + timedelta(days=T_hold)
    return h, "Khả dụng" if d >= h else "Chờ xác nhận"


def apply_refund(don, hoan, bac, delta):
    """CT 2.7 cho một CTV trong một kỳ.

    don : [{"id", "P", "mdr", "h_k"}], hoan: [{"id", "so_tien", "luc"}] theo thứ tự thời gian.
    Hoàn trước h_k thì tính lại (10a); từ h_k trở đi thì ghi khoản cấn trừ (10b).
    Trả về S, C, c_k sau mọi điều chỉnh; ghi_nhan là hoa hồng từng đơn trước cấn trừ; dieu_chinh gồm mọi khoản hoàn.
    """
    vt = {x["id"]: i for i, x in enumerate(don)}
    ref = [0] * len(don)

    def tinh():
        B, S = ctv_sales([(x["P"], r, x["mdr"]) for x, r in zip(don, ref)], delta)
        if isinstance(bac, CoDinh):
            c = fixed_commission(don, ref, B, bac.tien)
            return S, sum(c), c
        C = tiered_commission(S, bac)
        return S, C, allocate_commission(C, B, S)

    S, C, c = tinh()
    ghi_nhan, dieu_chinh = None, []
    som = [h for h in hoan if h["luc"] < don[vt[h["id"]]]["h_k"]]
    muon = [h for h in hoan if h["luc"] >= don[vt[h["id"]]]["h_k"]]
    for h in som + [None] + muon:
        if h is None:
            ghi_nhan = c
            continue
        ref[vt[h["id"]]] += h["so_tien"]
        S_moi, C_moi, c = tinh()
        dieu_chinh.append({**h, "can_tru": ghi_nhan is not None, "S_truoc": S, "S_sau": S_moi, "C_truoc": C, "C_sau": C_moi, "delta_C": C_moi - C})
        S, C = S_moi, C_moi
    return {"S": S, "C": C, "c_k": c, "ghi_nhan": ghi_nhan, "dieu_chinh": dieu_chinh}


def settle_payout(A, D_dau=0):
    """CT 2.8. A: số phát sinh từng kỳ. Trả về (Pay từng kỳ, số dư cấn trừ D từng kỳ, D ≤ 0)."""
    pay, du, no = [], [], D_dau
    for a in A:
        pay.append(max(0, a + no))
        no = min(0, a + no)
        du.append(no)
    return pay, du


def contribution_margin(don, theta_min):
    """CT 2.9. don: [{"NR", "cogs", "P", "Ref", "c_k", "thu_hoi"}]; cogs None là chưa khai báo giá vốn.

    thu_hoi: hàng hoàn được nhập lại kho nên giá vốn giảm theo phần đã hoàn. Biên là None khi NR ≤ 0 hoặc thiếu giá vốn.
    """
    NR, c = sum(x["NR"] for x in don), sum(x["c_k"] for x in don)
    kq = {"NR": NR, "hoa_hong": c, "gia_von": None, "CM": None, "m": None, "thieu": any(x["cogs"] is None for x in don), "vi_pham": []}
    if not kq["thieu"]:
        kq["gia_von"] = sum(lam_tron(x["cogs"] * (1 - Decimal(x["Ref"]) / x["P"])) if x["thu_hoi"] else x["cogs"] for x in don)
        kq["CM"] = NR - kq["gia_von"] - c
        if NR > 0:
            kq["m"] = Decimal(kq["CM"]) / NR
        if kq["CM"] < 0:
            kq["vi_pham"].append("CM")
        if kq["m"] is not None and kq["m"] < D(theta_min):
            kq["vi_pham"].append("m")
    kq["canh_bao"] = bool(kq["vi_pham"])
    return kq


def withhold_tax(pay, tax_mode="none", tax_rate=0, threshold=0):
    """CT 2.10, tính trên một lần chi. Trả về (thuế, thực nhận)."""
    if tax_mode not in ("none", "withhold"):
        raise ValueError("Chế độ thuế phải là none hoặc withhold.")
    if not 0 <= tax_rate < 1 or threshold < 0:
        raise ValueError("Thuế suất phải từ 0% đến dưới 100%, ngưỡng không âm.")
    thue = lam_tron(pay * D(tax_rate)) if tax_mode != "none" and pay >= threshold else 0
    return thue, pay - thue


def validate_inputs(don, hoan, ctv, shop=None):
    """Bảng 2.9. Không sửa đầu vào, không đoán giá trị thiếu.

    don : [{"id", "ma", "shop", "P", "cogs", "mdr", "paid", "ky", "tv"}] là đơn đã thanh toán thành công
    hoan: [{"id" (đơn), "so_tien", "luc"}], ctv: {tv: thời điểm rời chương trình hoặc None}
    Trả về (đơn hợp lệ, khoản hoàn hợp lệ, [(mã, lý do, cách xử lý)]).
    """
    tot, loi, da_co = [], [], set()
    for x in don:
        ly_do = None
        if not x["ma"]:
            ly_do = "Thiếu mã đơn"
        elif x["ma"] in da_co:
            ly_do = "Trùng mã đơn"
        elif shop is not None and x.get("shop") not in shop:
            ly_do = "Mã shop không tồn tại"
        elif not x["P"] > 0:
            ly_do = "Giá trị đơn không dương"
        elif x["cogs"] is not None and x["cogs"] < 0:
            ly_do = "Giá vốn âm"
        elif x["mdr"] is None or not 0 <= x["mdr"] < 1:
            ly_do = "Phí thanh toán ngoài khoảng [0; 1)"
        elif x["paid"] is None:
            ly_do = "Thiếu thời điểm thanh toán"
        elif x["ky"] != x["paid"].strftime("%Y-%m"):
            ly_do = "Thời điểm thanh toán nằm ngoài kỳ tính"
        if ly_do:
            loi.append((x["ma"], ly_do, "Loại khỏi tính toán"))
            continue
        da_co.add(x["ma"])
        if x["tv"] is not None and (x["tv"] not in ctv or (ctv[x["tv"]] and x["paid"] > ctv[x["tv"]])):
            loi.append((x["ma"], "Cộng tác viên đã rời chương trình" if x["tv"] in ctv else "Mã cộng tác viên không tồn tại", "Giữ đơn, không tính hoa hồng"))
            x = {**x, "tv": None}
        tot.append(x)
    theo, da_hoan, nhan = {x["id"]: x for x in tot}, {}, []
    for h in sorted(hoan, key=lambda h: h["luc"]):
        x = theo.get(h["id"])
        if not x:
            ly_do = "Hoàn cho đơn không hợp lệ hoặc không thành công"
        elif h["luc"] < x["paid"]:
            ly_do = "Hoàn trước khi thanh toán"
        elif h["so_tien"] is None or h["so_tien"] < 0:
            ly_do = "Số tiền hoàn âm hoặc thiếu"
        elif da_hoan.get(h["id"], 0) + h["so_tien"] > x["P"]:
            ly_do = "Tổng tiền hoàn vượt giá trị đơn"
        else:
            da_hoan[h["id"]] = da_hoan.get(h["id"], 0) + h["so_tien"]
            nhan.append(h)
            continue
        loi.append((x["ma"] if x else str(h["id"]), ly_do, "Từ chối khoản hoàn"))
    return tot, nhan, loi
