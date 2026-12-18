#!/usr/bin/env bash
# ppt 도구 준비: 글꼴(OFL)과 아이콘(Lucide, ISC)을 받아 두고 글꼴을 시스템에 알린다. 여러 번 돌려도 된다.
# 둘 다 용량이 커서 git에 올리지 않는다(.gitignore). 새 PC에서는 이것부터 실행.
set -euo pipefail
cd "$(dirname "$0")/../assets"
mkdir -p fonts icons
B=https://raw.githubusercontent.com/google/fonts/main/ofl
for p in "notosanskr/NotoSansKR%5Bwght%5D.ttf" "notoserifkr/NotoSerifKR%5Bwght%5D.ttf" "jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf" \
         "blackhansans/BlackHanSans-Regular.ttf" "dohyeon/DoHyeon-Regular.ttf" "notosanskr/OFL.txt"; do
  f=$(basename "$p" | sed 's/%5B/[/;s/%5D/]/')
  [ -s "fonts/$f" ] || { curl -sfL -o "fonts/$f" "$B/$p" && echo "글꼴 $f"; }
done
mkdir -p ~/.local/share/fonts && ln -sfn "$PWD/fonts" ~/.local/share/fonts/ppt && fc-cache -f >/dev/null
if [ ! -s icons/tags.json ]; then
  T=$(mktemp -d); (cd "$T" && npm pack lucide-static --silent >/dev/null && tar xzf lucide-static-*.tgz)
  cp "$T"/package/icons/*.svg "$T"/package/{tags.json,LICENSE} icons/ && rm -rf "$T" && echo "아이콘 $(ls icons/*.svg | wc -l)개"
fi
ls ~/.cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell >/dev/null 2>&1 \
  || echo "캡처용 크롬 없음: npx playwright install chromium-headless-shell (또는 PPT_CHROME=/경로)"
echo "준비 끝"
