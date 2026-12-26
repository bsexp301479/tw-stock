#!/bin/bash
# 建立虛擬環境、安裝套件、檢查 ODBC 驅動與 .env
set -e
cd "$(dirname "$0")/../.."

# 第 203 輪 A203-2（R1185）：macOS 內建的 python3 可能是 3.9，裝得起來但執行會出現 TypeError
PY=python3
[ -d .venv ] && PY=.venv/bin/python
if ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
  echo "❌ 需要 Python 3.10 以上，現在的 $PY 是 $("$PY" -V 2>/dev/null || echo 不能執行或沒有安裝)。請先安裝新版（例如 brew install python）$([ "$PY" = python3 ] || echo '，把 .venv 資料夾移走')，再執行一次"
  exit 1
fi

if [ ! -d .venv ]; then
  echo "▶ 建立虛擬環境 .venv"
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip -q
.venv/bin/python -m pip install -r requirements.txt -q
echo "✅ Python 套件已安裝"

if ! odbcinst -q -d 2>/dev/null | grep -q "ODBC Driver 18 for SQL Server"; then
  echo "⚠️  找不到 ODBC Driver 18，請執行："
  echo "    brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release"
  echo "    HOMEBREW_ACCEPT_EULA=Y brew install msodbcsql18"
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "⚠️  已建立 .env，請填入 DB_PASSWORD 後再執行：.venv/bin/python -m twstock setup-db"
else
  .venv/bin/python -m twstock setup-db
fi
