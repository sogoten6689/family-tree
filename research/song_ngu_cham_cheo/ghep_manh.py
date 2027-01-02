"""Chia việc GHÉP MẢNH: gom các cặp hạng C không trọn ý thành chuỗi để Claude ghép thành đơn vị trọn ý.

  python3 ghep_manh.py chia <thu_muc_cuon> [--co 60]      → <thu_muc_cuon>/ghep/viec_NN.json
  python3 ghep_manh.py kiem <thu_muc_cuon>                → kiểm kq_NN.jsonl: mỗi dòng đúng một lần
  python3 ghep_manh.py xn   <thu_muc_cuon>                → ghep/don_vi.jsonl + ghep/xn_ghep_de/ (đơn vị trọn ý)
  python3 cham_gemini.py <thu_muc_cuon>/ghep/xn_ghep_de <thu_muc_cuon>/ghep/xn_ghep_gemini[_dotN].jsonl  (mỗi đợt một tệp mới)
  python3 ghep_manh.py gop  <thu_muc_cuon>                → ghep/ghep.jsonl (xuat_bo_du_lieu.py đọc tệp này)
  python3 ghep_manh.py xem_lai <thu_muc_cuon>             → ghep/xem_lai.json: đơn vị Gemini bác + lý do; Claude xem ảnh,
      ghi bản sửa vào ghep/sua_NN.jsonl ({"u", "han", "viet", "tron", "chac", "sua_chu"}) → chạy lại xn (tệp kết quả mới) + gop.
      Bản sửa là đơn vị mới số u+500; chỉ lên B khi Gemini đồng ý đúng bản sửa đó. Mỗi đơn vị chỉ xem lại một lần.

Hướng dẫn cho phiên chạy: HUONG_DAN_GHEP_MANH.md.

Hạng của đơn vị ghép: B khi Claude ghi tron=true và Gemini xem ảnh đồng ý (dong_y=true); còn lại không
dùng. Đơn vị B thay cho các dòng thành phần khi xuất (kể cả dòng ngữ cảnh A/B đã bị ghép vào).
Trong lô xác nhận, "dong" là số thứ tự đơn vị trong don_vi.jsonl (cham_gemini cần khoá này), không phải số dòng.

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


def _doc(p: Path) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()] if p.exists() else []


def _don_vi(ra: Path) -> list[dict]:
    """Mọi đơn vị trong kq_*.jsonl. Số u = NN×1000 + thứ tự trong tệp, nên thêm tệp kq mới không đổi số cũ."""
    dv = []
    for f in sorted(ra.glob("kq_*.jsonl")):
        nn = int(f.stem.split("_")[1])
        dv += [dict(u, u=nn * 1000 + i, tep=f.name) for i, u in enumerate(_doc(f), 1)]
    # Bản Claude sửa lại sau khi Gemini bác (xem_lai): thêm đơn vị mới số u+500, cùng các dòng; bản cũ giữ nguyên (C).
    goc = {u["u"]: u for u in dv}
    for f in sorted(ra.glob("sua_*.jsonl")):
        for s in _doc(f):
            o = goc.get(s["u"])
            if o is None:  # đơn vị gốc thuộc việc đã đem ra làm lại (ghep/bo/), bỏ bản sửa
                continue
            dv.append(dict(o, **{k: s[k] for k in ("han", "viet", "tron", "chac", "sua_chu") if k in s},
                           u=s["u"] + 500, sua_tu=s["u"], tep=f.name))
    return dv


def xem_lai(thu_muc: str) -> None:
    """Gom các đơn vị Gemini bác (theo ghep.jsonl) kèm lý do → ghep/xem_lai.json cho Claude xem ảnh và sửa."""
    ra = Path(thu_muc) / "ghep"
    dv = {u["u"]: u for u in _don_vi(ra)}
    da_sua = {u["sua_tu"] for u in dv.values() if "sua_tu" in u}
    # đã có trong một đợt xem lại trước (xem_lai_dotN.json) thì không xem lại nữa, kể cả khi Claude giữ nguyên
    da_sua |= {x["u"] for f in ra.glob("xem_lai_*.json") for x in json.load(open(f, encoding="utf-8"))["don_vi"]}
    if (ra / "xem_lai.json").exists():
        raise SystemExit("Đã có ghep/xem_lai.json: đổi tên thành xem_lai_dotN.json rồi chạy lại.")
    rs = {r["dong"]: r for r in _doc(Path(thu_muc) / "doi_chieu.jsonl")}
    ds = []
    for g in _doc(ra / "ghep.jsonl"):
        if g["ket_qua"] != "gemini_bac" or g["u"] in da_sua or g["u"] % 1000 > 500:
            continue  # chỉ xem lại một lần: bản sửa mà Gemini lại bác thì để C
        u = dv[g["u"]]
        ds.append({"u": u["u"], "dong": u["dong"], "trang": u["trang"], "han": u["han"], "viet": u["viet"],
                   "gemini_bac": g["gemini_ly_do"],
                   "han_sv": [rs[x]["han_sv"] for x in u["dong"]], "viet_sv": [rs[x]["viet_sv"] for x in u["dong"]]})
    json.dump({"cuon": Path(thu_muc).name, "sinh_vien": Path(thu_muc).parent.name, "don_vi": ds},
              open(ra / "xem_lai.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(ds)} đơn vị bị bác cần xem lại → {ra / 'xem_lai.json'}")


def _xac_nhan(ra: Path) -> list[dict]:
    """Kết quả Gemini của mọi đợt: xn_ghep_gemini.jsonl, xn_ghep_gemini_dot2.jsonl, …
    cham_gemini bỏ qua lô theo TÊN lô, nên mỗi đợt xn phải ghi ra một tệp kết quả mới."""
    return [r for f in sorted(ra.glob("xn_ghep_gemini*.jsonl")) for r in _doc(f)]


def xn(thu_muc: str) -> None:
    from vong2 import DE_XN, chia_lo, ghi_lo

    d = Path(thu_muc)
    ra = d / "ghep"
    dv = _don_vi(ra)
    with open(ra / "don_vi.jsonl", "w", encoding="utf-8") as f:
        for u in dv:
            f.write(json.dumps(u, ensure_ascii=False) + "\n")
    da_co = {r["dong"] for r in _xac_nhan(ra)}  # đợt trước đã xác nhận thì không gửi lại
    rows = [{"dong": u["u"], "trang": sorted(set(u["trang"])), "han": u["han"], "viet": u["viet"]}
            for u in dv if u.get("tron") and u["u"] not in da_co]
    if (ra / "xn_ghep_de").exists():
        raise SystemExit("Đã có ghep/xn_ghep_de: đổi tên thư mục đợt trước (vd xn_ghep_de_dot1) rồi chạy lại.")
    anh = d.parents[3] / "00_raw" / "song_ngu_sv" / d.parent.name / d.name / "anh"
    ghi_lo(ra / "xn_ghep_de", anh, chia_lo(rows, 8), DE_XN,
           lambda r: f'[dong {r["dong"]}] (trang {", ".join(r["trang"])})\nHán: {r["han"]}\nViệt: {r["viet"]}\n')
    print(f"{len(dv)} đơn vị, {len(rows)} trọn ý gửi Gemini xác nhận (bỏ {len(da_co)} đã có kết quả)")


def gop(thu_muc: str) -> None:
    ra = Path(thu_muc) / "ghep"
    dv = _doc(ra / "don_vi.jsonl")
    xg = {r["dong"]: r for r in _xac_nhan(ra)}
    da_dung, dem = set(), {}
    with open(ra / "ghep.jsonl", "w", encoding="utf-8") as f:
        for u in dv:
            g = xg.get(u["u"])
            if not u.get("tron"):
                ket = "khong_tron"
            elif g is None:
                ket = "chua_xac_nhan"
            elif not g.get("dong_y"):
                ket = "gemini_bac"
            elif da_dung & set(u["dong"]):
                ket = "trung_dong"  # dòng đã nằm trong một đơn vị B khác (dòng ngữ cảnh dùng ở hai việc)
            else:
                ket = "dat"
                da_dung |= set(u["dong"])
            dem[ket] = dem.get(ket, 0) + 1
            f.write(json.dumps({"u": u["u"], "dong": u["dong"], "trang": u["trang"], "han": u["han"], "viet": u["viet"],
                                "hang": "B" if ket == "dat" else "C", "ket_qua": ket, "chac": u.get("chac"),
                                "gemini_ly_do": (g or {}).get("ly_do")}, ensure_ascii=False) + "\n")
    print(f"{len(dv)} đơn vị: {dem} → {ra / 'ghep.jsonl'}")


def kiem(thu_muc: str) -> None:
    ra = Path(thu_muc) / "ghep"
    o_dau = {}  # dòng → tệp kq đã dùng, để bắt dòng ngữ cảnh bị ghép ở hai việc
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
        hai_viec = sorted(x for x in dem if x in o_dau)
        o_dau.update((x, kq.name) for x in dem)
        lap = sorted(k for k, v in dem.items() if v > 1)
        tron = sum(bool(u.get("tron")) for u in dv)
        print(f"{kq.name}: {len(dv)} đơn vị, {tron} trọn ý; thiếu {thieu[:10]}{'…' if len(thieu) > 10 else ''}; lặp {lap[:10]}"
              + (f"; dòng đã dùng ở việc khác {hai_viec[:10]}" if hai_viec else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("lenh", choices=["chia", "kiem", "xn", "gop", "xem_lai"])
    ap.add_argument("thu_muc")
    ap.add_argument("--co", type=int, default=60, help="số dòng tối đa mỗi việc (không cắt giữa hai chuỗi nối được)")
    a = ap.parse_args()
    chia(a.thu_muc, a.co) if a.lenh == "chia" else {"kiem": kiem, "xn": xn, "gop": gop, "xem_lai": xem_lai}[a.lenh](a.thu_muc)
