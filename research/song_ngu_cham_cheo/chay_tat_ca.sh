#!/bin/bash
# Cho Gemini chấm lần lượt mọi cuốn trong danh_sach_cuon.txt; dừng hẳn nếu một cuốn báo 3 lô liên tiếp hỏng.
# Dùng: bash chay_tat_ca.sh <data_dir>
D=${1:?data dir}; R=$(cd "$(dirname "$0")" && pwd)
while read -r b; do
  [ -z "$b" ] && continue
  O=$D/01_interim/cham_cheo_sv/$b
  echo "=== $b $(date '+%H:%M')"
  python3 -u "$R/cham_gemini.py" "$O/de" "$O/gemini.jsonl" 2>&1 | grep -v Refreshed
  rc=${PIPESTATUS[0]}
  [ "$rc" = 2 ] && { echo "DỪNG TOÀN BỘ ở $b"; exit 2; }
done < "$D/01_interim/cham_cheo_sv/danh_sach_cuon.txt"
echo "XONG $(date '+%H:%M')"
