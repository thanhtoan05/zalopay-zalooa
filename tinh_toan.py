"""Các hàm tài chính, chép nguyên văn từ Split_Pay_Prototype.ipynb (mục 3).

Muốn sửa công thức thì sửa ở notebook trước rồi chép lại, để hai nơi luôn cho cùng kết quả.
"""
import numpy as np
import pandas as pd


def kiem_tra_bieu_bac(bac, ma=""):
    """Kiểm tra biểu bậc [(L_j, r_j)]: L_1 = 0, mốc tăng nghiêm ngặt, 0 <= r_j < 1."""
    moc, ty_le = zip(*bac)
    if moc[0] != 0 or any(b <= a for a, b in zip(moc, moc[1:])):
        raise ValueError(f"{ma}: mốc đầu phải bằng 0 và các mốc phải tăng dần")
    if any(not 0 <= r < 1 for r in ty_le):
        raise ValueError(f"{ma}: tỷ lệ hoa hồng phải thuộc [0; 1)")


def net_revenue(P, r_mdr, Ref=0):
    """Tính phí thanh toán và doanh thu thuần.

    Đầu vào: giá trị đơn P, tỷ lệ MDR, số tiền hoàn Ref (số hoặc Series).
    Đầu ra : (Fee, NR).
    """
    fee = P * r_mdr
    return fee, P - fee - Ref


def ctv_sales(P, Ref, r_mdr, delta):
    """Tính cơ sở hoa hồng từng đơn và doanh số của một CTV trong một kỳ.

    Đầu vào: P, Ref, r_mdr (Series các đơn của CTV trong kỳ), delta thuộc {0, 1}.
    Đầu ra : (B_k từng đơn, S_i).
    """
    B = (P - Ref) * (1 - delta * r_mdr)
    return B, float(B.sum())


def tiered_commission(S, bac):
    """Tính hoa hồng lũy tiến từng phần.

    Đầu vào: doanh số S, biểu bậc [(L_j, r_j), ...] tăng dần.
    Đầu ra : hoa hồng C (VND).
    """
    tran = [L for L, _ in bac[1:]] + [np.inf]
    return float(sum(r * max(0.0, min(S, t) - L) for (L, r), t in zip(bac, tran)))


def allocate_commission(C, B, S):
    """Phân bổ tổng hoa hồng C cho các đơn theo tỷ trọng B/S.

    Đầu vào: C, Series B, tổng S.   Đầu ra: Series c_k (bằng 0 nếu S = 0).
    """
    return C * B / S if S > 0 else B * 0.0


def commission_status(t_k, T_hold, ngay_bao_cao):
    """Xác định thời điểm hết giữ và trạng thái hoa hồng.

    Đầu vào: Series thời điểm thanh toán, số ngày giữ, thời điểm báo cáo.
    Đầu ra : (h_k, trạng thái).
    """
    h = t_k + pd.to_timedelta(T_hold, unit="D")
    return h, pd.Series(np.where(h <= ngay_bao_cao, "Khả dụng", "Chờ xác nhận"), index=t_k.index)


def apply_refund(don, hoan, bac, delta):
    """Tính hoa hồng của một CTV trong một kỳ, có xét hoàn tiền.

    Đầu vào: don  – đơn của CTV trong kỳ (order_id, order_value, mdr_rate, h_k)
             hoan – các khoản hoàn hợp lệ của những đơn này
             bac, delta – chính sách hoa hồng
    Đầu ra : dict gồm
             c_ghi_nhan – hoa hồng từng đơn trước cấn trừ
             can_tru    – danh sách khoản cấn trừ (thời điểm, mã đơn, ΔC)
             S, C, c_k  – doanh số, hoa hồng, phân bổ sau mọi điều chỉnh
    """
    d = don.set_index("order_id")
    ref = pd.Series(0.0, index=d.index)
    hoan = hoan.assign(sau_h=hoan["refunded_at"].values >= d["h_k"].reindex(hoan["order_id"]).values)

    for r in hoan[~hoan["sau_h"]].itertuples():             # nhánh 10a: hoàn trong thời gian giữ
        ref[r.order_id] += r.refund_amount
    B, S = ctv_sales(d["order_value"], ref, d["mdr_rate"], delta)
    C = tiered_commission(S, bac)
    c_ghi_nhan, can_tru = allocate_commission(C, B, S), []

    for r in hoan[hoan["sau_h"]].sort_values("refunded_at").itertuples():   # nhánh 10b
        ref[r.order_id] += r.refund_amount
        B, S_moi = ctv_sales(d["order_value"], ref, d["mdr_rate"], delta)
        C_moi = tiered_commission(S_moi, bac)
        can_tru.append({"refunded_at": r.refunded_at, "order_id": r.order_id, "refund_amount": r.refund_amount,
                        "S_truoc": S, "S_sau": S_moi, "delta_C": C_moi - C})
        S, C = S_moi, C_moi
    return {"c_ghi_nhan": c_ghi_nhan, "can_tru": can_tru, "S": S, "C": C, "c_k": allocate_commission(C, B, S)}


def settle_payout(A, D_dau=0.0):
    """Quyết toán lần lượt các kỳ của một CTV.

    Đầu vào: dãy A_t theo thứ tự kỳ, số dư cấn trừ đầu kỳ (<= 0).
    Đầu ra : (danh sách Pay_t, danh sách D_t).
    """
    pay, du, D = [], [], D_dau
    for a in A:
        so_du = a + D
        pay.append(max(0.0, so_du))
        D = min(0.0, so_du)
        du.append(D)
    return pay, du


def contribution_margin(NR, COGS, P, Ref, c, theta_min):
    """Tính lợi nhuận đóng góp của một nhóm đơn.

    Đầu vào: các Series theo đơn (NR, COGS, P, Ref, c_k) và ngưỡng θ_min.
    Đầu ra : dict NR, giá vốn, hoa hồng, CM, biên m (NaN nếu NR <= 0), cờ cảnh báo.
    """
    gia_von = COGS * (1 - Ref / P)
    CM, tong_NR = float((NR - gia_von - c).sum()), float(NR.sum())
    m = CM / tong_NR if tong_NR > 0 else np.nan
    return {"NR": tong_NR, "gia_von": float(gia_von.sum()), "hoa_hong": float(c.sum()),
            "CM": CM, "m": m, "canh_bao": bool(CM < 0 or m < theta_min)}
