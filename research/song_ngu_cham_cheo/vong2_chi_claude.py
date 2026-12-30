"""Vòng 2 do Claude chấm trước, Gemini xác nhận sau (khi lượt vòng 2 thường của Gemini không chạy được).

  python3 vong2_chi_claude.py xn  <thu_muc_cuon> <thu_muc_anh> <kq_claude.jsonl>...   → xn_claude_de/
  python3 cham_gemini.py <thu_muc_cuon>/xn_claude_de <thu_muc_cuon>/xn_claude_gemini.jsonl ...
  python3 vong2_chi_claude.py gop <thu_muc_cuon> <kq_claude.jsonl>...                  → vong2.jsonl

kq_claude.jsonl: {"dong", "han", "viet", "chon": "gemini|claude|moi", "ly_do"}. Claude xem lại ảnh và
lập luận Gemini vòng 1 rồi chốt bản cuối.

Thống nhất (dong_y=true) khi hai giám khảo cùng đứng sau một bản:
  - bản Claude vòng 2 trùng bản Gemini vòng 1  → cach "claude_theo_gemini_v1"
  - hoặc Gemini xem ảnh và chấp nhận bản Claude → cach "gemini_xac_nhan_claude_v2"
Còn lại dong_y=false (hạng C), cach "khong_thong_nhat_v2c".
Dòng đã có vòng 2 đủ hai bên (từ vong2.py gop) thì giữ nguyên, không đè.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from doi_chieu import ban_sua, chuan, doc
from vong2 import DE_XN, chia_lo, ghi_lo


def _nap(d: Path, kq: tuple[str, ...]):
    dc = {r["dong"]: r for r in map(json.loads, filter(str.strip, open(d / "doi_chieu.jsonl", encoding="utf-8")))}
    cl = {}
    for f in kq:
        cl.update(doc(Path(f)))
    cu = doc(d / "vong2.jsonl")
    co_gemini = {k for k, v in cu.items() if not str(v.get("cach", "")).endswith("_v2c")
                 and not str(v.get("cach", "")).startswith(("claude_", "gemini_xac_nhan_claude"))}
    return dc, cl, cu, co_gemini


def _trung_gemini_v1(r: dict, c: dict) -> tuple[bool, str, str]:
    hg, vg = ban_sua(r["gemini"], r["han_sv"], r["viet_sv"])
    return chuan(c["han"]) == chuan(hg) and chuan(c["viet"]) == chuan(vg), hg, vg


def xn(thu_muc: str, anh_dir: str, *kq: str) -> None:
    d = Path(thu_muc)
    dc, cl, _, co_gemini = _nap(d, kq)
    rows = [{"dong": k, "trang": dc[k]["trang"], "han": c["han"], "viet": c["viet"]}
            for k, c in sorted(cl.items()) if k not in co_gemini and not _trung_gemini_v1(dc[k], c)[0]]
    ghi_lo(d / "xn_claude_de", Path(anh_dir), chia_lo(rows, 8), DE_XN,
           lambda r: f'[dong {r["dong"]}] (trang {", ".join(r["trang"])})\nHán: {r["han"]}\nViệt: {r["viet"]}\n')


def gop(thu_muc: str, *kq: str) -> None:
    d = Path(thu_muc)
    dc, cl, cu, co_gemini = _nap(d, kq)
    xg = doc(d / "xn_claude_gemini.jsonl")
    dem = {}
    for k, c in sorted(cl.items()):
        if k in co_gemini:
            dem["giu_vong2_co_gemini"] = dem.get("giu_vong2_co_gemini", 0) + 1
            continue
        trung, hg, vg = _trung_gemini_v1(dc[k], c)
        if trung:
            cach, dong_y = "claude_theo_gemini_v1", True
        elif xg.get(k, {}).get("dong_y"):
            cach, dong_y = "gemini_xac_nhan_claude_v2", True
        else:
            cach, dong_y = "khong_thong_nhat_v2c", False
        dem[cach] = dem.get(cach, 0) + 1
        cu[k] = {"dong": k, "han": c["han"], "viet": c["viet"], "dong_y": dong_y, "cach": cach,
                 "ly_do": {"claude": c.get("ly_do"), "gemini": dc[k]["gemini"].get("ghi_chu"),
                           "gemini_xn": xg.get(k, {}).get("ly_do")},
                 "gemini": {"han": hg, "viet": vg}}
    with open(d / "vong2.jsonl", "w", encoding="utf-8") as f:
        for k in sorted(cu):
            f.write(json.dumps(cu[k], ensure_ascii=False) + "\n")
    thieu = sorted(k for k, v in cu.items() if v.get("cach") == "khong_thong_nhat_v2c" and k not in xg)
    print(f"vòng 2 Claude + Gemini xác nhận: {len(cl)} dòng {dem}; chưa có Gemini xác nhận: {len(thieu)}")


if __name__ == "__main__":
    {"xn": lambda: xn(*sys.argv[2:]), "gop": lambda: gop(*sys.argv[2:])}[sys.argv[1]]()
