# Ghép mảnh câu — hướng dẫn cho một phiên chạy

Bộ song ngữ Hán–Việt được dựng từ bài sinh viên. Sinh viên cắt văn bản theo cột ảnh, nên nhiều cặp chỉ là nửa câu. Những cặp này đang ở hạng C (`manh_thong_nhat` và các dòng C không trọn ý). Bước này ghép chúng thành đơn vị trọn ý để có thể lên hạng B.

Mỗi lần giao, phiên chạy nhận **một file việc**. Phiên chỉ đọc file việc và ảnh, rồi ghi đúng một file kết quả.

## Chuẩn bị (người giao làm một lần mỗi cuốn)

```
cd research/song_ngu_cham_cheo
python3 ghep_manh.py chia <data>/01_interim/cham_cheo_sv/<sinh_vien>/<cuon>
```

Lệnh này tạo `<thu_muc_cuon>/ghep/viec_NN.json`, mỗi việc khoảng 60–75 dòng. Đã tạo sẵn cho nom-147 (14 việc), nom-207 (26 việc), pdf-1001-la (12 việc) và tq-678 (6 việc).

## Việc của phiên chạy

### Đầu vào

`<thu_muc_cuon>/ghep/viec_NN.json`, gồm:

- `cuon`, `sinh_vien`;
- `chuoi`: danh sách chuỗi, đã xếp theo trang đầu. Mỗi chuỗi có:
  - `trang_dau`, `trang_cuoi`;
  - `noi_duoc_chuoi_truoc`: nếu là `true`, chuỗi này chạm hoặc chồng trang với chuỗi ngay trước. Câu có thể nối qua hai chuỗi;
  - `dong`: các dòng theo thứ tự bài sinh viên. Mỗi dòng có:
    - `dong`, `trang`, `han_sv`, `viet_sv`;
    - `ban_thong_nhat` (`han`, `viet`): hai giám khảo đã cùng một bản. Nếu không có `ban_thong_nhat` thì dòng có `claude_v1` và `gemini_v1`;
    - `ngu_canh: true`: dòng đã đạt hạng A/B, đứng ở đầu hoặc cuối chuỗi. Chỉ ghép dòng này vào một đơn vị khi cần nó để câu trọn. Không cần thì bỏ qua.

Ảnh trang nằm ở `<data>/00_raw/song_ngu_sv/<sinh_vien>/<cuon>/anh/<trang>.jpg`. Phải xem ảnh của mọi trang có trong việc. Chữ nhỏ thì cắt và phóng to bằng PIL, rồi ghi ảnh cắt vào scratchpad của phiên.

### Cách ghép

1. Chia mỗi chuỗi thành các đơn vị, giữ đúng thứ tự dòng. Đơn vị gồm các dòng liên tiếp, trừ trường hợp chú thích chen giữa câu ở bước 3:
   - Mỗi dòng không phải ngữ cảnh thuộc **đúng một** đơn vị.
   - Mỗi dòng ngữ cảnh thuộc **nhiều nhất một** đơn vị.
   - Không cắt đôi một dòng.
2. Đơn vị chỉ được vượt ra ngoài chuỗi theo hai cách:
   - lấy dòng ngữ cảnh ở hai đầu chuỗi;
   - nối cuối chuỗi trước với đầu chuỗi có `noi_duoc_chuoi_truoc`, khi ảnh cho thấy câu chạy tiếp sang đó.

   Gán trang còn nhiễu, nên phải đối chiếu ảnh trước khi nối qua hai chuỗi.
3. Ranh giới đơn vị chọn theo nghĩa: hết một câu, hết một mục (một đời, một người, một ngày giỗ), hoặc có dấu ngắt trên ảnh.
   - Một đơn vị thường dài 1–4 dòng. Văn xuôi có câu dài thì được dài hơn, miễn là trọn câu.
   - **Dòng chú thích chen giữa câu.** Chú thích chữ nhỏ hay chú dòng đôi đôi khi bị sinh viên chép xen vào giữa câu chính. Khi đó:
     - đơn vị câu chính được bỏ qua dòng chú thích, tức `dong` không liền nhau, ví dụ `[228, 229, 231]`;
     - dòng chú thích thành một đơn vị riêng, và đơn vị đó cũng có thể trọn ý;
     - chỉ bỏ qua khi ảnh cho thấy rõ đó là chú thích, như chữ nhỏ hoặc cột đôi. Không bỏ qua dòng của câu chính.
4. Vế Hán của đơn vị: nối vế Hán của các dòng theo thứ tự.
   - Mỗi dòng dùng `ban_thong_nhat` nếu có. Nếu không có, đối ảnh để chọn giữa `claude_v1` và `gemini_v1`, hoặc tự sửa theo ảnh.
   - Đối chiếu từng chữ với ảnh, kể cả dòng có `ban_thong_nhat`. Bản thống nhất vẫn có thể sai: đợt thử 02/01, Gemini bác 46/92 đơn vị, hầu hết vì sai chữ có sẵn từ vòng 1, ví dụ can chi 巳丑 đúng ra là 己丑.
   - Chỉ sửa chữ đọc rõ trên ảnh.
   - Bỏ 丶 và 口 dùng làm dấu ngắt. Không thêm dấu câu.
5. Vế Việt: dịch lại cho trọn và trôi nghĩa vế Hán của cả đơn vị.
   - Dùng các bản dịch sẵn có làm nền.
   - Không thêm ý không có trong vế Hán.
6. Gán `tron` và `chac`:
   - `tron`: `true` nếu đơn vị trọn ý, `false` nếu vẫn cụt. Đơn vị `false` vẫn phải ghi ra.
   - `chac`: `"cao"` nếu mọi chữ Hán đọc rõ, `"vua"` nếu còn chữ chưa chắc.

### Đầu ra

Ghi vào `<thu_muc_cuon>/ghep/kq_NN.jsonl`, mỗi dòng một đơn vị:

```
{"cuon": "...", "dong": [12, 13, 14], "trang": ["021"], "han": "...", "viet": "...", "tron": true, "chac": "cao", "sua_chu": [{"dong": 13, "cu": "X", "moi": "Y"}], "giam_khao": "claude-ghep"}
```

- `sua_chu` chỉ liệt kê những chữ Hán đã đổi so với bản được chọn của dòng. Để `[]` nếu không đổi chữ nào. Không ghi giải thích hay lý do.
- Ghi dần sau mỗi chuỗi.
- Xong việc thì chạy `python3 ghep_manh.py kiem <thu_muc_cuon>`. Kết quả phải không có dòng thiếu và không có dòng lặp.
- Câu trả lời cuối chỉ gồm ba con số: số đơn vị, số đơn vị trọn ý, số đơn vị `chac = "vua"`.
- Không sửa file nào khác.

## Sau khi ghép: Gemini xác nhận và gộp (người giao làm)

Đơn vị do Claude ghép chưa đủ để lên hạng B. Gemini phải xem ảnh và đồng ý trước. Làm sau khi mọi việc của một cuốn đã có `kq_NN.jsonl` và lệnh `kiem` báo không thiếu, không lặp:

```
cd research/song_ngu_cham_cheo
C=<data>/01_interim/cham_cheo_sv/<sinh_vien>/<cuon>
python3 ghep_manh.py xn  $C        # ghep/don_vi.jsonl + ghep/xn_ghep_de/ (chỉ đơn vị tron=true, 8 đơn vị/lô)
~/.pyenv/versions/3.10.0/bin/python3 cham_gemini.py $C/ghep/xn_ghep_de $C/ghep/xn_ghep_gemini.jsonl --che-do Carbon,Neon,Helium
python3 ghep_manh.py gop $C        # ghep/ghep.jsonl
python3 xuat_bo_du_lieu.py <data>/01_interim/cham_cheo_sv <thu_muc_xuat>
```

- Gọi Gemini tốn hạn mức, nên phải được anh Lâm đồng ý trước.
- Lượt Gemini thiếu lô thì chạy lại đúng lệnh đó. Lô đã có kết quả sẽ được bỏ qua.
- Không chạy lại `xn` giữa chừng, vì lệnh này dựng lại lô.
- Trong lô, `dong` là số đơn vị `u` (`NN×1000 + thứ tự trong kq_NN`), không phải số dòng.

`gop` gán kết quả cho từng đơn vị:

| `ket_qua` | Hạng | Ý nghĩa |
|---|---|---|
| `dat` | B | Claude ghi `tron = true` và Gemini đồng ý. |
| `gemini_bac` | C | Gemini không đồng ý. Lý do ghi ở `gemini_ly_do`. |
| `khong_tron` | C | Claude ghi `tron = false`. |
| `chua_xac_nhan` | C | Gemini chưa trả lời đơn vị này. |
| `trung_dong` | C | Có dòng đã nằm trong một đơn vị B khác. Chuyện này xảy ra khi một dòng ngữ cảnh bị ghép ở hai việc. |

Sau `gop`, xem lại một lần những đơn vị Gemini bác:

1. Chạy `python3 ghep_manh.py xem_lai $C` để tạo `ghep/xem_lai.json`. File này gồm các đơn vị bị bác, lời bác của Gemini và bài sinh viên.
2. Claude xem ảnh và làm như sau:
   - Nếu ảnh cho thấy đơn vị có lỗi, ghi bản sửa vào `ghep/sua_NN.jsonl`, mỗi dòng dạng `{"u", "han", "viet", "tron", "chac", "sua_chu"}`.
   - Nếu Gemini sai, không ghi gì cho đơn vị đó.
3. Đổi tên thư mục `xn_ghep_de` của đợt trước, chạy lại `xn`, rồi chạy `cham_gemini` với **tệp kết quả mới**, sau đó chạy `gop`.

Bản sửa là một đơn vị mới, có số `u + 500`. Đơn vị này chỉ lên B khi Gemini đồng ý đúng bản sửa đó. Bản sửa mà vẫn bị bác thì giữ hạng C, không xem lại thêm lần nữa.

Khi xuất, mỗi đơn vị B thay cho các dòng thành phần của nó, kể cả dòng ngữ cảnh A/B. Đơn vị có `id` dạng `<cuon>:gDDDD-DDDD`, `nguon = "ghep_manh"`, và `dong` là danh sách số dòng. Đơn vị hạng C không được xuất, nên các dòng gốc của nó giữ nguyên hạng cũ. `thong_ke.json` ghi `ghep_manh` cho từng cuốn: số đơn vị B và số dòng bị thay.

## Ghi chú

- Bản thử ngày 29/12 (việc 17 của nom-147) ghép 83 dòng thành 36 đơn vị, chỉ 13 đơn vị trọn ý. Lý do chính: câu chạy sang dòng A/B bên cạnh, hoặc sang chuỗi ở trang khác. Bản này sửa cả hai chỗ đó.
- Lần chạy đó có 2/3 agent bị hệ thống an toàn dừng (`reasoning_extraction`). Bản này đã bỏ yêu cầu ghi lý do và bỏ yêu cầu kể ví dụ khó. Nếu vẫn bị dừng thì báo người giao, không tự làm thay.
- Chỉ dùng ảnh trang làm căn cứ. Không dùng `ner-han` hay `dich` của Kim Hán Nôm làm chuẩn.
