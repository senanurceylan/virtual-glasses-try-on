#!/usr/bin/env bash
# Sanal Gözlük — tüm bileşenleri tek komutla başlatır (macOS, Homebrew PostgreSQL 16).
#   ./scripts/baslat.sh          → kontrol + PostgreSQL + backend (8000) + frontend (5173) + sağlık kontrolü
# Durdurmak için: ./scripts/durdur.sh
# Zaten çalışan bir backend/frontend varsa yeniden başlatılmaz, olduğu gibi kullanılır.
# Kurulum yapmaz (pip/npm install, migration); eksik bir şey varsa ne yapılacağını söyler.

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$ROOT/.run"
mkdir -p "$RUN"
cd "$ROOT"

ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '  \033[33m!\033[0m %s\n' "$*"; }
fail() { printf '  \033[31m✗\033[0m %s\n' "$*"; FAILED=1; }
FAILED=0
port_busy() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

echo "1) Ortam kontrolleri"
command -v node >/dev/null && ok "Node.js $(node -v)" || fail "Node.js bulunamadı (https://nodejs.org, ≥ 20)"
[ -d node_modules ] && ok "node_modules var" || fail "Frontend bağımlılıkları yok → npm install"
[ -f public/models/face_landmarker.task ] && ok "MediaPipe yüz modeli var" || fail "Yüz modeli yok → npm run model"
[ -x backend/.venv/bin/python ] && ok "Backend Python ortamı (backend/.venv)" || fail "Backend ortamı yok → backend/README.md › Kurulum"
[ -f backend/.env ] && ok "backend/.env var (içeriği okunmaz)" || fail "backend/.env yok → cp backend/.env.example backend/.env ve şifreyi doldurun"

echo "2) SVM model dosyası"
MODEL=backend/models/face_shape_svm.json
MANIFEST=backend/app/ml/model_manifest.json
if [ -f "$MODEL" ]; then
  WANT=$(python3 -c "import json;print(json.load(open('$MANIFEST'))['sha256'])")
  HAVE=$(shasum -a 256 "$MODEL" | cut -d' ' -f1)
  [ "$WANT" = "$HAVE" ] && ok "Model mevcut, SHA-256 manifest ile aynı" || warn "Model SHA-256 manifest ile uyuşmuyor; SVM devre dışı kalır (geometrik analiz çalışır)"
else
  warn "Model yok ($MODEL). SVM modu 'kullanılamıyor' der; geri kalan her şey çalışır. Kurulum: backend/README.md › Yüz şekli SVM servisi"
fi

[ "$FAILED" = 1 ] && { echo; echo "Eksikler giderilmeden başlatılamıyor."; exit 1; }

echo "3) PostgreSQL"
if pg_isready -q -h localhost -p 5432 2>/dev/null; then
  ok "PostgreSQL çalışıyor (localhost:5432)"
else
  warn "PostgreSQL kapalı; başlatılıyor (brew services start postgresql@16)"
  brew services start postgresql@16 >/dev/null 2>&1
  for _ in $(seq 1 20); do pg_isready -q -h localhost -p 5432 && break; sleep 0.5; done
  pg_isready -q -h localhost -p 5432 && ok "PostgreSQL başlatıldı" || { fail "PostgreSQL başlatılamadı"; exit 1; }
fi
CUR=$(cd backend && .venv/bin/alembic current 2>/dev/null | awk '{print $1}' | tail -1)
HEAD=$(cd backend && .venv/bin/alembic heads 2>/dev/null | awk '{print $1}' | tail -1)
if [ -n "$HEAD" ] && [ "$CUR" = "$HEAD" ]; then ok "Veri tabanı şeması güncel ($CUR)"; else warn "Şema güncel değil ($CUR → $HEAD): cd backend && .venv/bin/alembic upgrade head"; fi

echo "4) Backend (FastAPI, 127.0.0.1:8000)"
if port_busy 8000; then
  ok "8000 portunda zaten çalışıyor; yeniden başlatılmadı"
else
  cd "$ROOT/backend"
  nohup .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 </dev/null >"$RUN/backend.log" 2>&1 &
  echo $! >"$RUN/backend.pid"
  cd "$ROOT"
  ok "Başlatıldı (günlük: .run/backend.log)"
fi

echo "5) Frontend (Vite, localhost:5173)"
if port_busy 5173; then
  ok "5173 portunda zaten çalışıyor; yeniden başlatılmadı"
else
  BROWSER=none nohup npm run dev -- --strictPort </dev/null >"$RUN/frontend.log" 2>&1 &
  echo $! >"$RUN/frontend.pid"
  ok "Başlatıldı (günlük: .run/frontend.log)"
fi

echo "6) Sağlık kontrolü"
for _ in $(seq 1 40); do curl -fs http://127.0.0.1:8000/health >/dev/null 2>&1 && break; sleep 0.5; done
DB=$(curl -fs http://127.0.0.1:8000/health/db 2>/dev/null)
[ -n "$DB" ] && ok "Backend + veri tabanı: $DB" || fail "Backend yanıt vermiyor (bkz. .run/backend.log)"
ML=$(curl -fs http://127.0.0.1:8000/api/ml/face-shape/model 2>/dev/null | python3 -c "import json,sys;d=json.load(sys.stdin);print(('hazır, sürüm '+d['version']) if d['available'] else ('kullanılamıyor: '+str(d['error'])))" 2>/dev/null)
[ -n "$ML" ] && ok "SVM servisi: $ML" || warn "SVM servisi durumu alınamadı"
for _ in $(seq 1 40); do curl -fs http://localhost:5173/ >/dev/null 2>&1 && break; sleep 0.5; done
curl -fs http://localhost:5173/ >/dev/null 2>&1 && ok "Frontend yanıt veriyor" || fail "Frontend yanıt vermiyor (bkz. .run/frontend.log)"
curl -fs http://localhost:5173/api/catalog >/dev/null 2>&1 && ok "Frontend → backend proxy çalışıyor" || warn "Proxy üzerinden katalog alınamadı"

echo
echo "Uygulama:  http://localhost:5173   (Chrome önerilir; kamera izni verin)"
echo "API:       http://127.0.0.1:8000/docs"
echo "Durdurmak: ./scripts/durdur.sh"
[ "$FAILED" = 1 ] && exit 1 || exit 0
