"""Đối chiếu nhãn của hai giám khảo (Claude, Gemini) và dựng bản cặp câu cuối cùng.

Vào (trong <thu_muc_cuon> của 01_interim/cham_cheo_sv):
  gan_trang.jsonl  cặp gốc của sinh viên
  claude.jsonl     nhãn Claude, chấm độc lập
  gemini.jsonl     nhãn Gemini, chấm độc lập
  vong2.jsonl      (tuỳ chọn) phân xử các dòng bất đồng sau khi mỗi bên xem lập luận của bên kia:
                   {"dong", "han": "...", "viet": "...", "dong_y": true/false, "ly_do": "..."}
                   dong_y=false nghĩa là hai bên vẫn không thống nhất → hạng C.
Ra:
  doi_chieu.jsonl  mỗi cặp: bản cuối, hạng, nhãn hai bên
  tong_ket.json    tỷ lệ lỗi theo từng giám khảo, mức đồng thuận, Cohen's kappa

Hạng:
  A  hai bên cùng chấm đúng cả hai vế → giữ nguyên bài sinh viên.
  B  có lỗi, hai bên cùng đưa ra một bản sửa (ngay vòng 1, hoặc thống nhất ở vòng 2) → dùng bản sửa.
  C  còn bất đồng, hoặc cặp không trọn ý → loại khỏi bộ huấn luyện, giữ để xem lại.
     nguon="manh_thong_nhat": mảnh câu hai bên cùng sửa giống nhau → không gửi vòng 2.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def doc(p: Path) -> dict[int, dict]:
    if not p.exists():
        return {}
    return {(x := json.loads(l))["dong"]: x for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}


def chuan(s: str) -> str:
    return "".join(s.split()).rstrip("。.")


def ban_sua(nhan: dict, han: str, viet: str) -> tuple[str, str]:
    h = nhan["han_sua"] if not nhan["han_dung"] and nhan.get("han_sua") else han
    v = nhan["viet_sua"] if nhan["viet_nhan"] != "dung" and nhan.get("viet_sua") else viet
    return h, v


def co_loi(n: dict) -> bool:
    return (not n["han_dung"]) or n["viet_nhan"] != "dung" or not n.get("tron_y", True)


def kappa(a: list[bool], b: list[bool]) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def main(thu_muc: str) -> None:
    d = Path(thu_muc)
    caps, cl, ge, v2 = (doc(d / f) for f in ("gan_trang.jsonl", "claude.jsonl", "gemini.jsonl", "vong2.jsonl"))
    chung = sorted(set(cl) & set(ge))
    out, dem = [], {"A": 0, "B": 0, "C": 0}
    # Chạy cả bộ: Claude chỉ chấm cặp Gemini báo lỗi + mẫu 5% cặp Gemini đúng (chon_mau.py).
    # Cặp Gemini đúng mà Claude không chấm → hạng A, kiem_cheo=false (chỉ một giám khảo).
    chi_gemini = sorted(k for k in set(ge) - set(cl) if not co_loi(ge[k]))
    for k in chi_gemini:
        c = caps[k]
        dem["A"] += 1
        out.append({"dong": k, "trang": c["trang"], "hang": "A", "nguon": "chi_gemini", "kiem_cheo": False,
                    "han": c["han"], "viet": c["viet"], "han_sv": c["han"], "viet_sv": c["viet"],
                    "claude": None, "gemini": ge[k], "vong2": None})
    chua_xu_ly = sorted(set(caps) - set(chung) - set(chi_gemini))
    for k in chung:
        c, x, y = caps[k], cl[k], ge[k]
        hx, vx = ban_sua(x, c["han"], c["viet"])
        hy, vy = ban_sua(y, c["han"], c["viet"])
        trung = chuan(hx) == chuan(hy) and chuan(vx) == chuan(vy)
        tron = x["tron_y"] and y["tron_y"]
        if k in v2:
            hang = "B" if v2[k]["dong_y"] and tron else "C"
            han, viet, nguon = v2[k].get("han", hx), v2[k].get("viet", vx), "vong2"
        elif not co_loi(x) and not co_loi(y) and tron:
            hang, han, viet, nguon = "A", c["han"], c["viet"], "sinh_vien"
        elif trung and tron:
            hang, han, viet, nguon = "B", hx, vx, "hai_ben_cung_sua"
        elif trung:  # (đã qua nhánh trên nên ở đây không trọn ý)
            # Hai bên cùng bản sửa nhưng cặp không trọn ý: vòng 2 không đổi được tron_y (lấy từ vòng 1), nên không gửi.
            # Vẫn hạng C (không trọn ý), giữ bản sửa để sau ghép mảnh.
            hang, han, viet, nguon = "C", hx, vx, "manh_thong_nhat"
        else:
            hang, han, viet, nguon = "C", c["han"], c["viet"], "bat_dong"
        dem[hang] += 1
        out.append({"dong": k, "trang": c["trang"], "hang": hang, "nguon": nguon, "kiem_cheo": True,
                    "han": han, "viet": viet,
                    "han_sv": c["han"], "viet_sv": c["viet"], "claude": x, "gemini": y,
                    "vong2": v2.get(k)})
    out.sort(key=lambda r: r["dong"])
    with open(d / "doi_chieu.jsonl", "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    a = [co_loi(cl[k]) for k in chung]
    b = [co_loi(ge[k]) for k in chung]
    tk = {
        "so_cap": len(caps), "da_cham_ca_hai": len(chung), "hang": dem,
        "ty_le_loi_claude": round(sum(a) / len(a), 3) if a else None,
        "ty_le_loi_gemini": round(sum(b) / len(b), 3) if b else None,
        "dong_thuan_co_loi": round(sum(x == y for x, y in zip(a, b)) / len(a), 3) if a else None,
        "kappa_co_loi": kappa(a, b),
        "dong_vong2": sorted(v2),
        "chi_gemini": len(chi_gemini),
        "chua_xu_ly": chua_xu_ly,
    }
    # Tỷ lệ Gemini bỏ sót: trong các cặp Gemini chấm đúng mà Claude có chấm (mẫu), Claude thấy lỗi bao nhiêu.
    mau = [k for k in chung if not co_loi(ge[k])]
    if mau:
        sot = sum(co_loi(cl[k]) for k in mau)
        tk["gemini_bo_sot"] = {"mau": len(mau), "claude_thay_loi": sot, "ty_le": round(sot / len(mau), 3)}
    (d / "tong_ket.json").write_text(json.dumps(tk, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(tk, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
