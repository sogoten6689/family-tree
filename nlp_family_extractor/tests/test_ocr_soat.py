"""API đọc đối soát OCR theo dòng (app/doi_chieu/ocr_soat.py) trên một kho dữ liệu giả."""
import json

import pytest
from fastapi.testclient import TestClient

import api
from app.doi_chieu import ocr_soat


def _page(pid, voted, spans, engines=("deepseek", "gemini", "paddle_v6"), method="deepseek_backbone_line_vote_levenshtein_2_other"):
    return {
        "page_id": pid,
        "l1_ocr": {
            "voted_text": voted,
            "vote_method": method,
            "engines": {e: {"text": voted} for e in engines},
            "uncertain_spans": spans,
        },
        "l3_dich_nghia": "dịch" if pid == "001" else None,
    }


@pytest.fixture()
def kho(tmp_path, monkeypatch):
    root = tmp_path / "data"
    (root / "track1_hannom_only").mkdir(parents=True)
    (root / "track2_bilingual").mkdir(parents=True)
    bo_a = {
        "doc_id": "bo-a",
        "ten_han_viet": "Nguyễn thị gia phả",
        "ten_goc_han": "阮氏家譜",
        "track": "1",
        "pages": [
            _page("001", "安\n民\n己\n祖", [
                {"line": 1, "method": "line_confirmed_majority", "n_agree": 2, "n_total": 3},
                {"line": 2, "method": "line_no_majority", "n_agree": 1, "n_total": 3},
                {"line": 2, "method": "line_confirmed_majority", "n_agree": 2, "n_total": 3},  # trùng dòng: giữ mức nặng
                {"line": 99, "method": "line_no_majority"},  # ngoài phạm vi: bỏ
            ]),
            _page("002", "福", []),
            _page("004", "壽\n德", [], engines=(), method="gemini_web_tool"),  # một nguồn: không coi là khớp
            {"page_id": "003", "l1_ocr": None},  # chưa OCR: không tính
        ],
    }
    bo_b = {"doc_id": "bo-b", "ten_han_viet": "B",
            "pages": [_page("001", "德", [], engines=("google_vision",), method="google_vision_only_no_other_engine")]}
    bo_rong = {"doc_id": "bo-rong", "pages": [{"page_id": "001", "l1_ocr": None}]}
    for track, d in (("track1_hannom_only", bo_a), ("track2_bilingual", bo_b), ("track1_hannom_only", bo_rong)):
        (root / track / f"{d['doc_id']}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("HANNOM_DATASET_DIR", str(root))
    return root


@pytest.fixture()
def client():
    return TestClient(api.app)


def test_list_books_counts_lines_and_mismatches(kho, client):
    r = client.get("/api/public/ocr-soat")
    assert r.status_code == 200
    body = r.json()
    assert body["co_du_lieu"] is True
    assert [b["doc_id"] for b in body["bo"]] == ["bo-a", "bo-b"]  # bộ không có trang OCR bị bỏ, nhiều trang trước
    a = body["bo"][0]
    assert (a["so_trang"], a["so_dong"], a["lech"], a["nghi_ngo"], a["nguy_hiem"]) == (3, 7, 2, 1, 1)
    assert a["engines"] == ["deepseek", "gemini", "paddle_v6"]
    assert (a["trang_mot_nguon"], a["dong_mot_nguon"], a["nguon_mot_nguon"]) == (1, 2, ["gemini_web_tool"])
    b = body["bo"][1]
    assert (b["engines"], b["nguon_mot_nguon"]) == ([], ["google_vision"])
    assert "trang" not in a


def test_get_book_has_page_summaries(kho, client):
    r = client.get("/api/public/ocr-soat/bo-a")
    assert r.status_code == 200
    b = r.json()
    assert b["tong_so_bo"] == 2
    assert b["ten"] == "Nguyễn thị gia phả"
    assert [(p["page_id"], p["so_dong"], p["lech"], p["doi_chieu"], p["co_dich"]) for p in b["trang"]] == [
        ("001", 4, 2, True, True), ("002", 1, 0, True, False), ("004", 2, 0, False, False)]
    assert b["trang"][2]["nguon"] == ["gemini_web_tool"]


@pytest.mark.parametrize("doc_id", ["khong-co", "bo-rong", "..%2Fx"])
def test_unknown_book_404(kho, client, doc_id):
    assert client.get(f"/api/public/ocr-soat/{doc_id}").status_code == 404


def test_no_dataset(tmp_path, monkeypatch, client):
    monkeypatch.setenv("HANNOM_DATASET_DIR", str(tmp_path / "khong-co"))
    assert client.get("/api/public/ocr-soat").json() == {"co_du_lieu": False, "bo": []}


def test_public_and_allowed_in_research_mode(kho, client, monkeypatch):
    monkeypatch.setenv("RESEARCH_MODE", "1")
    assert client.get("/api/public/ocr-soat").status_code == 200


def test_status_of_unknown_method_still_needs_review():
    assert ocr_soat._status_of("la") == "nghi_ngo"
    assert ocr_soat._status_of("line_no_majority") == "nguy_hiem"


def test_page_detail_lines(kho, client):
    # thêm chữ lệch của engine vào trang 001 của bộ a
    d = json.loads((kho / "track1_hannom_only" / "bo-a.json").read_text(encoding="utf-8"))
    ocr = d["pages"][0]["l1_ocr"]
    ocr["uncertain_spans"][0]["disagreeing"] = [{"engine": "paddle_v6", "text": "氏", "similarity": 0.0}]
    ocr["uncertain_spans"][0]["positional"] = {"uncertain_positions": [{"backbone_pos": 0}]}
    d["pages"][0]["l2_phien_am"] = "an\ndân\nkỷ\ntổ"
    d["pages"][0]["pairs"] = [{"han": "安", "viet": "yên"}, {"han": "祖", "viet": "tổ tiên"}]
    (kho / "track1_hannom_only" / "bo-a.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    r = client.get("/api/public/ocr-soat/bo-a/001")
    assert r.status_code == 200
    p = r.json()
    assert (p["doi_chieu"], p["engines"], p["phien_am"]) == (True, ["deepseek", "gemini", "paddle_v6"], None)
    assert [x["trang_thai"] for x in p["dong"]] == ["chac_chan", "nghi_ngo", "nguy_hiem", "chac_chan"]
    d1 = p["dong"][1]
    assert d1["engines"] == {"deepseek": "民", "gemini": "民", "paddle_v6": "氏"}
    assert (d1["vi_tri_lech"], d1["phien_am"]) == ([0], "dân")
    assert [x["dich"] for x in p["dong"]] == ["yên", None, None, "tổ tiên"]


def test_page_detail_single_source_and_404(kho, client):
    p = client.get("/api/public/ocr-soat/bo-a/004").json()
    assert p["doi_chieu"] is False and p["engines"] == []
    assert {x["trang_thai"] for x in p["dong"]} == {"mot_nguon"}
    for url in ("bo-a/003", "bo-a/999", "khong-co/001", "bo-a/..%2Fx"):
        assert client.get(f"/api/public/ocr-soat/{url}").status_code == 404
