"""Chia việc GHÉP MẢNH: gom các cặp hạng C không trọn ý thành chuỗi để Claude ghép thành đơn vị trọn ý.

  python3 ghep_manh.py chia <thu_muc_cuon> [--co 60]      → <thu_muc_cuon>/ghep/viec_NN.json
  python3 ghep_manh.py kiem <thu_muc_cuon>                → kiểm kq_NN.jsonl: mỗi dòng đúng một lần

Hướng dẫn cho phiên chạy: HUONG_DAN_GHEP_MANH.md.

Khác bản thử 29/12 (13/36 đơn vị trọn ý):
  - mỗi chuỗi có thêm 1 dòng ngữ cảnh ở mỗi đầu (dòng hạng A/B hoặc C trọn ý), được phép ghép vào đơn vị;
  - các chuỗi xếp theo trang đầu; chuỗi có trang chạm trang cuối của chuỗi trước được đánh dấu
    `noi_duoc_chuoi_truoc`, cho phép một đơn vị nối qua hai chuỗi (câu sang trang).
    Thứ tự dòng TRONG chuỗi vẫn theo bài sinh viên, vì gán trang còn nhiễu.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _manh(r: dict) -> bool:
    c, g = r.get("claude"), r.get("gemini")
    hai_ben_tron = bool(c and g and c.get("tron_y") and g.get("tron_y"))
    return r["hang"] == "C" and not hai_ben_tron


def _ban(n: dict | None, h: str, v: str) -> tuple[str, str]:
    if not n:
        return h, v
    return (n["han_sua"] if not n.get("han_dung") and n.get("han_sua") else h,
            n["viet_sua"] if n.get("viet_nhan") != "dung" and n.get("viet_sua") else v)


def _mo(r: dict, ngu_canh: bool) -> dict:
    d = {"dong": r["dong"], "trang": r["trang"], "han_sv": r["han_sv"], "viet_sv": r["viet_sv"]}
    if ngu_canh:
        d["ngu_canh"] = True  # dòng đã đạt, chỉ ghép vào khi cần để trọn câu
        d["ban_thong_nhat"] = {"han": r["han"], "viet": r["viet"]}
    elif r.get("nguon") == "manh_thong_nhat" or (r.get("vong2") or {}).get("dong_y"):
        d["ban_thong_nhat"] = {"han": r["han"], "viet": r["viet"]}
    else:
        for ten in ("claude", "gemini"):
            h, v = _ban(r.get(ten), r["han_sv"], r["viet_sv"])
            d[f"{ten}_v1"] = {"han": h, "viet": v}
    return d


def _trang(r: dict) -> list[int]:
    return [int(t) for t in r["trang"] if str(t).isdigit()] or [0]


def chia(thu_muc: str, co: int) -> None:
    d = Path(thu_muc)
    rs = [json.loads(l) for l in open(d / "doi_chieu.jsonl", encoding="utf-8") if l.strip()]
    chuoi, cur = [], []
    for i, r in enumerate(rs):
        if not _manh(r):
            if cur:
                chuoi.append(cur)
                cur = []
            continue
        if cur and not (r["dong"] == rs[i - 1]["dong"] + 1 and _manh(rs[i - 1])
                        and min(abs(a - b) for a in _trang(r) for b in _trang(rs[i - 1])) <= 1):
            chuoi.append(cur)
            cur = []
        cur.append(i)
    if cur:
        chuoi.append(cur)

    khoi = []
    for idx in chuoi:
        dau, cuoi = idx[0], idx[-1]
        dong = [_mo(rs[dau - 1], True)] if dau > 0 and not _manh(rs[dau - 1]) else []
        dong += [_mo(rs[i], False) for i in idx]
        if cuoi + 1 < len(rs) and not _manh(rs[cuoi + 1]):
            dong.append(_mo(rs[cuoi + 1], True))
        khoi.append({"trang_dau": min(_trang(rs[dau])), "trang_cuoi": max(_trang(rs[cuoi])), "dong": dong})
    khoi.sort(key=lambda k: (k["trang_dau"], k["dong"][0]["dong"]))
    for a, b in zip(khoi, khoi[1:]):
        if b["trang_dau"] <= a["trang_cuoi"] + 1:  # chạm hoặc chồng trang
            b["noi_duoc_chuoi_truoc"] = True

    ra = d / "ghep"
    ra.mkdir(exist_ok=True)
    viec, n = [[]], 0
    for k in khoi:
        # cắt ở chỗ không nối được nếu quá `co`; quá 1,25×`co` thì cắt cả chỗ nối được (mất ít câu sang trang)
        if viec[-1] and ((n + len(k["dong"]) > co and not k.get("noi_duoc_chuoi_truoc"))
                         or n + len(k["dong"]) > co * 5 // 4):
            viec.append([])
            n = 0
        viec[-1].append(k)
        n += len(k["dong"])
    for i, v in enumerate(viec, 1):
        for k in v[:1]:
            k.pop("noi_duoc_chuoi_truoc", None)  # chuỗi trước nằm ở việc khác
        json.dump({"cuon": d.name, "sinh_vien": d.parent.name, "chuoi": v},
                  open(ra / f"viec_{i:02d}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    so_manh = sum(len(x) for x in chuoi)
    print(f"{d.name}: {so_manh} dòng mảnh, {len(khoi)} chuỗi → {len(viec)} việc ở {ra}")


def kiem(thu_muc: str) -> None:
    ra = Path(thu_muc) / "ghep"
    for f in sorted(ra.glob("viec_*.json")):
        kq = f.with_name(f.name.replace("viec_", "kq_").replace(".json", ".jsonl"))
        can = {x["dong"] for k in json.load(open(f, encoding="utf-8"))["chuoi"] for x in k["dong"] if not x.get("ngu_canh")}
        if not kq.exists():
            print(f"{f.name}: chưa có kết quả")
            continue
        dv = [json.loads(l) for l in open(kq, encoding="utf-8") if l.strip()]
        dem = {}
        for u in dv:
            for x in u["dong"]:
                dem[x] = dem.get(x, 0) + 1
        thieu = sorted(can - dem.keys())
        lap = sorted(k for k, v in dem.items() if v > 1)
        tron = sum(bool(u.get("tron")) for u in dv)
        print(f"{kq.name}: {len(dv)} đơn vị, {tron} trọn ý; thiếu {thieu[:10]}{'…' if len(thieu) > 10 else ''}; lặp {lap[:10]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("lenh", choices=["chia", "kiem"])
    ap.add_argument("thu_muc")
    ap.add_argument("--co", type=int, default=60, help="số dòng tối đa mỗi việc (không cắt giữa hai chuỗi nối được)")
    a = ap.parse_args()
    chia(a.thu_muc, a.co) if a.lenh == "chia" else kiem(a.thu_muc)
