"""Gom doi_chieu.jsonl của mọi cuốn → bộ song ngữ Hán–Việt có hạng chất lượng.

  python3 xuat_bo_du_lieu.py <01_interim/cham_cheo_sv> <03_derived/song_ngu_sv_vN>

Ra:
  cap_cau.jsonl     mọi cặp (cả hạng C), mỗi cặp: id, sinh_vien, cuon, dong, trang, hang, han, viet, han_sv, viet_sv, nguon
  train/dev/test.jsonl  chỉ hạng A+B, chia THEO CUỐN (cùng một cuốn không nằm ở hai phần → không rò rỉ).
                    Danh sách cuốn dev/test ghi cố định ở PHAN_CUON; cuốn chưa có tên ở đó vào train.
  thong_ke.json     số cặp theo hạng/cuốn, tỷ lệ lỗi từng giám khảo, kappa từng cuốn

Không có người duyệt: đây là bộ "hai máy thống nhất", không phải gold. Không đặt vào 02_gold.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Chọn tay 28/12/2026 trên 15 cuốn (3.130 cặp A+B) để dev/test mỗi phần ~10% số cặp, mỗi phần có
# hai sinh viên. Không đổi tên cũ khi thêm cuốn mới, để kết quả trên dev/test so sánh được giữa các bản.
PHAN_CUON = {
    "dev": ["pdf-1000-mai", "nlv-1042", "nom-1255"],
    "test": ["nom-595", "tq-347", "tq-950"],
}


def main(vao: str, ra: str) -> None:
    src, out = Path(vao), Path(ra)
    out.mkdir(parents=True, exist_ok=True)
    rows, thong_ke = [], {"cuon": {}}
    for dc in sorted(src.glob("*/*/doi_chieu.jsonl")):
        sv, cuon = dc.parent.parent.name, dc.parent.name
        tk = json.loads((dc.parent / "tong_ket.json").read_text(encoding="utf-8"))
        thong_ke["cuon"][f"{sv}/{cuon}"] = tk
        for l in dc.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            rows.append({"id": f"{cuon}:{r['dong']:04d}", "sinh_vien": sv, "cuon": cuon, "dong": r["dong"],
                         "trang": r["trang"], "hang": r["hang"], "nguon": r["nguon"], "han": r["han"],
                         "viet": r["viet"], "han_sv": r["han_sv"], "viet_sv": r["viet_sv"]})
    with open(out / "cap_cau.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    gan = {c: k for k, ds in PHAN_CUON.items() for c in ds}
    phan = {c: gan.get(c, "train") for c in sorted({r["cuon"] for r in rows})}
    dem = {"train": 0, "dev": 0, "test": 0}
    files = {k: open(out / f"{k}.jsonl", "w", encoding="utf-8") for k in dem}
    for r in rows:
        if r["hang"] in ("A", "B"):
            k = phan[r["cuon"]]
            files[k].write(json.dumps({"id": r["id"], "han": r["han"], "viet": r["viet"], "hang": r["hang"]},
                                      ensure_ascii=False) + "\n")
            dem[k] += 1
    for f in files.values():
        f.close()
    hang = {h: sum(r["hang"] == h for r in rows) for h in "ABC"}
    thong_ke.update({"tong_cap": len(rows), "hang": hang, "chia": dem, "phan_cuon": phan,
                     "ghi_chu": "Hai giám khảo máy (Claude, Gemini web) thống nhất; chưa có người duyệt — không phải gold."})
    (out / "thong_ke.json").write_text(json.dumps(thong_ke, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"tong_cap": len(rows), "hang": hang, "chia": dem}, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
