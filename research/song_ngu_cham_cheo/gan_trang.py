"""Gắn mỗi cặp câu trong TSV của sinh viên với trang ảnh chứa nó.

TSV không ghi số trang. `cap_cau.csv` (OCR máy, theo trang/dòng) thì có. Ta so bigram chữ Hán của
từng câu với chữ OCR của từng trang, rồi chọn dãy trang không giảm (văn bản đi theo thứ tự trang)
có tổng điểm lớn nhất; câu khớp rõ một trang (≥ NGUONG_RO) thì lấy thẳng trang đó, vì có bài không
theo thứ tự trang. Câu vắt qua hai trang được ghi cả trang kế nếu trang đó cũng khớp đáng kể.

Đầu ra (JSONL, mỗi dòng một cặp):
  {"dong": 1, "han": ..., "viet": ..., "trang": ["003"], "diem": 0.82, "chac": true}
`chac` = false khi điểm thấp hơn NGUONG_CHAC: không đoán, để người/LLM xem cả hai trang lân cận.

Dùng:  python gan_trang.py <thu_muc_cuon> <ra.jsonl>
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

NGUONG_CHAC = 0.35  # tỷ lệ bigram của câu tìm thấy trong trang
NGUONG_VAT = 0.25
NGUONG_RO = 0.6     # khớp từ mức này trở lên thì tin điểm của riêng câu hơn thứ tự trang   # trang kế cũng khớp ít nhất chừng này thì coi là câu vắt trang
HAN_RE = re.compile(r"[\u3400-\u9fff\U00020000-\U0003134f\uf900-\ufaff]")


def chu_han(s: str) -> str:
    return "".join(HAN_RE.findall(s))


def bigram(s: str) -> set[str]:
    s = chu_han(s)
    return {s[i:i + 2] for i in range(len(s) - 1)} or ({s} if s else set())


def doc_trang(cap_cau: Path) -> list[tuple[str, set[str]]]:
    rows = list(csv.DictReader(cap_cau.open(encoding="utf-8-sig")))
    trang: dict[str, list[tuple[int, str]]] = {}
    for r in rows:
        trang.setdefault(r["trang"], []).append((int(r["dong"] or 0), r["han"]))
    return [(t, bigram("".join(h for _, h in sorted(v)))) for t, v in sorted(trang.items())]


def doc_cap(tsv: Path) -> list[dict]:
    out = []
    for i, line in enumerate(tsv.read_text(encoding="utf-8").split("\n"), 1):
        if not line.strip():
            continue
        han, _, viet = line.partition("\t")
        out.append({"dong": i, "han": han, "viet": viet})
    return out


def gan(caps: list[dict], trang: list[tuple[str, set[str]]]) -> list[dict]:
    n, m = len(caps), len(trang)
    bg = [bigram(c["han"]) for c in caps]
    diem = [[len(b & t) / len(b) if b else 0.0 for _, t in trang] for b in bg]
    # DP: best[i][p] = tổng điểm tốt nhất khi câu i nằm ở trang p, các trang không giảm.
    best = [[0.0] * m for _ in range(n)]
    back = [[0] * m for _ in range(n)]
    for p in range(m):
        best[0][p] = diem[0][p]
    for i in range(1, n):
        run, arg = -1.0, 0
        for p in range(m):
            if best[i - 1][p] > run:
                run, arg = best[i - 1][p], p
            best[i][p] = run + diem[i][p]
            back[i][p] = arg
    p = max(range(m), key=lambda q: best[n - 1][q])
    chon = [0] * n
    for i in range(n - 1, -1, -1):
        chon[i] = p
        p = back[i][p]
    # Bài không theo thứ tự trang (vd nom-207: dòng 18 ở trang 085, dòng 401 ở trang 013): câu khớp rõ
    # một trang thì lấy trang đó; thứ tự trang (DP) chỉ dùng cho câu khớp yếu. Hoà điểm → trang gần trang DP.
    for i in range(n):
        tot = max(diem[i])
        if tot >= NGUONG_RO and diem[i][chon[i]] < tot:
            chon[i] = min((q for q in range(m) if diem[i][q] == tot), key=lambda q: abs(q - chon[i]))
    out = []
    for i, c in enumerate(caps):
        p = chon[i]
        ds = [trang[p][0]]
        cuoi_trang = i + 1 == n or chon[i + 1] != p  # câu cuối trang thường vắt sang trang sau
        if p + 1 < m and (diem[i][p + 1] >= NGUONG_VAT or cuoi_trang):
            ds.append(trang[p + 1][0])
        s = round(diem[i][p], 3)
        out.append({**c, "trang": ds, "diem": s, "chac": s >= NGUONG_CHAC})
    return out


def main(bdir: str, ra: str) -> None:
    b = Path(bdir)
    tsv = next(b.glob("*_parallel.tsv"))
    kq = gan(doc_cap(tsv), doc_trang(b / "cap_cau.csv"))
    Path(ra).parent.mkdir(parents=True, exist_ok=True)
    with open(ra, "w", encoding="utf-8") as f:
        for r in kq:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    chac = sum(r["chac"] for r in kq)
    print(f"{tsv.name}: {len(kq)} cặp, gắn chắc {chac} ({chac / len(kq):.0%})")


if __name__ == "__main__":
    main(*sys.argv[1:3])
