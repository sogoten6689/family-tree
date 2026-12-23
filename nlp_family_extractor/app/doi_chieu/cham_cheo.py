"""Kết quả chấm chéo Claude × Gemini của một cuốn, chỉ đọc (pipeline research/song_ngu_cham_cheo).

Thư mục (không nằm trong git, đặt qua CHAM_CHEO_DIR; mặc định <backend>/data/01_interim/cham_cheo_sv như DOI_CHIEU_DIR):

    <CHAM_CHEO_DIR>/<sinh-vien>/<ma-cuon>/gan_trang.jsonl  cặp của sinh viên + trang ảnh chứa cặp
        {"dong", "han", "viet", "trang": ["003"], "diem", "chac", "trang_tay"?}
    .../gemini.jsonl, claude.jsonl   nhãn hai giám khảo chấm độc lập, cùng một bảng tiêu chí
        {"dong", "han_dung", "loi_han", "han_sua", "viet_nhan", "viet_sua", "tron_y", "tin_cay", "ghi_chu", "lo", ...}
    .../vong2.jsonl                  (tuỳ chọn) phân xử dòng bất đồng sau khi mỗi bên xem lập luận bên kia
    .../doi_chieu.jsonl              (tuỳ chọn) bản cuối từng cặp: {"dong", "hang": A|B|C, "nguon", "han", "viet"}
    .../tong_ket.json                (tuỳ chọn) tỷ lệ lỗi từng bên, đồng thuận, Cohen's kappa
    .../de/lo_*.txt                  đề chấm đã chia lô (đếm tiến độ Gemini)

Một cặp "có lỗi" theo một giám khảo khi vế Hán sai ảnh, vế Việt không "dung", hoặc cặp không trọn ý
(giống doi_chieu.py). Hạng: A giữ nguyên bài sinh viên; B dùng bản sửa hai bên cùng đưa ra; C còn bất đồng
hoặc không trọn ý, loại khỏi bộ huấn luyện.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from app.doi_chieu import service

FILES = ("gan_trang.jsonl", "gemini.jsonl", "claude.jsonl", "vong2.jsonl", "doi_chieu.jsonl", "tong_ket.json")
STAGES = ("chua_cham", "gemini_dang_cham", "cho_claude", "da_doi_chieu")


def data_dir() -> Path | None:
    raw = os.getenv("CHAM_CHEO_DIR")
    path = Path(raw) if raw else Path(__file__).resolve().parents[2] / "data" / "01_interim" / "cham_cheo_sv"
    return path if path.is_dir() else None


def book_dir(student: str, book: str) -> Path | None:
    root = data_dir()
    if root is None or not (service.is_slug(student) and service.is_slug(book)):
        return None
    bdir = root / student / book
    return bdir if (bdir / "gan_trang.jsonl").is_file() else None


def co_loi(n: dict) -> bool:
    return (not n.get("han_dung", True)) or n.get("viet_nhan", "dung") != "dung" or not n.get("tron_y", True)


def _jsonl(path: Path) -> dict[int, dict]:
    out: dict[int, dict] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rec = json.loads(line)
                out[int(rec["dong"])] = rec
            except (ValueError, KeyError, TypeError):
                continue
    return out


def _signature(bdir: Path) -> tuple:
    sig = []
    for name in FILES:
        try:
            st = (bdir / name).stat()
            sig.append((name, st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append((name, 0, 0))
    try:
        sig.append(("de", (bdir / "de").stat().st_mtime_ns, 0))
    except OSError:
        pass
    return tuple(sig)


def _nhan(n: dict | None) -> dict | None:
    if n is None:
        return None
    keys = ("han_dung", "loi_han", "han_sua", "viet_nhan", "viet_sua", "tron_y", "tin_cay", "ghi_chu", "lo", "che_do", "giam_khao")
    return {k: n.get(k) for k in keys} | {"co_loi": co_loi(n)}


@lru_cache(maxsize=32)
def _load(path: str, sig: tuple) -> dict:
    bdir = Path(path)
    caps = _jsonl(bdir / "gan_trang.jsonl")
    ge, cl = _jsonl(bdir / "gemini.jsonl"), _jsonl(bdir / "claude.jsonl")
    v2, dc = _jsonl(bdir / "vong2.jsonl"), _jsonl(bdir / "doi_chieu.jsonl")
    tong_ket = None
    try:
        tong_ket = json.loads((bdir / "tong_ket.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    rows = []
    for k in sorted(caps):
        c, g, h, kq = caps[k], ge.get(k), cl.get(k), dc.get(k)
        rows.append({
            "dong": k,
            "han": c.get("han", ""),
            "viet": c.get("viet", ""),
            "trang": c.get("trang") or [],
            "chac": bool(c.get("chac")),
            "trang_tay": c.get("trang_tay"),
            "gemini": _nhan(g),
            "claude": _nhan(h),
            "vong2": ({"dong_y": v2[k].get("dong_y"), "ly_do": v2[k].get("ly_do", "")} if k in v2 else None),
            "ket_qua": ({"hang": kq.get("hang"), "nguon": kq.get("nguon"), "han": kq.get("han"), "viet": kq.get("viet")}
                        if kq else None),
        })
    lo = sorted(p.stem[3:] for p in (bdir / "de").glob("lo_*.txt")) if (bdir / "de").is_dir() else []
    lo_xong = {str(n.get("lo")) for n in ge.values()}
    return {"rows": rows, "tong_ket": tong_ket, "summary": _summary(rows, lo, lo_xong, tong_ket)}


def _summary(rows: list[dict], lo: list[str], lo_xong: set[str], tong_ket: dict | None) -> dict:
    n = len(rows)
    gem = [r for r in rows if r["gemini"]]
    gem_loi = [r for r in gem if r["gemini"]["co_loi"]]
    cl = [r for r in rows if r["claude"]]
    cho_claude = [r for r in gem_loi if not r["claude"]]
    hang = {"A": 0, "B": 0, "C": 0}
    for r in rows:
        if r["ket_qua"] and r["ket_qua"]["hang"] in hang:
            hang[r["ket_qua"]["hang"]] += 1
    if any(hang.values()):
        stage = "da_doi_chieu"
    elif not gem:
        stage = "chua_cham"
    elif len(gem) < n:
        stage = "gemini_dang_cham"
    else:
        stage = "cho_claude"
    return {
        "so_cap": n,
        "so_lo": len(lo),
        "lo_gemini_xong": len([x for x in lo if x in lo_xong]),
        "gemini_cham": len(gem),
        "gemini_bao_loi": len(gem_loi),
        "claude_cham": len(cl),
        "cho_claude": len(cho_claude),
        "gan_trang_chac": sum(r["chac"] or bool(r["trang_tay"]) for r in rows),
        "gan_trang_tay": sum(bool(r["trang_tay"]) for r in rows),
        "hang": hang if any(hang.values()) else None,
        "kappa": (tong_ket or {}).get("kappa_co_loi"),
        "giai_doan": stage,
    }


def load(bdir: Path) -> dict:
    return _load(str(bdir), _signature(bdir))


def summary(student: str, book: str) -> dict | None:
    bdir = book_dir(student, book)
    return load(bdir)["summary"] if bdir else None


def overview() -> list[dict]:
    root = data_dir()
    if root is None:
        return []
    out = []
    for sdir in sorted(p for p in root.iterdir() if p.is_dir() and service.is_slug(p.name)):
        for bdir in sorted(p for p in sdir.iterdir() if (p / "gan_trang.jsonl").is_file()):
            out.append({"student": sdir.name, "book": bdir.name, **load(bdir)["summary"]})
    return out
