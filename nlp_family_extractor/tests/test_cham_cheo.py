import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import api

DUNG = {"han_dung": True, "loi_han": [], "han_sua": "", "viet_nhan": "dung", "viet_sua": "", "tron_y": True, "tin_cay": "cao", "ghi_chu": ""}


def ghi(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


class ChamCheoApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.bdir = Path(self.tmp.name) / "sv-a" / "hxh-1"
        (self.bdir / "de").mkdir(parents=True)
        for lo in ("01", "02"):
            (self.bdir / "de" / f"lo_{lo}.txt").write_text("đề", encoding="utf-8")
        ghi(self.bdir / "gan_trang.jsonl", [
            {"dong": 1, "han": "始祖", "viet": "Thủy tổ", "trang": ["001"], "diem": 1.0, "chac": True},
            {"dong": 2, "han": "葉", "viet": "Nghiệp", "trang": ["001"], "diem": 0.1, "chac": False, "trang_tay": "x"},
            {"dong": 3, "han": "公", "viet": "Ông", "trang": ["002"], "diem": 0.9, "chac": True},
        ])
        ghi(self.bdir / "gemini.jsonl", [
            {"dong": 1, **DUNG, "lo": "01"},
            {"dong": 2, **DUNG, "han_dung": False, "loi_han": ["葉→業"], "han_sua": "業", "lo": "01"},
        ])
        self.old = os.environ.get("CHAM_CHEO_DIR")
        os.environ["CHAM_CHEO_DIR"] = self.tmp.name
        self.client = TestClient(api.app)

    def tearDown(self) -> None:
        if self.old is None:
            os.environ.pop("CHAM_CHEO_DIR", None)
        else:
            os.environ["CHAM_CHEO_DIR"] = self.old
        self.tmp.cleanup()

    def test_gemini_dang_cham(self) -> None:
        res = self.client.get("/api/public/doi-chieu/sv-a/hxh-1/cham-cheo")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        s = body["summary"]
        self.assertEqual((s["so_cap"], s["so_lo"], s["lo_gemini_xong"]), (3, 2, 1))
        self.assertEqual((s["gemini_cham"], s["gemini_bao_loi"], s["cho_claude"]), (2, 1, 1))
        self.assertEqual((s["gan_trang_chac"], s["gan_trang_tay"], s["giai_doan"]), (3, 1, "gemini_dang_cham"))
        self.assertTrue(body["rows"][1]["gemini"]["co_loi"])
        self.assertIsNone(body["rows"][2]["gemini"])

    def test_hang_sau_doi_chieu(self) -> None:
        ghi(self.bdir / "claude.jsonl", [{"dong": 2, **DUNG, "han_dung": False, "han_sua": "業", "lo": "01"}])
        ghi(self.bdir / "doi_chieu.jsonl", [
            {"dong": 1, "hang": "A", "nguon": "chi_gemini", "han": "始祖", "viet": "Thủy tổ"},
            {"dong": 2, "hang": "B", "nguon": "hai_ben_cung_sua", "han": "業", "viet": "Nghiệp"},
        ])
        (self.bdir / "tong_ket.json").write_text(json.dumps({"kappa_co_loi": 0.5}), encoding="utf-8")
        s = self.client.get("/api/public/doi-chieu/sv-a/hxh-1/cham-cheo").json()["summary"]
        self.assertEqual((s["giai_doan"], s["hang"], s["kappa"], s["cho_claude"]), ("da_doi_chieu", {"A": 1, "B": 1, "C": 0}, 0.5, 0))

    def test_overview_va_khong_co(self) -> None:
        books = self.client.get("/api/public/doi-chieu/cham-cheo").json()["books"]
        self.assertEqual([(b["student"], b["book"]) for b in books], [("sv-a", "hxh-1")])
        self.assertEqual(self.client.get("/api/public/doi-chieu/sv-a/khong-co/cham-cheo").status_code, 404)
        self.assertEqual(self.client.get("/api/public/doi-chieu/..%2F/hxh-1/cham-cheo").status_code, 404)


if __name__ == "__main__":
    unittest.main()
