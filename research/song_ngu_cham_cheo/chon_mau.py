"""Chọn các cặp Claude phải chấm khi chạy cả bộ (thiết kế đã duyệt 20/12/2026):
mọi cặp Gemini báo lỗi + 5% (tối thiểu 5) ngẫu nhiên trong số cặp Gemini chấm đúng.

  python3 chon_mau.py <thu_muc_cuon> [ty_le=0.05]   → claude_can_cham.json {"bao_loi": [...], "mau_dung": [...]}

Mẫu ngẫu nhiên cố định theo tên cuốn (chạy lại ra cùng mẫu). Phần "mau_dung" dùng để ước lượng tỷ lệ
Gemini bỏ sót lỗi; các cặp Gemini đúng không nằm trong mẫu → hạng A nhưng ghi kiem_cheo=false.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from pathlib import Path


TY_LE_NEON = 0.15


def co_loi(n: dict) -> bool:
    return (not n["han_dung"]) or n["viet_nhan"] != "dung" or not n.get("tron_y", True)


def main(thu_muc: str, ty_le: str = "0.05") -> None:
    d = Path(thu_muc)
    g = {(x := json.loads(l))["dong"]: x for l in (d / "gemini.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    caps = [json.loads(l)["dong"] for l in (d / "gan_trang.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    thieu = [k for k in caps if k not in g]
    bao_loi = sorted(k for k in g if co_loi(g[k]))
    dung = sorted(k for k in g if not co_loi(g[k]))
    rng = random.Random(int(hashlib.sha1(d.name.encode()).hexdigest()[:8], 16))
    # Neon hay bỏ sót lỗi hơn Carbon (đo 21/12) nên kiểm 15% thay vì 5%. Helium (dự phòng từ 25/12, chưa đo) cũng 15%.
    mau = []
    for nhom, tl in (([k for k in dung if g[k]["che_do"].startswith(("Neon", "Helium"))], TY_LE_NEON),
                     ([k for k in dung if not g[k]["che_do"].startswith(("Neon", "Helium"))], float(ty_le))):
        mau += rng.sample(nhom, min(len(nhom), max(5, math.ceil(len(nhom) * tl)))) if nhom else []
    mau.sort()
    (d / "claude_can_cham.json").write_text(json.dumps(
        {"bao_loi": bao_loi, "mau_dung": mau, "gemini_thieu": thieu}, ensure_ascii=False), encoding="utf-8")
    print(f"{d.name}: {len(caps)} cặp; Gemini báo lỗi {len(bao_loi)}, đúng {len(dung)} → mẫu {len(mau)}; Gemini thiếu {len(thieu)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
