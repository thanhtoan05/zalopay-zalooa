"""TEST 01–10 của đặc tả, các trường hợp biên và bất biến của tai_chinh.py. Không cần cơ sở dữ liệu."""
import copy
from datetime import datetime, timedelta
from decimal import Decimal
from random import Random

from chung import Kiem

from tai_chinh import (LoiBac, allocate_commission, apply_refund, chi_tiet_bac, commission_status, contribution_margin, ctv_sales, kiem_tra_bieu_bac, lam_tron, net_revenue, settle_payout,
                       tiered_commission, validate_inputs, withhold_tax)

k = Kiem("tài chính")
BAC, TR = [(0, .05), (10_000_000, .08), (30_000_000, .1)], 1_000_000
T = datetime(2026, 11, 1, 8)


def bang(ma, ten, that, dung):
    ok = that == dung
    k(ok, f"{ma} {ten}: ra {that}, cần {dung}")
    print(f"  {ma:8} {ten:52} {'ĐẠT' if ok else 'HỎNG'}   {that}")


def don(id_, P, h=7, mdr=0, luc=T):
    return {"id": id_, "P": P, "mdr": mdr, "h_k": luc + timedelta(days=h)}


hoan = lambda id_, tien, ngay: {"id": id_, "so_tien": tien, "luc": T + timedelta(days=ngay)}
for ma, S, C in (("TEST 01", 0, 0), ("TEST 02", 10 * TR, 500_000), ("TEST 03", 30 * TR, 2_100_000), ("TEST 04", 35 * TR, 2_600_000)):
    bang(ma, f"hoa hồng ở doanh số {S:,}".replace(",", "."), tiered_commission(S, BAC), C)
r = apply_refund([don(1, 29 * TR), don(2, 6 * TR)], [hoan(2, 6 * TR, 9)], BAC, 0)
bang("TEST 05", "35 triệu còn 29 triệu, ΔC", (r["C"], r["dieu_chinh"][0]["delta_C"]), (2_020_000, -580_000))
fee, nr = net_revenue(500_000, .01)
cm = contribution_margin([{"P": 500_000, "Ref": 0, "NR": nr, "cogs": 350_000, "c_k": 40_000, "thu_hoi": True}], .1)
bang("TEST 06", "lợi nhuận đóng góp, biên, cảnh báo", (cm["CM"], str(round(cm["m"] * 100, 2)), cm["canh_bao"]), (105_000, "21.21", False))
fee, nr = net_revenue(500_000, .01, 500_000)
cm = contribution_margin([{"P": 500_000, "Ref": 500_000, "NR": nr, "cogs": 350_000, "c_k": 0, "thu_hoi": True}], .1)
bang("TEST 07", "hoàn toàn bộ: NR = −phí, biên không xác định", (nr, cm["m"], cm["vi_pham"]), (-5_000, None, ["CM"]))
r = apply_refund([don(1, 29 * TR), don(2, 6 * TR)], [hoan(2, 6 * TR, 6)], BAC, 0)
bang("TEST 08", "hoàn trước h_k: tính lại, không cấn trừ", (r["C"], sum(r["ghi_nhan"]), r["dieu_chinh"][0]["can_tru"]), (2_020_000, 2_020_000, False))
r = apply_refund([don(1, 29 * TR), don(2, 6 * TR)], [hoan(2, 6 * TR, 7)], BAC, 0)
bang("TEST 09", "hoàn đúng lúc h_k: ghi khoản cấn trừ", (r["C"], sum(r["ghi_nhan"]), r["dieu_chinh"][0]["can_tru"]), (2_020_000, 2_600_000, True))
bang("TEST 10", "cấn trừ lớn hơn khả dụng: không chi số âm", settle_payout([500_000, -580_000, 200_000, 500_000]), ([500_000, 0, 0, 120_000], [0, -580_000, -380_000, 0]))

# biên của từng công thức
k(tiered_commission(10 * TR + 1, BAC) == 500_000 and tiered_commission(10 * TR + 13, BAC) == 500_001, "vừa qua mốc")
k([x[2] for x in chi_tiet_bac(35 * TR, BAC)] == [10 * TR, 20 * TR, 5 * TR], "phần doanh số từng bậc")
k(tiered_commission(29 * TR, BAC) == 500_000 + 1_520_000, "bậc cao nhất bị trừ trước")
k(net_revenue(500_000, .008) == (4_000, 496_000) and net_revenue(500_000, .008, 100_000, True) == (3_200, 396_800), "phí không hoàn và có hoàn")
k(net_revenue(1_250, .1) == (125, 1_125) and lam_tron(Decimal("2.5")) == 3 and lam_tron(Decimal("-2.5")) == -3, "làm tròn nửa lên")
k(net_revenue(187_500, .008)[0] == 1_500, "không sai do số thực")
k(ctv_sales([(1000, 1000, .01), (1000, 0, .01)], 1) == ([0, 990], 990) and ctv_sales([(1000, 200, .01)], 0) == ([800], 800), "cơ sở hoa hồng trước và sau phí")
k(allocate_commission(0, [0, 0], 0) == [0, 0], "S = 0 thì c_k = 0")
k(allocate_commission(100, [1, 1, 1], 3) == [34, 33, 33], "phần dư lớn nhất")
h, tt = commission_status(T, 7, T + timedelta(days=7))
k((h, tt) == (T + timedelta(days=7), "Khả dụng") and commission_status(T, 7, h - timedelta(seconds=1))[1] == "Chờ xác nhận" and commission_status(T, 0, T)[1] == "Khả dụng", "mốc hết hạn giữ")
r = apply_refund([don(1, 10 * TR)], [hoan(1, 3 * TR, 1), hoan(1, 3 * TR, 2), hoan(1, 4 * TR, 20)], BAC, 0)
k([x["delta_C"] for x in r["dieu_chinh"]] == [-150_000, -150_000, -200_000] and [x["can_tru"] for x in r["dieu_chinh"]] == [False, False, True] and r["C"] == 0, f"hoàn nhiều lần {r}")
k(apply_refund([], [], BAC, 0)["C"] == 0, "không có đơn")
k(settle_payout([100, -300, 50], -20) == ([80, 0, 0], [0, -300, -250]), "có số dư đầu kỳ")
cm = contribution_margin([{"P": 100, "Ref": 40, "NR": 59, "cogs": 50, "c_k": 3, "thu_hoi": t} for t in (True, False)], .1)
k(cm["gia_von"] == 30 + 50 and cm["CM"] == 118 - 80 - 6, f"hàng hoàn nhập kho và không nhập kho {cm}")
cm = contribution_margin([{"P": 100, "Ref": 0, "NR": 100, "cogs": None, "c_k": 5, "thu_hoi": True}], .1)
k(cm["thieu"] and cm["CM"] is None and cm["m"] is None and cm["NR"] == 100 and cm["hoa_hong"] == 5 and not cm["canh_bao"], "thiếu giá vốn")
k(contribution_margin([{"P": 100, "Ref": 0, "NR": 100, "cogs": 85, "c_k": 5, "thu_hoi": True}], .1)["canh_bao"] is False, "biên đúng bằng ngưỡng thì không cảnh báo")
k(contribution_margin([{"P": 100, "Ref": 0, "NR": 100, "cogs": 90, "c_k": 15, "thu_hoi": True}], .1)["vi_pham"] == ["CM", "m"], "lỗ")
k(withhold_tax(6 * TR) == (0, 6 * TR) and withhold_tax(6 * TR, "withhold", .1, 5 * TR) == (600_000, 5_400_000), "thuế tắt và bật")
k(withhold_tax(5 * TR, "withhold", .1, 5 * TR)[0] == 500_000 and withhold_tax(5 * TR - 1, "withhold", .1, 5 * TR)[0] == 0, "ngưỡng thuế")
for bac, i, o in (([], 0, "moc"), ([(1, .1)], 0, "moc"), ([(0, .1), (5, .2), (5, .3)], 2, "moc"), ([(0, .1), (5, 1)], 1, "ty_le"), ([(0, -.1)], 0, "ty_le")):
    try:
        kiem_tra_bieu_bac(bac)
        k(False, f"nhận biểu sai {bac}")
    except LoiBac as e:
        k((e.bac, e.o) == (i, o), f"chỉ sai bậc {bac}: {e}")
k(kiem_tra_bieu_bac([(0, 0)]) is None, "hoa hồng 0% hợp lệ")
for a in (("x", .1, 0), ("withhold", 1, 0), ("withhold", .1, -1)):
    try:
        withhold_tax(1, *a)
        k(False, f"nhận tham số thuế sai {a}")
    except ValueError:
        k(True, "")

# Bảng 2.9: từng loại dữ liệu lỗi
d0 = {"id": 1, "ma": "A", "shop": "S", "P": 100, "cogs": 50, "mdr": .01, "paid": T, "ky": "2026-11", "tv": 9}
sai = [("Thiếu mã đơn", {"ma": ""}), ("Trùng mã đơn", {}), ("Mã shop không tồn tại", {"ma": "B", "shop": "X"}), ("Giá trị đơn không dương", {"ma": "C", "P": 0}), ("Giá vốn âm", {"ma": "D", "cogs": -1}),
       ("Phí thanh toán ngoài khoảng [0; 1)", {"ma": "E", "mdr": 1}), ("Thiếu thời điểm thanh toán", {"ma": "F", "paid": None}), ("Thời điểm thanh toán nằm ngoài kỳ tính", {"ma": "G", "ky": "2026-10"})]
vao = [d0] + [{**d0, "id": i, **x} for i, (_, x) in enumerate(sai, 2)] + [{**d0, "id": 20, "ma": "H", "tv": 8}, {**d0, "id": 21, "ma": "I", "tv": 7}, {**d0, "id": 22, "ma": "J", "cogs": None}]
goc = copy.deepcopy(vao)
hoan_vao = [hoan(1, 60, 1), hoan(1, 50, 2), hoan(1, 40, 3), hoan(1, -1, 4), hoan(1, 0, -1), hoan(99, 5, 1)]
tot, nhan, loi = validate_inputs(vao, hoan_vao, {9: None, 8: T - timedelta(days=1)}, {"S"})
k([x["ma"] for x in tot] == ["A", "H", "I", "J"] and [x["tv"] for x in tot] == [9, None, None, 9], f"đơn hợp lệ {tot}")
k([x[1] for x in loi[:8]] == [x[0] for x in sai], f"lý do {loi}")
k([h["so_tien"] for h in nhan] == [60, 40] and vao == goc and tot[3]["cogs"] is None, "khoản hoàn hợp lệ, không đổi đầu vào, không đoán giá vốn")
k({"Tổng tiền hoàn vượt giá trị đơn", "Số tiền hoàn âm hoặc thiếu", "Hoàn trước khi thanh toán", "Hoàn cho đơn không hợp lệ hoặc không thành công"} <= {x[1] for x in loi}, "lý do từ chối hoàn")

# bất biến trên dữ liệu ngẫu nhiên có hạt giống cố định
r_ = Random(20261130)
for _ in range(400):
    ds = [don(i, r_.randint(1, 12 * TR), r_.randint(0, 9), r_.choice((0, .008, .011, .015)), T + timedelta(hours=r_.randint(0, 600))) for i in range(r_.randint(1, 8))]
    con, hs = {x["id"]: x["P"] for x in ds}, []
    for _ in range(r_.randint(0, 5)):
        x = r_.choice(ds)
        if con[x["id"]]:
            t = r_.randint(1, con[x["id"]])
            con[x["id"]] -= t
            hs.append({"id": x["id"], "so_tien": t, "luc": T + timedelta(days=30 + len(hs)) if r_.random() < .5 else x["h_k"] - timedelta(minutes=1)})
    hs.sort(key=lambda h: h["luc"])
    delta = r_.randint(0, 1)
    a = apply_refund(ds, hs, BAC, delta)
    k(sum(a["c_k"]) == a["C"] and all(type(c) is int and c >= 0 for c in a["c_k"]), "tổng phân bổ khác hoa hồng kỳ")
    k(sum(a["ghi_nhan"]) + sum(x["delta_C"] for x in a["dieu_chinh"] if x["can_tru"]) == a["C"], "ba trạng thái không khớp tổng")
    k(a["C"] == tiered_commission(ctv_sales([(x["P"], x["P"] - con[x["id"]], x["mdr"]) for x in ds], delta)[1], BAC), "khác tính một lần từ đầu")
    A = [r_.randint(-3 * TR, 3 * TR) for _ in range(6)]
    pay, du = settle_payout(A)
    k(min(pay) >= 0 and max(du) <= 0 and sum(pay) + du[-1] == sum(A), "chi trả không cân")
k.xong()
