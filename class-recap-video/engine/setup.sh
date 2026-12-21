#!/bin/bash
# One-time setup per container (the container loses pip installs and /tmp between days).
# Usage: bash setup.sh /path/to/project      (creates fonts/ img/ clips/ aud/ there)
set -e
P=${1:?project folder}; mkdir -p "$P"/fonts "$P"/img "$P"/clips "$P"/aud "$P"/stills
pip install -q faster-whisper opencv-python-headless 2>&1 | grep -v "running pip as the 'root'" || true
# Fonts: fonts.gstatic.com works (github raw is blocked). An old-IE user agent makes Google Fonts serve ONE full .woff
# (a modern UA serves per-script subsets, and the first one is Cyrillic = tofu boxes).
UA="Mozilla/5.0 (Windows NT 6.1; Trident/7.0; rv:11.0) like Gecko"
get() { u=$(curl -s -A "$UA" "https://fonts.googleapis.com/css2?family=$1" | grep -o 'https://[^)]*\.woff' | head -1); curl -s -o "$P/fonts/$2" "$u"; }
[ -s "$P/fonts/Andika-Bold.woff" ] || get "Andika:wght@700" Andika-Bold.woff
[ -s "$P/fonts/PatrickHand.woff" ] || get "Patrick+Hand" PatrickHand.woff
ls -la "$P/fonts"
test -f /usr/share/fonts/truetype/noto/NotoColorEmoji.ttf || echo "WARNING: NotoColorEmoji missing (apt-get install fonts-noto-color-emoji)"
test -f /usr/share/fonts/opentype/inter/Inter-Black.otf || echo "WARNING: Inter missing (apt-get install fonts-inter)"
python3 -c "import faster_whisper, cv2; print('python deps ok')"
