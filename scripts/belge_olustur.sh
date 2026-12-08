#!/usr/bin/env bash
# docs/teknik-rapor.md → docs/teknik-rapor.pdf (Chrome ile) ve docs/teknik-rapor.docx (python-docx).
# İlk çalıştırmada .run/docvenv içine 'markdown' ve 'python-docx' kurulur. Gereksinim: Google Chrome, python3.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
VENV=.run/docvenv; PNG=.run/diyagram-png; mkdir -p .run "$PNG"
[ -x "$VENV/bin/python" ] || { python3 -m venv "$VENV" && "$VENV/bin/pip" install -q markdown python-docx; }
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
for f in mimari:480 er:520 isleme-hatti:430; do n=${f%%:*}; h=${f##*:}
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --window-size=960,$h \
    --screenshot="$PNG/$n.png" "file://$ROOT/docs/diyagramlar/$n.svg" 2>/dev/null; done
"$VENV/bin/python" scripts/belge_olustur.py docs/teknik-rapor.md docs/teknik-rapor.pdf docs/teknik-rapor.docx "$PNG" \
  "Gerçek Zamanlı Sanal Gözlük Deneme Sistemi — Teknik Rapor"
# Sunum: docs/sunum-kaynak.html → docs/sunum.pdf (16:9, 16 slayt)
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer --allow-file-access-from-files \
  --print-to-pdf="$ROOT/docs/sunum.pdf" "file://$ROOT/docs/sunum-kaynak.html" 2>/dev/null
echo "pdf docs/sunum.pdf"
