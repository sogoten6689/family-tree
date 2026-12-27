"""Vòng 2 cho các dòng hai giám khảo bất đồng (hạng C sau doi_chieu.py).

  python3 vong2.py de <thu_muc_cuon> <anh_dir>   → vong2_de/lo_XX.txt/json: mỗi dòng bất đồng kèm nhận định
                                                    của CẢ HAI bên; chạy bằng cham_gemini.py như đề thường.
  python3 vong2.py xn <thu_muc_cuon> <anh_dir>   → xn_de/: dòng mà bản cuối hai bên còn khác chữ → gửi bản của
                                                    Claude cho Gemini xác nhận (chạy bằng cham_gemini.py → xn_gemini.jsonl).
  python3 vong2.py gop <thu_muc_cuon>            → vong2.jsonl cho doi_chieu.py.

Ở vòng 2 mỗi bên trả {"dong", "han", "viet", "ly_do"}: câu Hán và câu Việt cuối cùng mình cho là đúng.
Hai bên cùng một bản (bỏ khoảng trắng) → dong_y=true (hạng B). Khác chữ → Gemini xác nhận bản của Claude
(bước xn): chấp nhận → dong_y=true; bác → dong_y=false (hạng C, loại khỏi bộ huấn luyện).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DE_V2 = """Hai người thẩm định đã chấm độc lập các cặp câu Hán – Việt dưới đây (gia phả Hán Nôm) và KHÔNG thống nhất.
Đính kèm là ảnh trang gốc. Với mỗi dòng: xem lại ảnh, cân nhắc lập luận của CẢ HAI bên, rồi đưa ra bản cuối.
- Chỉ sửa chữ Hán khi đọc được rõ trên ảnh; không đọc rõ thì giữ như bài sinh viên.
- Vế Việt: dịch đủ, đúng nghĩa câu Hán cuối cùng; giữ văn phong bài, chỉ sửa chỗ sai.
Chỉ trả về MỘT mảng JSON, mỗi phần tử: {"dong": <số>, "han": "<câu Hán cuối>", "viet": "<câu Việt cuối>", "ly_do": "<ngắn>"}"""


def doc(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def tom_tat(n: dict) -> str:
    phan = []
    phan.append("Hán đúng" if n["han_dung"] else f"Hán sai {n.get('loi_han')} → {n.get('han_sua')}")
    phan.append("Việt đúng" if n["viet_nhan"] == "dung" else f"Việt {n['viet_nhan']} → {n.get('viet_sua')}")
    if n.get("ghi_chu"):
        phan.append(f"ghi chú: {n['ghi_chu']}")
    return "; ".join(phan)


MAX_ANH = 6  # nhiều ảnh quá trong một lần gửi thì Gemini bỏ sót ảnh (vòng 2 lô 1: 10 ảnh, báo thiếu trang 014)

DE_XN = """Dưới đây là bản cuối do một người thẩm định đề xuất cho các cặp câu Hán – Việt (gia phả Hán Nôm), kèm ảnh trang gốc.
Với mỗi dòng, kiểm tra: (1) câu Hán khớp ảnh; (2) câu Việt dịch đủ, đúng nghĩa câu Hán đó (khác chữ với cách bạn dịch vẫn
chấp nhận được nếu đúng và đủ nghĩa). Chấp nhận thì dong_y=true; chỉ bác (false) khi có lỗi cụ thể, nêu rõ trong ly_do.
Chỉ trả về MỘT mảng JSON, mỗi phần tử: {"dong": <số>, "dong_y": true/false, "ly_do": "<ngắn>"}"""


def chia_lo(rows: list[dict], moi_lo: int) -> list[list[dict]]:
    """Chia theo thứ tự, mỗi lô tối đa moi_lo dòng và MAX_ANH trang ảnh."""
    lo, cur, anh = [], [], set()
    for r in rows:
        moi = anh | set(r["trang"])
        if cur and (len(cur) >= moi_lo or len(moi) > MAX_ANH):
            lo.append(cur)
            cur, moi = [], set(r["trang"])
        cur.append(r)
        anh = moi
    if cur:
        lo.append(cur)
    return lo


def ghi_lo(out: Path, anh: Path, lo: list[list[dict]], dau: str, than) -> None:
    out.mkdir(exist_ok=True)
    for i, nhom in enumerate(lo, 1):
        trang = sorted({t for r in nhom for t in r["trang"]})
        (out / f"lo_{i:02d}.txt").write_text(f"{dau}\n\nẢnh đính kèm: {', '.join(trang)}.\n\n" + "\n".join(than(r) for r in nhom),
                                             encoding="utf-8")
        (out / f"lo_{i:02d}.json").write_text(json.dumps(
            {"anh": [str(next(anh.glob(t + ".*"))) for t in trang], "dong": [r["dong"] for r in nhom]},
            ensure_ascii=False), encoding="utf-8")
    print(f"{sum(map(len, lo))} dòng → {len(lo)} lô ở {out}")


def tao_xn(thu_muc: str, anh_dir: str) -> None:
    d = Path(thu_muc)
    dc = {r["dong"]: r for r in doc(d / "doi_chieu.jsonl")}
    g = {r["dong"]: r for r in doc(d / "vong2_gemini.jsonl")}
    c = {r["dong"]: r for r in doc(d / "vong2_claude.jsonl")}
    khac = [k for k in sorted(set(g) & set(c))
            if not (chuan(g[k]["han"]) == chuan(c[k]["han"]) and chuan(g[k]["viet"]) == chuan(c[k]["viet"]))]
    rows = [{"dong": k, "trang": dc[k]["trang"], "han": c[k]["han"], "viet": c[k]["viet"]} for k in khac]
    ghi_lo(d / "xn_de", Path(anh_dir), chia_lo(rows, 8), DE_XN,
           lambda r: f'[dong {r["dong"]}] (trang {", ".join(r["trang"])})\nHán: {r["han"]}\nViệt: {r["viet"]}\n')


def tao_de(thu_muc: str, anh_dir: str, moi_lo: int = 8) -> None:
    d, anh = Path(thu_muc), Path(anh_dir)
    c = [r for r in doc(d / "doi_chieu.jsonl") if r["hang"] == "C" and r["nguon"] == "bat_dong"]
    out = d / "vong2_de"
    out.mkdir(exist_ok=True)
    for i, nhom in enumerate(chia_lo(c, moi_lo), 1):  # ≤ moi_lo dòng và ≤ MAX_ANH ảnh mỗi lô
        so = f"{i:02d}"
        trang = sorted({t for r in nhom for t in r["trang"]})
        than = "\n".join(
            f'[dong {r["dong"]}] (trang {", ".join(r["trang"])})\nHán (sinh viên): {r["han_sv"]}\n'
            f'Việt (sinh viên): {r["viet_sv"]}\nNgười A: {tom_tat(r["claude"])}\nNgười B: {tom_tat(r["gemini"])}\n'
            for r in nhom
        )
        (out / f"lo_{so}.txt").write_text(f"{DE_V2}\n\nẢnh đính kèm: {', '.join(trang)}.\n\n{than}", encoding="utf-8")
        (out / f"lo_{so}.json").write_text(json.dumps(
            {"anh": [str(next(anh.glob(t + ".*"))) for t in trang], "dong": [r["dong"] for r in nhom]},
            ensure_ascii=False), encoding="utf-8")
    print(f"{len(c)} dòng bất đồng → {len(list(out.glob('lo_*.txt')))} lô vòng 2")


def chuan(s: str) -> str:
    return "".join((s or "").split()).rstrip("。.")


def gop(thu_muc: str) -> None:
    d = Path(thu_muc)
    g = {r["dong"]: r for r in doc(d / "vong2_gemini.jsonl")}
    c = {r["dong"]: r for r in doc(d / "vong2_claude.jsonl")}
    xn = {r["dong"]: r for r in doc(d / "xn_gemini.jsonl")}
    with open(d / "vong2.jsonl", "w", encoding="utf-8") as f:
        for k in sorted(set(g) & set(c)):
            trung = chuan(g[k]["han"]) == chuan(c[k]["han"]) and chuan(g[k]["viet"]) == chuan(c[k]["viet"])
            dong_y = trung or bool(xn.get(k, {}).get("dong_y"))
            f.write(json.dumps({"dong": k, "han": c[k]["han"], "viet": c[k]["viet"], "dong_y": dong_y,
                                "cach": "trung_nhau" if trung else ("gemini_xac_nhan" if dong_y else "khong_thong_nhat"),
                                "ly_do": {"claude": c[k].get("ly_do"), "gemini": g[k].get("ly_do"),
                                          "gemini_xn": xn.get(k, {}).get("ly_do")},
                                "gemini": {"han": g[k]["han"], "viet": g[k]["viet"]}},
                               ensure_ascii=False) + "\n")
    print(f"vòng 2: {len(set(g) & set(c))} dòng; thiếu Gemini {sorted(set(c) - set(g))}, thiếu Claude {sorted(set(g) - set(c))}")


if __name__ == "__main__":
    {"de": lambda: tao_de(sys.argv[2], sys.argv[3]), "xn": lambda: tao_xn(sys.argv[2], sys.argv[3]),
     "gop": lambda: gop(sys.argv[2])}[sys.argv[1]]()
