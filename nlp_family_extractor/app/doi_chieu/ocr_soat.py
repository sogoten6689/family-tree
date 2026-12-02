"""Đối soát OCR Hán Nôm theo dòng — đọc kho hannom-bilingual-dataset (chỉ đọc, công khai).

Nguồn: `<kho>/data/track*/*.json`, mỗi file là một bộ (cuốn), `pages[].l1_ocr` gồm
  voted_text       bản vote, mỗi dòng một chữ Hán (dòng = một mục khi tách theo "\\n")
  engines          {tên engine: {"text": ...}} — 0 đến 5 engine (deepseek, gemini, google_vision, kim_hannom_lab, paddle_v6)
  uncertain_spans  dòng các engine bất đồng: {"line": chỉ số 0-based, "method", "n_agree", "n_total", "disagreeing"}
Dòng không có trong uncertain_spans = mọi engine đồng ý — chỉ khi trang thật sự được vote (`vote_method` có
"backbone_line_vote"). Trang chỉ có một nguồn (`*_only_no_other_engine*`, `gemini_web_tool`, ...) không có gì để
so: đánh dấu `doi_chieu: false`, dòng của nó đếm riêng là "một nguồn", không coi là chắc chắn. Phân loại theo `method` của script vote
(research/hannom-bilingual-dataset/scripts/vote_ocr.py):
  line_confirmed_majority / line_majority_override → "nghi_ngo" (đa số đồng ý, vẫn có engine khác)
  line_no_majority                                 → "nguy_hiem" (không có đa số)

Thư mục kho: biến HANNOM_DATASET_DIR (trỏ vào thư mục `data/`), mặc định tìm `hannom-bilingual-dataset/data`
ở các thư mục cha của file này (repo dữ liệu nằm cạnh repo family-tree).
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/public/ocr-soat", tags=["Đối soát OCR"])

DOC_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
PAGE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,40}$")
NGHI_NGO = {"line_confirmed_majority", "line_majority_override"}
NGUY_HIEM = {"line_no_majority"}


def data_dir() -> Path | None:
    env = os.getenv("HANNOM_DATASET_DIR")
    if env:
        return Path(env) if Path(env).is_dir() else None
    for p in Path(__file__).resolve().parents:
        cand = p / "hannom-bilingual-dataset" / "data"
        if cand.is_dir():
            return cand
    return None


def _files(root: Path) -> list[Path]:
    return sorted(f for f in root.glob("track*/*.json") if f.is_file())


def _lines(text: object) -> list[str]:
    return str(text).split("\n") if text else []


def _status_of(method: str | None) -> str:
    if method in NGUY_HIEM:
        return "nguy_hiem"
    if method in NGHI_NGO:
        return "nghi_ngo"
    return "nghi_ngo"  # method lạ nhưng vẫn nằm trong uncertain_spans → vẫn cần soát


def _sources(ocr: dict) -> tuple[bool, list[str]]:
    """(trang có vote thật không, các nguồn OCR). Trang một nguồn: tên nguồn lấy từ vote_method."""
    method = str(ocr.get("vote_method") or "")
    engines = sorted((ocr.get("engines") or {}).keys())
    if "backbone_line_vote" in method:
        return True, engines
    if "_only_" in method:
        return False, [method.split("_only_")[0]]
    return False, [method] if method else engines


def page_summary(page: dict) -> dict | None:
    ocr = page.get("l1_ocr")
    if not isinstance(ocr, dict) or not ocr.get("voted_text"):
        return None
    doi_chieu, nguon = _sources(ocr)
    lines = _lines(ocr["voted_text"])
    n = len(lines)
    seen: dict[int, str] = {}
    for span in ocr.get("uncertain_spans") or []:
        i = span.get("line")
        if isinstance(i, int) and 0 <= i < n and seen.get(i) != "nguy_hiem":
            seen[i] = _status_of(span.get("method"))
    nguy = sum(1 for v in seen.values() if v == "nguy_hiem")
    return {
        "page_id": str(page.get("page_id")),
        "so_dong": n,
        "lech": len(seen),
        "nghi_ngo": len(seen) - nguy,
        "nguy_hiem": nguy,
        "doi_chieu": doi_chieu,
        "nguon": nguon,
        "co_dich": bool(page.get("l3_dich_nghia")),
    }


@lru_cache(maxsize=128)
def _read_book(path: str, mtime_ns: int, size: int) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    pages = [s for s in (page_summary(p) for p in d.get("pages") or [] if isinstance(p, dict)) if s]
    engines = sorted({e for p in pages if p["doi_chieu"] for e in p["nguon"]})
    mot_nguon = [p for p in pages if not p["doi_chieu"]]
    return {
        "doc_id": str(d.get("doc_id") or Path(path).stem),
        "ten": d.get("ten_han_viet") or d.get("doc_id"),
        "ten_han": d.get("ten_goc_han"),
        "ho": d.get("ho"),
        "dia_danh": d.get("dia_danh"),
        "nien_dai": d.get("nien_dai"),
        "track": str(d.get("track") or ""),
        "engines": engines,
        "so_trang": len(pages),
        "so_dong": sum(p["so_dong"] for p in pages),
        "lech": sum(p["lech"] for p in pages),
        "nghi_ngo": sum(p["nghi_ngo"] for p in pages),
        "nguy_hiem": sum(p["nguy_hiem"] for p in pages),
        "trang_mot_nguon": len(mot_nguon),
        "dong_mot_nguon": sum(p["so_dong"] for p in mot_nguon),
        "nguon_mot_nguon": sorted({n for p in mot_nguon for n in p["nguon"]}),
        "trang": pages,
    }


def load_book(f: Path) -> dict | None:
    try:
        st = f.stat()
        return _read_book(str(f), st.st_mtime_ns, st.st_size)
    except (OSError, ValueError):
        return None


def books(root: Path) -> list[dict]:
    out = [b for b in (load_book(f) for f in _files(root)) if b and b["so_trang"]]
    return sorted(out, key=lambda b: (-b["so_trang"], b["doc_id"]))


def _without_pages(b: dict) -> dict:
    return {k: v for k, v in b.items() if k != "trang"}


@router.get("")
def list_books() -> dict:
    """Mọi bộ có OCR vote, bộ nhiều trang trước; không kèm danh sách trang."""
    root = data_dir()
    if root is None:
        return {"co_du_lieu": False, "bo": []}
    return {"co_du_lieu": True, "bo": [_without_pages(b) for b in books(root)]}


def _line_texts(text: object, n: int) -> list[str] | None:
    """Tách văn bản theo dòng; chỉ dùng khi số dòng khớp bản vote, lệch thì trả None (hiện cả trang)."""
    lines = _lines(text)
    return lines if len(lines) == n else None


def _line_translations(pairs: list, voted: list[str]) -> list[str | None] | None:
    """Dịch nghĩa từng dòng từ `pairs`: khớp chữ Hán đúng dòng, hoặc theo thứ tự khi số cặp = số dòng."""
    pairs = [x for x in pairs or [] if isinstance(x, dict)]
    if not pairs:
        return None
    by_han = {str(x.get("han") or ""): x.get("viet") for x in pairs}
    out = [by_han.get(h) for h in voted]
    if any(v is not None for v in out):
        return out
    return [x.get("viet") for x in pairs] if len(pairs) == len(voted) else None


def page_detail(book: dict, page: dict) -> dict | None:
    """Chi tiết một trang: từng dòng với chữ vote, chữ từng engine, trạng thái, vị trí chữ lệch, phiên âm, dịch."""
    ocr = page.get("l1_ocr")
    if not isinstance(ocr, dict) or not ocr.get("voted_text"):
        return None
    doi_chieu, nguon = _sources(ocr)
    engines = sorted((ocr.get("engines") or {}).keys()) if doi_chieu else []
    voted = _lines(ocr["voted_text"])
    n = len(voted)
    spans: dict[int, dict] = {}
    for span in ocr.get("uncertain_spans") or []:
        i = span.get("line")
        if isinstance(i, int) and 0 <= i < n and (i not in spans or _status_of(span.get("method")) == "nguy_hiem"):
            spans[i] = span
    phien_am = _line_texts(page.get("l2_phien_am"), n)
    dich = _line_translations(page.get("pairs"), voted)
    dong = []
    for i, han in enumerate(voted):
        span = spans.get(i)
        if not doi_chieu:
            trang_thai = "mot_nguon"
        elif span:
            trang_thai = _status_of(span.get("method"))
        else:
            trang_thai = "chac_chan"
        khac = {d.get("engine"): d.get("text") for d in (span or {}).get("disagreeing") or [] if isinstance(d, dict)}
        vi_tri = sorted({
            u["backbone_pos"] for u in ((span or {}).get("positional") or {}).get("uncertain_positions") or []
            if isinstance(u, dict) and isinstance(u.get("backbone_pos"), int)
        })
        dong.append({
            "so": i + 1,
            "han": han,
            "trang_thai": trang_thai,
            "n_agree": (span or {}).get("n_agree"),
            "n_total": (span or {}).get("n_total"),
            # engine không nằm trong danh sách bất đồng = đọc giống bản vote
            "engines": {e: (khac[e] if e in khac else han) for e in engines},
            "vi_tri_lech": vi_tri,
            "phien_am": phien_am[i] if phien_am else None,
            "dich": dich[i] if dich else None,
        })
    return {
        "doc_id": book["doc_id"],
        "ten": book["ten"],
        "page_id": str(page.get("page_id")),
        "doi_chieu": doi_chieu,
        "nguon": nguon,
        "engines": engines,
        "vote_method": ocr.get("vote_method"),
        "anh": page.get("l0_image"),
        "ghi_chu": page.get("ghi_chu_trang"),
        # cả trang, khi không chia được theo dòng
        "phien_am": None if phien_am else page.get("l2_phien_am"),
        "dich_nghia": page.get("l3_dich_nghia"),
        "dong": dong,
    }


def _find_file(root: Path, doc_id: str) -> Path | None:
    if not DOC_ID_RE.match(doc_id):
        return None
    return next((f for f in _files(root) if f.stem == doc_id), None)


@router.get("/{doc_id}/{page_id}")
def get_page(doc_id: str, page_id: str) -> dict:
    """Chi tiết một trang để đối soát theo dòng."""
    root = data_dir()
    f = _find_file(root, doc_id) if root else None
    book = load_book(f) if f else None
    if not book or not PAGE_ID_RE.match(page_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy trang.")
    d = json.loads(f.read_text(encoding="utf-8"))
    for page in d.get("pages") or []:
        if isinstance(page, dict) and str(page.get("page_id")) == page_id:
            detail = page_detail(book, page)
            if detail:
                return detail
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy trang.")


@router.get("/{doc_id}")
def get_book(doc_id: str) -> dict:
    """Một bộ và tóm tắt từng trang (số dòng, số dòng lệch, engine)."""
    root = data_dir()
    if root is None or not DOC_ID_RE.match(doc_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bộ.")
    for f in _files(root):
        if f.stem == doc_id:
            b = load_book(f)
            if b and b["so_trang"]:
                return {**b, "tong_so_bo": len(books(root))}
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Không tìm thấy bộ.")
