#!/usr/bin/env bash
# Sanal Gözlük — baslat.sh'nin başlattığı backend ve frontend'i durdurur.
#   ./scripts/durdur.sh          → yalnızca baslat.sh'nin başlattığı süreçler (.run/*.pid)
#   ./scripts/durdur.sh --hepsi  → 8000 ve 5173 portlarını dinleyen tüm süreçler (başka terminalde açılanlar dahil)
# PostgreSQL'e dokunulmaz (başka projeler de kullanabilir). Kapatmak için: brew services stop postgresql@16

set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$ROOT/.run"

stop_pid() {
  local name=$1 file="$RUN/$1.pid"
  [ -f "$file" ] || return 0
  local pid; pid=$(cat "$file")
  if kill -0 "$pid" 2>/dev/null; then
    pkill -TERM -P "$pid" 2>/dev/null
    kill -TERM "$pid" 2>/dev/null && echo "  ✓ $name durduruldu (pid $pid)"
  fi
  rm -f "$file"
}

stop_port() {
  local port=$1 pids; pids=$(lsof -ti tcp:"$port" -sTCP:LISTEN 2>/dev/null)
  [ -n "$pids" ] && kill -TERM $pids 2>/dev/null && echo "  ✓ $port portu kapatıldı (pid $(echo $pids | tr '\n' ' '))"
}

stop_pid backend
stop_pid frontend
if [ "${1:-}" = "--hepsi" ]; then
  stop_port 8000
  stop_port 5173
fi
sleep 0.5
for p in 8000 5173; do
  if lsof -nP -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "  ! $p portu hâlâ açık (baslat.sh dışında başlatılmış olabilir). Kapatmak için: ./scripts/durdur.sh --hepsi"
  fi
done
echo "Tamam."
