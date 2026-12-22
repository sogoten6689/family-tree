"""Tạo đề chấm (cùng một bảng tiêu chí cho Gemini và Claude) theo từng lô trang ảnh.

Mỗi lô gồm vài trang ảnh và các cặp câu đã gắn vào những trang đó (gan_trang.py). Cặp gắn không
chắc được gửi kèm cả trang trước và sau. Hai giám khảo chấm độc lập, không thấy kết quả của nhau.

Dùng:  python tao_de.py <gan_trang.jsonl> <thu_muc_anh> <thu_muc_ra> [so_trang_moi_lo=3]
Ra: lo_01.txt, lo_01.json (danh sách ảnh + dòng), ...
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

MAX_CAP = 25  # nhiều cặp quá thì câu trả lời JSON dài, Gemini dễ cắt ngang
MAX_ANH = 6   # nhiều ảnh quá thì Gemini bỏ sót ảnh

TIEU_CHI = """Bạn là người thẩm định ngữ liệu song ngữ Hán – Việt (gia phả Hán Nôm). Đính kèm là ảnh trang gốc.
Dưới đây là các cặp câu do sinh viên làm: vế Hán (chép từ ảnh) và vế Việt (dịch nghĩa).
Chấm TỪNG cặp, đối chiếu với ẢNH, theo tiêu chí:

1. han_dung: vế Hán có chép đúng ảnh không (từng chữ; chữ dị thể cùng nghĩa coi là đúng).
   Nếu sai: liệt kê từng lỗi trong loi_han dạng "chữ_trong_bài→chữ_đúng_theo_ảnh", và ghi han_sua là câu Hán đã sửa.
   Không đọc rõ chữ trên ảnh thì KHÔNG đoán: ghi vào ghi_chu, giữ han_dung=true cho chữ đó.
2. viet_nhan: một trong
   - "dung": dịch đủ và đúng nghĩa vế Hán (đã sửa nếu có).
   - "OMISSION": vế Việt bỏ sót ý có trong vế Hán.
   - "ADDITION": vế Việt thêm ý không có trong vế Hán (lời giải thích ngắn trong ngoặc thì chấp nhận).
   - "SAI_NGHIA": dịch sai nghĩa (tên người/địa danh, số, quan hệ họ hàng, niên hiệu…).
   - "MISSING": vế Việt trống hoặc không tương ứng với vế Hán.
   Nếu không phải "dung": ghi viet_sua là câu Việt đã sửa (giữ văn phong của bài, chỉ sửa chỗ sai).
3. tron_y: cặp câu có trọn ý không (không bị cắt giữa câu hoặc dính hai câu không liên quan).
4. tin_cay: "cao" | "vua" | "thap" — độ chắc chắn của bạn với nhận định trên.

Chỉ trả về MỘT mảng JSON, không giải thích ngoài JSON, mỗi phần tử:
{"dong": <số>, "han_dung": true/false, "loi_han": [], "han_sua": "", "viet_nhan": "...", "viet_sua": "", "tron_y": true/false, "tin_cay": "...", "ghi_chu": ""}
Trả đủ mọi dòng được hỏi, đúng số "dong"."""


def main(gan: str, anh: str, ra: str, moi_lo: str = "3") -> None:
    caps = [json.loads(l) for l in Path(gan).read_text(encoding="utf-8").splitlines() if l.strip()]
    anh_dir = Path(anh)
    tat_ca = sorted(p.stem for p in anh_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    for c in caps:  # cặp gắn không chắc: xem thêm trang trước, sau
        if not c["chac"] and not c.get("trang_tay"):  # trang_tay: danh sách trang đã gán lại bằng tay, giữ nguyên
            i = tat_ca.index(c["trang"][0]) if c["trang"][0] in tat_ca else -1
            c["trang"] = sorted({*c["trang"], *[tat_ca[j] for j in (i - 1, i + 1) if 0 <= j < len(tat_ca)]})
    out = Path(ra)
    out.mkdir(parents=True, exist_ok=True)
    # Lô theo thứ tự trang đầu của cặp; mỗi lô tối đa MAX_CAP cặp, MAX_ANH ảnh và int(moi_lo) trang chính.
    caps.sort(key=lambda c: (c["trang"][0], c["dong"]))
    lo, cur, anh, chinh = [], [], set(), set()
    for c in caps:
        anh2, chinh2 = anh | set(c["trang"]), chinh | {c["trang"][0]}
        if cur and (len(cur) >= MAX_CAP or len(anh2) > MAX_ANH or len(chinh2) > int(moi_lo)):
            lo.append(cur)
            cur, anh2, chinh2 = [], set(c["trang"]), {c["trang"][0]}
        cur.append(c)
        anh, chinh = anh2, chinh2
    if cur:
        lo.append(cur)
    for k, cap_lo in enumerate(lo, 1):
        so = f"{k:02d}"
        anh_lo = sorted({t for c in cap_lo for t in c["trang"]})
        dong = "\n".join(
            f'[dong {c["dong"]}] (trang {", ".join(c["trang"])})\nHán: {c["han"]}\nViệt: {c["viet"]}\n' for c in cap_lo
        )
        de = f"{TIEU_CHI}\n\nẢnh đính kèm theo thứ tự: {', '.join(anh_lo)}.\n\n{dong}"
        (out / f"lo_{so}.txt").write_text(de, encoding="utf-8")
        (out / f"lo_{so}.json").write_text(json.dumps(
            {"anh": [str(next(anh_dir.glob(t + ".*"))) for t in anh_lo], "dong": [c["dong"] for c in cap_lo]},
            ensure_ascii=False), encoding="utf-8")
    da_hoi = {c["dong"] for c in caps}
    print(f"{len(caps)} cặp, {len(da_hoi)} đã chia lô, {len(list(out.glob('lo_*.txt')))} lô")


if __name__ == "__main__":
    main(*sys.argv[1:5])
