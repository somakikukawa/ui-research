#!/usr/bin/env bash
# 集めた画像を、レポートに埋め込める大きさの WebP にそろえる。
#
# 使い方:
#   bash prepare_images.sh <元の画像のフォルダ> <出力フォルダ>
#
# - 元のフォルダの下（サブフォルダも含む）の png / jpg / jpeg / webp / gif を探す。
# - 長辺が 1600px を超えるものは 1600px に縮め、WebP（品質 82）にする。
# - GIF は 1 コマ目だけを使う（別のコマが要るときは、先に PNG に切り出しておく）。
# - 出力のファイル名は「サブフォルダ名_元の名前.webp」。寸法は <出力フォルダ>/images.json に書く。
# - cwebp が無いときは sips（macOS）で JPEG にする。どちらも無ければ、そのまま写す。
#
# zsh では変数に入れたオプションが 1 つの引数のまま渡ってしまうので、変換はこのスクリプト（bash）でやる。
set -euo pipefail

src_dir=${1:?元の画像のフォルダを指定する}
out_dir=${2:?出力フォルダを指定する}
mkdir -p "$out_dir"
max=1600
json="$out_dir/images.json"
echo "{" > "$json"
first=1

dims() { sips -g pixelWidth -g pixelHeight "$1" 2>/dev/null | awk '/pixelWidth/{w=$2}/pixelHeight/{h=$2}END{print w, h}'; }

while IFS= read -r -d '' f; do
  rel=${f#"$src_dir"/}
  base=$(echo "${rel%.*}" | tr '/ ' '__')
  read -r w h < <(dims "$f") || { w=0; h=0; }
  w=${w:-0}; h=${h:-0}
  resize=()
  if [ "$w" -ge "$h" ] && [ "$w" -gt "$max" ]; then resize=(-resize "$max" 0)
  elif [ "$h" -gt "$w" ] && [ "$h" -gt "$max" ]; then resize=(-resize 0 "$max"); fi
  case "${f##*.}" in gif|GIF) input="$f[0]" ;; *) input="$f" ;; esac
  if command -v cwebp >/dev/null 2>&1 && [[ "$f" != *.gif && "$f" != *.GIF ]]; then
    out="$out_dir/$base.webp"
    cwebp -quiet -q 82 ${resize[@]+"${resize[@]}"} "$f" -o "$out"
  elif command -v magick >/dev/null 2>&1; then
    out="$out_dir/$base.webp"
    magick "$input" -resize "${max}x${max}>" -quality 82 "$out"
  elif command -v sips >/dev/null 2>&1; then
    out="$out_dir/$base.jpg"
    sips -s format jpeg -s formatOptions 82 -Z "$max" "$f" --out "$out" >/dev/null
  else
    out="$out_dir/$(basename "$f")"
    cp "$f" "$out"
  fi
  read -r ow oh < <(dims "$out") || { ow=0; oh=0; }
  [ $first -eq 1 ] || echo "," >> "$json"
  first=0
  printf '  "%s": {"width": %s, "height": %s, "from": "%s"}' "$(basename "$out")" "${ow:-0}" "${oh:-0}" "$rel" >> "$json"
done < <(find "$src_dir" -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.webp' -o -iname '*.gif' \) -print0 | sort -z)

printf '\n}\n' >> "$json"
count=$(grep -c '"width"' "$json" || true)
size=$(du -sh "$out_dir" | cut -f1)
echo "変換した画像: $count 枚（合計 ${size}）→ $out_dir"
echo "寸法: $json"
