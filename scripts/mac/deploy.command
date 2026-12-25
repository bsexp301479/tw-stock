#!/bin/bash
# 雙擊：把 site/ 部署到 Cloudflare Pages。先列出本機與線上的資料日，問過才上傳，之後再核對一次（第 183 輪）
cd "$(dirname "$0")/../.." || exit 1
URL=${URL:-https://tw-marketflow.pages.dev}
end() { [ -t 0 ] && read -n 1 -s -r -p "按任意鍵關閉…"; exit "$1"; }
day() { python3 -c 'import json,sys; d=json.load(sys.stdin); print("資料日", d["date"] + "，匯出", d["status"]["exported_at"][:16].replace("T", " "))' 2>/dev/null || echo "讀不到"; }
online() { curl -fsS -m 20 "$URL/data/latest.json?x=$RANDOM" 2>/dev/null | day; }
page() { [ "$(curl -fsS -m 20 "$URL/?x=$RANDOM" 2>/dev/null | shasum)" = "$(shasum < site/index.html)" ] && echo "相同" || echo "不同"; }
[ -f site/data/latest.json ] || { echo "❌ 還沒有網站檔案，請先執行 python3 -m twstock export"; end 1; }
# latest.json 是匯出最後寫的檔：有檔案比它新 = 匯出沒有完成，上傳後新舊數字會混在一起
[ -z "$(find site/data -name '*.json' -newer site/data/latest.json -print -quit)" ] || { echo "❌ 匯出沒有完成，請先執行 python3 -m twstock export"; end 1; }
L=$(day < site/data/latest.json); echo "本機：$L"
[ "$L" != "讀不到" ] || { echo "❌ 網站檔案有問題，請先執行 python3 -m twstock export"; end 1; }
echo "線上：$(online)；網頁程式和本機$(page)"
[ -z "$(git status --short site 2>/dev/null)" ] || echo "⚠️  site/ 有還沒 commit 的修改，也會一起上傳"
read -r -p "要部署嗎？(y/N) " a
case "$a" in y|Y) ;; *) echo "沒有部署"; end 0 ;; esac
SITE=$PWD/site
(cd /tmp && PATH=/opt/homebrew/bin:$PATH ${NPX:-npx} wrangler pages deploy "$SITE" --project-name tw-marketflow --branch main --commit-dirty=true) || { echo "❌ 部署失敗，請看上方訊息；用下面的「線上」確認現在是哪一版"; echo "線上：$(online)"; end 1; }
sleep "${WAIT:-20}"
echo "線上：$(online)；網頁程式和本機$(page)"
echo "如果仍是舊的，過一分鐘再開 $URL 看頂欄的資料日"
end 0
