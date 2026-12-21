#!/bin/bash
# Cho Gemini chấm lần lượt mọi cuốn trong danh_sach_cuon.txt. Một cuốn báo 3 lô liên tiếp hỏng (có thể do
# hết hạn mức) thì nghỉ tới 24 giờ sau rồi chạy tiếp các lô còn thiếu, tối đa SO_NGAY lượt (mặc định 14).
# Dùng: [CHE_DO=Carbon,Neon] bash chay_tat_ca.sh <data_dir>
PY=${PY:-$HOME/.pyenv/versions/3.10.0/bin/python3}  # bản có selenium + undetected_chromedriver
D=${1:?data dir}; R=$(cd "$(dirname "$0")" && pwd)
G=$D/01_interim/cham_cheo_sv; DS=$G/danh_sach_cuon.txt

con_thieu() {  # số lô chưa có kết quả, trên mọi cuốn
  "$PY" - "$G" "$DS" <<'P'
import json, sys
from pathlib import Path
g = Path(sys.argv[1]); n = 0
for b in Path(sys.argv[2]).read_text().split():
    f = g / b / "gemini.jsonl"
    co = {json.loads(l)["lo"] for l in f.read_text().splitlines() if l.strip()} if f.exists() else set()
    n += len({p.stem[3:] for p in (g / b / "de").glob("lo_*.txt")} - co)
print(n)
P
}

mot_luot() {
  while read -r b; do
    [ -z "$b" ] && continue
    O=$G/$b
    echo "=== $b $(date '+%d/%m %H:%M')"
    caffeinate -i "$PY" -u "$R/cham_gemini.py" "$O/de" "$O/gemini.jsonl" --che-do "${CHE_DO:-Carbon,Neon}" --timeout 600 --thu-lai 1 2>&1 </dev/null \
      | grep --line-buffered -v Refreshed
    [ "${PIPESTATUS[0]}" = 2 ] && return 2
  done < "$DS"
  return 0
}

for ngay in $(seq 1 "${SO_NGAY:-14}"); do
  truoc=$(con_thieu); bat_dau=$(date +%s)
  echo "##### LƯỢT $ngay $(date '+%d/%m %H:%M'): còn $truoc lô"
  mot_luot
  sau=$(con_thieu)
  echo "##### HẾT LƯỢT $ngay $(date '+%d/%m %H:%M'): xong $((truoc - sau)) lô, còn $sau"
  [ "$sau" = 0 ] && { echo "XONG"; exit 0; }
  # chờ theo đồng hồ, không sleep một mạch: máy ngủ rồi thức dậy vẫn đúng giờ
  while [ "$(date +%s)" -lt $((bat_dau + 86400)) ]; do sleep 60; done
done
echo "HẾT SỐ LƯỢT, còn $(con_thieu) lô"; exit 2
