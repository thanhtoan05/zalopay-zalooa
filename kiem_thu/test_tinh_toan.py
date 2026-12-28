"""So kết quả của web với notebook (kết quả notebook đã xuất sẵn trong ket_qua_notebook.json)."""
import json
from datetime import datetime
from pathlib import Path

from chung import Kiem, app_tam

import nap_du_lieu
from mo_hinh import ChuongTrinh, DieuChinh, Shop, ThanhVien, phien as db
from nghiep_vu import hoan_theo_lich, loi_nhuan, quyet_toan, tinh_shop
from sqlalchemy import select
from tai_chinh import settle_payout

k = Kiem("tính toán")
E = json.loads(Path(__file__).with_name("ket_qua_notebook.json").read_text(encoding="utf8"))
app_tam()
nap_du_lieu.nap(noi=lambda *_: 0, demo=True)
MA = {"my-pham-lan-anh": "PRG01", "thoi-trang-mint": "PRG02", "gia-dung-nhat-minh": "PRG03"}
lech = []                                                # chênh lệch với notebook, do web làm tròn tới đồng còn notebook thì không


def khop(a, b, mo_ta):
    """Notebook giữ số lẻ của từng đơn, web làm tròn từng đơn tới đồng: mỗi đơn lệch tối đa nửa đồng."""
    lech.append(abs(float(a) - b))
    k(lech[-1] < 3, mo_ta)


shops = db.scalars(select(Shop).where(Shop.ma.in_(MA))).all()
so = 0
for ngay in ("2026-09-30", "2026-10-31", "2026-11-30", "2026-12-31"):
    d = datetime.fromisoformat(ngay + "T23:59:59")
    for s in shops:
        if d > s.ngay_demo:
            hoan_theo_lich(s, s.ngay_demo, d)
            s.ngay_demo = d
            db.flush()
        kq = tinh_shop(s, d)
        for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == s.id)):
            for ky in kq["ky_don"]:
                h, e = kq["hoa_hong"].get((t.id, ky)), E[ngay]["com"].get(f"{t.ma}|{ky}")
                w = [h[c] for c in ("S", "C", "cho", "kha_dung", "can_tru", "bac")] if h else [0] * 6
                for a, b in zip(w, e or [0] * 6):
                    so += 1
                    khop(a, b, f"{ngay} {t.ma} {ky}: {w} / {e}")
            A = kq["A"].get(t.id, dict.fromkeys(kq["ky_qt"], 0))
            for ky, tra, du in zip(A, *settle_payout(A.values())):
                e = E[ngay]["pay"].get(f"{t.ma}|{ky}", [0, 0, 0])
                for a, b in zip((A[ky], tra, du), e):
                    so += 1
                    khop(a, b, f"{ngay} chi {t.ma} {ky}: {A[ky], tra, du} / {e}")
        ct = db.scalar(select(ChuongTrinh).where(ChuongTrinh.shop_id == s.id))
        k(ct.ma == MA[s.ma], "mã chương trình " + ct.ma)
        r, e = loi_nhuan(kq, kq["cs"][ct.id].tham_so(ngay[:7]).theta), E[ngay]["cm"][MA[s.ma]]
        k(sum(x["c_k"] for x in kq["don"]) == sum(h["C"] for h in kq["hoa_hong"].values()) and all(type(x["c_k"]) is int for x in kq["don"]), "tổng phân bổ theo đơn khác tổng theo cộng tác viên")
        for a, b in zip((r["NR"], r["hoa_hong"], r["CM"], r["canh_bao"]), e):
            so += 1
            khop(a, b, f"{ngay} {s.ma}: {r} / {e}")
# chi kỳ 11 vào ngày 05/12: số chi phải đúng bằng số tạm tính trong bảng, không lệch 1đ do làm tròn
for s in shops:
    kq = tinh_shop(s, datetime(2026, 12, 5, 9))
    for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == s.id)):
        q = quyet_toan(kq, t)
        k(q["con"] == next(x["tra"] for x in q["bang"] if x["ky"] == "2026-11"), f"số chi {t.ma}: {q['con']}")
    # bản ghi điều chỉnh lập lúc hoàn: thời điểm, cách xử lý khớp với lần tính lại
    ghi = {x.hoan_id: x for x in db.scalars(select(DieuChinh).join(ThanhVien, ThanhVien.id == DieuChinh.thanh_vien_id).where(ThanhVien.shop_id == s.id))}
    k(len(ghi) == len(kq["dieu_chinh"]) and all(ghi[x["hoan_id"]].can_tru == x["can_tru"] and ghi[x["hoan_id"]].luc == x["luc"] for x in kq["dieu_chinh"]), f"bản ghi điều chỉnh {s.ma}")
# shop demo: đúng số ở phần ví dụ của đặc tả
s = db.scalar(select(Shop).where(Shop.ma == "nha-sach-ha-an"))
kq = tinh_shop(s)
tv = {t.ma: t for t in kq["tv"].values()}
h = lambda ma, ky: kq["hoa_hong"][tv[ma].id, ky]
k((h("HAAN01", "2026-10")["C"], h("HAAN01", "2026-10")["can_tru"], h("HAAN01", "2026-10")["kha_dung"]) == (2_020_000, -580_000, 2_600_000), "35 triệu hoàn 6 triệu")
k((h("HAAN02", "2026-11")["S"], h("HAAN02", "2026-11")["C"]) == (35_000_000, 2_600_000), "35 triệu")
k((h("HAAN03", "2026-11")["C"], h("HAAN03", "2026-11")["can_tru"]) == (2_000_000, 0), "hoàn trong thời gian giữ")
ln = lambda ma, ky="2026-11": loi_nhuan(kq, .1, ky, tv[ma].id)
k(ln("HAAN03")["vi_pham"] == ["m"] and ln("HAAN04")["m"] is None and ln("HAAN04")["NR"] < 0 and ln("HAAN04B", "2026-10")["thieu"], "ba trường hợp biên lợi nhuận")
q = quyet_toan(kq, tv["HAAN05"])
k(q["toi"]["tra"] == 0 and q["toi"]["du"] == -500_000 and [x["tra"] for x in q["bang"] if x["da_chi"]] == [500_000], f"cấn trừ lớn hơn khả dụng {q['toi']}")
# notebook lệch bao nhiêu
print(f"  lệch lớn nhất so với notebook {max(lech):.2f}đ; số giá trị lệch từ 1đ: {sum(x >= 1 for x in lech)}/{len(lech)}")
k.xong(f"{so} giá trị")
