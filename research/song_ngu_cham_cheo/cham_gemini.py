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
import os
import re
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parents[1] / "hannom-bilingual-dataset" / "TOOL_Gemini_API"
PROFILE_DIR = Path.home() / ".cache" / "gemini_api_chrome"
GIAM_KHAO = "gemini-web"
# Khoá bắt buộc của mỗi phần tử kết quả, theo loại đề: vòng 1 (tao_de), vòng 2 (vong2 de), xác nhận (vong2 xn).
KHOA_THEO_DE = {"vong2_de": {"han", "viet"}, "xn_de": {"dong_y"}, "xn_claude_de": {"dong_y"}, "xn_ghep_de": {"dong_y"}}
KHOA_DE = {"han_dung", "viet_nhan"}
CHO_MODEL, MAX_CHO_MODEL = 600, 12  # bị thay model: chờ 10 phút một lần, tối đa 2 giờ


NHIP = [time.time()]  # lần cuối còn tiến triển; canh_gac() thoát hẳn nếu đứng quá lâu


def canh_gac(gioi_han: float) -> None:
    """22/12: mở lại Chrome bị treo trong undetected_chromedriver hơn một ngày, không báo lỗi.
    Đứng quá gioi_han giây thì thoát mã 3 để chay_tat_ca.sh sang cuốn sau, lượt sau chạy lại lô thiếu."""
    def chay():
        while True:
            time.sleep(60)
            if time.time() - NHIP[0] > gioi_han:
                print(f"DỪNG: đứng quá {gioi_han / 60:.0f} phút (Chrome treo?)", flush=True)
                os._exit(3)
    threading.Thread(target=chay, daemon=True).start()


def tao_tool(ra: Path, dang_nhap_tay: bool, timeout: int):
    """Mở Chrome; trang đôi khi tải lỗi (không thấy ô nhập) nên thử tối đa 3 lần."""
    for i in range(3):
        try:
            return _tao_tool(ra, dang_nhap_tay, timeout)
        except Exception as e:  # noqa: BLE001 — SystemExit (chưa đăng nhập) vẫn đi thẳng ra ngoài
            print(f"mở Chrome lỗi {type(e).__name__} (lần {i + 1})", flush=True)
            if i == 2:
                raise
            time.sleep(20)


def _tao_tool(ra: Path, dang_nhap_tay: bool, timeout: int):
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
    import tool_gemini_api  # noqa: PLC0415

    # Cửa sổ bị cửa sổ khác che thì Chrome ngừng vẽ (đo 21/12: hidden, 0 khung hình/1,5s). Giao diện Gemini
    # khi đó đứng hình: ảnh đã tải lên mà không hiện, bấm Gửi không chạy, câu trả lời không hiện ra.
    goc = tool_gemini_api.uc.ChromeOptions

    def tuy_chon():
        o = goc()
        for co in ("--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                   "--disable-background-timer-throttling"):
            o.add_argument(co)
        return o

    tool_gemini_api.uc.ChromeOptions = tuy_chon
    try:
        tool = tool_gemini_api.ToolGeminiAPI(str(ini))
    finally:
        tool_gemini_api.uc.ChromeOptions = goc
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
    if ((nut.innerText || '').trim().split('\\n')[0].trim() === ten) return ten;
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
    return doc_che_do(tool)


def doc_che_do(tool) -> str:
    """Nhãn chế độ đang hiện, kèm cấp độ tư duy nếu có ("Neon Cao"). Đọc SAU khi trả lời thì ra model thật."""
    nhan = tool.driver.execute_script(
        "const n=document.querySelector('[data-test-id=\"bard-mode-menu-button\"]');"
        "return n ? (n.innerText||'').trim() : '';"
    ) or "khong_ro"
    return " ".join(nhan.split())


def gio_dat_lai(nhan: str, bay_gio: datetime | None = None) -> datetime | None:
    """"Hạn mức sẽ được đặt lại vào0:45 22 thg 12" → thời điểm; không có thông báo thì None."""
    if "Hạn mức" not in nhan:
        return None
    nay = bay_gio or datetime.now()
    m = re.search(r"vào\s*(\d{1,2}):(\d{2})(?:\s*,?\s*(\d{1,2}) thg (\d{1,2}))?", nhan)
    if not m:
        return nay + timedelta(hours=1)
    gio, phut, ngay, thang = (int(x) if x else None for x in m.groups())
    t = nay.replace(hour=gio, minute=phut, second=0, microsecond=0)
    if ngay:
        t = t.replace(month=thang, day=ngay)
        if t < nay - timedelta(days=180):  # thông báo tháng 1 khi đang ở tháng 12
            t = t.replace(year=t.year + 1)
    elif t < nay:
        t += timedelta(days=1)
    return t


def han_muc(tool) -> datetime | None:
    """Mục chế độ bị khoá trong menu đang mở, nếu có, kèm giờ đặt lại."""
    return gio_dat_lai(tool.driver.execute_script(
        "return [...document.querySelectorAll('[role=\"menuitemradio\"][aria-disabled=\"true\"]')]"
        ".map(e => e.innerText).join(' ');") or "")


def boc_json(text: str | None, dong: list[int] | None = None) -> list | None:
    """Lấy mảng JSON kết quả. Carbon có khi viết cả bản nháp rồi mới tới bản cuối, nên duyệt mọi mảng trong
    câu trả lời và lấy mảng CUỐI CÙNG đủ dòng; không mảng nào đủ thì lấy mảng nhiều dòng nhất."""
    dec, ung_vien = json.JSONDecoder(), []
    i = 0
    while (m := re.compile(r"\[\s*\{").search(text or "", i)):
        try:
            a, i = dec.raw_decode(text, m.start())
        except ValueError:
            i = m.start() + 1
            continue
        if a and all(isinstance(x, dict) and "dong" in x and (KHOA_DE <= x.keys()) for x in a):
            ung_vien.append(a)
    if not ung_vien:
        return None
    du = [a for a in ung_vien if dong and set(dong) <= {int(x["dong"]) for x in a}]
    return du[-1] if du else max(ung_vien, key=len)


def json_tu_cay(text: str | None) -> str | None:
    """Dựng lại JSON từ chữ của khung cây (Tree): các dòng 'dong : 62', '0 : {', 'loi_han : []'.

    Dấu đóng '}' ']' có thể không hiện, nên đoán theo khoá: khoá là số mà đỉnh ngăn xếp là object
    thì đó là phần tử kế tiếp của mảng cha; khoá chữ mà đỉnh là mảng thì mảng đã đóng.
    """
    goc, ngan, dang = None, [], False
    for dong in (text or "").splitlines():
        s = dong.strip()
        if not dang:
            dang = s == "["
            if dang:
                goc = []
                ngan = [goc]
            continue
        if s in ("]", "}", "],", "},"):
            if len(ngan) > 1:
                ngan.pop()
            continue
        m = re.match(r"^([^\s:]+)\s*:\s*(.*)$", s)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        so = k.isdigit()
        while len(ngan) > 1 and ((so and not isinstance(ngan[-1], list)) or (not so and isinstance(ngan[-1], list))):
            ngan.pop()
        top = ngan[-1]
        if v in ("{", "[", "{…}", "[…]"):
            moi = {} if v.startswith("{") else []
            top.append(moi) if isinstance(top, list) else top.__setitem__(k, moi)
            if len(v) == 1:
                ngan.append(moi)
            continue
        try:
            gt = json.loads(v)
        except ValueError:
            gt = v.strip('"')
        top.append(gt) if isinstance(top, list) else top.__setitem__(k, gt)
    return json.dumps(goc, ensure_ascii=False) if goc else None


def json_tu_dom(tool) -> str | None:
    """Gemini hiện JSON dạng cây (Tree) nên .text là 'dong : 15'.

    Bấm nút 'Mã'/'Code' của khung JSON để hiện mã thô rồi đọc thẻ code/pre; vẫn kèm chữ khung cây
    (dựng lại bằng json_tu_cay) phòng khi giao diện đổi (22/12: chỉ còn dạng cây, lô 08 tq-859 hỏng).
    """
    try:
        tool.driver.execute_script(
            """
            const last = [...document.querySelectorAll('model-response')].pop();
            if (!last) return;
            for (const b of last.querySelectorAll('button, [role=tab], [role=radio]')) {
              const t = (b.innerText || b.getAttribute('aria-label') || '').trim();
              if (t === 'Mã' || t === 'Code') b.click();
            }
            """
        )
        time.sleep(2)
        tho = tool.driver.execute_script(
            """
            const last = [...document.querySelectorAll('model-response')].pop();
            if (!last) return null;
            const c = [...last.querySelectorAll('pre, code')].map(e => e.textContent || '')
              .filter(t => t.includes('"dong"'));
            return [...c, last.innerText || ''].join('\\n');
            """
        )
        return "\n".join(x for x in (json_tu_cay(tho), tho) if x)  # mã thô đứng sau: boc_json lấy mảng cuối
    except Exception:  # noqa: BLE001
        return None


def dong_tool(tool) -> None:
    try:
        tool.quit()
    except Exception:  # noqa: BLE001 — phiên đã chết thì không còn gì để đóng
        pass


def chon_loai(thu_tu: list[str], khoa: dict[str, datetime], nay: datetime) -> tuple[str, datetime | None]:
    """Loại ưu tiên cao nhất đang dùng được; nếu mọi loại đều bị khoá thì loại mở sớm nhất và giờ mở."""
    for x in thu_tu:
        if khoa.get(x, nay) <= nay:
            return x, None
    x = min(thu_tu, key=lambda c: khoa[c])
    return x, khoa[x]


def cho(dieu_kien, giay: float) -> bool:
    het = time.time() + giay
    while time.time() < het:
        try:
            if dieu_kien():
                return True
        except Exception:  # noqa: BLE001 — trang đang tải lại
            pass
        time.sleep(0.5)
    return False


def trang_san_sang(tool) -> bool:
    """Nút chế độ chỉ hiện khi Gemini tải xong; thao tác sớm hơn thì ảnh đính kèm bị rơi mất."""
    return cho(lambda: tool.driver.execute_script(
        "const n=document.querySelector('[data-test-id=\"bard-mode-menu-button\"]');"
        "return !!(n && (n.innerText||'').trim());"), 40)


def so_anh_dinh_kem(tool) -> int:
    return int(tool.driver.execute_script("return document.querySelectorAll('uploader-file-preview').length;") or 0)


def xoa_nhap(tool) -> None:
    """Gemini giữ lại prompt chưa gửi. Phải xoá: chữ "trang 048" trong đó làm tool tưởng 048.jpg đã đính kèm."""
    tool.driver.execute_script(
        """
        const el = document.querySelector('rich-textarea [contenteditable="true"], .ql-editor');
        if (el && (el.innerText || '').trim()) {
          el.focus(); document.execCommand('selectAll', false, null); document.execCommand('delete', false, null);
        }
        """
    )


def cham_lo(tool, de: str, anh: list[str], dong: list[int], che_do: str) -> tuple[list | None, str, str]:
    tool.new_chat()
    time.sleep(2)
    if not trang_san_sang(tool):
        return None, "", "trang_chua_tai_xong"
    xoa_nhap(tool)
    goc = tool.refresh

    def refresh_roi_cho():  # upload_file tự refresh rồi chỉ chờ 2 giây
        goc()
        trang_san_sang(tool)
        xoa_nhap(tool)

    tool.refresh = refresh_roi_cho
    try:
        tool.upload_file(anh)  # không tin giá trị trả về, tự đếm ảnh ở dưới
    finally:
        tool.refresh = goc
    if not cho(lambda: so_anh_dinh_kem(tool) == len(anh), 40):
        return None, "", f"thieu_anh {so_anh_dinh_kem(tool)}/{len(anh)}"
    mode = chon_che_do(tool, che_do)
    if mode.split(" ")[0] != che_do.split(" ")[0] and (t := han_muc(tool)):
        return None, mode, f"het_han_muc {t.isoformat()}"
    if mode != che_do and not mode.startswith(che_do + " "):
        return None, mode, f"sai_che_do {mode}"
    time.sleep(3)
    if so_anh_dinh_kem(tool) != len(anh):
        return None, mode, "rot_anh_truoc_khi_gui"
    text = tool.send_request(de)
    # Neon quá tải thì Gemini tự trả lời bằng model khác (Heli) dù đã chọn Neon; nhãn chế độ đổi theo.
    mode = doc_che_do(tool)
    if text and mode.split(" ")[0] != che_do.split(" ")[0]:
        return None, mode, f"bi_thay_model {mode}"
    a = boc_json((text or "") + "\n" + (json_tu_dom(tool) or ""), dong)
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
    ap.add_argument("--che-do", default="Carbon,Neon", help="thứ tự ưu tiên; hết hạn mức loại trước thì sang loại sau")
    ap.add_argument("--thu-lai", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--dang-nhap-tay", action="store_true")
    a = ap.parse_args()

    de_dir, ra = Path(a.thu_muc_de), Path(a.ra_jsonl)
    global KHOA_DE
    KHOA_DE = KHOA_THEO_DE.get(de_dir.name, KHOA_DE)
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
    canh_gac(a.timeout + 1800 + (900 if a.dang_nhap_tay else 0))
    tool = tao_tool(ra.parent, a.dang_nhap_tay, a.timeout)
    hong_lien = 0
    thu_tu, khoa = [x.strip() for x in a.che_do.split(",") if x.strip()], {}
    try:
        for so in can:
            if hong_lien >= 3:  # hết hạn mức, mất đăng nhập hoặc Gemini đổi giao diện: dừng, đừng đốt lượt
                print("DỪNG: 3 lô liên tiếp hỏng — xem loi/*.png", flush=True)
                sys.exit(2)
            meta = json.loads((de_dir / f"lo_{so}.json").read_text(encoding="utf-8"))
            de = (de_dir / f"lo_{so}.txt").read_text(encoding="utf-8")
            lan, cho_model = 0, 0
            while lan <= a.thu_lai:
                loai, den = chon_loai(thu_tu, khoa, datetime.now())
                if den:
                    dong_tool(tool)
                    print(f"HẾT HẠN MỨC {'/'.join(thu_tu)}: nghỉ tới {den:%H:%M %d/%m}", flush=True)
                    while datetime.now() < den:  # theo đồng hồ, để máy ngủ dậy vẫn đúng giờ
                        time.sleep(30)
                        NHIP[0] = time.time()
                    tool = tao_tool(ra.parent, False, a.timeout)
                lan += 1
                t0 = NHIP[0] = time.time()
                try:
                    kq, mode, loi = cham_lo(tool, de, meta["anh"], meta["dong"], loai)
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
                if loi.startswith("het_han_muc"):  # không phải lỗi của lô: khoá loại này tới giờ đặt lại
                    lan -= 1
                    den = datetime.fromisoformat(loi.split(" ")[1]) + timedelta(minutes=3)
                    khoa[loai] = max(den, datetime.now() + timedelta(minutes=5))
                    print(f"{loai} hết hạn mức tới {khoa[loai]:%H:%M %d/%m}", flush=True)
                elif loi.startswith("bi_thay_model") and cho_model < MAX_CHO_MODEL:
                    lan -= 1  # quá tải là tạm thời: khoá loại này một lúc
                    cho_model += 1
                    khoa[loai] = datetime.now() + timedelta(seconds=CHO_MODEL)
                    print(f"{loai} bị thay model, khoá {CHO_MODEL // 60} phút", flush=True)
                dong_tool(tool)  # phiên hỏng một lần thường hỏng tiếp: mở Chrome mới
                time.sleep(5)
                tool = tao_tool(ra.parent, False, a.timeout)
            else:
                print(f"lô {so}: BỎ sau {a.thu_lai + 1} lần", flush=True)
                hong_lien += 1
    finally:
        dong_tool(tool)


if __name__ == "__main__":
    main()
