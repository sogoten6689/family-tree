# Chấm chéo cặp câu Hán–Việt của sinh viên (Claude × Gemini)

Mục tiêu: từ bài nộp của sinh viên trên `/nghien-cuu/doi-chieu`, dựng bộ song ngữ Hán–Việt sạch, có
bằng chứng chất lượng: mỗi cặp được hai giám khảo máy chấm **độc lập** đối chiếu với ảnh trang gốc,
bất đồng được phân xử qua vòng 2. Không có người chấm: bộ này là "hai máy thống nhất", **không phải gold**.

## Quy trình cho một cuốn

Dữ liệu ở repo `data/` (git riêng). Ảnh gốc không commit (lấy lại từ máy chủ khi cần).

```bash
R=research/song_ngu_cham_cheo
D=data/01_interim/cham_cheo_sv/<sv>/<cuon>
RAW=data/00_raw/song_ngu_sv/<sv>/<cuon>

# 0. Lấy bài nộp + OCR theo trang + ảnh từ máy chủ
ssh vps-caohoc "docker exec family-tree-backend tar -C /app/data/doi_chieu/<sv>/<cuon> -cf - <cuon>_parallel.tsv cap_cau.csv anh" | tar -C $RAW -xf -
# 1. Gắn mỗi cặp với trang ảnh (dò bigram câu Hán với OCR từng trang, thứ tự trang không giảm)
python3 $R/gan_trang.py $RAW $D/gan_trang.jsonl
# 2. Đề chấm theo lô 3 trang (cùng một bảng tiêu chí cho cả hai giám khảo)
python3 $R/tao_de.py $D/gan_trang.jsonl $RAW/anh $D/de 3
# 3a. Gemini chấm (TOOL_Gemini_API, chế độ Neon, chat mới mỗi lô)
python3 $R/cham_gemini.py $D/de $D/gemini.jsonl          # lần đầu thêm --dang-nhap-tay
# 3b. Claude chấm cùng đề, độc lập (không xem gemini.jsonl) → $D/claude.jsonl
# 4. Đối chiếu → hạng A/B/C, kappa
python3 $R/doi_chieu.py $D
# 5. Vòng 2 cho dòng bất đồng: mỗi bên thấy lập luận của bên kia, đưa bản cuối
python3 $R/vong2.py de $D $RAW/anh && python3 $R/cham_gemini.py $D/vong2_de $D/vong2_gemini.jsonl
#    Claude viết $D/vong2_claude.jsonl; dòng còn khác chữ → Gemini xác nhận bản của Claude
python3 $R/vong2.py xn $D $RAW/anh && python3 $R/cham_gemini.py $D/xn_de $D/xn_gemini.jsonl
python3 $R/vong2.py gop $D && python3 $R/doi_chieu.py $D
# 6. Gom mọi cuốn → bộ dữ liệu
python3 $R/xuat_bo_du_lieu.py data/01_interim/cham_cheo_sv data/03_derived/song_ngu_sv_v1
```

## Hạng

| Hạng | Điều kiện | Dùng huấn luyện |
|---|---|---|
| A | Hai bên cùng chấm đúng cả hai vế | Có, giữ nguyên bài sinh viên |
| B | Có lỗi; hai bên cùng một bản sửa (vòng 1, hoặc vòng 2 trùng chữ, hoặc Gemini xác nhận bản của Claude) | Có, dùng bản sửa |
| C | Vẫn bất đồng, hoặc cặp không trọn ý | Không; giữ để người xem |

## Giới hạn đã biết

- Ảnh trên máy chủ chỉ 700 px; chữ chú nhỏ và chữ thảo hay bị đọc khác nhau → ghi `tin_cay`.
- Cả hai giám khảo đều là máy: lỗi chung của cả hai (cùng bỏ sót) không bị phát hiện. Kappa chỉ đo mức
  đồng thuận, không đo độ đúng.
- Vòng 2 không còn độc lập (mỗi bên thấy lập luận bên kia) — đúng thiết kế, nhưng ghi rõ `cach` trong vong2.jsonl.
- Gemini web: hạn mức theo tài khoản; giao diện đổi thì `TOOL_Gemini_API` có thể vỡ (xem `loi/*.png`).

## Chạy cả bộ (nhiều cuốn)

1. `bash chay_tat_ca.sh <data_dir>`: Gemini chấm lần lượt các cuốn trong `danh_sach_cuon.txt`, bỏ qua lô đã có.
   Hỏng 3 lô liên tiếp (hết hạn mức, mất đăng nhập hoặc Gemini đổi giao diện) thì nghỉ tới 24 giờ kể từ đầu lượt rồi chạy tiếp, tối đa
   `SO_NGAY=14` lượt. Biến `PY` chỉ Python có `selenium` và `undetected_chromedriver`.
2. `chon_mau.py`: chọn cặp cho Claude chấm: mọi cặp Gemini báo lỗi, cộng 5% ngẫu nhiên cặp Gemini cho qua
   (ít nhất 5 cặp mỗi cuốn). Chỉ phần 5% là Claude chấm độc lập, không biết trước ý Gemini.
3. `doi_chieu.py`: cặp Gemini cho qua mà không vào mẫu được hạng A với `kiem_cheo=false`, tức mới một máy đọc.

Lưu ý: Chrome ngừng vẽ trang khi cửa sổ bị che, làm Gemini đứng hình (giống hết hạn mức nhưng không phải).
`cham_gemini.py` đã bật cờ để vẫn vẽ khi bị che, và chỉ gửi đề khi đếm đủ ảnh đính kèm và đúng chế độ.

Chọn chế độ (đo 21/12 trên lô 03 và 06 của hxh-105, 47 cặp, 16 cặp có lỗi đã soi ảnh): Carbon bắt 16/16 và thấy thêm
lỗi thật mà Neon bỏ sót; Tự động bắt 15/16 nhưng báo nhầm hàng loạt chữ dị thể; Heli từ chối trả lời một lô. 16 lỗi này
do Neon báo trước nên không dùng để so Neon với loại khác. Mặc định: Carbon. Trường `che_do` ghi loại đã chấm từng cặp.

Từ 21/12 chạy xen: Carbon trước, hết hạn mức thì sang Neon, hết cả hai thì nghỉ tới giờ đặt lại sớm nhất. Mẫu kiểm của
Claude là 5% cặp Carbon cho qua và 15% cặp Neon cho qua (mỗi nhóm ít nhất 5 cặp mỗi cuốn).
