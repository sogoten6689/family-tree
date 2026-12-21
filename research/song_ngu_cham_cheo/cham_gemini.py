"""Cho Gemini chấm các lô đề (tao_de.py) qua TOOL_Gemini_API (Selenium điều khiển gemini.google.com).

Mỗi lô: chat mới → chọn chế độ (mặc định "Neon", phân tích sâu hơn) → tải ảnh trang → gửi đề → bóc mảng
JSON. Câu trả lời phải đủ đúng các "dong" của lô, nếu không thì thử lại (chat mới); hỏng thì chụp
màn hình vào <ra>/loi/. Lô đã có trong tệp kết quả được bỏ qua, nên chạy lại là chạy tiếp.

Hồ sơ Chrome để ở ~/.cache/gemini_api_chrome (không để /tmp như .ini gốc, vì /tmp bị dọn và mất
đăng nhập). Lần đầu: chạy với --dang-nhap-tay, Chrome mở ra, anh đăng nhập; script tự chờ (tối đa 15 phút).

Dùng (python3 hệ thống đã có selenium + undetected_chromedriver):
  python3 cham_gemini.py <thu_muc_de> <gemini.jsonl> [--lo 02 03] [--che-do Neon] [--dang-nhap-tay]
"""
from __future__ import annotations

import argparse
import configparser
import json
import sys
import time
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1] / "hannom-bilingual-dataset" / "TOOL_Gemini_API"
PROFILE_DIR = Path.home() / ".cache" / "gemini_api_chrome"
GIAM_KHAO = "gemini-web"


def tao_tool(ra: Path, dang_nhap_tay: bool, timeout: int):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(TOOL_DIR / "tool_gemini_api.ini", encoding="utf-8")
    cfg.set("options", "user-data-dir", str(PROFILE_DIR))
    cfg.set("options", "manual_login", "False")  # input() của tool không dùng được khi chạy nền
    cfg.set("options", "headless_mode", "False")
    cfg.set("context", "context_content", "")  # không gửi prompt dịch cn/sv/vi mặc định của tool
    cfg.set("context", "timeout", str(timeout))
    cfg.set("context", "stable_polls", "6")
    ini = ra / "tool_gemini_cham.ini"
    with ini.open("w", encoding="utf-8") as f:
        cfg.write(f)
    sys.path.insert(0, str(TOOL_DIR))
    from tool_gemini_api import ToolGeminiAPI  # noqa: PLC0415

    tool = ToolGeminiAPI(str(ini))
    if not tool.is_login():
        if not dang_nhap_tay:
            tool.quit()
            raise SystemExit("Chưa đăng nhập Gemini trong hồ sơ " + str(PROFILE_DIR) + ": chạy lại với --dang-nhap-tay.")
        print("Chưa đăng nhập: anh đăng nhập Google trong cửa sổ Chrome vừa mở (chờ tối đa 15 phút)...", flush=True)
        het = time.time() + 900
        while time.time() < het and not tool.is_login():
            time.sleep(5)
        if not tool.is_login():
            tool.quit()
            raise SystemExit("Hết giờ chờ đăng nhập.")
        tool.refresh()
        print("Đã đăng nhập.", flush=True)
    return tool


def chon_che_do(tool, ten: str) -> str:
    """Chọn chế độ theo nhãn hiển thị; trả về chế độ đang chọn sau đó (để ghi vào kết quả)."""
    js = """
    const ten = arguments[0];
    const nut = document.querySelector('[data-test-id="bard-mode-menu-button"]');
    if (!nut) return 'khong_thay_nut';
    if ((nut.innerText || '').trim() === ten) return ten;
    nut.click();
    return 'mo_menu';
    """
    kq = tool.driver.execute_script(js, ten)
    if kq == "mo_menu":
        time.sleep(1)
        tool.driver.execute_script(
            """
            const ten = arguments[0];
            const it = [...document.querySelectorAll('[role="menuitemradio"]')]
              .find(x => (x.innerText || '').includes(ten));
            if (it) it.click();
            """,
            ten,
        )
        time.sleep(1)
    return tool.driver.execute_script(
        "const n=document.querySelector('[data-test-id=\"bard-mode-menu-button\"]');"
        "return n ? (n.innerText||'').trim() : '';"
    ) or "khong_ro"


def boc_json(text: str | None) -> list | None:
    if not text:
        return None
    i, j = text.find("["), text.rfind("]")
    if i < 0 or j <= i:
        return None
    try:
        a = json.loads(text[i:j + 1])
    except ValueError:
        return None
    return a if isinstance(a, list) and all(isinstance(x, dict) and "dong" in x for x in a) else None


def json_tu_dom(tool) -> str | None:
    """Gemini hiện JSON dạng cây (Tree) nên .text là 'dong : 15'; JSON thô vẫn nằm trong thẻ code/pre."""
    try:
        return tool.driver.execute_script(
            """
            const rs = [...document.querySelectorAll('model-response')];
            if (!rs.length) return null;
            const last = rs[rs.length - 1];
            const c = [...last.querySelectorAll('code, pre')].map(e => e.textContent || '')
              .filter(t => t.includes('"dong"'));
            return c.length ? c.sort((a, b) => b.length - a.length)[0] : null;
            """
        )
    except Exception:  # noqa: BLE001
        return None


def con_song(tool) -> bool:
    try:
        return bool(tool.driver.current_url)
    except Exception:  # noqa: BLE001
        return False


def dong_tool(tool) -> None:
    try:
        tool.quit()
    except Exception:  # noqa: BLE001 — phiên đã chết thì không còn gì để đóng
        pass


def cham_lo(tool, de: str, anh: list[str], dong: list[int], che_do: str) -> tuple[list | None, str, str]:
    tool.new_chat()
    time.sleep(2)
    if not tool.upload_file(anh):  # upload_file tự refresh trang, nên chọn chế độ SAU bước này
        return None, "", "upload_that_bai"
    mode = chon_che_do(tool, che_do)
    text = tool.send_request(de)
    a = boc_json(text) or boc_json(json_tu_dom(tool))
    if a is None:
        return None, mode, "khong_boc_duoc_json"
    thieu = set(dong) - {int(x["dong"]) for x in a}
    if thieu:
        return None, mode, f"thieu_dong {sorted(thieu)}"
    return [x for x in a if int(x["dong"]) in set(dong)], mode, ""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("thu_muc_de")
    ap.add_argument("ra_jsonl")
    ap.add_argument("--lo", nargs="*", help="chỉ chạy các lô này, vd 02 03")
    ap.add_argument("--che-do", default="Neon")
    ap.add_argument("--thu-lai", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--dang-nhap-tay", action="store_true")
    a = ap.parse_args()

    de_dir, ra = Path(a.thu_muc_de), Path(a.ra_jsonl)
    loi_dir = ra.parent / "loi"
    loi_dir.mkdir(parents=True, exist_ok=True)
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    da_co = set()
    if ra.exists():
        da_co = {json.loads(l)["lo"] for l in ra.read_text(encoding="utf-8").splitlines() if l.strip()}
    cac_lo = sorted(p.stem[3:] for p in de_dir.glob("lo_*.txt"))
    can = [s for s in cac_lo if s not in da_co and (not a.lo or s in a.lo)]
    print(f"{len(cac_lo)} lô, đã có {len(da_co)}, chạy {can}")
    if not can:
        return
    tool = tao_tool(ra.parent, a.dang_nhap_tay, a.timeout)
    hong_lien = 0
    try:
        for so in can:
            if hong_lien >= 3:  # thường do hết hạn mức Neon hoặc Gemini đổi giao diện: dừng, đừng đốt lượt
                print("DỪNG: 3 lô liên tiếp hỏng — xem loi/*.png", flush=True)
                sys.exit(2)
            meta = json.loads((de_dir / f"lo_{so}.json").read_text(encoding="utf-8"))
            de = (de_dir / f"lo_{so}.txt").read_text(encoding="utf-8")
            for lan in range(1, a.thu_lai + 2):
                t0 = time.time()
                try:
                    kq, mode, loi = cham_lo(tool, de, meta["anh"], meta["dong"], a.che_do)
                except Exception as e:  # noqa: BLE001 — Chrome chết giữa chừng: tính là một lần hỏng
                    kq, mode, loi = None, "", f"ngoai_le {type(e).__name__}"
                if kq is not None:
                    with ra.open("a", encoding="utf-8") as f:
                        for x in kq:
                            f.write(json.dumps({**x, "giam_khao": GIAM_KHAO, "che_do": mode, "lo": so},
                                               ensure_ascii=False) + "\n")
                    print(f"lô {so}: {len(kq)} dòng, chế độ {mode}, {time.time() - t0:.0f}s", flush=True)
                    hong_lien = 0
                    break
                anh_loi = loi_dir / f"lo_{so}_lan{lan}.png"
                try:
                    tool.driver.get_screenshot_as_file(str(anh_loi))
                except Exception:  # noqa: BLE001 — chụp chỉ để chẩn đoán
                    pass
                print(f"lô {so} lần {lan}: {loi} (ảnh: {anh_loi.name})", flush=True)
                if not con_song(tool):
                    print("Phiên Chrome đã mất: mở lại", flush=True)
                    dong_tool(tool)
                    tool = tao_tool(ra.parent, False, a.timeout)
            else:
                print(f"lô {so}: BỎ sau {a.thu_lai + 1} lần", flush=True)
                hong_lien += 1
    finally:
        dong_tool(tool)


if __name__ == "__main__":
    main()
