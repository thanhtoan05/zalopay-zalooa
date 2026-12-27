"""So kết quả của web với notebook (kết quả notebook đã xuất sẵn trong ket_qua_notebook.json)."""
import json
from datetime import datetime
from pathlib import Path

from chung import Kiem, app_tam

import nap_du_lieu
from mo_hinh import Shop, ThanhVien, phien as db
from nghiep_vu import ChinhSach, hoan_theo_lich, loi_nhuan, tinh_shop
from sqlalchemy import select
from tinh_toan import settle_payout

k = Kiem("tính toán")
E = json.loads(Path(__file__).with_name("ket_qua_notebook.json").read_text(encoding="utf8"))
app_tam()
nap_du_lieu.nap(noi=lambda *_: 0)
shops = db.scalars(select(Shop)).all()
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
                    k(abs(a - b) < 1, f"{ngay} {t.ma} {ky}: {w} / {e}")
            A = kq["A"].get(t.id, dict.fromkeys(kq["ky_qt"], 0.0))
            for ky, tra, du in zip(A, *settle_payout(A.values())):
                e = E[ngay]["pay"].get(f"{t.ma}|{ky}", [0, 0, 0])
                for a, b in zip((A[ky], tra, du), e):
                    so += 1
                    k(abs(a - b) < 1, f"{ngay} chi {t.ma} {ky}: {A[ky], tra, du} / {e}")
        r, e = loi_nhuan(kq, ChinhSach(s).tham_so(ngay[:7]).theta), E[ngay]["cm"][{"my-pham-lan-anh": "PRG01", "thoi-trang-mint": "PRG02", "gia-dung-nhat-minh": "PRG03"}[s.ma]]
        for a, b in zip((r["NR"], r["hoa_hong"], r["CM"], r["canh_bao"]), e):
            so += 1
            k(abs(a - b) < 1, f"{ngay} {s.ma}: {r} / {e}")
# chi kỳ 11 vào ngày 05/12: số chi phải đúng bằng số tạm tính trong bảng, không lệch 1đ do làm tròn
from nghiep_vu import quyet_toan
for s in shops:
    kq = tinh_shop(s, datetime(2026, 12, 5, 9))
    for t in db.scalars(select(ThanhVien).where(ThanhVien.shop_id == s.id)):
        q = quyet_toan(kq, t.id)
        k(q["con"] == round(next(x["tra"] for x in q["bang"] if x["ky"] == "2026-11")), f"số chi {t.ma}: {q['con']}")
k.xong(f"{so} giá trị")
